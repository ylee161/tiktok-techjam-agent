# Track 2 — Autonomous ML Research Agent (KuaiRand-Pure) · MERGED PLAN

**TikTok TechJam 2026 · SOLO BUILD · ~30 h effort · Apple M4, 16 GB, no CUDA · no paid API credits**

> ✅ **Settled 27 Aug: one person, one M4 / 16 GB machine.** The 5-people /
> M2-8GB and 4-people figures are both withdrawn. This is not a detail — **§10 was written
> as five parallel lanes and has been rewritten as a single sequential build.** Read §10
> before §5: solo changes what is affordable, and therefore what is in the plan at all.

Merge of two independent plans: the `h(s)` spine and MLE-STAR/AOI chassis from PLAN.md,
the verified data findings and integrity firewall from the AURA plan. Where they
conflicted, the resolution and its reason are stated inline.

---

## 1. The one-paragraph version

We build an **autonomous ML research agent** on the MLE-STAR chassis (ablation → target
the highest-impact block → refine best-of-K). **The submission is the agent, not the
model.** Originality sits in two places, on two different axes:

1. **What the agent believes** — we redefine `h(s)`, the score function every MLE-STAR
   module consumes, from "validation primary" to a **rolling-origin temporal aggregate
   with an unbiased-log veto**. One-place change, whole-agent effect.
2. **What the agent knows about the task** — `long_view` is a *deterministic function of
   two logged columns*, so the problem is censored watch-time regression against a
   threshold that is known per row at inference time, not binary classification.

> Pitch line: *"We didn't change what the agent searches. We changed what it believes —
> and what it knows."*

---

## 2. Constraint envelope — VERIFIED against source documents

> 🔴 **This section previously declared four constraints "RESOLVED". None of them were.**
> A source audit on 27 Aug against every document in this repo — the Early Bird PDF, the
> starter kit, and our own issue tracker — found no corroboration for any of them. They
> have been restored to open. **Everything downstream of this table (the §5 tiering
> arithmetic, the §8 phase budget, the Feasibility positioning) is provisional until the
> 28 Aug webinar answers land.**

| Claim | Verified status | Source |
|---|---|---|
| Metric = `long_view`, GAUC / nDCG@5, primary = mean | **RESOLVED 27 Aug — CLOSED.** The organisers' dataset table has since been rewritten and now states it directly: *"Relevance label, task form and metrics are fixed by the organizers (pinned in the Starter Kit): the task treats `long_view` (native column) as the positive relevance label, ranks within each user's logged impressions (not full-catalog retrieval), and reports GAUC / nDCG@5. Primary score = mean(GAUC, nDCG@5)."* The metrics column now reads `GAUC / nDCG@5`. **The copy of the PDF in this repo is stale** — it still says `NDCG@10 / Recall@50`. The old §2 was right about this one; it just never cited the source. | Updated organiser dataset table, supplied 27 Aug; `evaluate.py`, `data.py` |
| Compute budget = 50 iterations / 6h wall-clock | **UNVERIFIED — treat as unknown.** The PDF Limits table says **"Compute budget: TBD"**. Our own tracker says TBD. No document in this repo contains "50 iterations" or "6 hours". | PDF L579; `map.md` L57; `issues/01` Q1 |
| Feasibility scores wall-clock, not GPU-hours; three coarse tiers; gated on beating baseline | **FALSE.** The PDF says the opposite, explicitly: *"Total GPU-hours consumed during training and evaluation… captures the actual compute resources used **in a way that wall-clock time alone cannot**."* No tiers, no baseline gate, appear anywhere in the document. | PDF L701, L753–754 |
| Recall@50 removed by the organisers | **TRUE for the dataset table — and now self-consistent.** The updated table reads `GAUC / nDCG@5`, and it explains *why*: the task is **within-user ranking over logged impressions, not full-catalog retrieval**, and Recall@50 is a full-catalog retrieval metric. It was never compatible with the task as pinned. ⚠️ **Residual check:** confirm §2.6's per-dataset scoring line was updated too — our stale copy still reads `NDCG@10 / Recall@50` there. Low risk, thirty seconds to verify. | Updated organiser dataset table; stale PDF L722 |
| ε = 0.002 / N = 3 convergence rule | **TRUE.** Confirmed in both PDF and `baseline_scores.json`. ε ≈ 2.5σ of the baseline's 5-seed std of 0.0008. | PDF L613; kit |
| **Primary score = `delta(m) = score_agent(m) − score_baseline(m)`, averaged over metrics, on the hidden test set** | **TRUE — and it was missing from this plan entirely.** We are not scored on an absolute number. We are scored on the *improvement over the official baseline*, measured on a later time period than we ever validate on. **A negative delta is a negative score, not a zero.** See §3a. | PDF L722–727 |
| **The scored submission is the validation-best checkpoint** | **TRUE, and stronger than the plan assumed.** §2.6 (Judging Criteria — the authoritative section for scoring) says it flatly: *"The submission scored for ranking is the validation-best checkpoint at that point, evaluated once on the hidden test set."* §2.2's *"the submission the agent designates as final"* is deliverable framing, not the scoring rule. **Webinar Q3 is now a confirmation, not an open question** — and the answer it will confirm is the one we already have to build for. | PDF L716; §2.6 |

**Strategic consequences, corrected.**

1. **Reinstate "GPU-hours ≈ 0, claim it loudly."** Feasibility (15%) is scored on
   *tokens + GPU-hours*. CPU-only means GPU-hours ≈ 0 — a free near-maximum on half that
   criterion. The merge deleted a winning move on the strength of an unsourced claim.
2. **Do not build the plan around 50/6h until it is confirmed.** The tiering in §5 is good
   engineering on its own merits (evaluation is cheap, training is the cost — finding E),
   but its stated *justification* — "6h ÷ 50 = 7.2 min per outer step" — is arithmetic on
   a number that may not exist. Keep the design, re-derive the numbers once the cap is known.
3. **Our copy of the problem statement is stale, and that is now a standing risk.** The
   metric contradiction that dominated this plan for two revisions was resolved by an
   organiser edit we did not have. **Re-pull the problem statement before S1 and diff it**,
   and treat every remaining "the PDF says…" citation in this file as provisional until then.
