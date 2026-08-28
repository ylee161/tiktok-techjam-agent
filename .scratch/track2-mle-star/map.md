# Map: Track 2 — Autonomous ML Research Agent (KuaiRand-Pure)

## Destination

A **locked build plan** for the TikTok TechJam 2026 Track 2 submission: architecture,
`h(s)` definition, AOI-agent port scope, and rules/metrics verified with the organizers —
such that the build can start with no design decisions left open.

The build itself is the handoff, not part of this map.

## Notes

- **Domain**: LLM agent orchestration + recommender-system ranking (within-user impression
  ranking, `GAUC` / `nDCG@5`).
- **Skills to consult**: `/grilling`, `/domain-modeling` for decision tickets; `/research`
  subagents for AFK research tickets.
- **Team**: **solo, one M4 / 16 GB, ~30 h of effort staged by dependency, not calendar
  days** (§10 of `AURA-TechJam2026-Plan (2).md`). Revised from an earlier 4-person/3-day
  framing — team size and schedule shape both changed after the plan was finalized.
- **Hard lane rule**: CPU is the required-benchmark lane (KuaiRand-Pure). Both bonus
  benchmarks (KuaiRand-1K, KuaiRand-27K) are **decided out of scope**, not merely
  deprioritized — see Decisions so far. Do not build two designs.
- **Authoritative sources**: `kuairand-starter-kit/evaluate.py` and `data.py` override the
  PDF prose wherever they disagree. `evaluate.py` must not be modified.
- **Standing bias**: score bands will compress (oracle primary ceiling is 0.8645; FM already
  took 30.7% of the range). Optimise the 65% that is not Technical Execution.
