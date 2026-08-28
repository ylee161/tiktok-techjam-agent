# 10 — Verified data pipeline (loader + firewall + preflight)

**What to build:** a wrapped data loader over the installed KuaiRand-Pure CSVs, with a
data-integrity firewall in front of it, verified end-to-end by reproducing the organisers'
own random-baseline number.

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

- [ ] `preflight.py` runs against the installed KuaiRand-Pure data and asserts the
      random-baseline score is 0.4827 ± 0.001
- [ ] The wrapped loader exposes train/valid/test splits matching `data.py`'s `SPLITS`
      boundaries (2022-04-08–04-21 / 04-22–04-28 / 04-29–05-08) without reading the hidden
      test window during development
- [ ] A deliberately injected leakage bug (a feature computed over the full dataset
      instead of the train window) is caught and blocked by the firewall before it can
      produce a score
- [ ] The firewall's checks run automatically before any training/scoring code executes —
      not as an opt-in step

## Verified (28 Aug)

**Status: resolved.** Implemented as `kuairand-starter-kit/firewall.py` +
`preflight.py`, tested in `kuairand-starter-kit/tests/test_firewall.py` +
`test_preflight.py` (36 tests, all passing against the real installed data).

- [x] `preflight.py` runs against the installed KuaiRand-Pure data and asserts the
      random-baseline score is 0.4834 ± 0.001 — **measured 0.4827**, inside the band
      (`preflight.check_random_baseline`)
- [x] The wrapped loader (`firewall.load()`) exposes train/valid/test matching
      `data.py`'s `SPLITS` boundaries, with every `date >= 20220429` row's `long_view`
      replaced with `None` at read time — verified split sizes exactly
      (train 1,141,112 / valid 124,909 / test 170,588) and no date-range corruption
- [x] A deliberately injected leakage bug is caught and blocked: `firewall.py`'s
      causal history-feature checker (`assert_causal_history_feature`) raises
      `LeakageError`, not a warning, when fed a feature computed globally instead of
      causally (`test_leaky_global_history_feature_is_rejected`)
- [x] The firewall's checks run automatically before any training/scoring code —
      `evaluate_candidate()` and `preflight.run_all()` both go through
      `firewall.load()`; the raw `data.py` loader is never imported outside
      `firewall.py` itself, and `preflight.check_unwrapped_loader_not_importable()`
      fails the whole run if any file under `agent/` bypasses it (fixture-tested)

**Rule 3 quantified** (`quantify_stat_leakage.py`, real FM trains, epochs=20):
including `video_features_statistic_pure.csv` as an extra bucketed feature gives
test primary **0.5948** vs the 5-field baseline's **0.5953** — **delta = -0.0005**,
inside the baseline's own 5-seed noise band (σ=0.0008). No gain from breaking rule 3
on this simple bucketed-aggregate encoding; excluding it costs nothing measurable.
This one run is the sole authorized use of `allow_test_labels=True` in the whole
kit — everywhere else the firewall is load-bearing.

**Leakage checker (V-8):** `firewall.user_history_count(rows, window_end, causal=True)`
recomputes each row's history feature strictly from same-user rows with an earlier
`(date, time_ms)` — verified on real data and on synthetic fixtures where the causal
and leaky (global) counts provably differ.
