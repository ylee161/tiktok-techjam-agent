"""ticket #17 — agent/discovery.py: tool-grounded discovery -> sanity/repair ->
score_fn, plus its wiring into run_iteration()'s champion-replace contract.
Fast/mocked tests exercise the loop logic and ordering guarantee; a handful of
@pytest.mark.slow tests do one real pass (real LLM if a key is registered, real FM
champion floor, real subprocess training) to prove the wiring end-to-end.
"""
import json
import os
import sys

import pytest

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT_ROOT)

import harness  # noqa: E402
from agent import discovery, model_runner, router as R  # noqa: E402

SEED_HYPOTHESIS = (
    "duration_ms and play_time_ms encode more than a single long_view threshold "
    "throws away -- model watch-time directly as a censored regression instead of "
    "one learned embedding-dot-product logit.")

FOLD_A_TRAIN = (20220408, 20220414)
FOLD_A_SCORE = (20220415, 20220421)


def _fake_complete_sequence(responses):
    """Returns a fake `router.complete` that replays `responses` in order (each
    already the full {'degraded', 'content', ...} dict), raising if called too often.
    """
    calls = {'n': 0, 'last_messages': []}

    def _complete(router, messages, deterministic_fallback=None, **kw):
        i = calls['n']
        calls['n'] += 1
        calls['last_messages'] = list(messages)
        if i >= len(responses):
            raise AssertionError(f"router.complete called more times ({i + 1}) than scripted "
                                  f"({len(responses)})")
        return responses[i]
    return _complete, calls


# --------------------------------------------------------------------- ASCII sanitization
def test_ascii_sanitize_replaces_common_unicode_punctuation():
    text = discovery._ascii_sanitize("censored regression — not a single threshold…")
    assert text == "censored regression - not a single threshold..."
    assert all(ord(c) < 128 for c in text)


def test_ascii_sanitize_falls_back_to_replace_for_anything_else():
    text = discovery._ascii_sanitize("emoji \U0001F600 stays ascii-safe")
    assert all(ord(c) < 128 for c in text)


def test_run_discovery_sanitizes_echoed_assistant_content(monkeypatch):
    """Regression test for the real #17 run: GitHub Models' litellm provider
    raised `'ascii' codec can't encode character` on an em-dash the MODEL ITSELF
    had put in a `reasoning` field, echoed back into a later request that
    happened to route to that provider. Static-prompt ASCII linting (issue #16)
    can't catch this -- it's dynamic, model-authored content."""
    tool_call = {'degraded': False, 'provider': 'mock', 'tokens_in': 1, 'tokens_out': 1,
                 'content': json.dumps({'action': 'call_tool', 'tool': 'measure_exposure_gap',
                                        'args': {}, 'reasoning': 'checking this — seems relevant'})}
    propose = {'degraded': False, 'provider': 'mock', 'tokens_in': 1, 'tokens_out': 1,
               'content': json.dumps({'action': 'propose_code', 'code': 'C', 'description': 'x'})}
    fake_complete, calls = _fake_complete_sequence([tool_call, propose])
    monkeypatch.setattr(R, 'complete', fake_complete)
    monkeypatch.setattr(discovery, '_call_tool', lambda name, args, data_dir: 1.0)

    discovery.run_discovery(router=object(), seed_hypothesis=SEED_HYPOTHESIS, data_dir='fake_data_dir')

    echoed = [m['content'] for m in _capture_last_messages(calls) if m['role'] == 'assistant']
    # the sequence captured is from the LAST call's message list, which includes
    # everything echoed from earlier turns
    assert echoed, "expected at least one echoed assistant message"
    for content in echoed:
        assert all(ord(c) < 128 for c in content), f"non-ASCII content leaked into messages: {content!r}"


def _capture_last_messages(calls):
    return calls.get('last_messages', [])


