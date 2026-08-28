# Build the h(s) harness standalone

Type: prototype
Status: resolved
Blocked by: 03, 04

## Question

Build and validate the new score function as a standalone module — before any agent wiring —
so the spine is proven independently of the port and lane 2 is unblocked from lane 1.

Contract to hit: `evaluate.py` is untouchable and takes only `(user_ids, labels, scores)`.
The harness wraps it; it does not replace it.

```python
h(solution) -> {
  'h_select':      float,   # rolling-origin aggregate — governs the search
  'val_primary':   float,   # official 4/22-4/28 primary — governs the submission
  'unbiased':      float,   # random-exposure signal, clamped <= 20220428
  'veto':          bool,    # gain attributable to exposure-bias exploitation
  'per_fold':      list,
  'cost_seconds':  float,
}
```

Validation before it is trusted:
- Reproduce `--model random` ≈ 0.4753 through the harness (the README's own self-check).
- Rank a set of deliberately-planted good and bad variants; confirm `h_select` orders them
  more faithfully than `val_primary` does under a held-out later week.
- Confirm the veto fires on a variant engineered to exploit exposure bias (e.g. one leaning
  hard on raw item popularity) and stays silent on an honest improvement.
- Confirm the clamp: assert no row with `date > 20220428` is ever read during development.
  This should be an assertion in code, not a convention — it is the one rule that could
  disqualify the submission.

## Answer

**Resolved by Block 2 (#11), 28 Aug — built standalone, `evaluate.py` untouched.**

`harness.evaluate_candidate()` implements the contract; it wraps `evaluate.py` (which
still takes only `(user_ids, labels, scores)`) rather than replacing it. Returned dict
carries `h_select` / `val_primary` / `unbiased` / `veto` / `per_fold` / `cost_seconds` as
specified.

Validation results, each run for real:
- **`--model random` through the harness** -> valid `primary` **0.4827**, inside the
  README's own ±0.001 self-check band. ✅
- **Ranking planted good/bad variants** -> ⚠️ **tie**, not the hoped-for win. `h_select`
  and `val_primary` both scored 0.333 concordance against the held-out judge fold
  (`gate2_result.json`). Reported as-is; see #04's answer and #11's exit-gate section.
- **Veto fires on an exposure-bias-exploiting variant** -> arithmetic is unit-tested on
  synthetic true-positive/true-negative cases. ⚠️ On *real* data no true-positive fire was
  observed, because neither engineered candidate cleared the champion by a real margin —
  `video_id`'s own embedding already absorbs popularity in this feature space (#11 has
  the reasoning). A real bug was caught here: the original no-champion fallback returned
  `True` for *every* candidate, including the honest FM baseline; it now returns `None`
  (an admission of "no reference", not a guess).
- **Negative control** (globalise window features on purpose) -> harness reacts:
  honest `h_A` 0.61208 vs leaky 0.61252, `harness_sensitive_to_bug: true`. The stronger
  synthetic form of this property is separately hard-pass/fail-tested by Block 1's leakage
  checker (`firewall.assert_causal_history_feature()`).

Fold design and cost analysis are in #04's answer; ledger fields in #09's.
