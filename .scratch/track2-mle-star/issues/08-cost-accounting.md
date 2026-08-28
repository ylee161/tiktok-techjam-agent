# Token and GPU-hour accounting

Type: task
Status: resolved
Blocked by: —

## Question

Feasibility & Practicality is 15% and is scored on *reported* numbers: "total token
consumption (input + output) from the agent's LLM calls, and total GPU time (GPU-hours)".
This is a deliverable, not an afterthought, and it cannot be reconstructed after the run.

Instrument before the first real run:
- Per-call token accounting through the LiteLLM/DeepSeek path, attributed to the agent that
  made the call (ablation vs planner vs coder vs debugger), so the report can show *where*
  the budget went — that breakdown is itself an insight judges can be shown.
- Wall-clock and device time per candidate evaluation, tagged CPU or GPU, so GPU-hours are
  a measurement rather than an estimate. In the CPU lane this should report ≈0 GPU-hours,
  which is a claim worth making loudly.
- A running budget the agent can *read*, so cost-aware abort (curve extrapolation, already
  present in the AOI repo) has something to reason against.

Cheapest ticket on the map with the highest rubric-per-hour. Do it early; retrofitting it
after a converged run means re-running.

## Answer

**Resolved by Block 3 (#11), 28 Aug — instrumented before the first real run, as the
ticket demanded.**

- **Per-call token accounting** through the LiteLLM router path: `router.complete()`
  returns `tokens_in`/`tokens_out` from `resp.usage` on every call, summed into the ledger
  row. Attribution by role is available because each `A_*` role logs its own call
  (`agent/roles.py`); the Block 10 run's `A_ablation` + `A_coder` usage is summed per
  iteration. Degraded (fallback) calls report **0, not `None`** — deliberately, so
  "no LLM was used" never reads as "not measured".
- **Wall-clock and device time per candidate**: `runtime_s` and `peak_memory_mb`
  (`tracemalloc`) on every ledger row.
- **GPU-hours ≈ 0, stated loudly** — as the ticket asked. Every model in this build is
  plain numpy on CPU. `writeup/resource_table.md`, generated from the real ledger:
  **10,963 tokens_in / 12,852 tokens_out / 829.8 s total runtime / GPU-hours 0.0000**
  across 10 real ledger rows.
- **A budget the agent can read**: `agent/config.py` + `agent/loop_guard.py`
  (`should_exit_outer()`, `lower_k()`) — the loop reasons against remaining
  iteration/wall-clock budget and logs the decision.

⚠️ One honest qualifier for the writeup: the 50-iteration / 6-hour budget those numbers
are measured against is a **planning assumption**, not a confirmed constraint — the PDF
says "Compute budget: TBD" and question O2 (ticket 01) never got an answer. Labelled as
such in `config.py`, `run_final_p3_block10.py`, and `writeup/program.md`.
