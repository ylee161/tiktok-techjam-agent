# agent/

The autonomous agent: chassis, roles, router, and the candidate-discovery path.
Nothing here imports `data` directly — go through `firewall.load()` instead.
`preflight.check_unwrapped_loader_not_importable()` enforces this and fails the
whole preflight run if it's violated. See `firewall.py` and `preflight.py`.

| file | ticket | what it is |
|---|---|---|
| `chassis.py` | #14 | phase machine (INIT → REFINEMENT → SUBMISSION → DONE), checkpoint/resume, budget hard-stop, honest-convergence stop |
| `checkpoint_io.py` / `checkpoint_lineage.py` | #14 | atomic JSON checkpoint read/write; hash/lineage helpers |
| `code_runner.py` / `retry_loop.py` | #14 | run a script as a subprocess with a timeout; classify its failure (syntax/timeout/oom/runtime); retry-with-repair |
| `config.py` | #14 | every tunable constant, each with its confidence/source noted |
| `loop_guard.py` | #14/#15/#18 | budget hard-stop, convergence bookkeeping (+ the actual stop-on-convergence check), champion-replace rule, K-lowering, seek_help escalation |
| `router.py` | #13 | multi-provider LLM router with failover + a fully-offline deterministic fallback |
| `context_packet.py` | #16 | bounded per-call context packet (not an accumulated transcript), token-budget assertion |
| `prompts.py` | #16/#17 | every role's system prompt + the local retrieval corpus — the exact label rule and exposure-gap number are never allowed here (`preflight.check_label_rule_not_in_prompts()`) |
| `roles.py` | #16 | the six roles (+ optional 7th), each: build packet → check budget → call the router → parse or degrade |
| `run_iteration.py` | #15/#16/#17 | `run_iteration()` (hypothesis → evaluate_candidate → champion update, the one contract every hypothesis source shares) + four ways to source a hypothesis: a fixture pool, a single live call, the full ablation→coder chain, and `agent.discovery`'s tool-grounded code-authoring loop |
| `discovery.py` | #17 | turns a seeded proposal into a real candidate: tool-grounded reasoning (`test_label_hypothesis`/`measure_exposure_gap`, hypothesis logged before the tool's answer) → code proposal → sanity-check-and-repair |
| `model_runner.py` | #17/#18 | executes agent-authored `fit_predict` code for real, out-of-process; `evaluate.py` still does all scoring, in-process, never the agent's own code |

Chassis's own `_seed_champion_floor()` is a placeholder (`fm_val_primary_seed`
defaults to `None`) — the real champion floor comes from
`run_iteration.seed_champion_floor()`, written into the checkpoint chassis then
resumes from. See `run_final_p3_block10.py` for how the two are wired together
for a real run.
