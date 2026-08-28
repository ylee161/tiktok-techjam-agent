# AURA — Implementation Checklist

Working checklist derived from `AURA-TechJam2026-Plan (2).md`. The plan is the *why*; this
is the *do*. Tickets referenced as `#NN` live in `.scratch/track2-mle-star/issues/`.
Verification items referenced as `V-n` are §13 of the plan.

**Phases are dependency-ordered, not calendar days.** The only real clock is **T−12h**.

```
   P0  prerequisites  ──┐
                        ├──►  P2  the agent  ──►  P3  discovery, run, story
   P1  the instrument ──┘

   P0 and P1 are independent. Two blocks of P2 (router, chassis) are ALSO unblocked now.
```

### The actual build order (one chain + three side-branches)

The phase numbers (P0–P3) are for grouping, not the literal sequence. The real
dependency chain is:

```
   #10 data pipeline
     └─► #11 h(s) harness + GATE 2  ◄── stop-and-fallback checkpoint if this fails
           └─► #15 champion floor (stub run_iteration)
                 └─► #16 live agent prompts   (also needs #13, router)
                       └─► #17 agent discovers censored head   (also needs #12, tools)
                             └─► #18 final run + writeup

   Side-branches — build anytime, just finish before the chain reaches the arrow into them:
     #13 router               ──► feeds into #16
     #14 chassis/checkpoint   ──► feeds into #15
     #12 findings-as-tools    ──► feeds into #17
   P0 items (keys, T−12h, statement diff, git init) — no code dependency on anything,
   do in dead time whenever
```

**Start with `#10`.** If you want a second thread going at the same time, `#13` or `#14`
— neither needs `#10` first.

---

## Standing rules — true in every phase

- [ ] Commit and push after every completed block (bus factor is 1)
- [ ] **Never cut:** the firewall · the veto · the checkers · the run logs
- [ ] **Cut order if P1 slips:** bonus datasets → privacy extras → multi-task heads → retrieval targeting
- [ ] No user record ever reaches a free-tier LLM — only the DP + k-anonymised data card
- [ ] Two scores, always both logged: `h_select` governs the **search**, `val_primary` governs the **submission**
- [ ] Deterministic code owns evaluation. The LLM never grades its own result.

---

## P0 — Prerequisites · ~1.5 h, mostly waiting · unblocks P2

Do these in dead time while P1 compiles. Every one of them can gate on something outside
your control, which is why they come first.

### Blocking inputs (not yours to decide — go get them)

- [x] **Fix T−12h on an actual clock** (M9) — deadline minus 12h. Write it in the plan header.
      Freeze at T−6h + a ≤6h final run is where the number comes from. **Operator call
      (27 Aug): explicitly deprioritized, not answered.** No real deadline was given — M9
      stays `open` in the plan header, this item is closed as "operator says don't block on
      it," not as "resolved." Revisit before starting the final run (Block 10) — that block
      still hard-needs a real T−12h to know when to start
- [x] Re-pull the problem statement and **diff it** against our copy — ours is stale and it
      has already cost two revisions of argument. **Diffed, not stale:** the local PDF's own
      footer says *"Problem Statement last updated: 26 August 2026, 6:33PM"*; our copy was
      captured 27 Aug (after that update). Ran a full text diff against every claim in
      `00-constraints.md`/`PRD.md` (label = `long_view` vs prose's `click`, GAUC+nDCG@5 vs
      prose's NDCG@10/Recall@50, the two contradictory final-submission-selection sentences
      in §2.2 vs §2.6, judging weights 35/20/20/15/10, `random`/`pop`/`fm` baseline numbers) —
      **no new contradictions found**, all already tracked in `01-webinar-questions.md`.
      Caveat: this is a diff against the local file's own claimed freshness, not a live
      re-fetch — no Feishu/Devpost URL for the doc is recorded anywhere in the repo, so an
      actual re-pull needs that link from the operator
- [ ] Webinar (28 Aug, 14:00–14:45 SGT) — five questions, in priority order:
  - [ ] **O2 — compute budget.** Wall-clock? GPU-hours? Token cap? Iteration cap? ("TBD" today)
  - [ ] **O3 — intervention counting.** Does a `seek_help` the agent raised itself count against us?
  - [ ] O4 — iteration unit for ε/N: outer step or inner candidate?
  - [ ] O5 — random-exposure log legality for the veto
  - [ ] O6 — pre-existing code (AOI-agent is our own repo) — for the record

### Environment

