"""issue #11 — the h(s) harness. These trains are real (small FM fits on real
windows), so this file is slower than the rest of the suite. Epochs are kept low
(this is exactly the tiered-evaluation idea in plan §5 — screen cheap, confirm once).
"""
import os

import pytest

import harness
import ledger as _ledger

FAST = dict(epochs=8, patience=2)


def test_evaluate_candidate_production_scheme_shape(data_dir):
    r = harness.evaluate_candidate(data_dir, variant='base', fold_scheme='production', **FAST)
    for key in ('h_A', 'h_B', 'h_select', 'val_primary', 'unbiased', 'veto', 'per_fold', 'tier'):
        assert key in r
    assert 0.0 <= r['h_A'] <= 1.0
    assert 0.0 <= r['h_B'] <= 1.0
    expected = harness.H_SELECT_WEIGHTS[0] * r['h_A'] + harness.H_SELECT_WEIGHTS[1] * r['h_B']
    assert r['h_select'] == pytest.approx(expected)
    assert r['val_primary'] == r['h_B']


def test_evaluate_candidate_score_fn_extension_point(data_dir):
    """ticket #17: `score_fn` bypasses the built-in FM path entirely (no subprocess
    here -- a plain constant predictor, to keep this test fast), but harness still
    owns scoring (evaluate.py) and the ledger/veto/regression-guard machinery
    unchanged. `unbiased` is None because the constant score_fn doesn't return an
    unbiased score -- that's the documented "no verdict" contract, not a bug.
    """
    import numpy as np

    def const_score_fn(train_rows, score_rows, seed):
        return np.full(len(score_rows), 0.5, dtype=np.float64), None

    r = harness.evaluate_candidate(data_dir, variant='agent_test', fold_scheme='production',
                                    score_fn=const_score_fn)
    assert r['unbiased'] is None
    assert r['veto'] is None   # no champion reference and no unbiased signal
    assert 0.0 <= r['h_A'] <= 1.0
    assert 0.0 <= r['h_B'] <= 1.0
    assert r['val_primary'] == r['h_B']


def test_evaluate_candidate_score_fn_returns_unbiased_when_given(data_dir):
    import numpy as np

    def score_fn_with_unbiased(train_rows, score_rows, seed):
        return np.full(len(score_rows), 0.5, dtype=np.float64), 0.55

    r = harness.evaluate_candidate(data_dir, variant='agent_test', fold_scheme='production',
                                    score_fn=score_fn_with_unbiased,
                                    champion_h_B=0.60, champion_unbiased=0.5)
    assert r['unbiased'] == pytest.approx(0.55)


def test_evaluate_candidate_writes_ledger_row(data_dir, tmp_path):
    path = str(tmp_path / 'ledger.jsonl')
    r = harness.evaluate_candidate(data_dir, variant='base', fold_scheme='production',
                                    ledger_path=path, phase='p1_test', iteration=0,
                                    hypothesis='smoke test', **FAST)
    rows = _ledger.read_all(path)
    assert len(rows) == 1
    row = rows[0]
    assert set(_ledger.SCHEMA) <= set(row)
    assert row['h_select'] == pytest.approx(r['h_select'])
    assert row['val_primary'] == pytest.approx(r['val_primary'])
    assert row['phase'] == 'p1_test'


def test_regression_guard_pins_h_select_to_h_B_when_champion_beats_it(data_dir):
    r = harness.evaluate_candidate(data_dir, variant='base', fold_scheme='production',
                                    champion_h_B=1.0,  # impossibly high -> forces "regression"
                                    **FAST)
    assert r['regression_guard_triggered'] is True
    assert r['h_select'] == r['h_B']


# --------------------------------------------------------------------- veto (V-7)
#
# _apply_veto's arithmetic is unit-tested directly with synthetic numbers below —
# that's the load-bearing test for "does the veto fire on an exposure-driven win and
# stay silent on a corroborated one". The real-data tests underneath it are a second,
# weaker check with a real FM/real dataset, and they surfaced a real finding worth
# keeping on record (see the docstring on test_veto_needs_a_champion_reference and
# test_real_cheat_candidate_does_not_clear_champion_by_a_real_margin): on THIS
# dataset, a popularity-bucket feature added on top of user_id/video_id cannot be
# made to beat the FM champion on val_primary at all (tried n_bins in {10,30,50}),
# because video_id's own embedding already captures item popularity — matching the
# starter kit's own documented ablation finding (README: item-side features beyond
# user_id x video_id don't move the score). So there's no "true positive" to observe
# with a real FM train in this feature space; the veto's ability to *fire* is only
# demonstrated synthetically here, honestly, rather than forced with a contrived
# real-data example.

