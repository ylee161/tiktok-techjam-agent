"""Phase machine —— INIT -> REFINEMENT -> SUBMISSION -> DONE，checkpoint/resume。

这是 #14 的交付核心：一个真的跑得起来、每步 checkpoint、能从 checkpoint 冷启动
恢复的外层循环骨架。它**不实现** `run_iteration()` 本身的真实逻辑（那是 #15
的范围，#15 又依赖 #11 的 `evaluate_candidate()`——P1 the spine 还没建好，
所以 #15 目前是真实被阻塞的，不是我选择跳过）。chassis 接受一个可插拔的
`iteration_fn(state) -> dict`，#15 到位后把它换成真的 run_iteration 调用即可；
这里默认的 `_selftest_iteration_fn` 只用于证明骨架本身正确（checkpoint 写入、
resume 续跑、budget 硬停、reserved submission 迭代存活），不是实际候选评分。
"""
import argparse
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # 让 `import ledger` 生效
import ledger  # noqa: E402  (repo 既有约定：顶层裸 import，见 tools.py/firewall.py)

from agent import checkpoint_io, config, loop_guard  # noqa: E402

logger = logging.getLogger(__name__)

PHASE_INIT = 'INIT'
PHASE_REFINEMENT = 'REFINEMENT'
PHASE_SUBMISSION = 'SUBMISSION'
PHASE_DONE = 'DONE'


def fresh_state() -> dict:
    return {
        'phase': PHASE_INIT,
        'outer_iteration': 0,
        'submission_iteration': 0,
        'elapsed_before_s': 0.0,
        'champion_run_id': None,
        'champion_val_primary': None,
        'history': [],
        'error_categories_seen': [],
    }


def load_or_init_state(checkpoint_path) -> dict:
    if checkpoint_io.checkpoint_exists(checkpoint_path):
        state = checkpoint_io.load_checkpoint(checkpoint_path)
        logger.info("resumed from checkpoint: phase=%s outer_iteration=%d elapsed_before_s=%.1f",
                    state.get('phase'), state.get('outer_iteration', 0),
                    state.get('elapsed_before_s', 0.0))
    else:
        state = fresh_state()
        logger.info("no checkpoint at %s — starting cold", checkpoint_path)
    state['_process_start_monotonic'] = time.monotonic()
    return state


def _seed_champion_floor(state: dict) -> None:
    """迭代 0 的 champion 是未修改的 fm baseline，run_id=0，parent_run_id=null
    （V-21，决策 #12）。chassis 只负责把这个种子放进 state；真实的 fm
    val_primary 数值由 #15 接上 evaluate_candidate() 后填入——这里先占位
    None，#15 落地时第一件事就是把它变成真的数字，不能悄悄留空跑过去。
    """
    if state.get('champion_run_id') is None:
        state['champion_run_id'] = '0'
        state['champion_val_primary'] = state.get('fm_val_primary_seed')  # None 直到 #15


def _save(state: dict, checkpoint_path) -> None:
    to_dump = {k: v for k, v in state.items() if not k.startswith('_')}
    to_dump['elapsed_before_s'] = loop_guard.current_elapsed_s(state)
    checkpoint_io.save_checkpoint(checkpoint_path, to_dump)


def _log_if_not_already(ledger_path, row: dict) -> None:
    """Real bug, found running #18 for real: every `run_iteration()`-based
    `iteration_fn` (#15/#16/#17 — `make_iteration_fn`/`make_live_iteration_fn`/
    `make_full_live_iteration_fn`/`make_discovery_iteration_fn`) already writes its
    own ledger row via `harness.evaluate_candidate(ledger_path=...)` (or, on a
    discovery failure, an explicit `_ledger.append()`). Chassis appending here
    *again*, from the row it got back, produced a second row under the SAME
    `run_id` with DIFFERENT field values -- `evaluate_candidate()`'s own row's
    `accepted` means "not vetoed"; `run_iteration()`'s returned row's `accepted`
    means "became champion" -- corrupting exactly what Block 11 depends on
    ("every number traceable to a ledger row"). Only `_selftest_iteration_fn`
    (chassis's own checkpoint/resume fixture, which writes nothing itself) still
    needs chassis to log on its behalf -- it never sets `_already_logged`.
    """
    if row.get('_already_logged'):
        return
    ledger.append(ledger_path, ledger.make_row(**{k: row.get(k) for k in row if k in ledger.SCHEMA}))


