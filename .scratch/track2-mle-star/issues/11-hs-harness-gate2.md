# 11 — h(s) harness + gate 2 verdict, with logging

**What to build:** the `evaluate_candidate()` seam — the rolling-origin two-fold harness
that every later phase of the agent will call through — answered end-to-end against real
data, with every call durably logged.

**Blocked by:** 10

**Status:** ready-for-agent

- [ ] `evaluate_candidate()` computes `h_A` (train 4/8–4/14 → score 4/15–4/21) and `h_B`
      (train 4/8–4/21 → score 4/22–4/28) independently
- [ ] `h_select = 0.35·h_A + 0.65·h_B` is computed with the regression guard applied
- [ ] The unbiased-log veto fires on a synthetic candidate constructed to win only by
      exploiting exposure bias
- [ ] Every `evaluate_candidate()` call durably logs one ledger row (hypothesis id, `h_A`,
      `h_B`, `h_select`, `val_primary`, tokens, wall-clock)
- [ ] Gate 2's verdict — does `h_select` outrank `val_primary` against the held-out later
      week — is computed against real data and produces a concrete pass/fail
- [ ] The negative control from the plan's §13.22: a candidate using a globally
      precomputed feature (rather than one recomputed per fold) is rejected, not silently
      passed