def test_apply_veto_fires_when_val_gain_not_corroborated_by_unbiased():
    veto, reason = harness._apply_veto(
        h_A=0.62, h_B=0.615, unbiased=0.360,
        champion_h_B=0.60, champion_unbiased=0.365)   # val +0.015 (>eps), unbiased -0.005
    assert veto is True
    assert 'not corroborated' in reason


def test_apply_veto_silent_when_unbiased_corroborates_the_win():
    veto, reason = harness._apply_veto(
        h_A=0.62, h_B=0.615, unbiased=0.375,
        champion_h_B=0.60, champion_unbiased=0.365)   # val +0.015, unbiased +0.010 (>=20%)
    assert veto is False
    assert reason is None


def test_apply_veto_silent_when_val_gain_below_eps():
    veto, reason = harness._apply_veto(
        h_A=0.601, h_B=0.601, unbiased=0.300,
        champion_h_B=0.600, champion_unbiased=0.365)  # val gain 0.001 < eps, nothing to interrogate
    assert veto is False


def test_apply_veto_none_without_a_champion_reference():
    """This is the bug this test used to hide: a self-referential absolute-threshold
    fallback that fired True on *every* candidate (including the honest FM baseline
    itself) because the random-exposure log is intrinsically a harder, noisier eval
    surface for any model — not evidence of exposure-bias exploitation specifically.
    Caught by running populate_p1_ledger.py against real data during P1 verification;
    removed rather than patched. No champion means no verdict, not a guessed one."""
    veto, reason = harness._apply_veto(h_A=0.61, h_B=0.60, unbiased=0.30)
    assert veto is None
    assert 'no champion' in reason


def test_veto_needs_a_champion_reference(data_dir):
    r = harness.evaluate_candidate(data_dir, variant='base', fold_scheme='production', **FAST)
    assert r['veto'] is None, "no champion passed -> no verdict, not a guessed False/True"


def test_real_cheat_candidate_does_not_clear_champion_by_a_real_margin(data_dir):
    """Documents the real-data finding above: with a real champion reference, neither
    the honest nor the popularity-cheat candidate manages to beat val_primary by more
    than eps here, so the veto correctly stays silent on both — there's no winning
    margin for it to interrogate. This is *not* the same claim as "the veto works on a
    true positive"; that's covered by the synthetic tests."""
    champion = harness.evaluate_candidate(data_dir, variant='base', fold_scheme='production', **FAST)
    for variant in ('honest_history', 'cheat_popularity'):
        r = harness.evaluate_candidate(data_dir, variant=variant, fold_scheme='production',
                                        champion_h_B=champion['h_B'],
                                        champion_unbiased=champion['unbiased'], **FAST)
        assert r['veto'] is False, (f"{variant}: expected silent (no real winning margin); "
                                     f"got reason={r['veto_reason']!r}")


# --------------------------------------------------------------------- gate 2 (V-6)
@pytest.mark.slow
def test_gate2_verdict_runs_end_to_end_and_reports_concordance(data_dir):
    v = harness.gate2_verdict(data_dir, variants=('base', 'honest_history', 'cheat_popularity'),
                               **FAST)
    assert set(v) >= {'passed', 'h_select_concordance', 'val_primary_concordance',
                       'per_variant', 'truth_rank'}
    assert 0.0 <= v['h_select_concordance'] <= 1.0
    assert 0.0 <= v['val_primary_concordance'] <= 1.0
    assert isinstance(v['passed'], bool)
    # not asserting passed==True: this is a real empirical measurement (plan §5),
    # not a guaranteed outcome. The result is recorded in the P1 verification notes.


