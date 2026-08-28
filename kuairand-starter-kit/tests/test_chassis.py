"""P2 Block 5 —— chassis (ticket #14) 的验收测试。全部离线、不碰真实数据/网络。"""
import json
import os
import signal
import subprocess
import sys
import time

import numpy as np
import pytest

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT_ROOT)

from agent import checkpoint_io, code_runner, config, loop_guard, retry_loop  # noqa: E402


# --------------------------------------------------------------------- checkpoint_io
def test_checkpoint_roundtrip(tmp_path):
    path = tmp_path / 'ckpt.json'
    data = {'a': 1, 'b': np.int64(7), 'c': np.float32(0.5), 'd': np.array([1, 2, 3])}
    checkpoint_io.save_checkpoint(path, data)
    loaded = checkpoint_io.load_checkpoint(path)
    assert loaded == {'a': 1, 'b': 7, 'c': pytest.approx(0.5), 'd': [1, 2, 3]}


def test_checkpoint_atomic_write_leaves_no_tmp_residue(tmp_path):
    path = tmp_path / 'ckpt.json'
    checkpoint_io.save_checkpoint(path, {'x': 1})
    checkpoint_io.save_checkpoint(path, {'x': 2})
    assert not (tmp_path / 'ckpt.json.tmp').exists()
    assert checkpoint_io.load_checkpoint(path) == {'x': 2}


def test_checkpoint_corrupt_file_raises(tmp_path):
    path = tmp_path / 'ckpt.json'
    path.write_text('{not json')
    with pytest.raises(RuntimeError):
        checkpoint_io.load_checkpoint(path)


# --------------------------------------------------------------------- code_runner (V-12)
def test_code_runner_syntax_error_classified():
    result = code_runner.run_script("def f(:\n    pass\n")
    assert code_runner.classify_error(result) == 'syntax_error'


def test_code_runner_timeout_classified():
    result = code_runner.run_script("import time\ntime.sleep(5)\n", timeout=1)
    assert result.timed_out
    assert code_runner.classify_error(result) == 'timeout'


def test_code_runner_success_classified_none():
    result = code_runner.run_script("print('ok')\n")
    assert result.returncode == 0
    assert code_runner.classify_error(result) == 'none'


def test_code_runner_oom_classified():
    # 真的分配到 OOM 在 CI 里不可控（可能被系统杀、可能巨慢）——用一个显式抛
    # MemoryError 的脚本模拟"进程报出内存问题"这一类信号，这是 classify_error
    # 唯一承诺要认出来的 OOM 形态（真实 OOM killer 走的是 returncode 那条分支，
    # 单独在下面测）。
    result = code_runner.run_script("raise MemoryError('simulated OOM')\n")
    assert code_runner.classify_error(result) == 'oom'


def test_code_runner_oom_returncode_classified():
    class Fake:
        timed_out = False
        returncode = -9
        stderr = ''
    assert code_runner.classify_error(Fake()) == 'oom'


# --------------------------------------------------------------------- retry_loop (V-12)
def test_retry_loop_repairs_syntax_error_and_continues():
    attempts = {'n': 0}

    def repair(script, category):
        attempts['n'] += 1
        return "print('fixed')\n"   # 修好了

    outcome = retry_loop.run_with_repair("def f(:\n", repair_fn=repair, max_attempts=3)
    assert outcome.succeeded
    assert outcome.error_categories[0] == 'syntax_error'
    assert outcome.error_categories[-1] == 'none'
    assert attempts['n'] == 1


def test_retry_loop_gives_up_after_max_attempts_without_raising():
    outcome = retry_loop.run_with_repair("def f(:\n", repair_fn=None, max_attempts=3)
    assert outcome.gave_up
    assert outcome.attempts == 3
    assert not outcome.succeeded
    assert all(c == 'syntax_error' for c in outcome.error_categories)


def test_retry_loop_survives_timeout_with_repair():
    scripts = iter(["import time\ntime.sleep(5)\n", "print('recovered')\n"])

    def repair(script, category):
        assert category == 'timeout'
        return next(scripts)

    outcome = retry_loop.run_with_repair(next(scripts), repair_fn=repair,
                                          max_attempts=2, timeout=1)
    assert outcome.succeeded


# --------------------------------------------------------------------- loop_guard: budget (V-10)
def test_budget_hard_stop_on_iteration_count():
    state = {'outer_iteration': config.OUTER_LOOP_MAX, '_process_start_monotonic': time.monotonic(),
              'elapsed_before_s': 0.0}
    assert loop_guard.should_exit_outer(state)


def test_budget_hard_stop_on_wall_clock():
    state = {'outer_iteration': 0, '_process_start_monotonic': time.monotonic(),
              'elapsed_before_s': config.WALL_CLOCK_BUDGET_S + 1}
    assert loop_guard.should_exit_outer(state)


