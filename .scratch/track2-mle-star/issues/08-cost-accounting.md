# Token and GPU-hour accounting

Type: task
Status: open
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

_(record here, then resolve)_
