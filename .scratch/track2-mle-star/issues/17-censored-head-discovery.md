# 17 — Agent discovers and implements the censored-head candidate

**What to build:** Contribution 2, implemented by the agent from a seeded proposal rather
than hand-built — the discrete-time bucketed head over censored watch-time.

**Blocked by:** 16, 12

**Status:** resolved (28 Aug) — three of four acceptance items pass; the fourth is a real,
measured miss, reported honestly rather than hidden. See "Verified" below.

- [x] The agent is given only the seeded proposal description (discrete-time bucketed
      head, one-sided loss on censored rows) — not hand-built code
- [x] The agent calls `test_label_hypothesis()` and/or `measure_exposure_gap()`
      (ticket 12) as part of forming its own hypothesis, visibly in its reasoning
      trace/ledger entry
- [x] The agent's own iteration produces a candidate implementing the bucketed head
- [ ] That candidate clears `evaluate_candidate()` with a measured `h_select` improvement
      over the `fm` floor — **measured miss, not achieved**: real run, `h_select=0.5529`
      vs. `fm` floor `h_select=0.6069`. See "The one item that didn't clear" below.

## What was built

Three new modules, none of which import `censored_head.py` (the P1 module that measures
training-cost only — `solution.py`'s own docstring explains why that file is deliberately
kept out of this path: wiring it in would turn "the agent discovers it" into "the agent
reads existing code"):

- **`agent/discovery.py`** — the tool-grounded reasoning loop. Given only
  `solution.BLOCK_REGISTRY['model']`'s `censored_watch_time_head` seed-hypothesis text
  (never the label rule, never `censored_head.py`), it can call `test_label_hypothesis`/
  `measure_exposure_gap` (up to `max_tool_calls`), stating *why* it's calling a tool
  before it sees the answer — the trace records `hypothesis` entries strictly before
  their matching `tool_result` entries, which is the literal mechanism behind "the
  ledger shows the hypothesis before the agreement rate." Once satisfied, it proposes
  code as `{"action": "propose_code", "code": ..., "description": ...}`.
- **`agent/model_runner.py`** — executes the proposed `fit_predict(train_rows,
  score_rows, seed)` for real, out-of-process (subprocess + timeout, reusing #14's
  `code_runner`), and lets `evaluate.py` — in this process, not the agent's — score
  the returned predictions. The standing rule ("Deterministic code owns evaluation, the
  LLM never grades its own result") holds for an agent-authored candidate exactly as it
  does for the built-in FM path.
- **`harness.py`**'s `evaluate_candidate()` gained a `score_fn` extension point
  (`_run_fold_agent_model`): when given, it bypasses the built-in FM training path
  entirely but keeps every other mechanism — h_select weighting, the regression guard,
  the veto, the ledger row — completely unchanged. This is the literal meaning of "that
  candidate clears `evaluate_candidate()`": the same function, not a parallel one.

`agent/run_iteration.py::make_discovery_iteration_fn()` wires all three into the same
`run_iteration()` contract every other hypothesis source uses (#15/#16): champion only
replaces on beating `fm + epsilon` on `val_primary`, never on a vetoed candidate.

## Real bugs found and fixed running this against live providers (not hypothetical)

Getting one clean end-to-end pass took eleven real attempts against live providers.
Every fix below was driven by an actual failure, not anticipated in advance:

1. **A parsed-but-malformed reply was treated as "no LLM available."** A real,
   on-topic reply that didn't match the required JSON action shape was discarded
   exactly like a dead provider — including, once, right after the model had spent
   four tool calls productively narrowing in on the real label threshold. Fixed with a
   bounded reformat-redirect loop that gives a genuine reply a real chance to correct
   itself before treating it as degraded.
2. **A model that used its full tool-call budget productively got thrown away** for
   trying to call one more tool it didn't know it was out of. Fixed by explicitly
   telling it the budget is spent and it must propose code now, instead of silently
   discarding the attempt.
3. **GitHub Models' litellm provider path threw `'ascii' codec can't encode
   character '—'`** on every attempt, reproducibly. Verified this was not our
   content — the outgoing system prompt and `json.dumps()`'d packet are both provably
   pure-ASCII (`json.dumps` without `ensure_ascii=False` cannot emit a raw non-ASCII
   byte). Excluded `github` from this pipeline's router rather than chase a
   litellm/provider-side issue further; `qwen` and `deepseek_maas` already carry every
   real call in Block 8's own tests.
5. **A full Python module, JSON-escaped inline, is genuinely hard for a free-tier
   model to produce reliably over several turns** — the run that finally succeeded
   only did so after adding a fenced-code-block fallback (`_extract_fenced_code_proposal`):
   models are extensively trained on markdown code fences, far less so on
   correctly-escaped multi-line-code-inside-JSON-string. Recovering from a fence when
   strict JSON parsing fails is what actually got a usable candidate out the door.
4. **Rebuilding the router immediately before the first LLM call**, rather than reusing
   the one built ~70s earlier (before the CPU-bound champion-floor training), removed
   what looked like stale-pooled-connection hangs on the very first call after that
   idle stretch.

## The real, complete, successful run (28 Aug)

`run_discovery_p3_block9.py`, live, `deepseek_maas` provider, `github` excluded:

- **Tool-grounded reasoning, hypothesis before answer, every time** (`discovery_p3_block9_result.json`'s
  `trace`): it tested four label-rule hypotheses before writing any code —
  `play_time_ms > 30000` (0.8845), `play_time_ms >= duration_ms*0.8` (0.8414),
  `play_time_ms > 0.5*duration_ms` (0.8690), `play_time_ms > 60000` (0.7847) — each
  preceded by its own stated reasoning, none of them the actual rule (which the tool
  deliberately never reveals — see `tools.py`).
- **The candidate it wrote**: not the seed's literal "discrete-time bucketed head"
  wording, but a genuine implementation of what the seed *asked for* — watch-time
  modeled as a continuous (lognormal) distribution rather than one threshold, with
  per-video/per-user smoothing, `P(long_view)` derived from the fitted distribution's
  survival function. A legitimate, different design choice than the human-written
  `censored_head.py` (bucketed-softmax + one-sided cross-entropy), arrived at
  independently.
- **It ran for real**: `evaluate_candidate(score_fn=...)` trained fold A and fold B
  (54.96s combined wall-clock — cheaper than the FM baseline, consistent with M2's
  earlier cost measurement), `error_category='none'`.

## The one item that didn't clear

`h_select=0.5529` / `val_primary=0.5529` vs. the real `fm` champion floor's
`h_select=0.6069` / `val_primary=0.6029` (same run, `ledger_p3_block9_discovery.jsonl`
row `0`). The candidate lost, `accepted=False` in `run_iteration()`'s champion-replace
sense (the ledger row's own `accepted` field means something narrower —
"not vetoed" — and is `True`; don't conflate the two `accepted`s, they come from
different layers). `veto=False`: it lost honestly, not on an exposure-bias technicality.

This is consistent with, not contradicted by, P1's own finding (CHECKLIST Block 2,
issue #11's M2 measurement): a real but untuned censored-head implementation
(`censored_head.py`, hand-written, more mature than a first LLM attempt) already
scored primary 0.493 against FM's 0.60 there. A single live attempt, on a free model,
against a real 33s-training FM baseline that already captures 30.7% of the total
achievable score range (`PLAN.md` §2), was always a stretch goal, not an expected win.
**Reported as the real result it is, flagged here, not re-run under different settings
until it happened to pass** — the same posture P1 took with Gate 2's tie.

## Reproducing

```bash
cd kuairand-starter-kit
python3 run_discovery_p3_block9.py
# writes discovery_p3_block9_result.json (full trace + code) and
# ledger_p3_block9_discovery.jsonl (2 real rows: champion floor + discovery candidate)
```

Tests: `tests/test_discovery.py` (22 fast/mocked + 1 real end-to-end),
`tests/test_model_runner.py` (2 fast + 7 real end-to-end),
`tests/test_harness.py`'s `score_fn` extension tests (2 fast + 2 real end-to-end).

---

## Follow-up (28 Aug): a real gap in the fold-failure path, found by running the slow suite

Not a re-litigation of this ticket's result — the negative result stands. This is an
infrastructure bug on the same path, found because the slow suite was actually run rather
than trusted.

**Symptom.** `tests/test_discovery.py::test_discovery_end_to_end_real_or_skip` failed:

```
RuntimeError: agent model fold failed (runtime_error):
  RuntimeWarning: overflow encountered in multiply
    user_emb[ui] -= lr * (grad * video_emb[vi] + reg * user_emb[ui])
  IndexError: tuple index out of range   (at u_scores.shape[0])
```

**Root cause — a seam nobody had crossed before.** `discover_and_build_score_fn()`
validates the agent's code against **fold A** only (`PRODUCTION_FOLDS['A']`, train
04/08-04/14). `evaluate_candidate()` afterwards runs that same code against **fold B**
(train 04/08-04/21, *twice* the training data) and against the unbiased log. Code whose
SGD stays numerically stable on A can overflow on B, return an empty score array, and
`IndexError`.

The resulting `RuntimeError` propagated straight out of `make_discovery_iteration_fn`'s
`_fn`. Consequences, all of which V-12 exists to prevent:
- no ledger row written for the candidate at all;
- the champion floor never updated (V-21's safety property silently skipped);
- the whole outer loop dead.

V-12 ("repair paths fire and the run continues: syntax error, timeout, OOM") was verified
at **build** time — `discovery` retries and repairs there. Nothing covered a candidate
that builds clean and then dies on a *later* fold. That is precisely the path where
genuinely new agent-authored code runs, so it is the path that most needed it.

**Fix.** `model_runner.AgentCodeFoldError` carries `code_runner.classify_error()`'s
category through the raise (a bare `RuntimeError` would have collapsed V-12's four-way
classification at this seam). `make_discovery_iteration_fn` catches it and writes a normal
`error_category` ledger row with `accepted=False`, `h_select`/`val_primary` `None`, the
stderr tail preserved in `proposal_json` so the failure is diagnosable from the ledger
alone, and the champion untouched — structurally identical to the existing
"never runnable after repairs" branch. **A candidate blowing up on a later fold is the
candidate's failure, not the pipeline's**, and belongs in the ledger like any other losing
candidate.

**Verification — against the real thing, not a mock.** Two new regression tests
(`test_candidate_that_dies_on_a_later_fold_is_logged_not_crashed`,
`test_agent_code_fold_error_carries_its_category`), and the previously-failing slow test
re-run live: it passed, and the live model **again** produced fold-B-diverging code —
`degraded=False provider=deepseek_maas error_category=runtime_error h_select=None
accepted=False`. Two consecutive live runs hit the same divergence, so this was never a
one-off flake; it was a reproducible hole that only the bigger fold could expose.

**Does this change this ticket's headline result?** No. #17's candidate scored
`h_select=0.5529` vs the `fm` floor's `0.6069` in a run that completed cleanly with
`error_category='none'`. The negative result is unchanged. What changed is that the
*failure* mode is now survivable and logged instead of fatal.
