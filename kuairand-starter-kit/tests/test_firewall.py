import os

import pytest

import firewall


# --------------------------------------------------------------------- rule 1
def test_wrapped_loader_nulls_test_labels(data_dir):
    splits = firewall.load(data_dir)
    test_rows = splits['test']
    assert len(test_rows) > 0
    assert all(r[-1] is None for r in test_rows), \
        "firewall must null every test-window label"
    # sanity: non-test splits are untouched
    assert all(r[-1] is not None for r in splits['train'])
    assert all(r[-1] is not None for r in splits['valid'])


def test_unwrapped_official_loader_does_leak_labels(data_dir):
    """Documents *why* the wrap is necessary: the official loader has no such
    protection on its own."""
    import data as official
    splits = official.load(data_dir)
    assert any(r[-1] is not None for r in splits['test']), \
        "if this ever fails, the official loader changed and the firewall wrap " \
        "may no longer be necessary (re-check §7 rule 1)"


def test_allow_test_labels_escape_hatch_is_explicit(data_dir):
    splits = firewall.load(data_dir, allow_test_labels=True)
    assert any(r[-1] is not None for r in splits['test'])


def test_is_wrapped_loader_active(data_dir):
    assert firewall.is_wrapped_loader_active(data_dir) is True


# --------------------------------------------------------------------- rule 2
def test_random_log_clamped_to_cutoff(data_dir):
    rows = firewall.load_random_log(data_dir)
    assert len(rows) > 0
    assert all(r['date'] <= firewall.RANDOM_LOG_CUTOFF for r in rows)


def test_random_log_clamp_actually_drops_majority_of_rows(data_dir):
    """Finding C: 897,721 of 1,186,059 random-log rows are contemporaneous with the
    test window. Confirms the clamp is doing real work, not a no-op."""
    import csv
    total = 0
    with open(os.path.join(data_dir, 'log_random_4_22_to_5_08_pure.csv')) as fh:
        for _ in csv.DictReader(fh):
            total += 1
    clamped = len(firewall.load_random_log(data_dir))
    assert clamped < total
    assert clamped == pytest.approx(288338, abs=50)


# --------------------------------------------------------------------- rule 3
def test_stat_file_blocked_by_default(data_dir):
    with pytest.raises(firewall.FirewallViolation):
        firewall.open_data_file(data_dir, 'video_features_statistic_pure.csv')


def test_stat_file_readable_with_explicit_allow(data_dir):
    fh = firewall.open_data_file(data_dir, 'video_features_statistic_pure.csv', allow=True)
    fh.close()


def test_other_files_not_blocked(data_dir):
    fh = firewall.open_data_file(data_dir, 'video_features_basic_pure.csv')
    fh.close()


# --------------------------------------------------------------- unwrapped-loader check
def test_no_violations_when_agent_dir_is_clean(tmp_path):
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(firewall.__file__)))
    violations = firewall.check_unwrapped_loader_not_importable(repo_root)
    assert violations == []


def test_unwrapped_import_in_agent_dir_is_caught(tmp_path):
    agent_dir = tmp_path / 'agent'
    agent_dir.mkdir()
    (agent_dir / 'cheater.py').write_text("from data import load\n\nload('./nope')\n")
    violations = firewall.check_unwrapped_loader_not_importable(str(tmp_path))
    assert violations == ['agent/cheater.py']


def test_import_data_statement_is_also_caught(tmp_path):
    agent_dir = tmp_path / 'agent'
    agent_dir.mkdir()
    (agent_dir / 'cheater2.py').write_text("import data\n\ndata.load('./nope')\n")
    violations = firewall.check_unwrapped_loader_not_importable(str(tmp_path))
    assert violations == ['agent/cheater2.py']


def test_firewall_import_in_agent_dir_is_fine(tmp_path):
    agent_dir = tmp_path / 'agent'
    agent_dir.mkdir()
    (agent_dir / 'honest.py').write_text("import firewall\n\nfirewall.load('./nope')\n")
    violations = firewall.check_unwrapped_loader_not_importable(str(tmp_path))
    assert violations == []


# --------------------------------------------------------------------- leakage checker (V-8)
def _toy_rows(n_users=5, n_per_user=6):
    """(date, time_ms, user_id, ...) rows spread over a few days, several per user,
    so causal-vs-global history counts actually differ."""
    rows = []
    for u in range(n_users):
        for i in range(n_per_user):
            date = 20220408 + i   # one interaction per day per user
            rows.append((date, i * 1000, f"u{u}", f"v{i}", 'tab', 0.0, 0.0, i % 2))
    return rows


def test_causal_history_feature_matches_itself(data_dir=None):
    rows = _toy_rows()
    windowed, correct = firewall.user_history_count(rows, as_of_window_end=20220411,
                                                      causal=True)
    assert firewall.assert_causal_history_feature(rows, 20220411, correct, sample=len(windowed))


def test_leaky_global_history_feature_is_rejected():
    """The deliberately injected leakage bug: computing the 'history count' feature
    from the *entire* window (including each row's own future) instead of causally.
    §10's acceptance criterion: caught and blocked, not merely flagged."""
    rows = _toy_rows()
    windowed, leaky_values = firewall.user_history_count(rows, as_of_window_end=20220411,
                                                           causal=False)
    with pytest.raises(firewall.LeakageError):
        firewall.assert_causal_history_feature(rows, 20220411, leaky_values,
                                                 sample=len(windowed))


def test_leaky_history_uses_more_future_data_than_causal():
    """Sanity: the leaky (global) count for a user's last-of-window row is strictly
    larger than the causal count, because it includes that row's own future peers."""
    rows = _toy_rows()
    _, causal_vals = firewall.user_history_count(rows, as_of_window_end=20220411, causal=True)
    _, leaky_vals = firewall.user_history_count(rows, as_of_window_end=20220411, causal=False)
    assert sum(leaky_vals) > sum(causal_vals)