4. **Build a floor before building a ceiling.** Because the score is a delta, an agent run
   that converges *below* the official baseline scores negative on 35% of the rubric. This is
   not hypothetical at this scope. **Seed the champion with the official FM baseline**
   (decision #12) so the validation-best checkpoint can never be worse than the thing we are
   measured against.
5. **The scoring rule is the strongest argument for Contribution 1 that we had not made.**
   `delta` is computed on the hidden test (04/29–05/08) while every selection decision we make
   is on validation (04/22–04/28). Validation overfitting therefore does not merely cost rank —
   it can drive the delta negative. **Temporal robustness is not a refinement of the selection
   criterion; under this scoring rule it *is* the selection criterion.** Put this in the pitch.

---

## 3. The task, as it actually is

```
LABEL  = 'long_view'
FIELDS = ['user_id','video_id','author_id','tab','dur_bucket']
SPLITS = train 20220408–20220421 | valid 20220422–20220428 | test 20220429–20220508
evaluate(user_ids, labels, scores, k=5) -> {GAUC, nDCG@5, primary, users, rows}
primary = mean(GAUC, nDCG@5)
```

All three splits are sliced from `log_standard_*` — **the hidden test carries the same
exposure bias as validation.** This single fact drives the `h(s)` design in §5.

### Score geometry — the leaderboard will compress

Oracle ceiling **0.8645** (not 1.0). 27.1% of test users all-negative (nDCG ≡ 0), 9.2%
all-positive (nDCG ≡ 1), 63.7% discriminative. FM baseline 0.5946 test / 0.6016 valid
already captures **30.7%** of the attainable range. Remaining headroom: 0.27.

**Implication (from PLAN.md, and it is the right strategic read):** Technical Execution
scores will bunch. **The 65% of the rubric that is not Technical Execution decides the
winner.** Optimise there.

### Organiser-published dead ends — do not spend iterations here

13 feature fields vs 5: 0.5940 vs 0.5950 (noise). FM capacity k=8/16/32: 0.5895 / 0.5902 /
0.5887 (flat). Plus a **structural invariance**: ranking is within-user, so any term
constant within a user contributes exactly zero — pure user-side first-order features are
provably useless. Only user×item crosses move the score. All seeded as negative prior in
the ablation table.

### The organisers' ranked untried list — every team has this

① pairwise/listwise loss · ② history sequences (DIN/SIM) · ③ multi-task ·
④ censored watch-time · ⑤ DeepFM/DCN *(deprioritised)* · ⑥ time features & drift ·
⑦ unbiased validation

**Corollary, and it is the sharpest line in either plan:** "our agent tried BPR loss"
earns nothing — it is item ① on their own list. Innovation credit must come from *doing
something to* the list that the list does not tell you to do.

> ⚠️ **Corrected 27 Aug.** This section previously claimed our two contributions "are
> chosen precisely because they are not on it." **That is false, and §6 already contradicted
> it.** Contribution 1 sits on items ⑥ (time features & drift) + ⑦ (unbiased validation);
> contribution 2 is item ④ (censored watch-time). A judge will notice. Do not make the
> off-list claim — it is the one line that can lose the room.
>
> **The honest framing is stronger than the false one.** We do not implement ④ and ⑦; we
> **invert ⑦ and make ④ exact**:
>
> - **⑦ inverted.** The list says "unbiased validation." We measured that the hidden test
>   carries the *same* exposure bias as validation (finding B, 3.9×), so debiasing the
>   objective corrects a bias the scorer does not correct for and **loses** points. The
>   unbiased signal is therefore a **veto, not an objective** — the opposite of what the
>   hint implies. That inversion is measured, not argued.
> - **④ made exact.** The list says "censored watch-time regression," and the reference
>   (CWM) rebuilds its own `long_view2` label. We recover the **official** label at 99.8%
>   and exploit the fact that τ varies *across candidates within one user* — a term a
>   binary classifier must learn implicitly and a watch-time model gets for free.
>
> Innovation is scored on *"what the agent identified as worth trying and why — not on
> implementation"*. "We tested the organisers' own hint and found it backwards" is a
> better answer to that than "we found something off your list.

### Verified data findings (read from the tarball, not assumed)

Neither the organisers nor PLAN.md have these. They are cheap to state and several are
load-bearing.

**A. `long_view` is a deterministic function of two columns.**
`long_view = 1[play_time_ms ≥ min(18000, duration_ms)]` reproduces the label on **97.8%**
of train rows, **99.8%** excluding the 2.0% with `duration_ms == 0`. → §6.

**B. Exposure bias, quantified: 3.9×.** `long_view` is **0.3133** on standard valid rows
but **0.0806** on randomly exposed rows in the same week. This is the empirical backing for
why the unbiased log must be a *veto*, not an objective (§5).

**C. 76% of the random-exposure log is outside the legal window.** 1,186,059 rows total;
only **288,338 (24%)** fall in 0422–0428. The other **897,721** are contemporaneous with
the hidden test period. PLAN.md's clamp instinct is right; these are the numbers.

**D. `video_features_statistic_pure.csv` is a leakage trap.** **52** columns of aggregate
per-video counts with **no date column**. If they span 04-08→05-08 they encode test-period
information. Neither plan caught this. Firewall by default, quantify, publish.

**E. Per-user lists are tiny.** valid 124,909 rows / 22,377 users = **5.58 impressions per
user**; test 170,588 / 23,875 = **7.15**. Within-user softmax groups are ~6 items and
therefore very cheap. **Evaluation is cheap; training is the entire cost** — which is what
makes §5's tiering necessary.

**E2. The cost anchor, measured on *this* machine, 27 Aug.** Full FM baseline:
**33.3 s wall, 661 MB peak RSS**, 11 epochs at ~2.0 s/epoch. Load + eval is ~10 s of that, so
**cached-data retraining costs ~22 s** — which is the real marginal cost of `h(s)`'s confirm
tier (§5), not 33 s. Scores reproduce: valid **0.6015** (plan: 0.6016), test **0.5953** (plan:
0.5946, and σ = 0.0008, so this is inside noise).

> **The baseline overfits at epoch 7.** Validation primary peaks at 0.6015 (epoch 7) and then
> *declines* to 0.5990 by epoch 11. Two consequences: `curve_extrapolation`'s early-abort has
> real signal to work with on this dataset, and **validation overfit is demonstrable in the
> organisers' own baseline** — which is a one-slide empirical argument for §5's whole premise.

**F. Little label drift.** Splits check out exactly (1,141,112 / 124,909 / 170,588); label
rate flat across valid (0.3133) and test (0.3135). Drift risk is in item/user composition,
not the base rate.

---

## 3a. The scoring rule — a delta, on a period we never validate on

Found 27 Aug, in the judging criteria, and it reframes the whole risk profile:

```text
delta(m)       = score_agent(m) − score_baseline(m)      # on the HIDDEN TEST
score_dataset  = mean over m of delta(m)
```

Three consequences the plan did not previously account for.

**1. The floor is not zero.** If the agent's converged validation-best scores below the
official baseline on test, `delta < 0`. We would be handing in a negative number on the 35%
criterion. Reference points from `baseline_scores.json`: `fm` = 0.6016 valid / **0.5946
test**; oracle test = 0.8645. So the entire achievable range is roughly **0 → +0.27**, and
the downside is unbounded in the other direction.

**2. Seed the champion with `fm`.** The cheapest insurance in the plan. If iteration 0's
champion *is* the official baseline, then validation-best ≥ baseline by construction, and
the worst case becomes `delta ≈ 0` rather than `delta < 0`. This costs one hour and removes
the only outcome that is worse than not competing. → decision #12.

**3. The gap between where we select and where we are scored is the whole game.** We select
on 04/22–04/28. We are scored on 04/29–05/08 — *a different, later, unobserved week*, against
a fixed baseline. A candidate that gains +0.004 on validation by fitting that week's
particular popularity distribution can easily lose more than that on the following one. Under
an absolute-score rule that costs rank; under a delta rule it can flip the sign.

> **This is the argument for `h(s)` (§5), and it is stronger than the one the plan was
> making.** Temporal robustness was framed as prudent methodology. It is not — given how the
> score is computed, it is the *only* selection criterion that is aimed at the quantity being
> measured. Lead with this.

---

## 3b. The three datasets — one is buildable, two are not

KuaiRand ships as Pure (required, **100% of the primary score**), 1K and 27K (bonus, and
*"skipping them does not reduce the KuaiRand-Pure score"*). The question is whether a
16 GB M4 can run all three. It cannot, and the arithmetic is not close.

Steady-state footprint for the starter kit's own FM at `d = 16`, `FIELDS = [user_id,
video_id, author_id, tab, dur_bucket]`:

| | interactions | X as int32 | vocab | embeddings | + Adam ×3 | **steady state** | official loader (py tuples) |
|---|---|---|---|---|---|---|---|
| **Pure** | 1.44 M | 29 MB | 37,856 | 2 MB | 7 MB | **36 MB** | 144 MB |
| **1K** | 11.7 M | 234 MB | 5.87 M | 376 MB | 1.13 GB | **1.36 GB** | 1.17 GB |
| **27K** | 322 M | 6.45 GB | 35.1 M | 2.24 GB | 6.73 GB | **13.18 GB** | **32.2 GB** |

*(item/author vocab sizes for 1K and 27K are estimated from the published KuaiRand
statistics — verify on download, but the order of magnitude is not in doubt.)*

**The killer is item vocabulary, not interaction count.** The bonus sets do not add users —
1K has *fewer* users than Pure. They add **items**: 7.6 K → 4.4 M → 32 M. Embedding tables
scale with vocabulary, so 27K needs a 2.24 GB embedding table and 6.7 GB of Adam state
before a single row is loaded.

**Verdict.**

- **Pure — yes, trivially. Measured 27 Aug: 661 MB peak RSS, 33.3 s wall** for the full FM
  baseline on this M4. ⚠️ **Note the gap:** the table's 36 MB is the *array* footprint; the
  real process peaks **18× higher** because the official loader builds Python tuples and vocab
  dicts before the arrays exist. Harmless on Pure, but it means **the 1K estimate below is
  optimistic** — treat 1.36 GB as a floor, not a forecast.
- **27K — no. Not on this machine, at any effort level.** 13.2 GB steady state on a 16 GB
  machine that is already spending ~4 GB on macOS, and the starter kit's row-by-row loader
  would need **32 GB transiently** before you reach steady state. Add a ~30 GB download.
- **1K — technically possible, strategically wrong.** 1.36 GB steady state fits. But the
  official loader would have to be rewritten (a 4.4 M-entry vocab dict plus 1.17 GB of Python
  tuples), which is roughly a day of solo engineering for **zero primary score**.

> **So: Pure only, and say so deliberately.** Because Feasibility (15%) is scored on tokens
> and GPU-hours, *declining* the bonus sets with this table on the slide is a better Feasibility
> answer than attempting them would have been. "We computed the footprint, it did not fit the
> hardware, we spent the budget on the agent instead" is exactly the resource-awareness the
> criterion asks for. **Do not treat this as a cut. Present it as a decision.**

---

## 4. Settled decisions

| # | Decision | Resolution |
|---|---|---|
| 1 | **Compute lane** | CPU/MPS on one M4 / 16 GB. **Bonus datasets are HARD out of scope** — 27K needs 13.2 GB steady state and 32 GB to load; 1K needs the loader rewritten for zero primary score (§3b). This is now a *presented decision with arithmetic*, not a cut. **GPU-hours *and* tokens are what is scored** (§2 correction) — CPU-only gives GPU-hours ≈ 0. Report it prominently. |
| 2 | **Architecture** | MLE-STAR chassis + recsys-native modules. Rejected: from-scratch topology (won't ship at this scope), faithful port with no deltas (concedes 20% Innovation). **⚠️ The "Google ADK dependency weight" rejection is withdrawn — see 2a.** |
| 2a | **Google ADK** | **KEEP IT.** `github.com/ylee161/AOI-agent` is *already* built on Google ADK + LiteLLM (`PLAN.md` §5). Rejecting ADK means **rewriting working code**, not avoiding a dependency. The PDF also puts *"any open-source library or framework"* in scope and states *"everything else is unrestricted"* — there was never a rules question. Reviewer's 90-minute adoption gate is near-free for us because we have already passed it in production. |
| 2b | **Agent topology** | **Keep MLE-STAR's specialised prompt roles; do not flatten to one agent.** The roles are sequential prompts under a deterministic controller — that already *is* the "one decision-maker + typed tools" shape, and the specialisation is the paper's measured edge (63.6% vs AIDE's 25.8%). What we adopt from the review is the **boundary rule**, not the agent count. |
| 2c | **The boundary rule** | **Deterministic code owns evaluation. The LLM never grades its own result.** The LLM proposes and explains; `h(s)`, the firewall, the checkers, champion selection and the budget stop are all deterministic. We already do this — §5, §7 — but it was never stated as a principle. **State it in the pitch.** |
| 3 | **Innovation spine** | Redefine `h(s)`, not what the agent searches. It feeds ablation ranking, planner trajectory, inner-loop argmax and ensemble selection. |
| 4 | **`h(s)` definition** | Tiered rolling-origin temporal aggregate, unbiased log (clamped ≤ 20220428) as veto. §5. |
| 5 | **Two scores** | `h(s)` governs the **search**; official `val_primary` governs the **submission**. Both logged every iteration. Their divergence plot is the demo. |
| 6 | **Iteration unit** | One iteration = **one outer-loop step.** Inner candidates are sub-rows. |
| 7 | **Autonomy line** | **Capabilities and corpus, never conclusions.** We build retrieval tooling, harness, sandbox, recovery. The agent decides what to try and why. |
| 8 | **LLM engine** | **Free-tier only**, via LiteLLM Router. No paid credits exist. §8. **Pool every team member's free-tier keys** into the router key ring (every member × Groq/Cerebras/Gemini/OpenRouter ≈ 15–20 independent quotas) — this is the cheapest available defence against the run stalling on rate limits. Also evaluate **Trae** (ByteDance, 7-day free trial, named in the PDF): a free lane, and using the organisers' own tool costs nothing. |
| 9 | **Inner-loop width `K`** | **`K = 2` to start, and it must be written in `config.py`, not inherited.** The plan never set `K` anywhere; the MLE-STAR paper's default is 4. `K` is the single largest lever on per-iteration cost — at 4 inner candidates the screen tier alone is ~4 trains before any confirm. Set it explicitly, log it, and let the agent's budget manager lower it under pressure as a **logged** decision. |
| 10 | **Context discipline** | Every iteration starts from a **bounded context packet**, not an accumulated transcript. §8a. Token count is a *scored* Feasibility axis, and free-tier TPM ceilings make unbounded prompts a convergence risk, not just a cost one. |
| 11 | **Agent roster — the number** | **6 LLM-calling roles, and everything else is deterministic.** Decision 2b said "don't flatten" without ever naming a count; this fixes it. **Agents:** `A_retriever` (corpus, phase 0 only) · `A_init` (writes the first `solution.py`) · `A_ablation` (reads the ablation table and argues *which block and why* — this is the artefact Innovation is scored on) · `A_coder` (writes the `K=2` block variants) · `A_debugger` (traceback → patch) · `A_ens_planner` (designs the combination). Optional 7th: `A_summarize` on the cheapest model in the ring, for §8a compaction. **Deliberately demoted to code** (agents in the MLE-STAR paper, not here): `A_leakage` → `firewall.py`, `A_data` → the wrapped loader, `A_test` → `preflight.py`, `A_planner` → the phase machine, `A_merger`/`A_extractor`/`A_ensembler` → plumbing, `A_abl`'s *measurement* → `factorial_ablation`. **An LLM that checks for leakage is a leakage risk** — say that on the panel. Call budget: ~4–6 calls/iteration × ~48 iterations ≈ **200–280 calls total**, comfortably inside pooled free tiers, which is the quantitative answer to "why not flatten". |
| 12 | **Champion floor** | **Iteration 0's champion is the official `fm` baseline, unmodified.** The score is a delta (§3a); starting from the baseline makes `delta < 0` structurally impossible. Any accepted candidate must beat `fm` + ε on `val_primary`. Log the baseline as `run_id = 0` with `parent_run_id = null` so the experiment tree is rooted at the thing we are measured against. |
| 13 | **Human findings become agent *tools*, never agent *facts*** | Findings A–F are **our** discoveries. Decision #7 says *capabilities and corpus, never conclusions* — and pasting `long_view = 1[play_time ≥ min(18000, duration)]` into the agent's prompt is handing it a conclusion, on the one criterion (Innovation, 20%) that is explicitly scored on *"what **the agent** identified as worth trying and why"*. **So ship finding A as a callable tool, not a fact:** `test_label_hypothesis(expr) -> agreement_rate` over train rows. The agent forms the hypothesis, calls the tool, reads 0.998, and writes it into the ledger as its own discovery. We know the tool works because we already know the answer. Same pattern for finding B: `measure_exposure_gap() -> float`. **This converts two human insights into two autonomous discoveries for about two hours of work, and it is honest** — we built the instrument, the agent made the measurement and drew the conclusion. |
| 14 | **Solo operating model — build the instrument, not the model** | **One person, ~30 h.** 65% of the rubric (Innovation 20 + Autonomy 20 + Feasibility 15 + Presentation 10) is about the *agent*, not the model's score. So the human builds the **instrument** — firewall, `h(s)`, ledger, tools, chassis — and the **agent** builds the model. Contribution 2 is therefore *not hand-built*: it ships as a seeded proposal plus `test_label_hypothesis()`, and the agent implements the censored head as one of its own candidates (§6a gives it the recipe to find). Decision #12's `fm` floor is what makes this safe to bet on. |
| 15 | **Solo cut list, decided in advance** | **Cut now, not under end-stage pressure:** both bonus datasets (§3b) · the unlearning demo · DP-SGD anything · multi-seed except for the final finalist · live web retrieval. **Kept, because each is cheap and rubric-load-bearing:** the DP data card (~1 h, required by free-tier ToS anyway) · `A_retriever` over a **static local corpus** of 10–15 pasted abstracts (~1 h, and it is the only thing serving Innovation's *"originality in drawing on published methods"* bullet) · `factorial_ablation` (inherited, not built) · checkpoint/resume (a crash at hour 4 solo is unrecoverable otherwise). |

**Why iteration = outer step** (from PLAN.md, and it is a genuine catch). Under the strict
reading — iteration = inner candidate — a nested-loop agent **freezes after three failed
candidates**, and most inner candidates fail by construction. Outer step also maps 1:1 onto
the required log schema: one hypothesis, one diff, one metric row. Rejected: resetting N on
ablation pivots, which is visible rule-lawyering that undercuts the autonomy story.

---

## 5. Contribution 1 — the `h(s)` harness (the technical spine)

`evaluate.py` is untouchable and takes only `(user_ids, labels, scores)`. **The harness
wraps it; it never replaces it.**

### The correction that matters

Two problems were being conflated, and getting this backwards costs points:

- **Exposure bias** — the random log fixes it, *but the hidden test has it too* (§3). A
  purely unbiased `h(s)` corrects a bias the scorer does not correct for, and can **lose**
  points. Finding B quantifies the gap at 3.9×, which is how far wrong you can go.
- **Temporal drift + validation overfit** — val is 4/22–4/28, test is 4/29–5/08, and up to
  50 outer iterations select against ~125k val rows. **This is the real threat, and the
  random log does nothing for it.**

**Resolution: select on temporal robustness; use the unbiased signal only to veto.**

### Tiered evaluation — the merge's own contribution

> ⚠️ **The numbers below assume the 50-iteration / 6h cap, which §2 shows is unsourced.**
> The *design* stands on its own — finding E (evaluation is cheap, training is the whole
> cost) is measured and does not depend on the cap. Re-derive the arithmetic once the real
> budget is known, and note that the 40 s figure is the FM baseline, not a real candidate.

PLAN.md's rolling-origin design assumed iterations were cheap. Under the 50-iteration / 6h
cap they are not: 6h ÷ 50 = **7.2 min per outer step**, and rolling-origin requires
*retraining* per fold (you cannot shift the train window without retraining). A naive
3-fold `h(s)` triples per-candidate cost and blows the ceiling.

Finding E says evaluation is cheap and training is the whole cost. So tier it:

| Tier | Used for | Cost |
|---|---|---|
| **Screen** — single-fold `val_primary` + `curve_extrapolation` early-abort | Inner-candidate triage (most candidates die here) | 1 train |
| **Confirm** — full rolling-origin `h_select` + veto | Outer-loop block ranking, inner argmax `k*`, ensemble selection | 2–3 trains |

Only survivors pay for confirmation. This is what makes the spine affordable under the cap,
and it doubles as the Feasibility story.

```python
h(solution) -> {
    'h_select':     float,   # rolling-origin aggregate — governs the search
    'val_primary':  float,   # official 4/22–4/28 primary — governs the submission
    'unbiased':     float,   # random-exposure signal, clamped <= 20220428
    'veto':         bool,    # gain attributable to exposure-bias exploitation
    'per_fold':     list,
    'tier':         str,     # 'screen' | 'confirm'
    'cost_seconds': float,
}
```

### Validation gates before the spine is trusted

1. Reproduce `--model random` ≈ **0.4834 valid / 0.4753 test** through the harness.
2. Rank planted good/bad variants — `h_select` must order them **more faithfully than
   `val_primary`** against a held-out later week. *If it does not, the spine is wrong and
   the plan needs redrawing.* This is the single highest-priority prototype.
3. The veto **fires** on a variant engineered to exploit exposure bias (e.g. one leaning
   hard on raw item popularity) and stays **silent** on an honest improvement.
4. No row with `date > 20220428` is ever read during development (§7).

### The fold design — sub-questions resolved 27 Aug

The splits are `train 20220408–20220421` (14d), `valid 20220422–20220428` (7d),
`test 20220429–20220508` (10d). That arithmetic answers three of the four open questions.

**How many folds? Two.** Three folds inside 14 days forces ~5-day training windows on
~230k rows — thin, cold-start-heavy and noisy enough that the aggregate stops meaning
anything. Two clean 7-day windows fit exactly:

```text
fold A   train 04/08 - 04/14   ->   score 04/15 - 04/21
fold B   train 04/08 - 04/21   ->   score 04/22 - 04/28     <-- IS val_primary
```

**Does the official val join the folds? Yes — it is fold B.** Which makes the cost answer
much better than the plan assumed: **fold B is the model the screen tier already trained.**

| Tier | Trains | Marginal |
|---|---|---|
| Screen | 1 (fold B) — yields `val_primary` | — |
| Confirm | 2 (fold B reused + fold A) | **+1 train, not +2 or +3** |

Confirming a candidate costs *one* extra training run. That materially changes the §5
budget worry and it is worth re-checking once the real per-candidate cost is measured (§13
item 20).

**Except during gate 2, where the official val is the judge, not a fold.** Gate 2 asks
whether `h_select` ranks variants better than `val_primary` against a *later* week — so the
later week has to be held out from both. Shift the whole design back seven days:

```text
proxy val_primary   train 04/08 - 04/14  ->  score 04/15 - 04/21
proxy h_select      fold 1: train 04/08 - 04/11  ->  score 04/12 - 04/14
                    fold 2: train 04/08 - 04/14  ->  score 04/15 - 04/21
