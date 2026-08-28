2# Track 2 Build Plan — Autonomous ML Research Agent (KuaiRand-Pure)

**TikTok TechJam 2026 · Track 2 · 4 people · 3 build days**
Last updated: 2026-08-27 · Source of record: `.scratch/track2-mle-star/`

---

## 1. The one-paragraph version

We are building an **autonomous ML research agent** on the MLE-STAR chassis
(ablation → target the highest-impact code block → refine best-of-K), ported from our
existing AOI-agent repo. The submission is **the agent, not the model**. All our
originality sits in one place: we redefine **`h(s)`**, the score function that every
MLE-STAR module consumes, from "validation primary" to a **rolling-origin temporal
aggregate with an unbiased-log veto**. One-place change, whole-agent effect.

> Framing line for the pitch: *"We didn't change what the agent searches. We changed what it believes."*

---

## 2. The task, as it actually is

The problem-statement PDF and the starter kit **disagree**. The starter kit
(`kuairand-starter-kit/evaluate.py`, `data.py`) is authoritative — its header says
口径全部写死在这里，不要改 ("all conventions hardcoded here, do not modify").

| PDF prose says | Starter kit actually does |
|---|---|
| positive label = `click` | **`long_view`** — `data.py: LABEL = 'long_view'` |
| NDCG@10 / Recall@50 | **GAUC + nDCG@5**, primary = their mean |
| implies retrieval | **within-user ranking** over logged impressions — no full-catalog retrieval |

Planning off the PDF prose is the single largest risk to the whole build. This is
webinar question #2 and gets asked first.

### Pinned facts

```
LABEL  = 'long_view'
FIELDS = ['user_id', 'video_id', 'author_id', 'tab', 'dur_bucket']
SPLITS = train 20220408–20220421 | valid 20220422–20220428 | test 20220429–20220508
evaluate(user_ids, labels, scores, k=5) -> {GAUC, nDCG@5, primary, users, rows}
primary = mean(GAUC, nDCG@5)
```

All three splits are sliced from `log_standard_*` — **the hidden test carries the same
exposure bias as validation.** This fact drives the `h(s)` design in §4.

### Score geometry — why the leaderboard will compress

| Quantity | Value |
|---|---|
| Oracle ceiling on primary | **0.8645** (not 1.0) |
| Users where nDCG ≡ 0 (all-negative) | 27.1% |
| Users where nDCG ≡ 1 (all-positive) | 9.2% |
| Users actually discriminative | 63.7% |
| FM baseline | 0.5946 test / 0.6016 valid, ~40s |
| Range already captured by FM | **30.7%** |
| Remaining headroom | 0.27 |

**Implication:** Technical Execution scores will bunch. The **65% of the rubric that is
not Technical Execution decides the winner.** Optimise there.

### Organizer-published dead ends — do not spend iterations here

| Tried | Result |
|---|---|
| 13 feature fields vs 5 | 0.5940 vs 0.5950 — noise |
| FM capacity k = 8 / 16 / 32 | 0.5895 / 0.5902 / 0.5887 — flat |

Plus a **structural invariance**: because ranking is *within-user*, any term constant
within a user contributes exactly zero. Pure user-side first-order features are
provably useless. Only user×item crosses move the score.

### The organizers' ranked untried list — every team has this

① pairwise/listwise loss (their top bet) · ② user history sequences (DIN/SIM) ·
③ multi-task over `is_click`/`is_like`/`play_time_ms` · ④ censored watch-time regression ·
⑤ DeepFM/DCN *(deprioritized)* · ⑥ time features & drift · ⑦ unbiased validation

**Corollary:** "our agent tried BPR loss" earns nothing — it is item #1 on their own
list. Innovation credit must come from what the agent does *beyond* the list.

---

## 3. Settled decisions

