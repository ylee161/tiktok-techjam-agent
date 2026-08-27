# Spec: Track 2 — Autonomous ML Research Agent (KuaiRand-Pure)

Status: ready-for-agent

Source: `AURA-TechJam2026-Plan (2).md` (finalized), `.scratch/track2-mle-star/map.md`
(wayfinder map, decisions closed 27 Aug), `kuairand-starter-kit/` (authoritative over the
PDF problem statement wherever they disagree).

## Seams

Two seams, agreed with the operator before writing this spec:

1. **`evaluate_candidate()` — the `h(s)` harness boundary.** A candidate script or its
   predictions in; `{h_A, h_B, h_select, val_primary, veto, gate_pass}` out. Pure
   functions, no LLM, no chassis — fully testable in S1, before any agent code exists.
   This is what S1's exit gate (gate 2) checks.
2. **`run_iteration()` — one outer-loop step.** A parent run + a hypothesis in; a new
   `run_id`, its ledger row, `h_select`/`val_primary`, and a champion-update flag out.
   This is where the chassis, the five agent prompts, and `code_runner` compose in S2.

Deliberately not one seam: S1 has no dependency on S2 (§10's dependency graph), so
collapsing to `run_iteration()` alone would make the harness untestable until the chassis
exists — contradicting the plan's own S1-before-S2 ordering.

## Problem Statement

The organisers score Track 2 on a **delta against their own FM baseline** on a hidden test
window the build never sees, using within-user impression ranking (`GAUC`/`nDCG@5`) over a
`long_view` label — not the click label or the retrieval framing the PDF prose implies.
65% of the rubric (Innovation, Autonomy, Feasibility, Presentation) grades the *agent*, not
the model score, yet the technical spine still has to survive contact with a genuinely
different held-out week. All of this has to happen solo, on one M4/16 GB with no CUDA, on
free-tier LLM inference behind a single confirmed API key, in roughly 30 hours of effort —
and a spine that overfits the validation week, an agent that is handed conclusions instead
of capabilities, or a run that stalls on a rate limit all lose real rubric points, not just
elegance.

## Solution

Redefine `h(s)` — the score function every MLE-STAR phase already consumes — as a
rolling-origin temporal aggregate with an unbiased-exposure veto, so the search rewards
temporal robustness instead of validation-week fit, and gate it (S1) before any agent code
is built. Port the chassis from AOI-agent (already on Google ADK + LiteLLM) rather than
building or forking a new one. Seed iteration 0's champion with the unmodified `fm`
baseline so the scored delta can never go negative. Ship the two human-found label-recovery
insights (findings A/B) as callable deterministic tools, not as facts in a prompt, so the
agent still has to discover and argue the conclusions that Innovation is scored on. Build
the instrument (firewall, harness, ledger, tools, chassis) as the human's work; let the
agent build the model, including the censored-watch-time head, from a seeded proposal.

## User Stories

1. As the operator, I want a data-integrity firewall that runs before any training code
   executes, so that a leakage bug can never silently pass gate 2 or reach the submission.
2. As the operator, I want `preflight.py` to assert the official random-baseline score
   (0.4827 ± 0.001) before any other work proceeds, so a broken harness is caught in
   minutes, not after hours of wasted iterations.
3. As the operator, I want the `h(s)` harness to compute two rolling-origin folds
   (A: train 4/8–4/14 → score 4/15–4/21; B: train 4/8–4/21 → score 4/22–4/28) combined as
   `h_select = 0.35·A + 0.65·B` plus a regression guard, so the search signal rewards
   temporal robustness rather than fitting the validation week.
4. As the operator, I want gate 2 to confirm `h_select` outranks `val_primary` against a
   held-out later week before S2 starts, so an unresolved spine is never carried into
   agent-building work.
5. As the operator, I want a documented automatic fallback (keep the veto and tiering,
   drop rolling-origin, lead with Contribution 2) if gate 2 fails, so a null result at the
   S1/S2 boundary doesn't stall the build.
6. As the agent (`A_ablation`), I want an ablation table annotated with both `h_select` and
   `val_primary` per block, so I can argue which block to target next — the artefact
   Innovation is scored on.
7. As the agent (`A_coder`), I want a fixed inner-loop width `K=2` read from `config.py`,
   so per-iteration cost is bounded, with the budget manager allowed to lower it under
   pressure as a logged decision.
8. As the agent, I want two deterministic tools, `test_label_hypothesis(expr)` and
   `measure_exposure_gap()`, so I can independently discover and verify findings A and B
   rather than being handed them as facts — preserving "capabilities and corpus, never
   conclusions."
9. As the agent, I want iteration 0's champion pre-seeded with the unmodified `fm`
   baseline (`run_id = 0`, `parent_run_id = null`), so every accepted candidate is measured
   as a delta against a real floor and a negative overall score is structurally impossible.
10. As the agent, I want a seeded proposal describing a discrete-time bucketed head over
    censored watch-time (mass above `bin(τ)`, one-sided loss on the 17.1% censored rows),
    so I can implement Contribution 2 as one of my own candidates rather than have it
    hand-built.
11. As the agent, I want every candidate's predicted watch-time distribution convertible
    to a ranking score via probability mass above `bin(τ)`, so within-user
    `GAUC`/`nDCG@5` can be computed directly from a censored regression head.
12. As the operator, I want each outer-loop iteration logged as one row (hypothesis, diff,
    `h_A`, `h_B`, `h_select`, `val_primary`, tokens, wall-clock) with inner candidates as
    sub-rows, so the required log schema, cost accounting, and the demo's divergence plot
    all fall out of one artefact instead of being reconstructed afterward.
13. As the operator, I want convergence declared honestly when `|Δh_select| < 0.002` over
    `N=3` consecutive outer iterations, so an early honest stop reads as a Feasibility
    strength, not a stall.
14. As the operator, I want the LLM router to hold every registered free-tier key (Qwen
    confirmed; Groq/Cerebras/Gemini/OpenRouter/GitHub Models/Trae to be registered in S0)
    with automatic fallback on rate-limit, so one provider's TPM/RPM ceiling never stalls
    an overnight run.
15. As the operator, I want AOI-agent cloned and executed under a 90-minute time-box
    (S0/S2), so a non-running port is discovered before it costs S2's whole budget rather
    than during it.
16. As the operator, I want a from-scratch minimal chassis (phase machine, `code_runner`
    with subprocess+timeout, retry loop, JSON checkpoint, iteration-counter loop guard)
    ready as the fallback if AOI-agent fails its time-box, so S2 can still ship in ~5h,
    losing only the ensemble phase, `warm_restart`, `fusion`, and `factorial_ablation`.
17. As the operator, I want checkpoint/resume wired from S1 onward, so a crash at hour 4
    of a solo unattended run doesn't lose the whole session.
18. As the judge, I want the resource table to report tokens spent and GPU-hours (≈0,
    CPU-only), so Feasibility is graded on an honest accounting, not an omission.
19. As the judge, I want the dataset scope (KuaiRand-Pure only, both bonus datasets
    declined) presented as a Feasibility decision backed by measured memory arithmetic
    (13.2 GB steady / 32 GB load for 27K; 1K needs a rewritten loader for zero
    primary-score benefit), so declining the bonus sets reads as engineering judgment, not
    a shortfall.
20. As the operator, I want a static local corpus of 10–15 pasted recsys abstracts
    available to `A_retriever`, so Innovation's "draws on published methods" bullet is
    satisfiable without the live web access that is out of scope.
21. As the operator, I want a DP + k-anonymised data card generated for anything a
    free-tier LLM could see, so no user record is ever sent to a provider whose ToS
    permits training on prompts.
22. As the operator, I want the `h(s)` harness to recompute window features per fold
    rather than read a globally precomputed feature table, so a leakage bug cannot let
    gate 2 pass by accident.
23. As the operator, I want the final full-convergence run to start no later than **T−12h**
    before the deadline (≤6h run + T−6h freeze), so a submittable artefact exists even if
    the run has to be aborted.
24. As the operator, I want the final selection step to use `h_select` for search and the
    official `val_primary`-best checkpoint for the submitted artefact, so the two-scores
    rule holds even at the very last step.
25. As the judge, I want the writeup (README, `program.md`, Devpost, demo script)
    generated from the ledger rather than written from memory afterward, so every claimed
    number in the story is traceable to a logged run.

## Implementation Decisions

- **Compute lane.** CPU/MPS on one M4/16 GB. Both bonus datasets (KuaiRand-1K, 27K) are
  hard out of scope on measured memory (§4 #1, §3b). GPU-hours are scored *against* the
  build at 15% Feasibility weight — CPU-only reports ≈0 and that should be stated
  prominently, not apologized for.
- **Architecture.** MLE-STAR chassis (ablation → target highest-impact block →
  best-of-K refine) ported from `github.com/ylee161/AOI-agent`, which already runs on
  Google ADK + LiteLLM — not rebuilt from scratch, not adopted as a faithful port with no
  deltas. Deterministic code owns all evaluation; the LLM never grades its own result
  (§4 #2, #2a–#2c).
- **Agent roster: exactly 6 LLM-calling roles.** `A_retriever` (phase 0 only), `A_init`,
  `A_ablation`, `A_coder`, `A_debugger`, `A_ens_planner`; optional 7th `A_summarize` for
  context compaction. Everything else — leakage checks, data loading, testing, planning,
  merging, the ablation *measurement* itself — is deterministic code, not an agent role
  (§4 #11). Call budget ≈200–280 calls total across a full run.
- **`h(s)` definition.** Two in-train-window folds: fold A trains 4/8–4/14, scores
  4/15–4/21; fold B trains 4/8–4/21, scores 4/22–4/28. `h_select = 0.35·A + 0.65·B` plus a
  regression guard. The random-exposure log (`log_random_4_22_to_5_08_pure.csv`, clamped
  to ≤ 20220428) is a disagreement/veto guard, not the primary signal — it fixes exposure
  bias, but the hidden test set is drawn from the same biased log-standard distribution, so
  an unbiased `h(s)` would correct a bias the scorer doesn't correct for (§5, §00-constraints).
- **Two scores tracked separately.** `h(s)` governs the search; the official
  `val_primary` (validation-best checkpoint, per PDF §2.6) governs the submitted artefact.
  Both logged every iteration (§4 #5).
- **Iteration unit.** One outer-loop step = one iteration; inner candidates (`K=2`) are
  sub-rows, not iterations. Convergence: honest stop at `|Δh_select| < 0.002` over `N=3`
  (§4 #6, #9).
- **Label recovery.** `long_view = 1[play_time_ms ≥ min(18000, duration_ms)]`. Exception:
  `duration_ms == 0` does **not** imply τ=0/P=1 — only 7.18% of those rows are long views;
  duration is *missing*, not zero, and these 24,076 rows are 89% of the label rule's total
  error (§6, closed M5). The mechanism that fixes this is a discrete-time bucketed head
  over censored watch-time: predict a distribution over duration buckets, convert to a
  ranking score as probability mass above `bin(τ)`, and use a one-sided loss for the 17.1%
  censored rows (§6a, closed M6).
- **Findings as tools, not facts.** `test_label_hypothesis(expr) -> agreement_rate` and
  `measure_exposure_gap() -> float` are shipped as callable deterministic tools the agent
  invokes and reasons over — the label rule and the exposure-bias finding are never pasted
  into a prompt as a given fact (§4 #13).
- **Champion floor.** Iteration 0's champion is the unmodified `fm` baseline,
  `run_id = 0`, `parent_run_id = null`. The competition score is a delta against this
  baseline; any accepted candidate must beat `fm + ε` on `val_primary` (§4 #12, §3a).
- **LLM engine.** Free-tier only via LiteLLM Router. Confirmed: one Qwen key. S0 task:
  register 3+ more providers (Groq, Cerebras, Gemini, OpenRouter, GitHub Models, Trae)
  before S2 needs them (§4 #8, §10 S0).
- **Context discipline.** Every iteration starts from a bounded context packet, not an
  accumulated transcript — token count is a scored Feasibility axis and free-tier TPM
  ceilings make unbounded prompts a convergence risk (§4 #10, §8a).
- **AOI-agent port with a hard time-box.** Clone and execute in S0; if it is not running
  within 90 minutes in S2, abandon the port and build the minimal chassis from scratch
  (phase machine, `code_runner`, retry loop, JSON checkpoint, iteration-counter loop
  guard) — ~5h, sufficient to run the loop. What is lost with the fallback:
  `warm_restart`, `fusion`, `factorial_ablation` (falls back to one-at-a-time), the
  ensemble phase (submit the single best checkpoint). What survives untouched: the
  firewall, `h(s)`, the ledger, the tools — all of S1 (§10 S2).
- **Compliance.** No user record is ever sent to a free-tier LLM (their ToS permits
  training on prompts) — only a DP + k-anonymised data card (§7).
- **Solo operating model.** One person, ~30h staged by dependency (S0 prerequisites, S1
  the instrument, S2 the agent, S3 run + story), not by calendar day. S0 and S1 have no
  dependencies and run in parallel; S2 needs both; S3 needs S2 (§10). Pre-decided cut list
  for the solo build: both bonus datasets, the unlearning demo, DP-SGD, multi-seed except
  the final finalist, live web retrieval (§4 #15).
- **The one hard clock.** The final convergence run must start by **T−12h** before the
  submission deadline (≤6h run budget + a T−6h freeze). This is still open — M9 in the
  plan's open-questions register — pending the operator fixing the actual deadline
  clock-time.

## Testing Decisions

- **Seam 1 (`evaluate_candidate`) tests run with zero LLM calls and zero network access.**
  Fixtures are derived once from the installed `KuaiRand-Pure` CSVs (a frozen parquet/pickle
  snapshot), not read live, so these tests are fast and deterministic. Cover: the random
  baseline reproduces 0.4827 ± 0.001; fold A/B compute independently; `h_select` weighting
  arithmetic; the veto fires on a synthetic candidate that only wins by exploiting exposure
  bias; gate 2's pass/fail boundary condition.
- **Negative control is a required test, not optional.** Per §13.22: intentionally wire a
  globally-precomputed (leaked) feature into a candidate and assert the harness's per-fold
  recomputation rejects it — i.e., confirm gate 2 cannot be passed by a leakage bug. This
  guards the one failure mode that would invalidate all of S1's other tests.
- **`test_label_hypothesis` / `measure_exposure_gap` are tested against fixture data with
  known answers** (0.998 agreement for the label rule; the measured exposure-gap float),
  independent of whether the agent ever calls them — this verifies the tool, not the
  agent's use of it.
- **Seam 2 (`run_iteration`) tests use a stubbed/fixture LLM response**, not a live API
  call — a deterministic canned diff standing in for each of the 5–6 prompt roles — so the
  outer loop, champion update, and ledger row are verified without spending a real API
  budget or depending on provider uptime.
- **Prior art / baseline anchor.** The organisers' own reference `evaluate.py` and
  `data.py` are the ground truth for split boundaries and metric computation — never
  modify `evaluate.py`; any test that disagrees with it is a test bug, not a spec bug.
- **What is explicitly not covered by automated tests:** the agent's actual hypothesis
  quality (Innovation is judged by a human/rubric, not asserted in code), and the
  AOI-agent port itself beyond "does it execute" (S0/S2's 90-minute time-box is a manual
  go/no-go, not a test suite).

## Out of Scope

- KuaiRand-1K and KuaiRand-27K (both bonus datasets) — declined on measured memory
  arithmetic against 16 GB, not deferred pending compute access (§3b, §4 #1).
- The unlearning demo, DP-SGD training, multi-seed runs except the final finalist, and
  live web retrieval — cut in advance for the solo build (§4 #15).
- Modifying `evaluate.py` or the pinned task/metric definitions in any way.
- A hand-tuned non-agent model that beats the baseline without agent involvement — it
  would forfeit Innovation (20%) and Autonomy (20%).
- The four-person "port scope and team split" question — moot under the solo operating
  model; superseded, see `.scratch/track2-mle-star/issues/05-port-plan-team-split.md`.
- Tracks 1, 3, 4, 5.

## Further Notes

- This spec collapses the wayfinder map at `.scratch/track2-mle-star/map.md`. Tickets
  `00` and `05` are closed/superseded; tickets `01`–`04`, `06`–`09` remain open and are
  expected to resolve by measurement during S0–S2 (per the plan's own "TECH — answered by
  measurement, not discussion" register), not by further grilling.
- The scoring rule is a **delta against the organisers' FM baseline** on the hidden test,
  `score_dataset = mean over m of (score_agent(m) − score_baseline(m))` — this is why the
  `fm`-seeded champion floor (a design decision, not an optimization) makes a negative
  score structurally impossible, and it is the strongest argument for the whole `h(s)`
  approach that the plan contains.
- Two things remain genuinely blocked on external input, not on more synthesis: **M9**,
  the deadline clock-time that fixes T−12h, and the **ORG register (O2–O6)** in the plan's
  §14, which waits on the 28 Aug webinar. Neither should be treated as a spec gap — they
  are inputs the spec is written to receive, not decisions the spec should have made.
- Standing bias: the oracle ceiling on primary is 0.8645, not 1.0, and the FM baseline
  already captures 30.7% of the achievable range. Score bands across all teams will
  compress; the 65% of the rubric that is not Technical Execution decides the outcome.