def test_extract_fenced_code_proposal_recovers_from_broken_json():
    """Regression test for the real #17 run: a model that reasoned correctly (4 real
    tool calls, real hypotheses) repeatedly failed to produce valid JSON once its
    response had to embed a full Python module -- but the code itself, in a normal
    markdown fence, was fine. Recovering from the fence instead of only strict JSON
    is what actually got a usable candidate out of that trace."""
    text = (
        "Here's my candidate, a censored bucket head:\n\n"
        "```python\n"
        "import numpy as np\n\n"
        "def fit_predict(train_rows, score_rows, seed=0):\n"
        "    return np.full(len(score_rows), 0.5)\n"
        "```\n"
    )
    out = discovery._extract_fenced_code_proposal(text)
    assert out is not None
    assert 'fit_predict' in out['code']
    assert out['description']


def test_extract_fenced_code_proposal_none_without_fit_predict():
    text = "```python\nprint('hello')\n```"
    assert discovery._extract_fenced_code_proposal(text) is None


def test_extract_fenced_code_proposal_none_without_a_fence():
    assert discovery._extract_fenced_code_proposal("just prose, no code here") is None


def test_run_discovery_recovers_via_code_fence_when_json_is_broken(monkeypatch):
    broken_json_with_fence = {
        'degraded': False, 'provider': 'mock', 'tokens_in': 10, 'tokens_out': 50,
        'content': (
            "I'll implement a censored head:\n\n```python\n"
            "import numpy as np\n\ndef fit_predict(train_rows, score_rows, seed=0):\n"
            "    return np.full(len(score_rows), 0.5)\n```\n"
            "(note: this response is deliberately not valid JSON)"),
    }
    fake_complete, calls = _fake_complete_sequence([broken_json_with_fence])
    monkeypatch.setattr(R, 'complete', fake_complete)

    out = discovery.run_discovery(router=object(), seed_hypothesis=SEED_HYPOTHESIS,
                                   data_dir='fake_data_dir')
    assert out['degraded'] is False
    assert 'fit_predict' in out['code']
    assert calls['n'] == 1   # recovered on the first response, no redirect needed


# --------------------------------------------------------------------- run_discovery ordering (V-23)
def test_hypothesis_logged_before_tool_result(monkeypatch):
    tool_call = {'degraded': False, 'provider': 'mock', 'tokens_in': 10, 'tokens_out': 5,
                 'content': json.dumps({'action': 'call_tool', 'tool': 'test_label_hypothesis',
                                        'args': {'expr': 'True'},
                                        'reasoning': 'testing a naive always-true rule'})}
    propose = {'degraded': False, 'provider': 'mock', 'tokens_in': 20, 'tokens_out': 30,
               'content': json.dumps({'action': 'propose_code', 'code': 'CODE',
                                      'description': 'censored bucket head'})}
    fake_complete, calls = _fake_complete_sequence([tool_call, propose])
    monkeypatch.setattr(R, 'complete', fake_complete)
    monkeypatch.setattr(discovery, '_call_tool', lambda name, args, data_dir: 0.42)

    out = discovery.run_discovery(router=object(), seed_hypothesis=SEED_HYPOTHESIS,
                                   data_dir='fake_data_dir')

    types = [e['type'] for e in out['trace']]
    assert types == ['hypothesis', 'tool_call', 'tool_result', 'code_proposal']
    hyp_idx = types.index('hypothesis')
    result_idx = types.index('tool_result')
    assert hyp_idx < result_idx, "the stated hypothesis must be logged before the tool's answer"
    assert out['trace'][hyp_idx]['text'] == 'testing a naive always-true rule'
    assert out['trace'][result_idx]['result'] == 0.42
    assert out['code'] == 'CODE'
    assert out['degraded'] is False
    assert out['tokens_in'] == 30 and out['tokens_out'] == 35
    assert calls['n'] == 2


def test_call_tool_dispatches_by_name(monkeypatch):
    seen = {}

    class FakeTools:
        @staticmethod
        def test_label_hypothesis(expr, data_dir=None):
            seen['expr'] = expr
            return 0.99

        @staticmethod
        def measure_exposure_gap(data_dir=None):
            return 3.9

    monkeypatch.setitem(sys.modules, 'tools', FakeTools)
    assert discovery._call_tool('test_label_hypothesis', {'expr': 'x > 0'}, 'dd') == 0.99
    assert seen['expr'] == 'x > 0'
    assert discovery._call_tool('measure_exposure_gap', {}, 'dd') == 3.9
    with pytest.raises(ValueError):
        discovery._call_tool('not_a_real_tool', {}, 'dd')


