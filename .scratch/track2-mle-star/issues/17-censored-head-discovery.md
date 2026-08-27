# 17 — Agent discovers and implements the censored-head candidate

**What to build:** Contribution 2, implemented by the agent from a seeded proposal rather
than hand-built — the discrete-time bucketed head over censored watch-time.

**Blocked by:** 16, 12

**Status:** ready-for-agent

- [ ] The agent is given only the seeded proposal description (discrete-time bucketed
      head, one-sided loss on censored rows) — not hand-built code
- [ ] The agent calls `test_label_hypothesis()` and/or `measure_exposure_gap()`
      (ticket 12) as part of forming its own hypothesis, visibly in its reasoning
      trace/ledger entry
- [ ] The agent's own iteration produces a candidate implementing the bucketed head
- [ ] That candidate clears `evaluate_candidate()` with a measured `h_select` improvement
      over the `fm` floor