def test_wall_clock_carries_over_correctly_across_resume():
    # Simulate: first "process" ran for 0.2s of wall time before checkpointing
    # elapsed_before_s=0.2; a fresh "process" resumes and its own monotonic
    # clock restarts at 0 for _process_start_monotonic. Elapsed must be
    # 0.2 + (time since this process started), not just the latter alone.
    state = {'elapsed_before_s': 0.2, '_process_start_monotonic': time.monotonic() - 0.05}
    elapsed = loop_guard.current_elapsed_s(state)
    assert elapsed >= 0.2 + 0.04   # carried-over 0.2s + ~0.05s this process, not just ~0.05s


def test_reserved_submission_iterations_survive_artificial_exhaustion():
    # 人为耗尽 refinement：outer_iteration 撞到 (OUTER_LOOP_MAX - RESERVED)。
    refinement_cap = config.OUTER_LOOP_MAX - config.RESERVED_SUBMISSION_ITERATIONS
    state = {'outer_iteration': refinement_cap, '_process_start_monotonic': time.monotonic(),
              'elapsed_before_s': 0.0}
    assert loop_guard.refinement_budget_exhausted(state)
    # 但整体预算还没到硬顶——submission 阶段的 2 次还没跑，不该被 should_exit_outer 拦下。
    assert not loop_guard.should_exit_outer(state)


# --------------------------------------------------------------------- loop_guard: convergence
def test_convergence_streak_requires_n_consecutive_small_deltas():
    state = {}
    assert not loop_guard.record_delta_and_check_convergence(state, 0.50)   # first point, no delta yet
    assert not loop_guard.record_delta_and_check_convergence(state, 0.50 + config.CONVERGENCE_EPSILON)
    assert not loop_guard.record_delta_and_check_convergence(state, 0.50 + 2 * config.CONVERGENCE_EPSILON)
    converged = False
    val = 0.50 + 2 * config.CONVERGENCE_EPSILON
    for _ in range(config.CONVERGENCE_N):
        val += config.CONVERGENCE_EPSILON * 0.5   # small deltas
        converged = loop_guard.record_delta_and_check_convergence(state, val)
    assert converged


def test_convergence_streak_resets_on_big_delta():
    state = {}
    loop_guard.record_delta_and_check_convergence(state, 0.5)
    loop_guard.record_delta_and_check_convergence(state, 0.5001)
    loop_guard.record_delta_and_check_convergence(state, 0.5002)
    assert state['convergence_streak'] == 2
    loop_guard.record_delta_and_check_convergence(state, 0.6)   # big jump
    assert state['convergence_streak'] == 0


def test_should_exit_outer_stops_on_honest_convergence_not_just_budget():
    """ticket #18 / V-16: convergence must actually stop the outer loop, not just be
    recorded in `state['convergence_streak']` and ignored."""
    state = {'outer_iteration': 3, 'convergence_streak': config.CONVERGENCE_N,
              '_process_start_monotonic': time.monotonic(), 'elapsed_before_s': 0.0}
    assert loop_guard.should_exit_outer(state)   # well under both budgets, but converged


def test_should_exit_outer_does_not_stop_before_convergence_streak_reached():
    state = {'outer_iteration': 3, 'convergence_streak': config.CONVERGENCE_N - 1,
              '_process_start_monotonic': time.monotonic(), 'elapsed_before_s': 0.0}
    assert not loop_guard.should_exit_outer(state)


def test_lower_k_logs_the_decision():
    state = {'outer_iteration': 7}
    new_k = loop_guard.lower_k(state, 1, reason='TPM ceiling too tight at K=2')
    assert new_k == 1
    assert loop_guard.current_k(state) == 1
    assert state['k_decisions'] == [{'from': config.K_INNER_WIDTH, 'to': 1,
                                       'reason': 'TPM ceiling too tight at K=2', 'iteration': 7}]


def test_lower_k_rejects_a_non_decrease():
    with pytest.raises(ValueError):
        loop_guard.lower_k({}, config.K_INNER_WIDTH, reason='not actually lower')


def test_champion_replace_requires_beating_epsilon():
    assert not loop_guard.champion_should_replace(0.501, 0.500)   # under epsilon
    assert loop_guard.champion_should_replace(0.503, 0.500)       # clears epsilon


# --------------------------------------------------------------------- loop_guard: seek_help (V-25)
def test_seek_help_auto_denies_without_stalling():
    called = {'fallback': False}

    def fallback():
        called['fallback'] = True
        return 'fallback-answer'

    record = loop_guard.seek_help({}, 'is this candidate safe?', fallback,
                                   get_operator_answer=None, timeout_s=0.01)
    assert called['fallback']
    assert record['answered_by'] == 'auto-deny'
    assert record['intervention_flag'] is False
    assert record['answer'] == 'fallback-answer'


def test_seek_help_operator_answer_counts_as_intervention():
    record = loop_guard.seek_help({}, 'q', lambda: 'never', get_operator_answer=lambda: 'yes',
                                   timeout_s=5)
    assert record['answered_by'] == 'operator'
    assert record['intervention_flag'] is True


# --------------------------------------------------------------------- chassis end-to-end
def _run_chassis(checkpoint, ledger, stop_after=None, timeout=30):
    cmd = [sys.executable, '-m', 'agent.chassis', '--checkpoint', str(checkpoint),
           '--ledger', str(ledger)]
    if stop_after is not None:
        cmd += ['--stop-after', str(stop_after)]
    return subprocess.run(cmd, cwd=KIT_ROOT, capture_output=True, text=True, timeout=timeout)


