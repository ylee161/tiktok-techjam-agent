# 14 — Chassis with checkpoint/resume (AOI-agent port or from-scratch fallback)

**What to build:** a running phase-machine loop with checkpoint/resume, sourced from the
AOI-agent port if it executes within a 90-minute time-box, or built from scratch if it
doesn't. Same acceptance criteria either way.

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

- [ ] AOI-agent is cloned and an execution attempt is made under a 90-minute time-box
- [ ] If it runs within the time-box: the phase machine, `code_runner`, `retry_loop`,
      `checkpoint_io`, and `loop_guard` are wired for this task
- [ ] If it does not run within the time-box: a from-scratch minimal chassis (phase
      machine, `code_runner` with subprocess+timeout, retry loop, JSON checkpoint,
      iteration-counter loop guard) is built instead
- [ ] Either way: a phase-machine loop executes and checkpoints at least one iteration
- [ ] Killing the process mid-run and restarting resumes from the last checkpoint rather
      than starting cold
- [ ] The go/no-go decision and which path was taken is recorded, not silently chosen
