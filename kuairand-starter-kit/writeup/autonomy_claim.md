# Autonomy claim: "one operator, n interventions"

**Counted honestly, not rounded to zero.** An "intervention" here means: the
operator made a call that changed what the agent/pipeline did, where the honest
alternative was to let a mechanism the plan already designed for that situation
run its course. `loop_guard.seek_help()`'s own distinction is reused: an
auto-denied `seek_help` (V-25 — no answer within `SEEK_HELP_TIMEOUT_S`, fallback
fires, the run doesn't stall) does **not** count as an intervention; only an
answer the operator actually gave does.

## The operator interventions, in order (cross-referenced to where they're logged)

1. **P0 — T−12h left un-set** (CHECKLIST.md P0, "operator call (27 Aug)"). The
   operator explicitly deprioritized fixing a real deadline rather than let the
   pipeline block on it. Logged as a deliberate call, not silently defaulted.
2. **P0 — provider keys left at one (Qwen)** (CHECKLIST.md P0, "operator
   confirmed (27 Aug)"). Same shape: the plan wanted ≥4 keys; the operator said
   stop at one and rely on `13-llm-router-fallback.md`'s degraded-mode path
   instead of chasing more signups.
3. **P1 exit-gate decision — Gate 2's tie** (issue #11, CHECKLIST P1 Block 2).
   Gate 2 ran for real and tied (concordance 0.333 = 0.333), not the clean pass
   the plan hoped for. Flagged for the operator rather than silently resolved
   either way; carried forward as an accepted risk, not re-run under different
   settings to force a pass.
That's it for *operator* interventions — a human making a scope/schedule call.

## What does **not** count (the mechanisms designed to keep it from counting)

- **P3 Block 10's session-scoped run budget** (`run_final_p3_block10.py`'s module
  docstring). `agent/config.py`'s own 50-iteration / 6-hour budget is itself an
  unverified planning assumption (O2 never got a real answer); running it in full
  doesn't fit an interactive review session, so the run used a smaller budget
  instead. This was **not** an operator call — no human was asked — it's the
  build agent's own logged scoping decision, the same shape as
  `loop_guard.lower_k()`'s "budget manager lowers K, logs why, no human involved."
  Listed here specifically so it isn't miscounted as operator intervention in
  either direction.

- Every `seek_help` auto-denial during the actual runs (`agent/loop_guard.py`'s
  `seek_help()` — `intervention_flag=True` only on a real operator answer).
- Every `A_*` role falling back to `router.deterministic_proposer()` on a
  provider failure (`agent/router.py`) — degraded, logged, not an intervention.
- Every candidate the veto rejected, or that lost on `val_primary` — the champion
  mechanism (`agent/loop_guard.py::champion_should_replace`) making that call
  correctly *is the point of the pipeline*, not a human stepping in.
- The repair loop retrying a failing agent-authored candidate
  (`agent/discovery.py::_sanity_check_and_repair`) — LLM-driven self-repair, zero
  operator involvement, whether or not it ultimately succeeds.

## Bottom line

**One operator. Three interventions across the whole build**, all of them
scope/schedule calls made explicitly and logged where they happened, none of them
a substitution for a result the pipeline itself was supposed to produce.