JUDGE               official val 04/22 - 04/28        (never in either selector)
```

Nothing here touches test. Gate 2 is runnable in S1 with the firewall on.

**Aggregation: recency-weighted mean, plus a regression guard.** With only two folds, `min`
degenerates to "whichever fold is worse" and throws away half the information. Weight the
recent fold higher — `h_select = 0.35·A + 0.65·B` — because the scored period is *later*
still, and **reject any candidate that regresses on fold B even if the mean improves**. That
guard is what stops a candidate winning on stale data. *Proposed, not settled: confirm the
weights empirically during gate 2, and log whichever is used.*

**Cost fallback, now trivial.** Under budget pressure, confirm degrades to screen — i.e.
`h_select := val_primary` for that iteration, `tier` logged as `screen`, `per_fold` short.
**A logged decision, never a silent one.**

> 🔴 **Leakage hazard inside `h(s)` itself — added 27 Aug, and this one is subtle.**
> Rolling origin shifts the *training window*, so every window-derived feature must shift with
> it. If per-user history, popularity counts, or any aggregate are computed once over
> 04/08–04/21 and then reused for fold A, fold A's scoring rows (04/15–04/21) carry features
> built from **their own scoring period**. `h_select` would then look sharper than
> `val_primary` for entirely the wrong reason — and **gate 2 would pass on a bug.** Every
> fold recomputes its features from its own train window only, and §13 item 8's ordering
> assertion runs **per fold**, not once globally.

**Still open:** exact fold-A/B weights (gate 2 answers it); whether ensemble selection uses
`h_select` or `val_primary` (§13 item 17 forces `val_primary` for the submitted artefact —
decide whether the *search* over ensembles may still use `h_select`).

---

## 6. Contribution 2 — exact-threshold label recovery

Finding A reframes the task. `long_view = 1[play_time_ms ≥ min(18000, duration_ms)]` at
99.8%, and `duration_ms` is a **feature available at inference time**. So this is not binary
classification; it is **censored watch-time regression against a per-row known threshold**:
predict the play-time distribution, then `P(long_view) = P(play_time ≥ τ)`,
`τ = min(18000, duration_ms)`. **15.2%** of train rows are right-censored
(`play_time ≥ duration`, excluding `duration_ms == 0`), so the loss must be one-sided.

**Why this is beyond the organisers' list.** Item ④ is "censored watch-time regression," and
CWM (their ref [4]) does exactly that — but CWM *rebuilds its own* `long_view2` label. We
recover the **official** label exactly and exploit the fact that **τ varies across the
candidate videos within a single user**. A binary classifier must learn that τ-dependence
implicitly; a watch-time model gets it for free. That gap is the contribution, and it is
defensible in front of a panel because it is measured, not argued.

**Honest caveat:** because ④ is on the published list, this reads as a *sharpening* rather
than a discovery. Present it that way. The h(s) spine is the headline; this is the
problem-insight companion.

### Verified against the real dataset, 27 Aug

Downloaded and re-measured. **Finding A holds. Two other numbers moved.**

| Claim | Measured | Verdict |
|---|---|---|
| Label rule, all train rows | **97.81%** | ✅ plan said 97.8% |
| Label rule, `duration_ms > 0` | **99.76%** on 1,117,036 rows | ✅ plan said 99.8% |
| Label rule, valid + test | **98.25%** | ✅ holds outside train |
| Right-censored | **15.23%** train excl. `duration==0` · 17.34% incl. · 15.47% valid+test | ⚠️ plan said a flat **17.1%** — that figure is train-including-`duration==0` and does not reproduce exactly. Use 15.2% |
| `--model random` | valid **0.4827** / test **0.4757** | ✅ inside ±0.001 |
| Split sizes | train 1,141,112 · valid 124,909 · test 170,588 | ✅ |
| Duplicate `(user_id, video_id)` in test | **3.06%**, max 12 repeats | ✅ matches the kit README — `row_id` is the only valid key |

> 🔴 **`duration_ms == 0` is missing data, not zero-length video — and it is the entire
> residual error.** 24,076 train rows (2.11%). Naive reading says `τ = min(18000, 0) = 0`, so
> every such row should be a long view. **The data says otherwise: only 7.18% of them have
> `long_view == 1`.** Those 22,348 mismatches are **89% of every failure of the label rule.**
> Strip them and the rule is 99.76%; leave them in and it is 97.81%. So `duration_ms == 0`
> means *duration unknown*, and the rule must not be applied to those rows at all — impute,
> or route them to a separate head. **This was M5, and the answer is the opposite of what the
> plan assumed.**

### 6a. How a watch-time prediction becomes a ranking score

§6 already says the right thing — *predict the play-time **distribution**, then
`P(long_view) = P(play_time ≥ τ)`* — but it never says how, and that gap is where this
contribution would quietly fail. Naming the mechanism, because it is not obvious:

**Why a point estimate is wrong.** `τ = min(18000, duration_ms)` **varies per candidate
video inside a single user's list**. Ranking by predicted `E[play_time]` therefore ranks the
wrong quantity: a 60 s video predicted at 15 s (τ = 18000 → *not* a long view) outranks a 4 s
video predicted at 4 s (τ = 4000 → *certain* long view). The metric ranks by *crossing a
per-item finish line*, so the score has to be a **probability of crossing**, which needs
spread, not a mean.

**The recipe — a discrete-time bucketed head.** Cheapest correct option on CPU, no
distributional assumption:

```text
1. Bucket play_time into B log-spaced bins (the kit already ships `dur_bucket`,
   so reuse those boundaries and refine near the common durations).