def run(iteration_fn, checkpoint_path=config.DEFAULT_CHECKPOINT_PATH,
        ledger_path=config.DEFAULT_LEDGER_PATH, max_wall_s=None,
        stop_after_n_new_iterations=None):
    """跑到 DONE，或者跑够 `stop_after_n_new_iterations` 次新迭代就提前返回
    （后者只用于"kill 模拟"测试：真实进程会一路跑到 DONE 或预算耗尽）。
    """
    state = load_or_init_state(checkpoint_path)
    _seed_champion_floor(state)
    new_iterations_done = 0

    while state['phase'] != PHASE_DONE:
        if max_wall_s is not None and loop_guard.current_elapsed_s(state) >= max_wall_s:
            break

        if state['phase'] == PHASE_INIT:
            state['phase'] = PHASE_REFINEMENT
            _save(state, checkpoint_path)
            continue

        if state['phase'] == PHASE_REFINEMENT:
            exhausted = (loop_guard.should_exit_outer(state)
                         or loop_guard.refinement_budget_exhausted(state))
            if exhausted:
                state['phase'] = PHASE_SUBMISSION
                _save(state, checkpoint_path)
                continue
            row = iteration_fn(state)
            state['outer_iteration'] += 1
            state['history'].append(row)
            if row.get('error_category') and row['error_category'] != 'none':
                state['error_categories_seen'].append(row['error_category'])
            if row.get('val_primary') is not None and state.get('champion_val_primary') is not None:
                if loop_guard.champion_should_replace(row['val_primary'], state['champion_val_primary']):
                    state['champion_run_id'] = row.get('run_id')
                    state['champion_val_primary'] = row['val_primary']
            if row.get('h_select') is not None:
                loop_guard.record_delta_and_check_convergence(state, row['h_select'])
            _log_if_not_already(ledger_path, row)
            _save(state, checkpoint_path)
            new_iterations_done += 1

        elif state['phase'] == PHASE_SUBMISSION:
            # 2 个 reserved 迭代 —— 即使 refinement 是被人为耗尽的，这两次也要跑（V-10）。
            if state['submission_iteration'] >= config.RESERVED_SUBMISSION_ITERATIONS:
                state['phase'] = PHASE_DONE
                _save(state, checkpoint_path)
                continue
            row = iteration_fn(state)
            state['submission_iteration'] += 1
            state['history'].append(row)
            _log_if_not_already(ledger_path, row)
            _save(state, checkpoint_path)
            new_iterations_done += 1

        if (stop_after_n_new_iterations is not None
                and new_iterations_done >= stop_after_n_new_iterations):
            break

    return state


# --------------------------------------------------------------------- self-test fixture
def _selftest_iteration_fn(state: dict) -> dict:
    """纯骨架自检用：产生一个单调上升然后收敛的假 h_select/val_primary 序列，
    不碰真实数据、不调用 evaluate_candidate()。用来验证 chassis 本身
    （checkpoint/resume/budget/reserved-submission），不是用来验证候选质量。
    """
    n = state['outer_iteration']
    time.sleep(0.05)   # 让"迭代之间有真实耗时"这件事在 wall-clock 测试里可观测
    h_select = 0.50 + min(n, 8) * 0.01
    val_primary = h_select - 0.01
    return {
        'run_id': f"selftest-{n}",
        'parent_run_id': state.get('champion_run_id'),
        'phase': state['phase'],
        'iteration': n,
        'hypothesis': f"fixture iteration {n}",
        'h_select': h_select,
        'val_primary': val_primary,
        'error_category': 'none',
        'accepted': None,
    }


def main():
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--checkpoint', default=config.DEFAULT_CHECKPOINT_PATH)
    ap.add_argument('--ledger', default=config.DEFAULT_LEDGER_PATH)
    ap.add_argument('--stop-after', type=int, default=None,
                     help='停在这么多次*新*迭代之后（用于 kill 模拟测试）')
    ap.add_argument('--resume', action='store_true', help='no-op：resume 是自动的，'
                     '有 checkpoint 就续跑；这个 flag 只是让调用方的意图显式可读')
    args = ap.parse_args()
    final_state = run(_selftest_iteration_fn, checkpoint_path=args.checkpoint,
                       ledger_path=args.ledger, stop_after_n_new_iterations=args.stop_after)
    print(f"phase={final_state['phase']} outer_iteration={final_state['outer_iteration']} "
          f"submission_iteration={final_state['submission_iteration']}")


if __name__ == '__main__':
    main()
