# 15 — run_iteration(): one full outer-loop step, fm-seeded champion

**What to build:** the `run_iteration()` seam — one outer-loop step, from a hypothesis to a
logged, scored run that correctly updates the champion — with iteration 0 seeded as the
unmodified `fm` baseline. A stubbed/fixture hypothesis stands in for a live LLM call here;
ticket 16 replaces the stub.

**Blocked by:** 11, 14

**Status:** ready-for-agent

- [ ] Iteration 0's champion is seeded as the unmodified `fm` baseline with `run_id = 0`
      and `parent_run_id = null`
- [ ] `run_iteration()` accepts a parent run + a hypothesis (a stubbed/fixture hypothesis
      is sufficient for this ticket) and produces a new `run_id`
- [ ] The new run's result is scored via `evaluate_candidate()` (ticket 11) and logged as
      a ledger row
- [ ] The champion updates only when the new run beats `fm + ε` on `val_primary`;
      otherwise the previous champion is retained
- [ ] Convergence bookkeeping (tracking `|Δh_select|` across consecutive iterations) is
      wired even though it isn't expected to trigger yet