# --------------------------------------------------------------------- negative control (V-22 / §13.22)
@pytest.mark.slow
def test_negative_control_leaky_features_change_fold_a_score(data_dir):
    """§13.22: deliberately globalise the window feature (reuse the whole 04/08-04/21
    snapshot for fold A instead of recomputing from fold A's own 04/08-04/14 window)
    and confirm the harness's fold-A score is NOT identical to the honest version —
    i.e. the harness is sensitive to the bug, which is the precondition for gate 2
    being able to fail on it."""
    honest = harness.evaluate_candidate(data_dir, variant='honest_history',
                                         fold_scheme='production', leaky=False, **FAST)
    leaky = harness.evaluate_candidate(data_dir, variant='honest_history',
                                        fold_scheme='production', leaky=True, **FAST)
    # fold B's own train window already reaches 04/21, so leaky==honest there by
    # construction; the bug can only show up in fold A. Measured on a real run
    # (epochs=15/patience=3): h_A 0.6121 -> 0.6125. Assert direction, not an exact
    # value (single-seed FM trains at FAST settings can vary run to run).
    assert honest['h_A'] != leaky['h_A'], \
        "harness is not sensitive to the leakage bug -- gate 2 could never fail on it"


def test_leaky_snapshot_uses_strictly_more_data_than_honest_for_fold_a(data_dir):
    import firewall
    all_rows = firewall.load_raw_timestamped(data_dir)
    fold_a_train = harness._in_window(all_rows, *harness.PRODUCTION_FOLDS['A']['train'])
    honest_fn = harness.variant_extra_field('honest_history', fold_a_train, all_rows,
                                             fold_train_end=20220414)
    leaky_fn = harness.variant_extra_field('leaky_history', fold_a_train, all_rows,
                                            fold_train_end=20220414, leaky_snapshot_end=20220421)
    fold_a_score = harness._in_window(all_rows, *harness.PRODUCTION_FOLDS['A']['score'])
    sample = fold_a_score[:200]
    honest_vals = [int(honest_fn(r)) for r in sample]
    leaky_vals = [int(leaky_fn(r)) for r in sample]
    assert sum(leaky_vals) >= sum(honest_vals)
    assert leaky_vals != honest_vals


# --------------------------------------------------------------------- #18: final submission
def test_rows_for_submission_matches_data_load_official_order(data_dir):
    import data as _official
    official = _official.load(data_dir)['test']
    rows = harness.rows_for_submission(data_dir, split='test')
    assert len(rows) == len(official)
    # official (date, uid, vid, aid, tab, dur, label) vs harness 8-tuple
    # (date, time_ms, uid, vid, tab, dur, play_time_ms, label) -- same order, reshaped.
    assert all((o[0], o[1], o[2]) == (r[0], r[2], r[3]) for o, r in zip(official, rows))


def test_rows_for_submission_nulls_hidden_test_labels(data_dir):
    rows = harness.rows_for_submission(data_dir, split='test')
    assert all(r[7] is None for r in rows), "firewall must still null test-window labels"


def test_rows_for_submission_valid_split_keeps_real_labels(data_dir):
    rows = harness.rows_for_submission(data_dir, split='valid')
    assert any(r[7] is not None for r in rows)


@pytest.mark.slow
def test_train_champion_and_score_submission_matches_val_primary(data_dir):
    """The retrained-for-submission model uses the SAME procedure evaluate_candidate()'s
    fold B / val_primary already used (same seed, same train/early-stop windows,
    same hyperparameters) -- scoring it on the official valid split should reproduce
    val_primary almost exactly. Not asserted bit-identical: two independent training
    runs (even same-seeded) can pick a different early-stopping epoch on a near-tie,
    which is real floating-point non-determinism in the training loop itself, not a
    bug in this reproduction path -- abs=1e-3 confirms "the same model", not "the
    same floats"."""
    r = harness.evaluate_candidate(data_dir, variant='base', fold_scheme='production', **FAST)
    rows, scores = harness.train_champion_and_score_submission(data_dir, variant='base',
                                                                 split='valid', **FAST)
    users = [x[2] for x in rows]
    labels = [x[7] for x in rows]
    import evaluate as ev
    reproduced = ev.evaluate(users, labels, scores)['primary']
    assert reproduced == pytest.approx(r['val_primary'], abs=1e-3)


@pytest.mark.slow
def test_train_champion_and_score_submission_test_split_has_no_labels_to_leak(data_dir):
    rows, scores = harness.train_champion_and_score_submission(data_dir, variant='base',
                                                                 split='test', **FAST)
    assert len(scores) == len(rows)
    assert all(x[7] is None for x in rows)