def test_run_discovery_stops_calling_tools_after_max_and_forces_a_result(monkeypatch):
    tool_call = {'degraded': False, 'provider': 'mock', 'tokens_in': 1, 'tokens_out': 1,
                 'content': json.dumps({'action': 'call_tool', 'tool': 'measure_exposure_gap',
                                        'args': {}, 'reasoning': 'checking exposure bias again'})}
    fake_complete, calls = _fake_complete_sequence([tool_call] * 10)   # always wants to call tools
    monkeypatch.setattr(R, 'complete', fake_complete)
    monkeypatch.setattr(discovery, '_call_tool', lambda name, args, data_dir: 3.9)

    out = discovery.run_discovery(router=object(), seed_hypothesis=SEED_HYPOTHESIS,
                                   data_dir='fake_data_dir', max_tool_calls=2)

    assert out['tool_calls_made'] == 2
    assert out['degraded'] is True   # never got a real propose_code -> honest degraded stub
    assert out['code'] == discovery._DEGRADED_STUB_CODE
    # 2 tool calls handled + 3 redirect attempts (still asking for a tool it's out of
    # budget for) exhausting the reformat/redirect budget, then falls back on the 6th.
    assert calls['n'] == 6


def test_run_discovery_redirects_when_out_of_tool_budget_then_recovers(monkeypatch):
    """Regression test for the real #17 run: a model that used its tool-call budget
    productively must not be discarded just because it asks for one more tool call
    it doesn't know it's out of -- it should be redirected and given a real chance
    to propose code."""
    tool_call = {'degraded': False, 'provider': 'mock', 'tokens_in': 1, 'tokens_out': 1,
                 'content': json.dumps({'action': 'call_tool', 'tool': 'measure_exposure_gap',
                                        'args': {}, 'reasoning': 'checking exposure bias'})}
    propose = {'degraded': False, 'provider': 'mock', 'tokens_in': 5, 'tokens_out': 5,
               'content': json.dumps({'action': 'propose_code', 'code': 'REAL_CODE',
                                      'description': 'grounded candidate'})}
    fake_complete, calls = _fake_complete_sequence([tool_call, tool_call, tool_call, propose])
    monkeypatch.setattr(R, 'complete', fake_complete)
    monkeypatch.setattr(discovery, '_call_tool', lambda name, args, data_dir: 3.9)

    out = discovery.run_discovery(router=object(), seed_hypothesis=SEED_HYPOTHESIS,
                                   data_dir='fake_data_dir', max_tool_calls=2)

    assert out['degraded'] is False
    assert out['code'] == 'REAL_CODE'
    assert calls['n'] == 4   # 2 real tool calls + 1 redirected attempt + 1 recovered proposal


def test_run_discovery_degraded_when_router_none():
    out = discovery.run_discovery(router=None, seed_hypothesis=SEED_HYPOTHESIS,
                                   data_dir='fake_data_dir')
    assert out['degraded'] is True
    assert out['code'] == discovery._DEGRADED_STUB_CODE
    assert out['tokens_in'] == 0 and out['tokens_out'] == 0


def test_run_discovery_malformed_reply_gets_a_reformat_chance_before_degrading(monkeypatch):
    """A real (non-degraded) reply that fails to parse is not the same thing as
    'no LLM available' -- it should get `max_reformat_retries` chances to correct
    itself before discovery gives up and falls back to the honest degraded stub."""
    garbage = {'degraded': False, 'provider': 'mock', 'tokens_in': 1, 'tokens_out': 1,
               'content': 'not json at all'}
    fake_complete, calls = _fake_complete_sequence([garbage, garbage, garbage, garbage])
    monkeypatch.setattr(R, 'complete', fake_complete)
    out = discovery.run_discovery(router=object(), seed_hypothesis=SEED_HYPOTHESIS,
                                   data_dir='fake_data_dir')
    assert calls['n'] == 4   # 3 reformat retries exhausted, then falls back on the 4th
    assert out['degraded'] is True
    assert out['code'] == discovery._DEGRADED_STUB_CODE