| # | Decision | Resolution |
|---|---|---|
| 1 | **Compute lane** | CPU is the **required** lane (KuaiRand-Pure). GPU is the **bonus** lane only (KuaiRand-1k/27k). One design with a config flag, not two designs. GPU-hours are scored *against* us at 15%. |
| 2 | **Architecture** | MLE-STAR chassis + recsys-native modules. Rejected: forking `google/adk-samples` (weak Innovation, 3-day debug risk), from-scratch topology (won't ship), faithful port with no deltas (concedes 20% Innovation). |
| 3 | **Innovation spine** | Redefine `h(s)`, not what the agent searches. It feeds ablation ranking, planner trajectory, inner-loop argmax, and ensemble selection — one change, whole-agent effect. |
| 4 | **`h(s)` definition** | Rolling-origin temporal aggregate over in-train week splits, with the random-exposure log (clamped ≤ 20220428) as a **veto** guard. |
| 5 | **Two scores** | `h(s)` governs the **search**; official `val_primary` governs the **submission**. Both logged every iteration. |
| 6 | **Iteration unit** | One iteration = **one outer-loop step**. Inner candidates are sub-rows. Converge honestly when ε=0.002 / N=3 fires. |
| 7 | **Autonomy line** | **Capabilities and corpus, never conclusions.** We build retrieval tooling, the eval harness, sandbox and recovery. The agent decides what to try and why. |
| 8 | **Train/validation separation** | **Never merge.** Train on `20220408–20220421` only; `20220422–20220428` is tuning/early-stopping/`h(s)`-check signal only, never folded into the training set — confirmed by domain expert as a "dramatic drop" mistake, not a minor one. Applies to both the rolling-origin `h(s)` folds (ticket 04) and the final submission model. Resolves ticket 04 Q3. |

### Why `h(s)` is *not* purely unbiased — the correction that matters

Two problems were being conflated:

- **Exposure bias** — the random log fixes it, *but the hidden test has it too.* A purely
  unbiased `h(s)` corrects a bias the scorer does not correct for, and can **lose** points.
- **Temporal drift + validation overfit** — val is 4/22–4/28, test is 4/29–5/08, and
  hundreds of agent iterations select against ~125k val rows. **This is the real threat,
  and the random log does nothing for it.**

**Resolution: select on temporal robustness, use the unbiased signal to veto.**

> ⚠️ **Compliance hard rule.** `log_random_4_22_to_5_08_pure.csv` **overlaps the hidden
> test window.** It must be clamped to `date <= 20220428`. This must be a **code
> assertion, not a convention.** It is the one rule that could disqualify the submission.

### Why iteration = outer step

Under the strict reading (iteration = inner candidate), a nested-loop agent **freezes
after three failed candidates** — and most inner candidates fail by construction. Outer
step maps 1:1 onto the required log schema (one hypothesis, one diff, one metric row).
Rejected: resetting N on ablation pivots — visible rule-lawyering that undercuts the
autonomy story.

---

## 4. The `h(s)` harness — the technical spine

`evaluate.py` is untouchable and takes only `(user_ids, labels, scores)`. **The harness
wraps it; it does not replace it.**

```python
h(solution) -> {
    'h_select':     float,   # rolling-origin aggregate — governs the search
    'val_primary':  float,   # official 4/22–4/28 primary — governs the submission
    'unbiased':     float,   # random-exposure signal, clamped <= 20220428
    'veto':         bool,    # gain attributable to exposure-bias exploitation
    'per_fold':     list,
    'cost_seconds': float,
}
```

**Validation gates before it is trusted:**

1. Reproduce `--model random` ≈ **0.4753** through the harness (the README's own self-check).
2. Rank planted good/bad variants — confirm `h_select` orders them **more faithfully than
   `val_primary`** under a held-out later week. *If it does not, the spine is wrong and the
   plan needs redrawing.*
3. Confirm the veto **fires** on a variant engineered to exploit exposure bias (e.g. one
   leaning hard on raw item popularity) and stays **silent** on an honest improvement.
4. Assert no row with `date > 20220428` is ever read during development.

**Open sub-questions** (ticket 04): how many folds fit in a 14-day window (2 or 3?);
mean vs min aggregation; what is the per-fold cost ceiling below which the agent falls
back to fewer folds — and that fallback must be a **logged decision, not a silent one**.

**Resolved:** whether the official val split joins the folds or stays held out — it
**stays held out** (decision #8 above).

---

## 5. AOI-agent reuse — ≈11k of 17,316 LOC

Repo: `github.com/ylee161/AOI-agent` · Google ADK + LiteLLM + DeepSeek · 4 phases ·
checkpointed/resumable · 55 `.py` files. **Coupling was measured, not guessed** — 30/55
files mention the old domain, but only as prompt strings inside 400–2000 line files.

### Reuse roughly as-is (~11k)

| Layer | LOC |
|---|---|
| Phase-2 refinement — `ablation` (864), `planner` (1534), `evaluator` (1971), `ideator`, `reflexion`, `diagnosis`, `error_analysis`, `warm_restart`, `fusion` | ~7k |
| Phase-3 ensemble, `guards`, `retry_loop`, `code_runner`/`code_diff`, `checkpoint_io`/`lineage`, `loop_guard`, `curve_extrapolation`, `regression_guard`, `kb_semantic`, `factorial_ablation`, `selection_metrics` | ~4k |

### Rewrite (~3k)

| File | LOC | Change |
|---|---|---|
| `data_split.py` | 633 | board-grouped → **temporal split** |
| `script_template.py` | 1034 | torch-image → **numpy/torch tabular** |
| `config.py`, `baseline_coder`, `retriever`, `small_data_strategy_validator` | ~1.4k | rewrite / retarget to recsys |
| `metric_guard`, `acceptance_scoring`, `metrics_parser`, `labels` | ~0.8k | recalibrate to **GAUC / nDCG@5** |

### Three capabilities we already have that the paper lacks — and the rubric rewards

1. **`curve_extrapolation.py`** — kills doomed candidates early → token savings → Feasibility (15%).
2. **`seek_help` escalation** — already counts human escalations → Autonomy is *literally* scored on intervention count (20%).
3. **`factorial_ablation.py`** — the paper does one-at-a-time ablation. Ours is strictly better.

Plus: **DeepSeek is cheap**, which is a real edge on the token-consumption criterion.

> 🚧 **Gated on the prior-code rules.** Neither PDF states any rule on pre-existing code.
> See §8.

---

## 6. Rubric mapping — where each point comes from

| Criterion | % | Our lever |
|---|---|---|
| Technical Execution | 35% | The agent's own search. Expect compression — don't over-invest. |
| **Innovation** | **20%** | The `h(s)` redefinition + the **ablation module's reasoning** — judged on *what the agent identified as worth trying and why, not on implementation*. Retrieval targeting is a direct lever here. |
| **Impact / Autonomy** | **20%** | Intervention count. `seek_help`, debugger, leakage checker, data-usage checker, checkpointed recovery. |
| Feasibility & Practicality | 15% | Token + GPU-hour report. CPU lane ⇒ **≈0 GPU-hours** — claim that loudly. Curve-extrapolation abort. |
| Presentation | 10% | The iteration log as demo; the `h_select` vs `val_primary` divergence plot. |

**The Evidence lane owns 30% (Impact + Presentation) and is the lane teams habitually
under-staff.**

---

## 7. Work plan — 9 tickets

Files live in `.scratch/track2-mle-star/issues/`.

| # | Ticket | Type | Blocked by | Owner |
|---|---|---|---|---|
| 01 | [Webinar questions](.scratch/track2-mle-star/issues/01-webinar-questions.md) ⏰ | task | — | |
| 02 | [Prior-code rules](.scratch/track2-mle-star/issues/02-prior-code-rules.md) | task | 01 | |
| 03 | [Stand up baseline](.scratch/track2-mle-star/issues/03-stand-up-baseline.md) | task | — | |
| 04 | [Rolling-origin schedule](.scratch/track2-mle-star/issues/04-rolling-origin-schedule.md) | prototype | 03 | |
| 05 | [Port plan + team split](.scratch/track2-mle-star/issues/05-port-plan-team-split.md) | grilling | 02, 03 | |
| 06 | [What the agent is told](.scratch/track2-mle-star/issues/06-agent-task-description.md) | grilling | 01 | |
| 07 | [h(s) harness](.scratch/track2-mle-star/issues/07-hs-harness.md) | prototype | 03, 04 | |
| 08 | [Cost accounting](.scratch/track2-mle-star/issues/08-cost-accounting.md) | task | — | |
| 09 | [Iteration log schema](.scratch/track2-mle-star/issues/09-iteration-log-schema.md) | prototype | 07 | |

**Frontier — takeable right now: 01, 03, 08.**

### Do first

1. **01 — Webinar questions.** Webinar is **28 Aug, 2:00–2:45pm SGT**. Seven questions;
   ask the metric contradiction (#2) first.
2. **03 — Stand up baseline.** ~1 hour, fully AFK. `--model random` **must** give
   ≈0.4753 ±0.001 — if it doesn't, the harness is broken, fix that before anything else.
3. **08 — Cost accounting.** Cheapest ticket, highest rubric-per-hour. Retrofitting it
   after a converged run means re-running.

### The four build lanes (ticket 05, to be grilled)

| Lane | Owns |
|---|---|
| **Chassis** | `config.py`, `data_split.py` → temporal, `labels.py`, strip AOI vocabulary. Owns *"the agent starts and runs end-to-end."* |
| **Scorer** | `script_template.py` → tabular, recalibrate metric guards, wire the `h(s)` harness. |
| **Search** | Retarget `retriever_agent` + `baseline_coder_agent` at recsys feature-engineering and debiasing literature. |
| **Evidence** | Iteration log schema, cost accounting, intervention counting, Devpost/README. **Owns 30% of the rubric.** |

Tensions to resolve: lanes 1 and 2 are serially coupled — does lane 2 build the harness
standalone (ticket 07) to break the dependency? Is a full-day integration buffer
reserved, or is day 3 assumed productive? What is the abort criterion if the port stalls
— at what hour do we fall back, and to what?

---

## 8. Open risks

| Risk | Impact | Mitigation |
|---|---|---|
| 🔴 **Prior-code reuse rules unknown** | ~11k LOC and ~2 of 3 build days | Webinar Q6 + ticket 02. Three planned outcomes below. |
| 🔴 **Metric contradiction unresolved** | Could invalidate the entire build | Webinar Q2, asked first. Default: starter kit wins. |
| 🟡 **Compute budget is literally "TBD"** | Gates whether bonus benchmarks are attemptable | Webinar Q1 |
| 🟡 **Intervention counting undefined** | Autonomy = 20% | Webinar Q7 |
| 🟡 **14-day window may not carve 3 folds** | The `h(s)` spine | Ticket 04 prototype — 2 folds may be the honest maximum |

### Prior-code contingency

| Outcome | Response |
|---|---|
| **Allowed with disclosure** | Port proceeds. Disclosure in README + Devpost, stated plainly, not buried. |
| **Allowed only if rewritten during the event** | AOI becomes a *reference*; we rebuild the chassis from it. Costs ~1 day. Still far ahead of cold start. |
| **Disallowed** | Fall back to a minimal from-scratch chassis. **The `h(s)` spine survives; the port scope in ticket 05 does not.** |

---

## 9. Out of scope

- Tracks 1, 3, 4, 5.
- **A hand-tuned, non-agent model that beats the baseline.** It scores Technical
  Execution and forfeits Autonomy (20%) + Innovation (20%). The submission is the agent.
- Modifying `evaluate.py` or the pinned task definition in any way.

## 10. Not yet specified

- **Ensemble phase under the new `h(s)`** — does the veto apply to ensemble selection?
  Are parallel solutions affordable at all in the CPU lane? Needs ticket 07 first.
- **Retrieval corpus targeting** — depends on ticket 06 and what search keys exist.
- **Demo artifact** — 10% plus the judges' actual experience. Shape depends on ticket 09.
- **Intervention taxonomy** — needs webinar Q7.
- **GPU / bonus lane** — depends on the compute budget, currently "TBD".

---

## Appendix — MLE-STAR reference

arXiv 2506.15692v3 · Google Cloud + KAIST · NeurIPS 2025.
**63.6%** medal rate on MLE-bench Lite vs AIDE's 25.8%.

Agent roster: `A_retriever`, `A_init`, `A_merger`, `A_abl`, `A_summarize`, `A_extractor`,
`A_coder`, `A_planner`, `A_ens_planner`, `A_ensembler`, `A_debugger`, `A_leakage`,
`A_data`, `A_test`.

Core loop — outer: ablation identifies the highest-impact block `c_t`; inner: K refinement
plans, `s_t^k = s_t.replace(c_t, c_t^k)`, `k* = argmax_k h(s_t^k)`.

Paper config: 4 retrieved models, 4 outer, 4 inner, 5 ensemble rounds, 2 parallel solutions
→ **14.1 h/solution** on 96 vCPU / 360 GB / 8× V100.

**Our economics are inverted:** a 40-second CPU baseline means we can afford far more
iterations at ≈0 GPU-hours.