- [x] **Register 3+ more free LLM providers** (M11). Confirmed state: **one Qwen key**, against
      a plan written for 15–20 pooled quotas. Groq · Cerebras · Gemini · OpenRouter ·
      GitHub Models · Trae. ~40 min, free, no card. Signup can gate on phone/email verification.
      **Operator confirmed (27 Aug): still just the one Qwen key**, not registering more
      right now — closed as "operator's call," not as done. `13-llm-router-fallback.md`'s
      degraded-mode path (deterministic proposer keeps the loop alive with zero keys) is the
      real mitigation if this stays at one key into P2
- [x] **Clone AOI-agent and actually execute it** (M10). Owner's read: *"exists but may not run."*
      You need this answer **before** P2 starts, not during it — **answered: it runs.** Full
      venv install + `pytest -q` → 247 passed, 0 failed. See
      [`.scratch/track2-mle-star/issues/19-aoi-agent-execution-check.md`](.scratch/track2-mle-star/issues/19-aoi-agent-execution-check.md)
- [x] `git init` + initial commit (map, spec, tickets, plan) — `/implement` commits to the
      current branch and will not create one

**P0 exit:** T−12h is on the wall, the statement is diffed, ≥4 provider keys exist, and you
know whether AOI-agent runs.

**P0 status (27 Aug):** the statement is diffed (no new contradictions) and AOI-agent is
confirmed running (247/247 tests). T−12h and the ≥4-key bar are **operator-waived, not
met** — one Qwen key stands, no deadline was fixed. Both are logged as deliberate calls,
not oversights: the ≥4-key bar has a real fallback (`13-llm-router-fallback.md`'s degraded
mode), and T−12h has a real re-open point (before Block 10's final run). The webinar
(28 Aug) hasn't happened yet — its five questions are the one item nothing here could
close early. **P0 is exited on the operator's authority, with those two flagged as open
risk carried into P1/P2, not resolved.**

---

## P1 — The instrument · ~10 h · no dependencies · **start here**

No LLM calls. No chassis. No keys. Pure Python against a dataset that is already installed
and verified. **This is the stage you can start right now.**

### Block 1 — Verified data pipeline · `#10` · ~2.5 h

- [ ] Wrapped loader exposes train/valid/test per `data.py` `SPLITS`
      (04-08–04-21 / 04-22–04-28 / 04-29–05-08)
- [ ] `--model random` reproduces **0.4834 ± 0.001** valid (our measured 0.4827 sits inside
      the band) · `pop` → 0.5807 · `fm` → valid 0.6016 / test 0.5946 — **V-1**
- [ ] **Firewall rule 1** — no code path reads `long_view` at `date >= 20220429`. ⚠️ The
      *official* `data.py:load()` reads the label for every row including test, so this must
      **wrap/shim the official loader** and null test-period labels at read time — **V-3, V-18**
- [ ] `preflight.py` fails if the *unwrapped* loader is importable from agent code — **V-18**
- [ ] **Firewall rule 2** — random log clamped to `date <= 20220428` (897,721 of its 1,186,059
      rows are contemporaneous with the test window) — **V-4**
- [ ] **Firewall rule 3** — `video_features_statistic_pure.csv` excluded by default;
      quantify what it would have gained and publish the number — **V-4**
- [ ] `preflight.py` fails fast on corrupted splits, schema change, broken label rule, or an
      inactive firewall — verify by mutating each in a fixture — **V-2**
- [ ] Label rule holds on ≥99.7% of train rows with `duration_ms > 0` — **V-5**
- [ ] Leakage checker: every history feature strictly precedes its row's timestamp — **V-8**
- [ ] A deliberately cheating patch is **rejected**, not merely flagged — **V-3**

### Block 2 — `h(s)` harness + gate 2 · `#11` · ~5 h · **THE SPINE**

- [ ] `evaluate_candidate()` computes `h_A` (train 4/8–4/14 → score 4/15–4/21) and `h_B`
      (train 4/8–4/21 → score 4/22–4/28) independently
- [ ] `h_select = 0.35·h_A + 0.65·h_B`, regression guard applied
- [ ] Window-derived features are **recomputed per fold from that fold's own train window**
- [ ] Veto fires on a popularity/exposure-exploiting variant, stays silent on an honest
      improvement — **V-7**
- [ ] Every call logs one ledger row: hypothesis, diff, `h_A`, `h_B`, `h_select`,
      `val_primary`, tokens, wall-clock
- [ ] 🔴 **GATE 2** — `h_select` ranks planted variants more faithfully than `val_primary`
      against a held-out later week — **V-6**
- [ ] 🔴 **NEGATIVE CONTROL** — globalise the window features on purpose and confirm **gate 2
      then fails**. A gate that cannot fail is not a gate — **V-22**
- [ ] **Measure one real candidate train** (censored head), not the 33 s FM baseline. Every
      budget number in the plan depends on this multiple — **V-20, M2**

> **⛔ P1's exit gate is gate 2. If it fails, stop and take the fallback BEFORE starting P2:**
> keep the veto and the tiering, drop rolling-origin, lead with Contribution 2.
> Never carry an unresolved spine into P2 — solo, it is the one failure that invalidates
> work already done.

### Block 3 — Ledger + cost accounting · folded into `#11` · ~1.5 h

- [ ] Ledger schema: one row per outer iteration, inner candidates as sub-rows
- [ ] `parent_run_id` lineage recorded — the experiment tree generates from this
- [ ] `tokens_in` / `tokens_out` logged per call **and** per iteration — **V-19**
- [ ] Wall-clock and peak RSS per run

> Cheapest rubric-per-hour item in the plan. Retrofitting it after a converged run means
> re-running. This is why it is a P1 item and not a P3 one.

### Block 4 — Findings as tools · `#12` · ~1 h

- [ ] `test_label_hypothesis(expr) -> agreement_rate` returns ~0.998 for the known rule
- [ ] `measure_exposure_gap() -> float` returns the measured gap
- [ ] Both callable with zero agent/LLM involvement
- [ ] 🔴 The exact label rule appears in **no prompt anywhere** — grep the packet builder — **V-23**

---

## P2 — The agent · ~11.5 h · needs P0 + P1

> **Note:** blocks 5 and 6 below (chassis, router) genuinely have **no dependency on P1** —
> only block 7 does. If P1 stalls or you want a change of task, these two are available.

### Block 5 — Chassis + checkpoint/resume · `#14` · ~7 h · **done**

- [x] Port from AOI-agent: phase machine, `code_runner`, `guards`, `retry_loop`,
      `checkpoint_io`, `loop_guard` — hybrid: infra ported, phase machine built from
      scratch (ADK orchestration is #16's, not #14's) — see issue #14 for the full record
- [x] ⏱ **90-MINUTE TIME-BOX.** Real clone + inspection of `github.com/ylee161/AOI-agent`
      done within the box; decision recorded in issue #14, not silently chosen
- [x] Record which path was taken and why — this is a logged decision, not a silent one
- [x] **Resume works:** real `SIGKILL` mid-run → resume → checkpoint continues, not cold,
      carried-over wall-clock is correct — **V-11** (`test_chassis_kill_mid_run_then_resume`)
- [x] Repair paths fire and the run continues: forced syntax error, timeout, OOM — **V-12**
- [x] Budget hard stop at 50 iterations / 6 h, with **2 reserved submission iterations** that
      survive an artificially exhausted refinement phase — **V-10**. ⚠️ 50/6h is a
      **planning assumption** (PDF: "Compute budget: TBD"), not a confirmed fact —
      overridable via env vars, flag this in the P3 writeup
- [x] Escalation timeout: an unanswered `seek_help` **auto-denies**, the agent proceeds with
      its logged fallback, the run does not stall — **V-25**

> `kuairand-starter-kit/agent/` + `tests/test_chassis.py` (22/22 passing). Does **not**
> yet run real `run_iteration()` — that's #15, blocked on #11 clearing gate 2.
> If the port dies, what dies with it: `warm_restart`, `fusion`, `factorial_ablation` (fall
> back to one-at-a-time), the ensemble phase (submit the single best checkpoint).
> **What survives untouched: everything in P1.** That is why P1 comes first.

### Block 6 — Router · `#13` · ~1.5 h · **done**

- [x] LiteLLM Router holds every registered key in one ring
- [x] Simulated rate-limit on provider #1 → automatic failover, invisible to the caller — **V-13**
- [x] With **all** keys revoked, the deterministic proposer keeps the loop alive (logged as
      degraded) — **V-13**
- [~] Measure actual TPM/RPM ceilings per provider (M8) — `measure_rate_limit()` exists and
      works, but only Qwen has a real key to measure against (operator call, P0); the other
      6 slots stay unmeasured until more keys land — genuinely partial, not swept under
- [x] Adding a provider is a config/key entry, not a code change

> `kuairand-starter-kit/agent/router.py` + `tests/test_router.py` (9/9 passing, all offline
> via litellm's `mock_response`). See issue #13.

### Block 7 — Seeds + champion floor (`run_iteration` stub) · `#15` · ~1 h · needs `#11` + `#14`

- [ ] `K = 2` written explicitly in `config.py`, logged, lowerable by the budget manager as a
      **logged** decision
- [ ] 🔴 **Champion floor:** iteration 0's champion is the unmodified `fm` baseline,
      `run_id = 0`, `parent_run_id = null`. This is what makes a negative delta structurally
      impossible — **V-21**
- [ ] `run_iteration()` works end-to-end with a **stubbed/fixture hypothesis** standing in
      for a live LLM call — candidate in, score out, champion updates only when a candidate
      beats `fm + ε` on `val_primary`
- [ ] `solution.py` declares an **explicit block registry** (features / model / loss /
      training loop / scoring); `factorial_ablation` enumerates exactly those and no others;
      the ablation table has one row per declared block — **V-24, M7**
- [ ] Seed proposals staged: censored watch-time head (§6a) · listwise loss · sequences
- [ ] Ablation sanity: reproduces the organisers' published "no gain" static-feature result
      within noise — **V-14**

### Block 8 — Agent roles + prompts · `#16` · ~2 h · needs `#15` + `#13`

- [ ] Six roles wired: `A_retriever` · `A_init` · `A_ablation` · `A_coder` · `A_debugger` ·
      `A_ens_planner` (optional 7th `A_summarize` on the cheapest model)
- [ ] Static local corpus of 10–15 pasted recsys abstracts for `A_retriever` (no live web)
- [ ] Every iteration starts from a **bounded context packet**, not an accumulated transcript
- [ ] Assert the assembled packet is under a fixed token ceiling **before every call** — **V-19**
- [ ] A live free-tier call **replaces the Block 7 stub** and produces a real diff that
      flows through `run_iteration()` end-to-end with no stub left in the path

**P2 exits by starting a full convergence run.** Start it before any long break — an agent
run is the only thing that parallelises with a solo builder.

---

## P3 — Discovery, the run, and the story · ~7 h · needs P2

Start the final run **first**, then write while it executes. All of it generates from the
ledger — which is why the ledger was a P1 item.

### Block 9 — The agent's own discovery · `#17`

- [ ] The agent receives only the **seeded proposal**, never hand-built censored-head code
- [ ] `A_ablation` reaches finding A **through** `test_label_hypothesis()`, and the ledger
      shows the hypothesis *before* the agreement rate — **V-23**
- [ ] The agent's own iteration produces a working bucketed-head candidate that clears
      `evaluate_candidate()` with a measured `h_select` gain over the `fm` floor

### Block 10 — The run · `#18`

- [ ] ⏰ **Final run STARTS by T−12h** (≤6 h run + T−6h freeze)
- [ ] Convergence declared honestly: ≥3 consecutive outer iterations with Δ ≤ 0.002 — **V-16**
- [ ] 🔴 **Submission-selection assertion at write time:** the submitted checkpoint is the
      **`val_primary`-best**, not the `h_select`-best. Log both ranks — **V-17**
- [ ] 🔴 Assert `val_primary(submitted) ≥ val_primary(fm)`. If it fails, **submit the
      baseline and say so** — **V-21**
- [ ] `submit.py --check --split test` passes; `--score --split valid` reproduces our table — **V-9**
- [ ] Freeze at T−6h

### Block 11 — The story

- [ ] README + `program.md` + Devpost — every number traceable to a ledger row
- [ ] Experiment tree rendered from `parent_run_id`
- [ ] Resource table: tokens spent, **GPU-hours ≈ 0** (state it prominently — it is scored)
- [ ] `h_select` vs `val_primary` divergence plot — this is the demo
- [ ] The §3b dataset-decision slide: bonus sets declined **with arithmetic** (27K needs
      13.2 GB steady / 32 GB to load; 1K needs a loader rewrite for zero primary score)
- [ ] Autonomy claim: *"one operator, n interventions"* — count them honestly
- [ ] DP + k-anonymised data card (~1 h, required by free-tier ToS anyway)
- [ ] Label the 50/6h budget as a **planning assumption**, not a fact, unless O2 answered it
- [ ] Demo script

---

## Deferred / explicitly not doing

- [ ] ~~KuaiRand-1K and KuaiRand-27K~~ — declined on measured memory, presented as a
      Feasibility answer with numbers
- [ ] ~~Unlearning demo~~ (V-15 is therefore not run) · ~~DP-SGD~~ · ~~multi-seed except the
      final finalist~~ · ~~live web retrieval~~
- [ ] ~~Modifying `evaluate.py`~~ — ever

---

## Known gaps in the plan itself

- `V-1` asserts random = **0.4834** ± 0.001 (organisers' published); §10 block 1 writes
  **0.4827** (our measurement). Both are consistent — 0.4827 sits inside the band — but
  assert against 0.4834 and treat 0.4827 as the observation.
- §11's RAM row still cites **36 MB** for Pure; that is the *array* footprint. Measured peak
  RSS for the full FM baseline is **661 MB** (§3b). The conclusion (RAM is a non-issue on
  Pure) is unchanged.