2. Softmax over the B bins -> a proper discrete distribution per row.
3. score = sum of probability mass in every bin at or above bin(tau).
4. Censoring (15.2% of train rows, excluding duration==0): the observation
   is a LOWER BOUND, not a value. Loss for those rows is
       -log( sum of mass in bins >= bin(play_time) )
   not cross-entropy against a single bin. This is the one-sided loss S6 asks for.
5. duration_ms == 0 (2.11% of train) is MISSING DURATION, not a zero-length
   video -- measured 27 Aug, see S6. Only 7.18% of these rows are long views,
   so tau is undefined, NOT zero. Do not apply the rule to them: route them to
   a separate head or impute duration, and never let them define a bucket.
   They are 89% of the label rule's total error.
```

**Solo note.** Per decision #14 this is not on the human's build list. It is written here so
the *agent* can be seeded with it as a first refinement proposal and so the reviewer can see
the contribution is specified, not gestured at.

---

## 7. Compliance & the integrity firewall

PLAN.md flags the random-log overlap as the one rule that could disqualify us. Correct — but
it is narrower than the actual exposure. Three rules, all **code assertions, not
conventions**, enforced by a data-usage checker on every patch:

| Rule | Why |
|---|---|
| **1. No code path reads `long_view` for `date >= 20220429`** | **We physically possess the test labels** — they ship in the public download. "The agent never sees the hidden test set" is an honour-system constraint we must enforce ourselves. Neither original plan had this, and it is the largest exposure. **⚠️ Implementation collision, found 27 Aug: the *official* `data.py:load()` reads `r[LABEL]` for every row including test, and `submit.py --split test` is a supported code path.** So this rule cannot be an assertion over *our* code — the firewall must **wrap or shim the official loader** so test-period labels are nulled at read time. Assert on the wrapped loader, and make `preflight.py` fail if the unwrapped one is importable from agent code. |
| **2. Random log clamped to `date <= 20220428`** | 897,721 of its 1,186,059 rows are contemporaneous with the test window (finding C). |
| **3. `video_features_statistic_pure.csv` excluded by default** | Undated aggregates that may span the test period (finding D). Quantify the gain it would give, then publish the number and the decision. |

**On "no external training data":** the plan complies. Every byte trained on comes from
`KuaiRand-Pure.tar.gz`; no pretrained weights; arXiv retrieval is *reading papers*, which the
brief explicitly permits. The random log is a KuaiRand file, so the *provenance* rule permits
it outright — what restricts it is the separate "develops only on train + validation"
sentence, which is why rule 2 cuts by **date**, not by file.

**This costs us score.** Rules 2 and 3 are both "use it and rank higher." We choose the
lower, defensible number. The team must agree to that explicitly, and it is webinar Q3.

---

## 8. Chassis, phases and cost

### Chassis — the reuse question

PLAN.md measures ~11k of AOI-agent's 17,316 LOC as reusable (coupling measured, not guessed:
30/55 files mention the old domain, but only as prompt strings). Reuse-as-is: phase-2
refinement (`ablation`, `planner`, `evaluator`, `ideator`, `reflexion`, `diagnosis`,
`warm_restart`, `fusion`), phase-3 ensemble, `guards`, `retry_loop`, `code_runner`,
`checkpoint_io`, `loop_guard`, `curve_extrapolation`, `regression_guard`,
`factorial_ablation`. Rewrite ~3k: `data_split.py` → temporal, `script_template.py` → tabular,
`config.py`/`baseline_coder`/`retriever` → recsys, metric guards → GAUC/nDCG@5.

Three inherited capabilities the MLE-STAR paper lacks and the rubric rewards:
**`curve_extrapolation`** (kills doomed candidates early → wall-clock tier),
**`seek_help`** (already counts human escalations → Autonomy is literally scored on
intervention count), **`factorial_ablation`** (strictly better than the paper's
one-at-a-time).

> 🔴 **Gated on prior-code rules — webinar Q1.** Contingencies: *allowed with disclosure* →
> port proceeds, disclosed plainly in README and Devpost, not buried. *Allowed only if
> rewritten during the event* → AOI becomes a reference, we rebuild from it, ~1 day cost,
> still far ahead of cold start. *Disallowed* → minimal from-scratch chassis; **the `h(s)`
> spine and the firewall survive, the port scope does not.**
>
> **Build so the spine never depends on the port.** Ticket 07 is standalone by design.

### Four phases with reserved budget

A single undifferentiated loop can exhaust 50 iterations mid-refinement and end with **no
ensemble and no valid submission**. So reserve:

| Phase | Reserved | Purpose |
|---|---|---|
| Initialization | 3 | Baseline repro, seed the ablation table from the published dead ends (§8, *Prior knowledge*) |
| Refinement | ≤ 35 | MLE-STAR outer/inner loop over `solution.py` blocks |
| Ensemble | ≤ 8 | Agent-designed combination |
| **Submission** | **2, hard-reserved** | Final refit, schema check, write CSV — the ceiling can never eat these |

Unused refinement iterations roll forward to ensemble. **Checkpoint/resume** throughout: a
crash at hour 4 under a 6h ceiling is otherwise fatal; the ledger is append-only, so resume
= replay + restore best checkpoint, with wall-clock carried across so the reported figure
stays honest. **`preflight.py`** gates iteration 0: firewall active, schema matches, split
sizes exact, label rule ≥99.7%, `--model random` = 0.4834 ± 0.001.

### Cost — the free-tier router

**PLAN.md assumes DeepSeek. There are no paid credits.** `router.py` is built on **LiteLLM's
`Router`** over no-credit-card free tiers (Groq, Cerebras, Gemini, OpenRouter, GitHub
Models): one interface, built-in fallback/retry chains, and per-call `usage` — which is
exactly the metered input+output token total the deliverable asks for. Under a wall-clock
ceiling a rate-limited provider directly threatens convergence, so failover is load-bearing,
not decorative.

**The router is the single point of failure for 20% of the rubric.** If all providers fail
and we fall back to a deterministic prior-queue proposer, the system stops being an
autonomous agent and becomes a hardcoded loop — forfeiting exactly the Autonomy that this
track scores. The fallback is still correct as a *last* resort (a stalled run scores worse
than a degraded one), but it must be the last of several, and every minute spent in it must
be logged and reported honestly. Defences, in order:

1. 🔴 **Actual state, 27 Aug: one key, Qwen. The plan assumed 15–20.** Key pooling assumed
   five people × five providers. Solo it would be ~5. **We have one.** That is not a degraded
   defence, it is *no* defence: one rate-limited provider and the run stops, forfeiting the
   20% Autonomy score the router exists to protect. **S0 fix, ~40 minutes total, all free,
   no credit card:**

   | Provider | Where | Note |
   |---|---|---|
   | **Groq** | `console.groq.com` | Fast, generous RPM, the best single addition |
   | **Cerebras** | `cloud.cerebras.ai` | Free tier, very fast inference |
   | **Google Gemini** | `aistudio.google.com` | Free tier; we already depend on Google ADK |
   | **OpenRouter** | `openrouter.ai` | Aggregates several genuinely free models |
   | **GitHub Models** | GitHub Marketplace | Free with any GitHub account |

   Qwen stays in the ring — LiteLLM routes it fine — it just cannot be the only lane.
   **Four keys is the target; three is acceptable; one is a single point of failure on 20% of
   the rubric.** Consequences if it stays low:
   **(a)** Defence #3 (bounded context packets) is promoted to **joint-first** — with few
   quotas, tokens-per-call is the *primary* lever, not a supplement.
   **(b)** Measure real TPM/RPM before relying on any of it (M8). Pooling defends against
   *daily* caps; a per-minute ceiling below your packet size blocks every key equally.
2. **Trae** (ByteDance, 7-day free trial, named in the PDF §2.4) as an additional lane.
3. **Bounded context packets** (§8a) — the cheapest way to not hit a TPM ceiling is to send
   far fewer tokens per call. This is also directly scored.
4. Deterministic prior-queue proposer, logged as degraded operation, only after 1–3.

**Privacy is why free tiers are safe here.** Their ToS permits training on submitted prompts,
so the agent never sends a user record to an LLM — it sends a **DP + k-anonymised data card**
instead. One decision, two rubric lines.

**Scoped privacy differentiator.** Keeping only the parts that are near-free and cutting the
rest, because Innovation is scored on *what the agent targeted and why*, not on ethics
posture: **keep** the DP data card (needed anyway for ToS) and the **unlearning demo** —
within-user ranking makes per-user embeddings a no-op, so a behaviour-derived user vector is
already on the score path, and "forget user X" becomes dropping their history with no
retrain, a 30-second panel moment for nearly zero cost. **Cut** DP-SGD Pareto curves and the
membership-inference audit: both cost score and build hours for little rubric return.

---

### Prior knowledge — what the organisers already measured

The kit README publishes measured dead ends. Two are already in §3. **A third was missed and
it is the most useful of the three, because it removes a whole region of the search space:**

> **Pure user-side first-order terms contribute *exactly* zero.** Ranking happens *within* a
> user, so any term that is constant across that user's impressions cannot change the order.
> The organisers measured it: `item_pop × user_bias` scores identically to plain `item_pop`,
> to the last digit. **User-side features can only act through crossings with the item side.**

Also published as measured-and-useless: adding CWM's full 13 feature domains (0.5940 vs
0.5950 — noise, slightly worse), and raising embedding dimension (k = 8/16/32 → 0.5895 /
0.5902 / 0.5887 — flat). *"The bottleneck is not features and not capacity."*

Their **unexplored** list, in their own priority order: ① loss function (pointwise logloss vs
ranking metrics — they call this the most likely win) · ② user history sequences (DIN/SIM —
"completely blank") · ③ multi-task over the other 11 signals · ④ censored watch-time (CWM) ·
⑤ different architectures (deprioritised, since capacity is not the bottleneck) · ⑥ time
features and drift · ⑦ unbiased validation from the random-exposure log.

**This is the initialization phase's whole job:** three ablation rows that are already
*negative* and one structural constraint that is already *proven*, entered into the ledger at
iteration 0 as prior knowledge. It costs zero iterations and it is exactly the *"what the
agent identified as worth trying and why"* evidence Innovation is scored on — the agent can
show it *declined* to spend budget on capacity because the evidence was already in.

---

## 8a. Context discipline and the experiment ledger

Neither original plan said anything about how context is managed across a long run. That
was the largest genuine hole in the review, and it is cheap to close. Two artefacts.

### The context packet — what one iteration is allowed to see

Every iteration starts from a **freshly built packet**, not an accumulated transcript.
Summarise a completed iteration and start a fresh (or compacted) invocation; never replay
the session.

```text
1. Immutable objective, metric definitions, data-use rules      (constant, cached)
2. Champion: config + code hash + current scores                (small)
3. Last 2-3 experiments and their outcomes                      (verbatim)
4. Compressed summary of older successes / failures / banned ideas
5. ONLY the code block, error trace or artefact the next decision needs
6. Remaining wall-clock, iteration and token budget
```

Everything else — full code, datasets, raw logs, old conversations — lives **outside the
prompt** in versioned files plus the ledger, retrieved on demand. Record the context and
artefact IDs used for every decision so the run stays auditable.

**Why this is not just hygiene.** Token consumption is one of the two scored Feasibility
axes, and free-tier TPM ceilings make an ever-growing prompt a *convergence* risk, not
merely a cost one. This single change serves 15% of the rubric and the biggest run-killer
in §11 at the same time.

### The ledger — one append-only record per iteration

The PDF requires hypothesis, code diff, resulting metrics, and error/recovery events
(§2.4 item 5). This schema is a superset, and it is what the Evidence lane owns.

```text
run_id, parent_run_id, timestamp, phase, iteration,
hypothesis, proposal_json, code_hash, config_hash,
data_and_feature_manifest, random_seed,
runtime_s, peak_memory_mb, gpu_seconds, tokens_in, tokens_out,
h_select, val_primary, unbiased, veto, per_fold, tier,
firewall_result, checker_results, veto_reason,
accepted (bool), error_category, intervention_flag
```

- **`parent_run_id` is not optional** — it turns the ledger into an experiment *tree*, which
  is the Presentation visual (10%) and costs one column.
- **`gpu_seconds` stays in the schema even though it will read 0.00** — a column of honest
  zeroes is the evidence for the Feasibility claim in §9.
- **Champion replacement threshold: reuse the organisers' own ε = 0.002.** Do not invent a
  number. It is ≈ 2.5σ of the baseline's 5-seed std (0.0008), so it is already calibrated
  against noise, and using their constant is defensible in a way that a house rule is not.
- **Seeds.** A single seed per candidate is defensible *because* ε ≈ 2.5σ. Spend multi-seed
  budget only on the final 2–3 finalists, and only if the budget survives.
- **`intervention_flag`** is how we count Autonomy ourselves before a judge does. Pending
  webinar Q7 on what actually counts.

---

## 9. Rubric mapping

| Criterion | % | Lever |
|---|---|---|
| Technical Execution | 35% | The agent's own search + contribution 2. Expect compression — don't over-invest. |
| **Innovation** | **20%** | `h(s)` redefinition + exact-threshold reframing + the ablation module's *reasoning*. Judged on what the agent identified and why, **not implementation**. |
| **Impact / Autonomy** | **20%** | Intervention count. `seek_help`, debugger, leakage + data-usage checkers, checkpointed recovery. |
| Feasibility | 15% | **Tokens + GPU-hours** (§2 correction — the wall-clock/tiers claim was false). **CPU-only ⇒ GPU-hours ≈ 0, a free near-max on half this criterion — say so loudly.** On the token half: bounded context packets (§8a), `K = 2`, tiered `h(s)` + curve-extrapolation abort. |
| Presentation | 10% | The iteration log as demo; the **`h_select` vs `val_primary` divergence plot**; the unlearning demo. |

**The Evidence lane owns 30% (Impact + Presentation) and is the lane teams habitually
under-staff.**

---

## 10. Work plan — solo, four stages

**Not a calendar.** Stages are ordered by *dependency*, not by day: each one names what it
needs before it can start and what it unblocks. Hours are effort estimates, ~30 h total.
Work them in whatever rhythm suits — the only hard constraint is the arrow order.

```text
   S0  prerequisites  ──┐
       (no deps)        ├──►  S2  the agent  ──►  S3  run + story
   S1  the instrument ──┘
       (no deps either)

   S1 needs NO LLM and NO chassis. It is fully unblocked right now.
   S0 and S1 are independent -- do S0 in dead time while S1 compiles.
