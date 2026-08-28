# 14 — Chassis with checkpoint/resume (AOI-agent port or from-scratch fallback)

**What to build:** a running phase-machine loop with checkpoint/resume, sourced from the
AOI-agent port if it executes within a 90-minute time-box, or built from scratch if it
doesn't. Same acceptance criteria either way.

**Blocked by:** None — can start immediately.

**Status:** resolved

## Decision (recorded, not silently chosen)

Cloned the real repo (`github.com/ylee161/AOI-agent`, confirmed URL from issue #19 /
`00-constraints.md`) into a scratch dir and inspected `mle_star_agent/` within the
time-box. Verdict: **a hybrid, not a clean either/or** — the repo's own structure splits
along exactly the line this ticket cares about:

- `shared/checkpoint_io.py` (atomic JSON write via `os.replace`), the subprocess+timeout
  core of `shared/code_runner.py`, and the hashing utilities in
  `shared/checkpoint_lineage.py` are **zero-AOI-coupling infrastructure** — ported
  directly into `kuairand-starter-kit/agent/` (see each file's header for exactly what
  changed vs. the source).
- `shared/loop_guard.py`'s *shape* (should_exit_outer, no_improve tracking, budget check)
  was ported; its *fields* (`ng_recall`/`miss_rate`/`overkill_rate`, AOI board-defect
  vocabulary) were renamed to this repo's vocabulary (`h_select`/`val_primary`, matching
  `ledger.py`'s SCHEMA).
- `agent.py`'s `google-adk` `SequentialAgent`/`LoopAgent` orchestration and all four
  phases' LLM prompts are AOI-domain-coupled framework code — porting them is #16's job
  (live agent prompts, needs #13 + #15 first), not #14's. #14 only needs the chassis
  *skeleton* to exist and be provably correct; it does not run real `run_iteration()`
  logic yet (that's #15, blocked on #11).

Built from scratch: the phase machine itself (`agent/chassis.py`, INIT → REFINEMENT →
SUBMISSION → DONE) and `agent/retry_loop.py` (a thinner N-attempt primitive than
AOI-agent's ADK-`BaseAgent` `RetryLoopAgent`, since there's no ADK event/escalate
semantics to strip at this stage — that only exists once #16 brings ADK in).

## Verification (all real, all passing — `kuairand-starter-kit/tests/test_chassis.py`, 22/22)

- [x] AOI-agent is cloned and an execution attempt is made under a 90-minute time-box
- [x] Hybrid path taken: infra modules ported (`checkpoint_io`, `code_runner` core,
      `checkpoint_lineage` hashing, `loop_guard` shape), phase machine + retry_loop built
      from scratch — recorded above, not silently chosen
- [x] A phase-machine loop executes and checkpoints at least one iteration —
      `test_chassis_executes_and_checkpoints_one_iteration`
- [x] Killing the process mid-run (real `SIGKILL` via subprocess, not simulated) and
      restarting resumes from the last checkpoint, not cold —
      `test_chassis_kill_mid_run_then_resume`
- [x] Repair paths fire and the run continues: forced syntax error, timeout, OOM (V-12) —
      `test_retry_loop_repairs_syntax_error_and_continues`,
      `test_retry_loop_survives_timeout_with_repair`,
      `test_code_runner_oom_classified` / `_returncode_classified`
- [x] Budget hard stop at 50 iterations / 6h, with 2 reserved submission iterations
      surviving an artificially exhausted refinement phase (V-10) —
      `test_budget_hard_stop_on_iteration_count`, `_on_wall_clock`,
      `test_reserved_submission_iterations_survive_artificial_exhaustion`. ⚠️ 50/6h itself
      is a **planning assumption** (PDF says "Compute budget: TBD"), overridable via
      `AURA_OUTER_LOOP_MAX` / `AURA_WALL_CLOCK_BUDGET_S` env vars — flag this in the
      writeup per CHECKLIST P3 Block 11, don't present it as a confirmed fact
- [x] Escalation timeout: an unanswered `seek_help` auto-denies and the run proceeds with
      its logged fallback (V-25) — `test_seek_help_auto_denies_without_stalling`
- [x] Carried-over wall-clock is correct across resume (V-11) —
      `test_wall_clock_carries_over_correctly_across_resume`

## Deliberately not done here (belongs to a later ticket)

- Real `run_iteration()` logic (#15, blocked on #11's `evaluate_candidate()` clearing
  gate 2) — `agent/chassis.py` accepts a pluggable `iteration_fn`; the self-test fixture
  in the file is explicitly a fixture, not a stand-in for #15's real acceptance criteria.
- Convergence actually triggering on live `h_select` deltas — bookkeeping is wired
  (`loop_guard.record_delta_and_check_convergence`) per #15's own acceptance criteria,
  which says this isn't expected to fire yet either.
