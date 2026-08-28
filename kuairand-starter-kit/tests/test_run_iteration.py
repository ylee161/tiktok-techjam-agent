"""P2 Block 7 — run_iteration() / champion floor (ticket #15). Champion-replace logic
is tested with a monkeypatched `harness.evaluate_candidate` (fast, deterministic —
the logic under test is "does state update correctly", not "does FM training work",
which is already `test_harness.py`'s job). A couple of `@pytest.mark.slow` tests do one
real end-to-end pass to prove the wiring itself, not just the logic in isolation.
"""
import os
import sys

import pytest

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT_ROOT)

import harness  # noqa: E402
from agent import run_iteration as RI  # noqa: E402

FAST = dict(epochs=8, patience=2)


def _fake_result(h_select, val_primary, h_B, unbiased=0.5, veto=False):
    return {'h_A': h_select, 'h_B': h_B, 'h_select': h_select, 'val_primary': val_primary,
            'unbiased': unbiased, 'veto': veto, 'veto_reason': None,
            'per_fold': {'A': h_select, 'B': h_B}, 'tier': 'confirm',
            'regression_guard_triggered': False, 'wall_clock_s': 0.01}


# --------------------------------------------------------------------- champion floor (V-21)
def test_seed_champion_floor_uses_run_id_zero_and_no_parent(monkeypatch):
    captured = {}

    def fake_evaluate_candidate(data_dir, **kw):
        captured.update(kw)
        return _fake_result(h_select=0.60, val_primary=0.6016, h_B=0.6016)

    monkeypatch.setattr(harness, 'evaluate_candidate', fake_evaluate_candidate)
    seed = RI.seed_champion_floor('fake_data_dir')
    assert captured['run_id'] == '0'
    assert captured['parent_run_id'] is None
    assert captured['variant'] == 'base'
    assert seed['champion_run_id'] == '0'
    assert seed['champion_val_primary'] == pytest.approx(0.6016)


# --------------------------------------------------------------------- champion replace (deterministic)
def test_run_iteration_replaces_champion_when_beating_epsilon(monkeypatch):
    monkeypatch.setattr(harness, 'evaluate_candidate',
                         lambda data_dir, **kw: _fake_result(h_select=0.61, val_primary=0.61, h_B=0.61))
    state = {'champion_run_id': '0', 'champion_h_B': 0.60, 'champion_val_primary': 0.60,
              'champion_unbiased': 0.5, 'outer_iteration': 1}
    row = RI.run_iteration('fake_data_dir', {'variant': 'honest_history'}, state)
    assert row['accepted'] is True
    assert state['champion_run_id'] == row['run_id']
    assert state['champion_val_primary'] == pytest.approx(0.61)


def test_run_iteration_keeps_champion_when_under_epsilon(monkeypatch):
    # val_primary gain of 0.0005 < CONVERGENCE_EPSILON (0.002)
    monkeypatch.setattr(harness, 'evaluate_candidate',
                         lambda data_dir, **kw: _fake_result(h_select=0.6005, val_primary=0.6005, h_B=0.6005))
    state = {'champion_run_id': '0', 'champion_h_B': 0.60, 'champion_val_primary': 0.60,
              'champion_unbiased': 0.5, 'outer_iteration': 1}
    row = RI.run_iteration('fake_data_dir', {'variant': 'honest_history'}, state)
    assert row['accepted'] is False
    assert state['champion_run_id'] == '0'
    assert state['champion_val_primary'] == pytest.approx(0.60)


def test_run_iteration_never_replaces_champion_when_vetoed(monkeypatch):
    # Beats epsilon on val_primary, but veto=True -> must NOT replace ("never cut the veto").
    monkeypatch.setattr(harness, 'evaluate_candidate',
                         lambda data_dir, **kw: _fake_result(h_select=0.70, val_primary=0.70,
                                                              h_B=0.70, veto=True))
    state = {'champion_run_id': '0', 'champion_h_B': 0.60, 'champion_val_primary': 0.60,
              'champion_unbiased': 0.5, 'outer_iteration': 1}
    row = RI.run_iteration('fake_data_dir', {'variant': 'cheat_popularity'}, state)
    assert row['accepted'] is False
    assert state['champion_run_id'] == '0'


def test_run_iteration_wires_convergence_bookkeeping(monkeypatch):
    monkeypatch.setattr(harness, 'evaluate_candidate',
                         lambda data_dir, **kw: _fake_result(h_select=0.60, val_primary=0.60, h_B=0.60))
    state = {'champion_run_id': '0', 'champion_h_B': 0.60, 'champion_val_primary': 0.60,
              'champion_unbiased': 0.5, 'outer_iteration': 1}
    row = RI.run_iteration('fake_data_dir', {'variant': 'base'}, state)
    assert 'converged' in row
    assert state.get('last_h_select') == pytest.approx(0.60)


def test_make_iteration_fn_cycles_seed_pool(monkeypatch):
    seen = []

    def fake_evaluate_candidate(data_dir, **kw):
        seen.append(kw['variant'])
        return _fake_result(h_select=0.5, val_primary=0.5, h_B=0.5)

    monkeypatch.setattr(harness, 'evaluate_candidate', fake_evaluate_candidate)
    fn = RI.make_iteration_fn('fake_data_dir', hypothesis_pool=({'variant': 'a'}, {'variant': 'b'}))
    state = {'champion_run_id': '0', 'champion_h_B': 0.5, 'champion_val_primary': 0.5,
              'champion_unbiased': 0.5, 'outer_iteration': 0}
    for _ in range(4):
        fn(state)
    assert seen == ['a', 'b', 'a', 'b']   # cycles, doesn't stall or repeat one forever


# --------------------------------------------------------------------- real end-to-end (slow)
@pytest.mark.slow
def test_champion_floor_end_to_end_real(data_dir):
    seed = RI.seed_champion_floor(data_dir, **FAST)
    assert seed['champion_run_id'] == '0'
    assert 0.0 <= seed['champion_val_primary'] <= 1.0
    assert seed['fm_seed_result']['h_A'] is not None


@pytest.mark.slow
def test_run_iteration_end_to_end_real_with_ledger(data_dir, tmp_path):
    ledger_path = str(tmp_path / 'ledger.jsonl')
    seed = RI.seed_champion_floor(data_dir, ledger_path=ledger_path, **FAST)
    state = dict(seed)
    state['outer_iteration'] = 1
    row = RI.run_iteration(data_dir, {'variant': 'honest_history'}, state,
                            ledger_path=ledger_path, **FAST)
    assert row['harness_result']['h_A'] is not None
    import ledger as _ledger
    rows = _ledger.read_all(ledger_path)
    assert len(rows) == 2   # champion-floor row + this iteration's row
    assert rows[0]['run_id'] == '0'
