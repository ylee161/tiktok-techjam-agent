"""run_iteration() —— ticket #15 的核心交付：一次真实的外层迭代，从 hypothesis
到 evaluate_candidate() 打分到 champion 更新，全部真跑（`harness.evaluate_candidate`
真的训练 FM，不是假数据）。唯一还没接真的地方是 hypothesis 的**来源**——这里接受
一个 stubbed/fixture hypothesis（下面的 `SEED_HYPOTHESIS_POOL`），#16 会把它换成
`agent.router.complete()` 的真实 LLM 输出；`run_iteration()` 本身的契约（parent
run + hypothesis -> 新 run_id -> ledger 行 -> champion 更新）不因此改变。
"""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import harness  # noqa: E402
import ledger as _ledger  # noqa: E402

from agent import loop_guard  # noqa: E402

# #15 验收条款里的 "stubbed/fixture hypothesis"：循环喂 harness.py 里*已经实现*的
# feature variant。censored_watch_time_head / listwise / sequence_head（solution.py
# 里 staged 的三个真候选）在这里故意不出现——它们没有可运行的实现，用它们当
# fixture 会假装 run_iteration() 验证过还不存在的代码路径。
SEED_HYPOTHESIS_POOL = (
    {'variant': 'honest_history', 'description': 'per-user history count, honest per-fold snapshot'},
    {'variant': 'base', 'description': 're-confirm the fm floor (no feature change)'},
)


def seed_champion_floor(data_dir, ledger_path=None, **eval_kwargs):
    """V-21：iteration 0 的 champion 是未修改的 fm baseline，`run_id='0'`，
    `parent_run_id=None`。用 harness 自己的口径（`evaluate_candidate(variant='base')`）
    跑一次，而不是照抄 `baseline_scores.json` 里独立测出的数字——这样往后每一次
    候选比较，都是跟"同一套训练/评分流程下的 fm"比，不是跟一个可能用了不同
    epoch/lr 设置的历史数字比。
    """
    result = harness.evaluate_candidate(
        data_dir, variant='base', fold_scheme='production', run_id='0', parent_run_id=None,
        phase='INIT', iteration=0, hypothesis='fm baseline (champion floor)',
        ledger_path=ledger_path, **eval_kwargs)
    return {
        'champion_run_id': '0', 'champion_h_B': result['h_B'],
        'champion_val_primary': result['val_primary'], 'champion_unbiased': result['unbiased'],
        'champion_h_select': result['h_select'], 'fm_seed_result': result,
    }


def run_iteration(data_dir, hypothesis, state, ledger_path=None, run_id=None,
                   phase='REFINEMENT', **eval_kwargs):
    """一次外层迭代。`hypothesis` 是 `{'variant': <harness.py 已知的 variant 名>,
    'description': ...}`；`state` 至少要有 `champion_run_id`/`champion_h_B`/
    `champion_val_primary`/`champion_unbiased`（`seed_champion_floor()` 的返回值
    可以直接摊平进 state）。champion 只在新 run 的 val_primary 超过
    `champion_val_primary + ε` **且没被 veto** 时才更新（veto=True 直接不接受，
    不看分数——"never cut the veto"是标准规则）；否则保留原 champion，不是报错。
    """
    variant = hypothesis['variant']
    run_id = run_id or _ledger.new_run_id()
    parent_run_id = state.get('champion_run_id')
    iteration = state.get('outer_iteration', 0)

    result = harness.evaluate_candidate(
        data_dir, variant=variant, fold_scheme='production',
        champion_h_B=state.get('champion_h_B'), champion_unbiased=state.get('champion_unbiased'),
        run_id=run_id, parent_run_id=parent_run_id, phase=phase, iteration=iteration,
        hypothesis=hypothesis.get('description', variant), ledger_path=ledger_path, **eval_kwargs)

    replace = (
        result['veto'] is not True
        and loop_guard.champion_should_replace(result['val_primary'],
                                                state.get('champion_val_primary', float('-inf')))
    )
    if replace:
        state['champion_run_id'] = run_id
        state['champion_h_B'] = result['h_B']
        state['champion_val_primary'] = result['val_primary']
        state['champion_unbiased'] = result['unbiased']

    converged = loop_guard.record_delta_and_check_convergence(state, result['h_select'])

    return {
        'run_id': run_id, 'parent_run_id': parent_run_id, 'phase': phase, 'iteration': iteration,
        'hypothesis': hypothesis.get('description', variant), 'h_select': result['h_select'],
        'val_primary': result['val_primary'], 'veto': result['veto'], 'accepted': replace,
        'converged': converged, 'error_category': 'none', 'harness_result': result,
    }


def make_iteration_fn(data_dir, hypothesis_pool=SEED_HYPOTHESIS_POOL, ledger_path=None,
                       **eval_kwargs):
    """把 `run_iteration()` 包成 `agent.chassis.run()` 要的 `iteration_fn(state) ->
    dict` 形状。`hypothesis_pool` 循环喂——#16 接入真实 LLM 后，这里会换成
    `agent.router.complete()` 解析出的提案，`run_iteration()` 本身不用改。
    """
    cycle = itertools.cycle(hypothesis_pool)

    def _fn(state):
        return run_iteration(data_dir, next(cycle), state, ledger_path=ledger_path, **eval_kwargs)
    return _fn
