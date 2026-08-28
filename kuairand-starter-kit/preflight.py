"""preflight.py —— issue #10 的验收脚本。跑在任何训练/打分代码之前，不是可选步骤
（`evaluate_candidate()` 和 `submit.py` 都应当在真正开始前先跑这个；本文件本身也提供
`run_all()` 给别的入口调用，而不仅仅是当命令行工具用）。

失败就非零退出——"fail fast"，不是打个警告了事（issue #10 第四条、V-2）。

覆盖：
  1. random-baseline 复现 0.4834 ± 0.001（V-1；本地实测 0.4827，在带内）
  2. split 大小 / 无重叠 — 抓"数据损坏"（corrupted splits, V-2）
  3. 关键 CSV 的表头 — 抓"schema 变了"（V-2）
  4. 标签规则在 duration_ms>0 的行上 ≥ 99.7% 一致（V-5，同时抓"label rule 坏了"）
  5. 防火墙包装是否真的生效（inactive firewall, V-2）
  6. agent/ 目录下没有绕过防火墙直接 import data 的代码（issue #10 第四条）
  7. 规则 3：video_features_statistic_pure.csv 默认不可读
"""
import argparse
import os
import sys

import firewall
import tools

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))

EXPECTED_SPLIT_SIZES = {'train': 1_141_112, 'valid': 124_909, 'test': 170_588}
EXPECTED_LOG_HEADER = ['user_id', 'video_id', 'date', 'hourmin', 'time_ms', 'is_click',
                        'is_like', 'is_follow', 'is_comment', 'is_forward', 'is_hate',
                        'long_view', 'play_time_ms', 'duration_ms', 'profile_stay_time',
                        'comment_stay_time', 'is_profile_enter', 'is_rand', 'tab']
RANDOM_BASELINE_BAND = (0.4834 - 0.001, 0.4834 + 0.001)
LABEL_RULE_MIN_AGREEMENT = 0.997
KNOWN_LABEL_RULE = ("None if duration_ms == 0 else "
                     "(1 if play_time_ms >= min(18000, duration_ms) else 0)")


class PreflightFailure(Exception):
    pass


def check_random_baseline(data_dir, seed=0):
    """Only scores 'valid', never 'test' — the firewall nulls test labels, and
    scoring 'test' here isn't needed for this check anyway (V-1 only asserts the
    valid-band number)."""
    import numpy as np
    from evaluate import evaluate as ev_evaluate
    rows = firewall.load(data_dir)['valid']
    rng = np.random.default_rng(seed)
    r = ev_evaluate([x[1] for x in rows], [x[6] for x in rows], rng.random(len(rows)))
    p = r['primary']
    lo, hi = RANDOM_BASELINE_BAND
    if not (lo <= p <= hi):
        raise PreflightFailure(
            f"--model random valid primary {p:.4f} outside {lo:.4f}-{hi:.4f} band — "
            f"harness is broken (V-1)")
    return p


def check_split_sizes(data_dir, expected=EXPECTED_SPLIT_SIZES, tolerance=0):
    splits = firewall.load(data_dir)
    sizes = {k: len(v) for k, v in splits.items()}
    bad = {k: (sizes[k], expected[k]) for k in expected if abs(sizes[k] - expected[k]) > tolerance}
    if bad:
        raise PreflightFailure(f"split sizes don't match expected (got, expected): {bad}")
    # no date overlap between splits
    ranges = {'train': (20220408, 20220421), 'valid': (20220422, 20220428),
              'test': (20220429, 20220508)}
    for name, rows in splits.items():
        lo, hi = ranges[name]
        bad_rows = [r for r in rows if not (lo <= r[0] <= hi)]
        if bad_rows:
            raise PreflightFailure(f"{len(bad_rows)} rows in split {name!r} fall outside "
                                    f"its date range {ranges[name]} — corrupted split")
    return sizes


def check_schema(data_dir, files=('log_standard_4_08_to_4_21_pure.csv',
                                   'log_standard_4_22_to_5_08_pure.csv')):
    import csv
    for f in files:
        with open(os.path.join(data_dir, f)) as fh:
            header = next(csv.reader(fh))
        if header != EXPECTED_LOG_HEADER:
            raise PreflightFailure(
                f"{f} header changed. expected {EXPECTED_LOG_HEADER}, got {header}")
    return True


