# Constraints & settled decisions (charting session, 2026-08-27)

Type: grilling
Status: resolved

> **Revision note (27 Aug, later session):** the constraint envelope below was renegotiated
> after this ticket closed. It is now a **solo build, one M4/16 GB, ~30 h staged by
> dependency (S0→S1→S2→S3), not "4-person team, 3 build days."** Both bonus datasets
> (KuaiRand-1K, KuaiRand-27K) went from "the GPU lane" to **hard out of scope** on measured
> memory arithmetic. The CPU-required / GPU-bonus lane split, the architecture position, the
> h(s) definition, the two-scores rule, the iteration unit, and the autonomy line below are
> all still accurate as written. See `AURA-TechJam2026-Plan (2).md` §4 (decisions #1, #14,
> #15) and §10, and the map's "Decisions so far" for the current envelope. This note is
> appended rather than the text below rewritten, per wayfinder's own convention of not
> editing history out of a closed ticket.

## Question

What is the constraint envelope, and what strategic positions does the team commit to
before the map's tickets can be specified?

## Answer

**Constraint envelope.** 4-person team. 3 build days. GPU access possible but not
guaranteed. Local dev machine is an Apple M4 / 10 cores / 16 GB — no CUDA.

Resolved: **CPU is the required-benchmark lane, GPU is the bonus-benchmark lane.**
KuaiRand-Pure is 1.1M rows with a 40-second numpy baseline; it never needs a GPU, and
GPU-hours are explicitly scored *against* the team at 15% (Feasibility). KuaiRand-1k
(11.7M) and 27k (322M) are the optional bonus and are the only justification for GPU.
One design with a config flag, not two designs.

**Architecture position.** MLE-STAR chassis + recsys-native modules. The ablation →
target → refine loop is the chassis; all originality lives in the deltas. Rejected:
forking google/adk-samples (weak Innovation story, 3-day debugging risk on someone
else's framework), a from-scratch novel topology (won't ship), and a faithful port
with no deltas (concedes the 20% Innovation criterion).

**Innovation spine.** Redefine `h(s)` — the score function that MLE-STAR's ablation
ranking, planner feedback trajectory, inner-loop argmax, and ensemble selection all
consume — rather than changing what the agent searches. One-place change, whole-agent
effect. Framing: *"we didn't change what the agent searches, we changed what it believes."*

**h(s) definition.** Rolling-origin temporal aggregate over week splits inside the
training window, with the random-exposure log used as a disagreement detector that
vetoes candidates whose gain comes from exploiting exposure bias.

Rationale, and the tension that settled it: the hidden test set is sliced from
`log_standard_*` — the *same biased distribution as validation* (verified in `data.py`).
So a purely unbiased `h(s)` corrects a bias the scorer does not correct for, and can
lose points. Two distinct problems were being conflated:
- *Exposure bias* — the random log fixes it, but the test set has it too.
- *Temporal drift + validation overfit* — val is 4/22–4/28, test is 4/29–5/08, and
  hundreds of agent iterations select against ~125k val rows. **This is the real threat,
  and the random log does nothing for it.**
Hence: select on temporal robustness, use the unbiased signal to veto.

Constraint: the random log is `log_random_4_22_to_5_08_pure.csv` and **overlaps the
hidden test window**. It must be clamped to ≤ 20220428 or it violates "no hidden-test
access during development."

**Two scores, tracked separately.** The docs contradict each other on which picks the
final submission ("the submission the agent designates as final" vs "the validation-best
checkpoint"). Resolved defensively: `h(s)` governs the search, validation primary governs
the submission. If the agent only *generates* temporally-robust candidates, val-best
among a robust population is still robust. Both must be logged every iteration.

**Iteration unit.** One iteration = one outer-loop step (ablation → targeted block →
best-of-K refinement). Inner-loop candidates are logged as sub-rows, not iterations.
Rationale: it maps 1:1 onto the required log schema (one hypothesis, one diff, one metric
row), and the alternative — inner candidate = iteration — freezes the run almost
immediately, since most inner candidates fail by construction and ε=0.002/N=3 would fire
after three duds. Convergence is declared honestly when the rule fires; an early honest
convergence is a Feasibility win, not a loss. Rejected: resetting N on ablation pivots
(visible rule-lawyering that undercuts the autonomy story).

**Autonomy line.** Resolved by evidence rather than judgment: the starter-kit README
already ships a ranked idea list ("换损失函数 / 用户历史序列 / 多目标 / 时长建模 / 换模型 /
时间特征与漂移 / 无偏验证") to every team as part of the task description. Seeding an idea
menu is therefore moot — everyone has one. The line is **capabilities and corpus, never
conclusions**: build retrieval tooling, a temporal-robust evaluation harness, sandbox and
recovery. The agent still decides what to try and why.

Corollary that reshapes the Innovation strategy: because every team receives that list,
"our agent tried BPR loss" earns nothing — it is item #1 on the organizers' own list.
Innovation credit must come from what the agent does *beyond* the list.

## Source findings

Recorded here because they contradict the problem-statement PDF and drive everything else.

**The starter kit overrides the PDF prose on three points:**

| PDF prose | `kuairand-starter-kit/` (authoritative) |
|---|---|
| positive label = `click` | **`long_view`** (`data.py: LABEL = 'long_view'`) |
| NDCG@10 / Recall@50 | **GAUC + nDCG@5**, primary = their mean (`evaluate.py`) |
| implies retrieval | **within-user ranking over logged impressions** — no full-catalog retrieval |

**Score geometry.** Oracle ceiling on primary is **0.8645**, not 1.0 (27.1% of test users
are all-negative → nDCG ≡ 0; 9.2% all-positive → nDCG ≡ 1). FM baseline 0.5946 has already
captured 30.7% of the achievable range. Remaining headroom is 0.27. Expect score bands to
compress across teams → the 65% that is *not* Technical Execution decides the winner.

**Organizer-tested dead ends** (do not spend iterations here): more static features
(0.5940 vs 0.5950, noise); more capacity k=8/16/32 (0.5895/0.5902/0.5887, flat).
Plus a structural invariance: because ranking is within-user, **any term constant within a
user contributes exactly zero** — pure user-side first-order features are provably useless;
only user×item crosses move the score.

**AOI-agent reuse assessment** (github.com/ylee161/AOI-agent, 17,316 LOC, ADK + LiteLLM +
DeepSeek, 4 phases, checkpointed/resumable). Coupling measured, not guessed:

| Layer | LOC | Verdict |
|---|---|---|
| Phase-2 refinement (ablation 864, planner 1534, evaluator 1971, ideator, reflexion, diagnosis, error-analysis, warm-restart, fusion) | ~7k | reuse ~as-is; domain coupling is prompt strings only |
| Phase-3 ensemble, guards, retry loop, code_runner/diff, checkpoint_io/lineage, loop_guard, curve_extrapolation, regression_guard, kb_semantic, factorial_ablation, selection_metrics | ~4k | reuse ~as-is |
| `data_split.py` (633, board-grouped) | ~0.6k | rewrite → temporal split |
| `script_template.py` (1034, torch-image) | ~1k | rewrite → numpy/torch tabular |
| `config.py`, `baseline_coder`, `retriever`, `small_data_strategy_validator` | ~1.4k | rewrite / retarget |
| `metric_guard`, `acceptance_scoring`, `metrics_parser`, `labels` | ~0.8k | recalibrate to GAUC/nDCG@5 |

≈11k of 17k reusable, ≈3k to rewrite. The repo already carries capabilities the paper
lacks and the rubric rewards: factorial ablation, curve-extrapolation early abort (token
savings → Feasibility), a persistent KB, reflexion/diagnosis, and `seek_help` escalation
(→ the intervention counter that Autonomy is literally scored on). DeepSeek is cheap,
which is a real edge on the token criterion.

Gated on ticket 02 (prior-code-reuse rules).
