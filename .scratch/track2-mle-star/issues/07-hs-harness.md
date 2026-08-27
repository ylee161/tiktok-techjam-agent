# Build the h(s) harness standalone

Type: prototype
Status: open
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

_(record here, then resolve)_