def check_label_rule(data_dir, min_agreement=LABEL_RULE_MIN_AGREEMENT):
    rows = tools._train_rows(data_dir)
    nonzero = [r for r in rows if r[5] > 0]   # r[5] = duration_ms
    agreement = tools.test_label_hypothesis(KNOWN_LABEL_RULE, rows=nonzero)
    if agreement < min_agreement:
        raise PreflightFailure(
            f"label rule agreement {agreement:.4f} < {min_agreement} on "
            f"duration_ms>0 rows (V-5) — label rule may be broken")
    return agreement


def check_firewall_active(data_dir):
    if not firewall.is_wrapped_loader_active(data_dir):
        raise PreflightFailure("firewall inactive: test-window long_view is readable "
                                "through firewall.load() — V-2/rule 1")
    return True


def check_unwrapped_loader_not_importable(repo_root=REPO_ROOT):
    violations = firewall.check_unwrapped_loader_not_importable(repo_root)
    if violations:
        raise PreflightFailure(
            f"agent code imports the raw `data` module directly, bypassing the firewall: "
            f"{violations}")
    return True


LABEL_RULE_PATTERNS = [
    r'min\(\s*18000',
    r'play_time.{0,30}(>=|≥).{0,30}duration',
    r'18000.{0,10}duration_ms',
]


def check_label_rule_not_in_prompts(repo_root=REPO_ROOT, prompt_dirs=('prompts', 'agent')):
    """§13.23 / issue #12: the exact label-rule expression must appear in no prompt
    anywhere — grep the packet builder. No prompt infra exists yet in P1 (that's P2's
    Block 8), so this passes vacuously today; the mechanism exists and is fixture-tested
    (tests/test_preflight.py) so it can't silently regress once prompts do exist.
    """
    import re
    hits = []
    patterns = [re.compile(p, re.IGNORECASE) for p in LABEL_RULE_PATTERNS]
    for d in prompt_dirs:
        full = os.path.join(repo_root, d)
        if not os.path.isdir(full):
            continue
        for dirpath, _, filenames in os.walk(full):
            for fn in filenames:
                if 'prompt' not in fn.lower() and 'prompt' not in dirpath.lower():
                    continue
                path = os.path.join(dirpath, fn)
                try:
                    text = open(path, errors='ignore').read()
                except OSError:
                    continue
                if any(p.search(text) for p in patterns):
                    hits.append(os.path.relpath(path, repo_root))
    if hits:
        raise PreflightFailure(f"the label rule literal appears in prompt file(s): {hits}")
    return True


def check_stat_file_excluded_by_default(data_dir):
    try:
        firewall.open_data_file(data_dir, 'video_features_statistic_pure.csv').close()
    except firewall.FirewallViolation:
        return True
    raise PreflightFailure("video_features_statistic_pure.csv is readable without "
                            "allow=True — rule 3 is not enforced")


CHECKS = [
    ('random_baseline', check_random_baseline),
    ('split_sizes', check_split_sizes),
    ('schema', check_schema),
    ('label_rule', check_label_rule),
    ('firewall_active', check_firewall_active),
    ('unwrapped_loader_not_importable', lambda data_dir: check_unwrapped_loader_not_importable()),
    ('stat_file_excluded_by_default', check_stat_file_excluded_by_default),
    ('label_rule_not_in_prompts', lambda data_dir: check_label_rule_not_in_prompts()),
]


def run_all(data_dir, checks=CHECKS, verbose=True):
    """跑全部检查，第一个失败就抛 PreflightFailure（fail fast）。返回每项检查的结果。"""
    results = {}
    for name, fn in checks:
        try:
            results[name] = fn(data_dir)
            if verbose:
                print(f"  ✓ {name}: {results[name]}")
        except PreflightFailure as e:
            if verbose:
                print(f"  ✗ {name}: {e}")
            raise
    return results


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--data_dir', default='./KuaiRand-Pure/data')
    a = ap.parse_args()
    print(f"preflight against {a.data_dir} ...")
    try:
        run_all(a.data_dir)
    except PreflightFailure as e:
        print(f"\nPREFLIGHT FAILED: {e}")
        sys.exit(1)
    print("\nPREFLIGHT OK")