def test_run_discovery_recovers_after_one_malformed_reply(monkeypatch):
    """The reformat retry actually pays off when the model corrects itself."""
    garbage = {'degraded': False, 'provider': 'mock', 'tokens_in': 1, 'tokens_out': 1,
               'content': 'sure, here is my plan in words...'}
    propose = {'degraded': False, 'provider': 'mock', 'tokens_in': 5, 'tokens_out': 5,
               'content': json.dumps({'action': 'propose_code', 'code': 'REAL_CODE',
                                      'description': 'censored bucket head'})}
    fake_complete, calls = _fake_complete_sequence([garbage, propose])
    monkeypatch.setattr(R, 'complete', fake_complete)
    out = discovery.run_discovery(router=object(), seed_hypothesis=SEED_HYPOTHESIS,
                                   data_dir='fake_data_dir')
    assert calls['n'] == 2
    assert out['degraded'] is False
    assert out['code'] == 'REAL_CODE'


# --------------------------------------------------------------------- sanity check + repair (V-12)
def test_sanity_check_and_repair_fixes_after_one_failure(monkeypatch):
    from agent import code_runner
    attempts = {'n': 0}

    def fake_run_fold(code, data_dir, train_window, score_window, seed=0, need_unbiased=False,
                       timeout=None):
        attempts['n'] += 1
        if attempts['n'] == 1:
            bad = code_runner.RunResult(returncode=1, stdout='', stderr='SyntaxError: bad',
                                         duration_ms=1.0, timed_out=False)
            return None, 'syntax_error', bad
        ok = code_runner.RunResult(returncode=0, stdout='OK', stderr='', duration_ms=1.0,
                                    timed_out=False)
        return {'scores': [0.5]}, 'none', ok

    monkeypatch.setattr(model_runner, 'run_fold', fake_run_fold)

    def fake_repair(router, code, error_category, stderr, **kw):
        return 'FIXED_CODE', {'degraded': False, 'tokens_in': 5, 'tokens_out': 5}

    monkeypatch.setattr(discovery, 'repair_code_with_llm', fake_repair)

    final_code, ok, cat, t_in, t_out = discovery._sanity_check_and_repair(
        router=object(), code='BROKEN_CODE', data_dir='fake_data_dir',
        train_window=FOLD_A_TRAIN, score_window=FOLD_A_SCORE, max_repair_attempts=3)

    assert ok is True
    assert final_code == 'FIXED_CODE'
    assert attempts['n'] == 2
    assert t_in == 5 and t_out == 5


def test_sanity_check_and_repair_gives_up_after_max_attempts(monkeypatch):
    from agent import code_runner

    def always_fails(code, data_dir, train_window, score_window, seed=0, need_unbiased=False,
                      timeout=None):
        bad = code_runner.RunResult(returncode=1, stdout='', stderr='ValueError: nope',
                                     duration_ms=1.0, timed_out=False)
        return None, 'runtime_error', bad

    monkeypatch.setattr(model_runner, 'run_fold', always_fails)
    monkeypatch.setattr(discovery, 'repair_code_with_llm',
                         lambda router, code, cat, stderr, **kw: (code + '_v2', {'tokens_in': 1, 'tokens_out': 1}))

    final_code, ok, cat, t_in, t_out = discovery._sanity_check_and_repair(
        router=object(), code='BROKEN', data_dir='fake_data_dir',
        train_window=FOLD_A_TRAIN, score_window=FOLD_A_SCORE, max_repair_attempts=3)

    assert ok is False
    assert cat == 'runtime_error'