- **Scoring is a delta, not an absolute** — `delta(m) = score_agent(m) − score_baseline(m)`,
  meaning the FM baseline is the floor to beat, not a benchmark to reference. Seeding the
  champion with `fm` (Decision #12) makes `delta < 0` structurally impossible.

## Decisions so far

- [Constraint envelope](issues/00-constraints.md) — **solo build, one M4/16 GB, effort
  staged by dependency** (revised from 4-person/3-day); CPU = required lane, GPU = bonus
  lane, both bonus datasets now hard out of scope on memory arithmetic (13.2 GB steady /
  32 GB load for 27K; 1K needs a loader rewrite for zero primary-score benefit) —
  `AURA-TechJam2026-Plan (2).md` §3b, §4 #1.
- [Architecture position](issues/00-constraints.md) — MLE-STAR chassis reimplemented/ported
  on Google ADK + LiteLLM, all originality in the deltas; not a faithful port, not a
  from-scratch architecture. The ADK-rejection idea from an earlier review is withdrawn —
  AOI-agent is already built on ADK, so rejecting it means rewriting working code (§4 #2a).
- [Agent topology](issues/00-constraints.md) — keep MLE-STAR's specialised prompt roles,
  do not flatten to one agent; the boundary rule adopted from review is *deterministic code
  owns evaluation, the LLM never grades its own result* (§4 #2b, #2c).
- **Agent roster fixed at 6 LLM-calling roles** — `A_retriever`, `A_init`, `A_ablation`,
  `A_coder`, `A_debugger`, `A_ens_planner` (+ optional `A_summarize`). Everything else
  (leakage checks, data loading, testing, planning, merging) is demoted to deterministic
  code. Call budget ≈ 200–280 calls total, comfortably inside one Qwen key plus whatever
  S0 registers (§4 #11).
- [Innovation spine](issues/00-constraints.md) — redefine `h(s)`, the score function every
  MLE-STAR module consumes, rather than changing what the agent searches (§4 #3).
- [h(s) definition](issues/00-constraints.md) — rolling-origin temporal aggregate over two
  in-train-window folds (fold A: train 4/8–4/14 → score 4/15–4/21; fold B: train 4/8–4/21
  → score 4/22–4/28), `h_select = 0.35·A + 0.65·B` plus a regression guard, with the
  random-exposure log (clamped ≤ 20220428) as a disagreement/veto guard. `h(s)` governs the
  search; validation primary governs the submission; both logged every iteration (§4 #4,
  #5; §5).
- [Iteration unit](issues/00-constraints.md) — one iteration = one outer-loop step
  (ablation → targeted block → best-of-K, K=2). Inner candidates log as sub-rows. Converge
  honestly when ε=0.002 / N=3 fires (§4 #6, #9).
- [Autonomy line](issues/00-constraints.md) — capabilities and corpus, never conclusions.
  Findings A/B (label rule, exposure gap) ship as callable tools
  (`test_label_hypothesis()`, `measure_exposure_gap()`), not as facts pasted into a prompt
  — the agent still has to discover and argue the conclusion (§4 #13).
- **Champion floor** — iteration 0's champion is the unmodified `fm` baseline, `run_id = 0`,
  `parent_run_id = null`. Combined with the delta scoring rule, this makes a negative
  score structurally impossible (§4 #12).
- **Label recovery mechanism found** — `duration_ms == 0` does **not** mean τ=0/P=1 (only
  7.18% of those rows are long views; duration is missing, not zero). The actual
  mechanism is a discrete-time bucketed head over censored watch-time, one-sided loss on
  the 17.1% censored rows (§6, §6a — closed M5/M6).
- **Solo operating model** — the human builds the *instrument* (firewall, `h(s)`, ledger,
  tools, chassis); the agent builds the *model*, including the censored head, from a
  seeded proposal (§4 #14).
- **Work staged S0→S1→S2→S3 by dependency, not days** — S0 (prerequisites) and S1 (the
  instrument) have no dependencies and run in parallel; S2 (the agent) needs both; S3 (run
  + story) needs S2. Full graph and hour estimates in §10. S1's exit gate is gate 2 —
  never carry an unresolved spine into S2.
- [AOI-agent execution check](issues/19-aoi-agent-execution-check.md) — **M10 answered: it
  runs.** Full venv + `mle_star_agent/requirements.txt` install, then `python -m pytest -q`
  → 247 passed, 0 failed on this M4 machine. Import chain (all four phases, checkpointing,
  guards, retry_loop) is clean; the 90-min Block 5 time-box risk is domain retargeting, not
  framework breakage. Two new items surfaced: pin `google-adk==2.1.0` explicitly
  (`SequentialAgent`/`LoopAgent` are deprecated in it, used throughout); `config.py` hard-
  requires a `DEEPSEEK_API_KEY` specifically — our one confirmed key is Qwen, not DeepSeek.
- **Qwen key detail (27 Aug):** it's a direct Alibaba MaaS gateway key (OpenAI-compatible,
  not the public DashScope endpoint) — `.env.example` has the base URL and model slugs.
  Operator reports the same gateway/key also serves a DeepSeek model, which would resolve
  the DEEPSEEK_API_KEY gap above **without a second registration** — but it is not a
  drop-in env swap: AOI-agent's `config.py` calls LiteLLM's built-in `deepseek/` provider,
  which always targets `api.deepseek.com` and would reject this key. Using the gateway for
  both means repointing `config.py`'s `MODEL`/`MODEL_PRO` at a custom OpenAI-compatible
  endpoint during the Block 5 port (see `.env.example`'s DeepSeek section for the two
  options). Get the exact DeepSeek model slug on the gateway before committing to this.

- **Ticket status reconciliation (28 Aug).** Tickets 03, 04, 07, 08, 09 were still marked
  `open` long after the work they specify had shipped in blocks #10/#11 — bookkeeping
  drift, not real frontier. All five now `resolved` with their measured answers recorded
  under `## Answer`. Ticket 06 (what the agent is told) resolved as **option 2 — task
  definition only, both the dead-ends table and the ranked idea list withheld** — settled
  de facto by `context_packet.build_packet()` and verifiable by grep, and the reason #17's
  discovery trace is evidence of anything. Ticket 02 (pre-existing code) retriaged
  `needs-info` with a partial answer: only the organizers can rule, but #14's hybrid
  (infra ported, everything AURA-specific written during the event) shrank the downside
  from "a day" to "a few hours". Ticket 01 (webinar) retriaged `ready-for-human` with a
  build-informed priority order — the metric contradiction is the question that matters
  most now that everything has been measured against the starter kit's reading.

## Not yet specified

- **Ensemble phase under the new h(s).** MLE-STAR phase 3 selects ensemble plans by
  `h(s)`. Whether the veto guard applies to ensemble selection is still open, though it is
  now moot if AOI-agent's 90-minute time-box fails — the from-scratch fallback drops the
  ensemble phase entirely and submits the single best checkpoint (§10, S2 note).
- **Block registry contents (M7).** `factorial_ablation` has nothing to enumerate yet —
  the concrete list of `solution.py` ablation blocks is an S2 task, not decided here.
- ~~**Measured free-tier TPM/RPM ceilings per provider (M8).**~~ **Closed 28 Aug** —
  measured for real (`m8_rate_limits.json`): `qwen` ~3.5 s/req (~17 RPM),
  `deepseek_maas` ~0.66 s/req (~91 RPM), 0 errors, 5 requests each. The remaining five
  slots have no key and are reported unmeasured, not estimated. It also settled the
  "how many providers did S0 actually register" half of this item: **one** — the Qwen
  key, serving two model slugs on the same gateway. An apparent second key (GitHub
  Models) turned out to be a `.env.example` comment that python-dotenv parsed as a
  value; it had entered the failover ring posing as capacity. Fixed at the cause; see
  issue #16's Correction.
- **Demo and presentation artifact.** 10% of score. Shape depends on the ledger schema,
  which is now fixed as an S1 deliverable (§10, block 3) rather than an open question —
  but the artifact itself (README, `program.md`, Devpost, demo script) is drafted in S3.

## Out of scope

- Tracks 1, 3, 4, 5 — the build is committed to Track 2.
- A hand-tuned, non-agent model that beats the baseline. It would score Technical
  Execution and forfeit Autonomy (20%) and Innovation (20%). The submission is the agent,
  not the model.
- Modifying `evaluate.py` or the pinned task definition in any way.
- **Both bonus datasets, KuaiRand-1K and KuaiRand-27K** — decided out of scope on measured
  memory arithmetic against the 16 GB M4, not deferred pending compute access (§3b, §4 #1;
  closed as T7). Presented as a Feasibility decision with numbers, not a cut made under
  pressure.
- The unlearning demo, DP-SGD, multi-seed runs (except the final finalist), and live web
  retrieval — cut in advance for the solo build, not under end-stage pressure (§4 #15).