def test_chassis_executes_and_checkpoints_one_iteration(tmp_path):
    ckpt, led = tmp_path / 'c.json', tmp_path / 'l.jsonl'
    proc = _run_chassis(ckpt, led, stop_after=1)
    assert proc.returncode == 0, proc.stderr
    assert checkpoint_io.checkpoint_exists(ckpt)
    state = checkpoint_io.load_checkpoint(ckpt)
    assert state['outer_iteration'] >= 1
    assert os.path.exists(led)
    with open(led) as fh:
        rows = [json.loads(l) for l in fh]
    assert len(rows) >= 1
    assert rows[0]['run_id'] == 'selftest-0'


def test_chassis_does_not_double_log_a_self_logging_iteration_fn(tmp_path):
    """Real bug, found running #18 for real: every run_iteration()-based
    iteration_fn already writes its own ledger row via
    harness.evaluate_candidate(ledger_path=...); chassis.run() used to append a
    SECOND, differently-shaped row under the same run_id every iteration --
    corrupting exactly what Block 11 depends on. A row must carry
    `_already_logged=True` (what every real run_iteration()-based fn sets) to
    suppress chassis's own append.
    """
    import ledger as _ledger
    from agent import chassis

    ckpt, led = str(tmp_path / 'c.json'), str(tmp_path / 'l.jsonl')

    def self_logging_fn(state):
        n = state['outer_iteration']
        row = _ledger.make_row(run_id=f'real-{n}', parent_run_id=state.get('champion_run_id'),
                                phase=state['phase'], iteration=n, hypothesis='x',
                                h_select=0.6, val_primary=0.6, accepted=True)
        _ledger.append(led, row)   # the real component already logged this, for real
        return {'run_id': f'real-{n}', 'h_select': 0.6, 'val_primary': 0.6,
                'error_category': 'none', 'accepted': None, '_already_logged': True}

    chassis.run(self_logging_fn, checkpoint_path=ckpt, ledger_path=led,
                stop_after_n_new_iterations=3)
    rows = _ledger.read_all(led)
    run_ids = [r['run_id'] for r in rows]
    assert len(run_ids) == len(set(run_ids)), f"duplicate run_ids in ledger: {run_ids}"
    assert run_ids == ['real-0', 'real-1', 'real-2']


def test_chassis_still_logs_on_its_own_when_iteration_fn_does_not(tmp_path):
    """Backward-compat: an iteration_fn that never sets `_already_logged` (the
    selftest fixture's own shape) must still get logged by chassis -- the fix
    above must not silently stop logging for a plain iteration_fn.
    """
    import ledger as _ledger
    from agent import chassis

    ckpt, led = str(tmp_path / 'c.json'), str(tmp_path / 'l.jsonl')
    chassis.run(chassis._selftest_iteration_fn, checkpoint_path=ckpt, ledger_path=led,
                stop_after_n_new_iterations=2)
    rows = _ledger.read_all(led)
    assert len(rows) == 2
    assert rows[0]['run_id'] == 'selftest-0'


def test_chassis_kill_mid_run_then_resume(tmp_path):
    """真的 kill -9 一个正在跑的 chassis 子进程，再用同一个 checkpoint 路径重新
    启动，确认它从上次的 iteration 续跑，而不是从 0 冷启动（V-11）。
    """
    ckpt, led = tmp_path / 'c.json', tmp_path / 'l.jsonl'
    cmd = [sys.executable, '-m', 'agent.chassis', '--checkpoint', str(ckpt), '--ledger', str(led)]
    proc = subprocess.Popen(cmd, cwd=KIT_ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        # 等到至少写出过 2 次迭代的 checkpoint 再 kill —— 给它一点真实运行时间。
        deadline = time.monotonic() + 10
        seen_iter = -1
        while time.monotonic() < deadline:
            if checkpoint_io.checkpoint_exists(ckpt):
                try:
                    seen_iter = checkpoint_io.load_checkpoint(ckpt).get('outer_iteration', -1)
                except RuntimeError:
                    seen_iter = -1   # 正好撞上原子写窗口之外的极端情况，重试
            if seen_iter >= 2:
                break
            time.sleep(0.05)
        assert seen_iter >= 2, "chassis did not make progress before the kill deadline"
        os.kill(proc.pid, signal.SIGKILL)
        proc.wait(timeout=5)
    finally:
        if proc.poll() is None:
            proc.kill()

    state_before_resume = checkpoint_io.load_checkpoint(ckpt)
    iter_at_kill = state_before_resume['outer_iteration']

    resumed = _run_chassis(ckpt, led, stop_after=1)
    assert resumed.returncode == 0, resumed.stderr
    state_after = checkpoint_io.load_checkpoint(ckpt)
    # Resume 必须从 kill 时的进度继续，不是从 0 冷启动重来。
    assert state_after['outer_iteration'] == iter_at_kill + 1
    assert state_after['elapsed_before_s'] >= state_before_resume['elapsed_before_s']