def test_sanity_check_and_repair_stops_early_when_repair_makes_no_change(monkeypatch):
    from agent import code_runner
    attempts = {'n': 0}

    def always_fails(code, data_dir, train_window, score_window, seed=0, need_unbiased=False,
                      timeout=None):
        attempts['n'] += 1
        bad = code_runner.RunResult(returncode=1, stdout='', stderr='x', duration_ms=1.0,
                                     timed_out=False)
        return None, 'runtime_error', bad

    monkeypatch.setattr(model_runner, 'run_fold', always_fails)
    # degraded repair (no LLM) returns the SAME code unchanged -> loop should bail early
    monkeypatch.setattr(discovery, 'repair_code_with_llm',
                         lambda router, code, cat, stderr, **kw: (code, {'tokens_in': 0, 'tokens_out': 0}))

    discovery._sanity_check_and_repair(router=object(), code='BROKEN', data_dir='fake_data_dir',
                                        train_window=FOLD_A_TRAIN, score_window=FOLD_A_SCORE,
                                        max_repair_attempts=5)
    # 1 run_fold call: the first failure's repair attempt returns the same code
    # unchanged (degraded/no-op repair), so the loop bails immediately -- not 5.
    assert attempts['n'] == 1


# --------------------------------------------------------------------- full pipeline (mocked)
def test_discover_and_build_score_fn_wires_score_fn_on_success(monkeypatch):
    monkeypatch.setattr(discovery, 'run_discovery', lambda *a, **kw: {
        'code': 'GOOD_CODE', 'description': 'agent censored head', 'trace': [{'type': 'hypothesis'}],
        'degraded': False, 'provider': 'mock', 'tokens_in': 10, 'tokens_out': 10})
    monkeypatch.setattr(discovery, '_sanity_check_and_repair',
                         lambda *a, **kw: ('GOOD_CODE', True, 'none', 0, 0))
    sentinel = object()
    monkeypatch.setattr(model_runner, 'make_score_fn', lambda code, data_dir, timeout=None: sentinel)

    out = discovery.discover_and_build_score_fn(router=object(), seed_hypothesis=SEED_HYPOTHESIS,
                                                  data_dir='fake_data_dir',
                                                  train_window=FOLD_A_TRAIN, score_window=FOLD_A_SCORE)
    assert out['score_fn'] is sentinel
    assert out['error_category'] == 'none'
    assert out['code'] == 'GOOD_CODE'


def test_discover_and_build_score_fn_none_when_never_runnable(monkeypatch):
    monkeypatch.setattr(discovery, 'run_discovery', lambda *a, **kw: {
        'code': 'BAD_CODE', 'description': 'x', 'trace': [], 'degraded': False,
        'provider': 'mock', 'tokens_in': 1, 'tokens_out': 1})
    monkeypatch.setattr(discovery, '_sanity_check_and_repair',
                         lambda *a, **kw: ('BAD_CODE', False, 'syntax_error', 0, 0))

    out = discovery.discover_and_build_score_fn(router=object(), seed_hypothesis=SEED_HYPOTHESIS,
                                                  data_dir='fake_data_dir',
                                                  train_window=FOLD_A_TRAIN, score_window=FOLD_A_SCORE)
    assert out['score_fn'] is None
    assert out['error_category'] == 'syntax_error'


# --------------------------------------------------------------------- run_iteration wiring (mocked)
def test_make_discovery_iteration_fn_accepts_a_winning_candidate(monkeypatch):
    from agent import run_iteration as RI

    monkeypatch.setattr(discovery, 'discover_and_build_score_fn', lambda *a, **kw: {
        'score_fn': object(), 'code': 'C', 'description': 'agent censored head',
        'trace': [], 'degraded': False, 'provider': 'mock', 'tokens_in': 1, 'tokens_out': 1,
        'error_category': 'none'})
    monkeypatch.setattr(harness, 'evaluate_candidate', lambda data_dir, **kw: {
        'h_A': 0.62, 'h_B': 0.62, 'h_select': 0.62, 'val_primary': 0.62, 'unbiased': 0.5,
        'veto': False, 'veto_reason': None, 'per_fold': {'A': 0.62, 'B': 0.62}, 'tier': 'confirm',
        'regression_guard_triggered': False, 'wall_clock_s': 0.01})

    fn = RI.make_discovery_iteration_fn('fake_data_dir', router=object(),
                                         seed_hypothesis=SEED_HYPOTHESIS)
    state = {'champion_run_id': '0', 'champion_h_B': 0.60, 'champion_val_primary': 0.60,
             'champion_unbiased': 0.5, 'outer_iteration': 1}
    row = fn(state)
    assert row['accepted'] is True
    assert state['champion_val_primary'] == pytest.approx(0.62)


