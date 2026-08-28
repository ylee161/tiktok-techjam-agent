"""issue #10 / V-2: preflight fails fast on corrupted splits, schema change, broken
label rule, or an inactive firewall — verified here by mutating each in a fixture.
"""
import csv
import os

import pytest

import preflight


# --------------------------------------------------------------------- happy path
def test_run_all_passes_on_real_data(data_dir):
    results = preflight.run_all(data_dir, verbose=False)
    assert set(results) == {name for name, _ in preflight.CHECKS}


# --------------------------------------------------------------------- V-1
def test_random_baseline_reproduces_official_band(data_dir):
    p = preflight.check_random_baseline(data_dir)
    lo, hi = preflight.RANDOM_BASELINE_BAND
    assert lo <= p <= hi


# --------------------------------------------------------------------- corrupted splits
def test_split_sizes_pass_on_real_data(data_dir):
    preflight.check_split_sizes(data_dir)


def test_corrupted_split_sizes_are_caught(data_dir, monkeypatch):
    import firewall as fw
    real_load = fw.load

    def corrupted_load(dd, allow_test_labels=False):
        splits = real_load(dd, allow_test_labels=allow_test_labels)
        splits = dict(splits)
        splits['train'] = splits['train'][:100]   # drop almost all of train
        return splits

    monkeypatch.setattr(preflight.firewall, 'load', corrupted_load)
    with pytest.raises(preflight.PreflightFailure):
        preflight.check_split_sizes(data_dir)


def test_split_date_overlap_corruption_is_caught(data_dir, monkeypatch):
    import firewall as fw
    real_load = fw.load

    def bleeding_load(dd, allow_test_labels=False):
        splits = dict(real_load(dd, allow_test_labels=allow_test_labels))
        # inject a handful of out-of-range rows into 'valid'
        bad_row = (20220101,) + splits['valid'][0][1:]
        splits['valid'] = [bad_row] + list(splits['valid'])
        return splits

    monkeypatch.setattr(preflight.firewall, 'load', bleeding_load)
    with pytest.raises(preflight.PreflightFailure):
        preflight.check_split_sizes(data_dir, expected={'valid': 124_909 + 1}, tolerance=0)


# --------------------------------------------------------------------- schema change
def test_schema_passes_on_real_data(data_dir):
    preflight.check_schema(data_dir)


def test_schema_change_is_caught(tmp_path):
    bad = tmp_path / 'bad.csv'
    with open(bad, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['user_id', 'video_id', 'date'])   # truncated/renamed header
        w.writerow(['0', '1', '20220408'])
    with pytest.raises(preflight.PreflightFailure):
        preflight.check_schema(str(tmp_path), files=('bad.csv',))


# --------------------------------------------------------------------- broken label rule
def test_label_rule_passes_on_real_data(data_dir):
    agreement = preflight.check_label_rule(data_dir)
    assert agreement >= preflight.LABEL_RULE_MIN_AGREEMENT


def test_broken_label_rule_is_caught(data_dir, monkeypatch):
    monkeypatch.setattr(preflight.tools, 'test_label_hypothesis', lambda *a, **k: 0.5)
    with pytest.raises(preflight.PreflightFailure):
        preflight.check_label_rule(data_dir)


# --------------------------------------------------------------------- inactive firewall
def test_firewall_active_on_real_data(data_dir):
    preflight.check_firewall_active(data_dir)


def test_inactive_firewall_is_caught(monkeypatch):
    monkeypatch.setattr(preflight.firewall, 'is_wrapped_loader_active', lambda dd: False)
    with pytest.raises(preflight.PreflightFailure):
        preflight.check_firewall_active('unused')


# --------------------------------------------------------------------- unwrapped-loader check
def test_unwrapped_loader_check_passes_on_real_repo():
    preflight.check_unwrapped_loader_not_importable()


def test_unwrapped_loader_check_is_caught(tmp_path, monkeypatch):
    agent_dir = tmp_path / 'agent'
    agent_dir.mkdir()
    (agent_dir / 'cheater.py').write_text("from data import load\n")
    with pytest.raises(preflight.PreflightFailure):
        preflight.check_unwrapped_loader_not_importable(repo_root=str(tmp_path))


# --------------------------------------------------------------------- stat file rule
def test_stat_file_excluded_by_default_check(data_dir):
    preflight.check_stat_file_excluded_by_default(data_dir)