```

### S0 — prerequisites · unblocks S2 · ~1.5 h, mostly waiting

| | Task | Why it cannot wait for S2 |
|---|---|---|
| 🔴 | **Register 3+ more free LLM providers.** Confirmed state: **one key, Qwen** | Signup can gate on phone/email verification. ~40 min, free, no card. §8 has the links. Discovering a blocked signup mid-run costs the run |
| 🔴 | **Clone AOI-agent and execute it.** Owner's read: *"exists but may not run"* | S2's estimate is 7 h *if it runs*. The no-branch is a different build entirely — you need the answer before S2 starts, not during it |
| 🔴 | **Re-pull the problem statement and diff it** | Our copy is stale; it cost this plan two revisions of argument about a metric the organisers had already fixed (§2) |
| | **Webinar — five questions, not seven** (O1, O7 closed) | Priority: **O2 compute budget** → **O3 intervention counting** → O4/O5/O6 for the record |
| | **Fix T−12h on a clock** (M9) | Freeze at T−6h *plus* a ≤6 h final run ⇒ the last run starts twelve hours before the deadline |

### S1 — the instrument · no dependencies · ~10 h

**This is the stage you can start immediately.** No LLM calls, no chassis, no keys — pure
Python against a dataset that is installed and verified.

| # | Block | Hours | Note |
|---|---|---|---|
| 1 | `firewall.py` + `preflight.py` + wrapped loader | 2.5 | Gates everything downstream. `--model random` must return valid 0.4827 ± 0.001 |
| 2 | **`h(s)` harness + gate 2** | 5 | The spine. 2 folds, confirm costs **+1 train** (§5), and cached retraining is ~22 s (§3 E2) |
| 3 | Ledger + token/cost accounting | 1.5 | Cheapest rubric-per-hour in the plan. Retrofitting it after a converged run means re-running |
| 4 | `test_label_hypothesis()` + `measure_exposure_gap()` | 1 | Decision #13 — what makes findings A and B *the agent's* |

> **S1's exit gate is gate 2.** If `h_select` does not outrank `val_primary` against a
> held-out later week, stop and take the §11 fallback *before* starting S2: keep the veto and
> the tiering, drop rolling-origin, lead with contribution 2. **Never carry an unresolved
> spine into S2** — it is the one failure that invalidates work already done.

### S2 — the agent · needs S0 + S1 · ~11.5 h

| # | Block | Hours |
|---|---|---|
| 5 | Chassis from AOI-agent: phase machine, `code_runner`, `guards`, `retry_loop`, `checkpoint_io`, `loop_guard` | **7** *(raised from 5 — the repo is unverified)* |
| 6 | `router.py` + all available keys + measured TPM/RPM ceilings (M8) | 1.5 |
| 7 | Five agent prompts (§4 #11, minus live search) + static corpus of 10–15 abstracts | 2 |
| 8 | Seed proposals (censored head §6a, listwise loss, sequences) + champion = `fm` (#12) | 1 |

> 🔴 **If AOI-agent does not run, do not try to fix it.** Time-boxed at **90 minutes**: if it
> is not executing by then, abandon the port and build the minimum chassis from scratch —
> *phase machine, `code_runner` (subprocess + timeout), retry with N attempts, checkpoint as a
> JSON dump, `loop_guard` as an iteration counter.* ~5 h, and genuinely enough to run the loop.
> **What dies with the port:** `warm_restart`, `fusion`, `factorial_ablation` (fall back to
> one-at-a-time) and the ensemble phase (submit the single best checkpoint). **What survives
> untouched: the firewall, `h(s)`, the ledger, the tools — all of S1.** This is exactly why S1
> comes first and depends on nothing.

**S2 exits by starting a full convergence run.** Start it before any long break — agent runs
are the only thing that parallelises with a solo builder, so a run should always be in flight
while you are writing or asleep.

### S3 — the run and the story · needs S2 · ~7 h, mostly writing

Start the final run **first**, then write while it executes: README, `program.md`, Devpost,
the experiment tree from `parent_run_id`, the resource table (tokens + GPU-hours ≈ 0), the
§3b dataset-decision slide, the demo script. All of it generates from the ledger, which is
why the ledger is an S1 item and not an S3 one.

> ⏰ **The one real clock in this plan: the final run must START by T−12h** (≤6 h run + a
> T−6h freeze). Everything else is dependency-ordered and can flex.

### What solo changes about the score

- **Autonomy (20%) gets easier.** Fewer humans touching the run means fewer interventions to
  count. Say so — *"one operator, n interventions"* is a stronger claim than a team's.
- **Technical Execution (35%) gets harder**, which is why decision #12 (the `fm` floor) and
  decision #14 (the agent builds the model) exist.
- **Presentation (10%) is the most at-risk item**, because it is last and there is no slack
  behind it. S3's writing happens *during* the run, never after it.

---

## 11. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| 🔴 **§2 constraints are unsourced** — budget, Feasibility basis and metric were all declared resolved without a source | Every downstream number: §5 tiering arithmetic, §8 phase budget, §9 positioning | Webinar Q1/Q2. **Until answered, treat 50/6h as a planning assumption, not a fact, and label it as such in the writeup.** |
| 🟡 **Submission-selection rule** *(downgraded from 🔴 27 Aug)* — `h_select` cannot pick the submitted checkpoint | Contribution 1's scope | **PDF §2.6 already answers it:** *"the validation-best checkpoint… evaluated once on the hidden test set."* Build for that reading now; webinar Q3 is confirmation only. Decision #5 already says `h_select` governs the *search* — that framing is correct and unchanged, and §13 item 17 asserts it at write time |
| 🟡 **Prior-code reuse rules** *(downgraded from 🔴 27 Aug)* | ~11k LOC | The PDF likely already permits it — *"everything else is unrestricted"*, one hard rule about training **data**, and AOI-agent is **our own repo**. Confirm at the webinar for the record; stop planning around the disallowed branch |
| 🔴 **`h(s)` gate 2 fails** — `h_select` orders variants no better than `val_primary` | The entire innovation spine | Prototype in S1. Fallback: keep the veto and the tiering, drop rolling-origin, and lead with contribution 2 |
| 🔴 **Per-iteration budget may not close at all** | Convergence never reached | If the 50/6h cap is real: at `K=4` the screen tier alone is ~4 trains. **Set `K=2` (decision #9)**, 2 folds not 3, subsample folds, logged fallback. ⚠️ **The 40s figure is the *FM baseline*.** A censored-watch-time head, a listwise loss or DIN/SIM sequences cost multiples of that — the real arithmetic is worse than any estimate made so far. **Measure one real candidate train in S1 before trusting any budget plan.** |
| 🔴 **Router failure degrades us out of the Autonomy score** | 20% Impact/Autonomy | Pool all members' keys (§8); Trae as an extra lane; bounded packets to stay under TPM; deterministic proposer only as last resort, logged as degraded |
| 🟡 **The firewall costs measurable score** | Rank | Team agrees explicitly; quantify and publish the delta; webinar Q3 |
| 🟡 **Free-tier rate limits stall the run into the ceiling** | Convergence | LiteLLM fallback chain + deterministic proposer; test by revoking a key |
| 🟢 **RAM ceiling** *(downgraded 27 Aug — 16 GB confirmed)* | Iterations lost | On Pure the whole dataset is **36 MB** (§3b); RAM is a non-issue for the required benchmark. It only bites on sequence features: keep the per-user history array (27k × 50) indexed, never 1.14M × N, and run `h(s)` folds **sequentially, not via multiprocessing**. An induced OOM is still worth keeping as a recovery demo |
| 🔴 **Dataset not present** — findings A–F are unreproducible and `preflight.py` cannot run | *Everything.* S1 does not start | **CLOSED — downloaded and verified 27 Aug.** See §6 |
| 🟡 **50 iterations is few** | No budget to recover from a wrong prior | S1 must show listwise + watch-time axes actually move the number |
| 🔴 **Negative delta** — the score is `agent − baseline`, so converging below `fm` scores *negative*, not zero | 35% of the rubric, with an unbounded downside | **Decision #12**: iteration 0's champion is the official `fm` baseline, so validation-best ≥ baseline by construction. §13 item 21 asserts it |
| 🔴 **Gate 2 passes on a bug** — if window-derived features are computed once globally, fold A sees its own scoring period and `h_select` looks better for the wrong reason | The entire spine, *and we would not know* | Recompute features per fold from that fold's train window only. §13 item 22 is a **negative control**: deliberately globalise the features and gate 2 must then fail |
| 🟡 **`solution.py` has no defined block structure** | `factorial_ablation` has nothing to enumerate; "seed the ablation table" is meaningless | Declare an explicit block registry (features / model / loss / training loop / scoring) in the initial `solution.py`. §13 item 24 |
| 🟡 **`seek_help` raised at 03:00 and nobody answers** | Run stalls into the wall-clock ceiling — the worst Autonomy *and* Robustness outcome simultaneously | Escalations auto-deny after a fixed timeout and the agent proceeds with its own fallback, logged. A stalled run scores worse than a degraded one. §13 item 25 |
| 🟡 **End-stage arithmetic does not obviously close** | No final run | Freeze at T−6h *and* a ≤6h final run means the last run must start by **T−12h**. S2's convergence run is therefore the real dress rehearsal, not a bonus. Put the T−12h start time on the wall |
| 🔴 **Bus factor 1** *(new 27 Aug — solo build)* | No submission at all | Nothing in this plan survives the builder losing a stage. **Mitigation is scope, not heroics:** decision #15's cut list is decided *in advance* precisely so that end-stage pressure never has to make it. Commit and push after every block |
| 🔴 **No parallelism** *(new — solo)* | A failed gate costs the critical path, not one lane | Gate 2 is S1's exit gate, and the fallback is pre-decided (drop rolling-origin, keep veto + tiering, lead with contribution 2). **The purpose of front-loading it is that a solo builder cannot absorb a late surprise** |
| 🟡 **Presentation (10%) is squeezed last** *(new — solo)* | Up to 10% of the rubric, plus the Devpost gate | Write *during* S3's run, not after it. The experiment tree, the resource table and the §3b dataset-decision slide are all generated from the ledger, so they cost minutes if the ledger exists — which is why the ledger is an S1 item |
| 🔴 **Chassis port fails** *(new 27 Aug)* — AOI-agent is not on this machine and is unverified | S2, and with it the whole run | **Time-box the port at 90 minutes.** Fallback is a ~5 h minimum chassis (phase machine, `code_runner`, retry, JSON checkpoint, iteration counter). `warm_restart` / `fusion` / `factorial_ablation` / the ensemble phase die; **S1's work survives entirely.** Verify the clone in **S0** |
| 🔴 **One LLM key** *(new 27 Aug)* — one Qwen key, against a plan written for 15–20 pooled quotas | 20% Autonomy, via a stalled or degraded run | Register 3–4 more free providers in S0, ~40 min (§8). Until then the router has no failover at all and defence #4 (deterministic proposer) is one rate-limit away |
| 🟢 **Bonus datasets** *(closed 27 Aug)* | None | 27K needs 13.2 GB steady state / 32 GB to load; 1K needs a loader rewrite for zero primary score (§3b). Declined with arithmetic, and presented as a Feasibility answer rather than a gap |

**Cut order if S1 slips:** bonus datasets → privacy extras → multi-task heads →
retrieval targeting. **Never cut:** the firewall, the veto, the checkers, the run logs.

---

## 12. Out of scope

- Tracks 1, 3, 4, 5.
- **KuaiRand-1K and KuaiRand-27K — hard out, with arithmetic (§3b).** Not "if there is time".
  Skipping them does not reduce the Pure score, and the footprint table is a Feasibility slide.
- **The solo cut list (decision #15):** unlearning demo, DP-SGD, multi-seed except the final
  finalist, live web retrieval.
- **Hand-building the censored watch-time head.** It ships as a seeded proposal and a tool;
  the *agent* implements it (decision #14). §6a specifies it so the agent can be seeded well.
- **A hand-tuned non-agent model that beats the baseline.** It scores Technical Execution and
  forfeits Autonomy (20%) + Innovation (20%). **The submission is the agent.**
- Modifying `evaluate.py` or the pinned task definition in any way.

---

## 13. Verification

1. `--model random` → valid 0.4834 ± 0.001; `pop` → 0.5807; `fm` → valid 0.6016 / test 0.5946.
2. **`preflight.py`** fails fast on corrupted splits, schema change, broken label rule or
   inactive firewall — verify by mutating each in a fixture.
3. **Firewall rule 1:** any read of `long_view` at `date >= 20220429` raises; a deliberately
   cheating patch is rejected by the data-usage checker.
4. **Firewall rules 2–3:** patches reading random rows `> 20220428`, or opening
   `video_features_statistic_pure.csv`, are rejected.
5. **Label rule:** `long_view == 1[play_time ≥ min(18000, duration)]` on ≥99.7% of train rows
   with `duration_ms > 0`.
6. **`h(s)` gate 2:** `h_select` ranks planted variants more faithfully than `val_primary`
   against a held-out later week. Go/no-go for the spine.
7. **Veto:** fires on a popularity-exploiting variant, silent on an honest improvement.
8. Leakage checker: every history feature strictly precedes its row's timestamp.
9. `submit.py --check --split test` passes; `--score --split valid` reproduces our table.
10. Budget: hard stop at 50 iterations and 6h; the 2 reserved submission iterations survive an
    artificially exhausted refinement phase.
11. **Resume:** SIGKILL mid-refinement, then `--resume` — ledger replays, best checkpoint
    restores, phase and iteration continue, carried-over wall-clock is correct.
12. Repair paths: a fixture forcing syntax error, timeout and OOM — all three fire, run continues.
13. Router failover: revoke provider #1; LiteLLM falls through. With all keys revoked, the
    deterministic proposer keeps the loop alive.
14. Ablation sanity: reproduces the organisers' published "no gain" feature result within noise.
15. Unlearning: forget one user; only that user's scores change, no retraining.
16. Convergence: ≥3 consecutive outer iterations with Δ ≤ 0.002; submitted checkpoint is the
    validation-best at that point.
17. **Submission-selection assertion.** At write time, assert the submitted checkpoint is the
    **`val_primary`-best**, not the `h_select`-best, and log both ranks. The PDF §2.6 says
    *"the validation-best checkpoint"*; §2.2 says *"the submission the agent designates as
    final"*. Until webinar Q3 resolves the contradiction, comply with the stricter reading.
    This also applies to ensemble selection, which currently uses `h_select` (§5).
18. **Official-loader shim.** `data.py:load()` reads `long_view` for test rows. Verify the
    firewall's wrapped loader returns nulls there, and that `preflight.py` fails if the
    unwrapped loader is importable from agent code.
19. **Context packet bound.** Assert the assembled packet is under a fixed token ceiling
    before every call; log `tokens_in`/`tokens_out` per call and per iteration.
20. **Real candidate cost.** Measure wall-clock and peak RSS for one *actual* improved
    candidate (censored watch-time head), not the 40 s FM baseline, before committing to any
    per-iteration budget.
21. **Negative-delta floor.** Iteration 0's champion is the unmodified `fm` baseline and is
    logged as `run_id = 0`. At submission, assert `val_primary(submitted) ≥ val_primary(fm)`.
    Failing that assertion means we submit the baseline and say so.
22. **Per-fold feature recomputation — a negative control.** Verify that window-derived
    features are rebuilt from each fold's own train window. Then deliberately break it (compute
    them once globally) and confirm **gate 2 fails**. A gate that cannot fail is not a gate.
23. **Discovery, not disclosure.** `A_ablation` reaches finding A through
    `test_label_hypothesis()`, and the ledger shows the hypothesis *before* the agreement rate.
    Assert the exact label rule never appears in any prompt (grep the packet builder).
24. **Block registry.** `solution.py` declares its ablation blocks explicitly;
    `factorial_ablation` enumerates exactly those and no others; the ablation table has one row
    per declared block.
25. **Escalation timeout.** An unanswered `seek_help` auto-denies after the configured timeout,
    the agent proceeds with its logged fallback, and the run does not stall.

---

## 14. Open questions register

Every unresolved question, with an owner and a date. Status: `open` · `asking` · `closed`.
**Solo build — "owner" is you unless it says otherwise; the column tracks *which stage* (§10).**

### ORG — only the organisers can answer (webinar 28 Aug, 14:00–14:45 SGT)

| # | Question | Priority | What breaks without it | Status |
|---|---|---|---|---|
| O1 | ~~Metric contradiction~~ | — | **CLOSED 27 Aug.** The updated organiser dataset table pins `long_view`, within-user impression ranking, `GAUC / nDCG@5`, `primary = mean`. Our PDF copy was stale | `closed` |
| O2 | **Compute budget** — Limits still says "TBD". Wall-clock? GPU-hours? Token cap? Iteration cap? | **1st** | §5 tiering arithmetic, §8 phase budget, the Day-3 T−12h clock | `open` |
| O3 | **Intervention counting** — who counts, and does a `seek_help` the agent raised itself count against us? | **2nd** | 20% of the rubric, and the escalation-timeout design (§13.25) | `open` |
| O4 | Iteration unit for ε / N — outer step or inner candidate? | 3rd | Decision #6. Defensible either way | `open` |
| O5 | Random-exposure log legality for the veto | 4th | The veto, not the spine | `open` |
| O6 | Pre-existing code (AOI-agent, our own repo) | 5th | Nothing — for the record only | `open` |
| O7 | ~~Submission selection~~ | — | **CLOSED.** PDF §2.6: *"the validation-best checkpoint"* | `closed` |

### TEAM — decided 27 Aug

| # | Question | Resolution | Status |
|---|---|---|---|
| T1 | Where did the old §2 "resolutions" come from? | **Partly answered.** The organisers had updated the dataset table; our copy was stale. The old §2 was right about the metric and never cited it. **Standing action: re-pull and diff the statement in S0** | `closed` |
| T2 | Team size and hardware | **Solo. One M4 / 16 GB. Three days.** §10 rewritten as a sequence; decisions #14 and #15 added | `closed` |
| T3 | Is `h(s)` on the critical path? | **Yes — S1, block 2, and it is S1's exit gate.** Solo has no slack for a late surprise, and gate 2 gates 20% of the rubric. Fallback pre-decided | `closed` |
| T4 | Does ensemble *search* use `h_select` or `val_primary`? | **`h_select` for the search, `val_primary` for the artefact** — consistent with decision #5 and asserted by §13.17 | `closed` |
| T5 | What if the agent's best is worse than `fm`? | **Structurally impossible.** Decision #12 seeds the champion with `fm` | `closed` |
| T6 | Decision #13 — findings as tools, not facts? | **Accepted 27 Aug.** ~2 h. §13.23 asserts the label rule never appears in a prompt | `closed` |
| T7 | Bonus datasets on 16 GB? | **No — §3b.** Presented as a Feasibility decision, not a cut | `closed` |

### TECH — answered by measurement, not discussion

| # | Question | Stage | Blocks | Status |
|---|---|---|---|---|
| M1 | ~~Download KuaiRand-Pure and verify findings A–F~~ | — | **CLOSED 27 Aug.** Downloaded to `kuairand-starter-kit/KuaiRand-Pure/`. Label rule, split sizes, random baseline and duplicate rate all reproduce; censoring rate and `duration_ms == 0` corrected — see §6 | `closed` |
| M2 | Cost of one real candidate train (censored head) | **S1** | Every budget number in this file. §13.20. **Baseline anchor now measured: 33.3 s / 661 MB, ~22 s cached-retrain** (§3 E2). Still need a *real candidate* multiple | `open` |
| M10 | **Does AOI-agent still run?** Owner: *"exists but may not."* Clone and execute it | **S0** | S2. Estimate raised 5 h → 7 h; 90-min time-box and a from-scratch fallback are now written into §10 | `open` |
| M11 | **Register 3+ more free LLM providers.** Confirmed state: **one key, Qwen** | **S0** | §8's router defence, and 20% of the rubric. ~40 min, free, no card | `open` |
| M3 | **Gate 2** — does `h_select` outrank `val_primary` against a held-out later week? | **S1** | The spine. **S1's exit gate** | `open` |
| M4 | Fold A/B weights — 0.35 / 0.65 is proposed, not derived | **S1** | `h_select` definition | `open` |
| M5 | ~~`duration_ms == 0` ⇒ τ = 0 ⇒ `P = 1`?~~ | — | **CLOSED — and the answer was NO.** Only 7.18% of those rows are long views. `duration_ms == 0` is *missing duration*; τ is undefined, not zero. These 24,076 rows are **89% of the label rule's total error**. §6 | `closed` |
| M6 | ~~How does a watch-time prediction become a ranking score?~~ | — | **CLOSED — §6a.** Discrete-time bucketed head, mass above `bin(τ)`, one-sided loss for the 17.1% censored rows. §6 already said "distribution"; §6a says *which* | `closed` |
| M7 | Block registry — what are `solution.py`'s ablation blocks? | **S2** | `factorial_ablation` has nothing to enumerate | `open` |
| M8 | Measured free-tier TPM/RPM ceilings per provider | **S2** | §8's router defence is untested arithmetic until then | `open` |
| M9 | **What clock time is T−12h?** | **S0** | S3's start time. Write it in the header | `open` |

---

## Appendix — MLE-STAR reference

arXiv 2506.15692v3 · Google Cloud + KAIST · NeurIPS 2025 · **63.6%** medal rate on MLE-bench
Lite vs AIDE's 25.8%. Agents: `A_retriever`, `A_init`, `A_merger`, `A_abl`, `A_summarize`,
`A_extractor`, `A_coder`, `A_planner`, `A_ens_planner`, `A_ensembler`, `A_debugger`,
`A_leakage`, `A_data`, `A_test`. Outer: ablation identifies the highest-impact block `c_t`;
inner: K plans, `s_t^k = s_t.replace(c_t, c_t^k)`, `k* = argmax_k h(s_t^k)`.

Paper config: 4 retrieved models, 4 outer, 4 inner, 5 ensemble rounds, 2 parallel solutions →
**14.1 h/solution** on 96 vCPU / 360 GB / 8× V100. **We get one laptop and — if the assumed
cap holds — 6h with a 50-iteration ceiling**, which is why the seeded prior, the tiering and
`curve_extrapolation` are not optimisations but preconditions. Even if the real budget turns
out to be looser, the ratio to the paper's configuration is large enough that none of these
become optional.

---

## Review adjudication (27 Aug 2026)

Two independent AI reviews were run against this plan — one (Codex) inline, one (Gemini Pro
via Antigravity) as a blind second read — then both were checked against the actual source
documents. **Accepted items have been folded into the body above; this section is the audit
trail of what was accepted, what was rejected, and why.**

### Accepted and applied

| # | Point | Where it landed |
|---|---|---|
| 1 | **Bound the context explicitly** — the single best point in either review, and the plan's largest genuine hole | New §8a; decision #10 |
| 2 | **Richer ledger schema** with `parent_run_id`, cost columns and error categories | New §8a |
| 3 | **State the boundary rule** — deterministic code owns evaluation, the LLM never grades its own result. We already did this; we never *said* it | Decision #2c |
| 4 | **Keep Google ADK** — and for a stronger reason than the reviewer gave (see below) | Decision #2a |
| 5 | **Firewall must wrap the official loader**, not just assert over our code | §7 rule 1; verification #18 |
| 6 | **Pin `K` explicitly**; pool free-tier keys; router is an Autonomy SPOF | Decisions #8, #9; §8 |
| 7 | **Drop the "not on the organisers' list" claim** — it was false and §6 already contradicted it | §3 |

### Rejected, with reasons

- **"Adopt ADK behind a 90-minute gate."** Right conclusion, wrong framing — and both
  reviewers missed the decisive fact: **AOI-agent is already built on ADK + LiteLLM**
  (`PLAN.md` §5). The question was never "should we take on this dependency"; it was "should
  we rewrite working code to remove one". No.
- **"Start with one LLM decision-maker, not a multi-agent team."** False opposition.
  MLE-STAR's roles are sequential prompts under a deterministic controller — that already
  *is* the recommended shape, and the specialisation is the paper's measured edge. We took
  the boundary rule, not the agent count.
- **"Define the MVP loop before implementing `h(s)`."** Right content, wrong shape. §10
  already mandates a 2-iteration smoke run as S1's gate, and the reviewer serialises a
  team that has five parallel lanes. Lanes A+D build the loop; lane B runs `h(s)` gate 2
  concurrently.
- **"Obtain a written answer on prior-code reuse; check AOI-agent's licence."** The licence
  point is simply wrong — it is our own repo — and the PDF likely already permits reuse.
  Risk downgraded from 🔴 to 🟡 (§11).
- **"Demote `h(s)` to 'add next'."** Innovation is 20% and explicitly judged on *what the
  agent identified and why, not implementation*, while Technical Execution (35%) will
  compress (§3). Trading the former for polish on the latter is a bad trade.
- **"Multiple fixed seeds for finalists."** Accepted only for the final 2–3. ε ≈ 2.5σ makes
  a single seed defensible per candidate (§8a).
- **"Get five separate dev environments; the team shares one laptop."** Over-read — no
  document says the team shares a machine. It did surface a real problem though: the
  hardware spec contradicts itself across our own documents (see header).

### What neither review caught

**§2 was four unsourced assertions.** Neither reviewer questioned the constraint envelope.
The second review's headline finding — "the compute budget does not close" — is arithmetic
built on 50 iterations / 6 h, a number that appears in **no document in this repo**. Its
strongest claim rests on this plan's least-verified one. See §2, now rewritten against
source. **This is the item that decides whether the plan is ready, and it is the one thing
to settle at tomorrow's webinar.**