def test_make_discovery_iteration_fn_never_replaces_champion_when_vetoed(monkeypatch):
    from agent import run_iteration as RI

    monkeypatch.setattr(discovery, 'discover_and_build_score_fn', lambda *a, **kw: {
        'score_fn': object(), 'code': 'C', 'description': 'x', 'trace': [], 'degraded': False,
        'provider': 'mock', 'tokens_in': 1, 'tokens_out': 1, 'error_category': 'none'})
    monkeypatch.setattr(harness, 'evaluate_candidate', lambda data_dir, **kw: {
        'h_A': 0.70, 'h_B': 0.70, 'h_select': 0.70, 'val_primary': 0.70, 'unbiased': 0.2,
        'veto': True, 'veto_reason': 'looks exposure-driven', 'per_fold': {'A': 0.7, 'B': 0.7},
        'tier': 'confirm', 'regression_guard_triggered': False, 'wall_clock_s': 0.01})

    fn = RI.make_discovery_iteration_fn('fake_data_dir', router=object(),
                                         seed_hypothesis=SEED_HYPOTHESIS)
    state = {'champion_run_id': '0', 'champion_h_B': 0.60, 'champion_val_primary': 0.60,
             'champion_unbiased': 0.5, 'outer_iteration': 1}
    row = fn(state)
    assert row['accepted'] is False
    assert state['champion_run_id'] == '0'


def test_make_discovery_iteration_fn_logs_failure_row_when_never_runnable(monkeypatch, tmp_path):
    from agent import run_iteration as RI
    import ledger as _ledger

    monkeypatch.setattr(discovery, 'discover_and_build_score_fn', lambda *a, **kw: {
        'score_fn': None, 'code': 'BAD', 'description': 'gave up after repairs',
        'trace': [{'type': 'hypothesis', 'text': 'x'}], 'degraded': False, 'provider': 'mock',
        'tokens_in': 3, 'tokens_out': 4, 'error_category': 'runtime_error'})

    ledger_path = str(tmp_path / 'ledger.jsonl')
    fn = RI.make_discovery_iteration_fn('fake_data_dir', router=object(),
                                         seed_hypothesis=SEED_HYPOTHESIS, ledger_path=ledger_path)
    state = {'champion_run_id': '0', 'champion_h_B': 0.60, 'champion_val_primary': 0.60,
             'champion_unbiased': 0.5, 'outer_iteration': 1}
    row = fn(state)
    assert row['accepted'] is False
    assert row['error_category'] == 'runtime_error'
    rows = _ledger.read_all(ledger_path)
    assert len(rows) == 1
    assert rows[0]['error_category'] == 'runtime_error'
    assert rows[0]['accepted'] is False


