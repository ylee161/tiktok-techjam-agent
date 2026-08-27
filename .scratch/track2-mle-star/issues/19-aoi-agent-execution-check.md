# AOI-agent execution check (M10)

Type: task
Status: resolved
Blocked by: —

## Question

CHECKLIST.md P0: "Clone AOI-agent and actually execute it (M10). Owner's read: *'exists
but may not run.'* You need this answer **before** P2 starts, not during it."

## Answer

**It runs.** Cloned `github.com/ylee161/AOI-agent` (17,316 LOC per ticket 00's assessment),
built a Python 3.11 venv, installed `mle_star_agent/requirements.txt` in full (google-adk
2.1.0, litellm, torch 2.13, torchvision, opencv-headless, pandas, sklearn, optuna,
albumentations — all resolved cleanly on this M4 machine, no CUDA needed).

- `python test_data_split.py` — imports the full package (`mle_star_agent/__init__.py`
  pulls in `agent.py`, which constructs `root_agent`) and runs to its expected failure
  mode (`No lot folders found` — there is no AOI board dataset here, which is correct;
  this repo's task is KuaiRand-Pure, not defect detection). Import chain is clean.
- `python -m pytest -q` (excluding `test_data_split.py`, which is a standalone script with
  a module-level `sys.exit(1)`, not a pytest test) — **247 passed**, 0 failed, 10
  deprecation warnings in 26 s. This exercises phase1_init, phase2_refinement (ablation,
  planner, evaluator), phase3_ensemble, phase4_submission, checkpoint/lineage, guards,
  retry_loop, curve_extrapolation, regression_guard, kb_semantic, factorial_ablation,
  seek_help — i.e. essentially everything ticket 00's reuse table marked "reuse as-is."
- Config hard-refuses to start without `DEEPSEEK_API_KEY` (`mle_star_agent/config.py`) —
  confirmed by first running with `.env` unset (`RuntimeError`), then with a **dummy**
  key set (`sk-dummy-for-smoke-test`, not a real credential, no live calls made) to get
  past the guard for the smoke test above. A real end-to-end `adk run` (live LLM calls,
  real board images) was **not** attempted — out of scope for a smoke test and not what
  P0 asked for.

**Verdict for the 90-minute port time-box (P2 Block 5):** the code itself is not the
risk — it imports, constructs its four-phase agent graph, and its full test suite passes
unmodified on this machine. The actual port work is domain retargeting (§00's reuse
table: `data_split.py`, `script_template.py`, `config.py`, `metric_guard` /
`acceptance_scoring` — AOI vocabulary → KuaiRand/recsys), not framework archaeology.

**New risk surfaced, not previously tracked:** `google-adk` 2.1.0 emits
`DeprecationWarning` on every `SequentialAgent` and `LoopAgent` construction ("will be
removed in future versions, use Workflow instead") — used throughout all four phases and
in `agent.py`'s `root_agent`. Currently harmless (still functional), but pin
`google-adk==2.1.0` explicitly rather than letting a fresh `pip install` drift onto a
version that has actually removed them mid-build.

**Also confirmed:** the port target requires a DeepSeek key specifically (hardcoded
`DEEPSEEK_API_KEY` check in `config.py`) — our one confirmed key is Qwen, not DeepSeek.
Either register a DeepSeek key (add to the ticket 01/M11 provider list) or edit
`config.py`'s LiteLLM model string to point at a different provider during the port —
flag this so it isn't a surprise mid-Block-5.