def test_candidate_that_dies_on_a_later_fold_is_logged_not_crashed(monkeypatch, tmp_path):
    """Regression test for a real failure caught by the slow suite on 28 Aug.

    `discover_and_build_score_fn()` only ever validates the agent's code on **fold A**
    (`PRODUCTION_FOLDS['A']`, train 04/08-04/14). `evaluate_candidate()` then runs that
    same code on **fold B** (train 04/08-04/21 -- twice the data) and on the unbiased
    log. Code that converges on A can diverge on B; the observed case was
    `overflow encountered in multiply` -> an empty score array -> `IndexError`.

    Before the fix that `AgentCodeFoldError` propagated straight out of the iteration
    function: no ledger row, champion floor untouched, whole outer loop dead -- V-12's
    "runs, doesn't crash" contract bypassed entirely, because V-12's coverage stopped at
    build time. A candidate blowing up on a later fold is the *candidate's* failure, not
    the pipeline's, and must be recorded like any other losing candidate.
    """
    from agent import run_iteration as RI
    from agent import model_runner as MR
    import ledger as _ledger

    monkeypatch.setattr(discovery, 'discover_and_build_score_fn', lambda *a, **kw: {
        'score_fn': object(), 'code': 'C', 'description': 'diverges on the bigger fold',
        'trace': [{'type': 'hypothesis', 'text': 'x'}], 'degraded': False,
        'provider': 'mock', 'tokens_in': 7, 'tokens_out': 9, 'error_category': 'none'})

    def _boom(data_dir, **kw):
        raise MR.AgentCodeFoldError(
            "agent model fold failed (runtime_error): overflow encountered in multiply "
            "... IndexError: tuple index out of range", 'runtime_error')
    monkeypatch.setattr(harness, 'evaluate_candidate', _boom)

    ledger_path = str(tmp_path / 'ledger.jsonl')
    fn = RI.make_discovery_iteration_fn('fake_data_dir', router=object(),
                                         seed_hypothesis=SEED_HYPOTHESIS,
                                         ledger_path=ledger_path)
    state = {'champion_run_id': '0', 'champion_h_B': 0.60, 'champion_val_primary': 0.60,
             'champion_unbiased': 0.5, 'outer_iteration': 1}

    row = fn(state)   # must NOT raise

    assert row['error_category'] == 'runtime_error'
    assert row['accepted'] is False
    assert row['h_select'] is None and row['val_primary'] is None
    # champion floor survives untouched -- the whole point of V-21
    assert state['champion_run_id'] == '0'
    assert state['champion_val_primary'] == pytest.approx(0.60)

    rows = _ledger.read_all(ledger_path)
    assert len(rows) == 1
    assert rows[0]['error_category'] == 'runtime_error'
    assert rows[0]['accepted'] is False
    # the stderr tail is kept so the failure is diagnosable from the ledger alone
    assert 'overflow' in json.dumps(rows[0]['proposal_json'])


def test_agent_code_fold_error_carries_its_category():
    """The category has to survive the raise, or the caller can only ever log a
    generic 'runtime_error' and V-12's four-way classification is lost at this seam.
    """
    from agent import model_runner as MR
    for cat in ('syntax_error', 'timeout', 'oom', 'runtime_error'):
        e = MR.AgentCodeFoldError('x', cat)
        assert e.error_category == cat
        assert isinstance(e, RuntimeError)   # stays catchable by existing handlers


# --------------------------------------------------------------------- real end-to-end (slow)
@pytest.mark.slow
def test_discovery_end_to_end_real_or_skip(data_dir, tmp_path):
    """The actual #17 acceptance bar, run for real: the agent calls the real tools,
    proposes real code, that code actually trains via a real subprocess, and the
    result is scored by evaluate_candidate() against a real fm champion floor.
    Skips (doesn't fail) if no real provider key is registered, same convention as
    test_run_iteration.py's live tests.
    """
    from agent import run_iteration as RI
    router = R.build_router()
    if router is None:
        pytest.skip("no real provider keys registered")

    ledger_path = str(tmp_path / 'ledger.jsonl')
    FAST = dict(epochs=8, patience=2)
    seed = RI.seed_champion_floor(data_dir, ledger_path=ledger_path, **FAST)
    state = dict(seed)
    state['outer_iteration'] = 1

    fn = RI.make_discovery_iteration_fn(data_dir, router, SEED_HYPOTHESIS, ledger_path=ledger_path,
                                         **FAST)
    row = fn(state)

    print(f"\n  degraded={row['llm_degraded']} provider={row.get('llm_provider')} "
          f"error_category={row['error_category']} h_select={row.get('h_select')} "
          f"val_primary={row.get('val_primary')} accepted={row['accepted']}")
    assert row['error_category'] in ('none', 'syntax_error', 'runtime_error', 'timeout', 'oom')
    assert any(e['type'] == 'hypothesis' for e in row['trace']) or row['llm_degraded']
