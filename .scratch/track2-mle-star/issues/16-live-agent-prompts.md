# 16 — Live agent-role prompts replace the stub

**What to build:** real free-tier LLM calls from the agent-role prompts, routed through
ticket 13, producing a real code diff that flows through `run_iteration()` end-to-end — no
more fixture stub.

**Blocked by:** 15, 13 — both done (see issues #14/#13/#15).

**Status:** resolved

## What was built

- `kuairand-starter-kit/agent/prompts.py`: system prompts for all 6 required roles
  (`A_retriever`, `A_init`, `A_ablation`, `A_coder`, `A_debugger`, `A_ens_planner`) plus
  the optional 7th (`A_summarize`), and `LOCAL_CORPUS` — 12 original short technical
  abstracts (FM, DIN, SIM, listwise loss, GAUC, exposure bias, censored regression,
  cold-start, multi-task heads, negative sampling, calibration, recency weighting) for
  `A_retriever`. No live web access anywhere in the retrieval path.
- `kuairand-starter-kit/agent/context_packet.py`: `build_packet()` (bounded — only
  champion state + last `RECENT_HISTORY_WINDOW=3` summarized iterations + registry
  summary, never the accumulated ledger) and `assert_within_budget()` (token-ceiling
  check via `tiktoken`, called before every single role call — **V-19**).
- `kuairand-starter-kit/agent/roles.py`: one call wrapper per role, each building its own
  bounded packet, checking budget, calling `agent.router.complete()` (so #13's
  failover/degraded-mode machinery applies to every role call), and parsing structured
  output with a safe fallback to `router.deterministic_proposer()` when a role's JSON
  response is unusable or a variant it names isn't actually implemented.
- `kuairand-starter-kit/agent/run_iteration.py`: two live entry points —
  `make_live_iteration_fn()` (simple: `A_init` alone replaces the ticket-15 stub) and
  `make_full_live_iteration_fn()` (this ticket's literal wording: `A_ablation` reads a
  real `factorial_ablation()` table and produces a targeting decision, `A_coder` turns
  that into a concrete runnable diff — both calls' token usage summed into the ledger
  row's `tokens_in`/`tokens_out`).

## Real bugs found running this (not hypothetical — hit live, fixed, regression-tested)

1. **GitHub Models' litellm provider chokes on non-ASCII text.** A plain em-dash (—,
   U+2014) in a few prompt/corpus strings produced
   `'ascii' codec can't encode character '—'` from GitHub's client, exhausting
   retries and forcing degraded mode. #13's router handled it gracefully (that's
   exactly what it's for), but the right fix is the input, not relying on degradation
   to paper over it — replaced every non-ASCII character in `prompts.py` with plain
   ASCII. `test_llm_facing_text_is_pure_ascii_for_provider_compatibility` guards
   against it coming back.
2. **`A_ablation` had no degraded-mode fallback.** Every other role had one; this one
   would have raised `DegradedModeError` and killed the whole outer iteration the first
   time a real provider hiccup hit it. Fixed: falls back to naming the block with the
   largest measured `|delta_h_select|` from the real ablation table — a real, if
   unreasoned-about, answer, not a guess. `test_a_ablation_degrades_gracefully_with_zero_providers`.
3. **`.env` was never actually loaded into the process environment.** `router.py`
   read `os.environ` directly; nothing sourced `.env`, so `build_router()` silently saw
   zero keys even with real ones on disk. Added `python-dotenv` auto-load at import
   time (`override=False`, so a real shell-exported var always wins). This is also how
   it was discovered that a **second real key is now registered** — GitHub Models, not
   just Qwen — beyond what CHECKLIST P0's "still just the one Qwen key" note says;
   that note is now stale but wasn't updated here (out of scope for this ticket).

## Verification (all real where it counts — `tests/test_context_packet.py` 6/6,
`tests/test_roles.py` 13/13 fast + 1 slow, `tests/test_run_iteration.py`'s live-path
tests: 2 mocked + 2 real end-to-end, 5 real live-LLM runs total across confirmation
passes, hitting `qwen`, `deepseek_maas`, and (once, before the fix) the `github` failure
path)

- [x] Six roles wired: `A_retriever` · `A_init` · `A_ablation` · `A_coder` · `A_debugger`
      · `A_ens_planner` (+ optional 7th `A_summarize`) — `agent/roles.py`
- [x] Static local corpus of 10-15 pasted recsys abstracts for `A_retriever` (no live
      web) — `prompts.LOCAL_CORPUS`, 12 entries
- [x] Every iteration starts from a bounded context packet, not an accumulated
      transcript — `test_packet_is_bounded_not_accumulated_transcript`,
      `test_packet_size_does_not_grow_with_iteration_count` (10000-entry fake history
      produces the same packet size as a 3-entry one)
- [x] Assert the assembled packet is under a fixed token ceiling before every call —
      **V-19** — `context_packet.assert_within_budget()`, called inside `roles._call()`
      (every role, every call, not just once) —
      `test_every_role_checks_token_budget_before_calling`
- [x] `A_ablation` reads a real ablation table (`h_select`/`val_primary` per block) and
      produces a targeting decision via a live free-tier call —
      `make_full_live_iteration_fn()`, real end-to-end test
- [x] `A_coder` produces a real diff via a live call, replacing the ticket 15 stub —
      same test; `A_coder`'s output is the `hypothesis` that flows into `run_iteration()`
- [x] The live-generated diff flows through `run_iteration()` end-to-end (scored,
      logged, champion check) with no stub anywhere in the path — real FM training runs,
      real ledger rows, confirmed 5 times against real provider keys across the two live
      entry points
- [x] Token/cost accounting for each call appears in the ledger row —
      `router.complete()` now surfaces `tokens_in`/`tokens_out` from `resp.usage`
      (0/0 for degraded calls, not `None`), summed across the ablation+coder calls and
      passed into `evaluate_candidate(tokens_in=..., tokens_out=...)`

## Scope line held (see issue #15 for why)

`model`/`loss` block candidates (censored watch-time head, listwise loss, sequences)
stay `implemented: False` in `solution.BLOCK_REGISTRY` — `A_coder`'s live output can
only ever pick a currently-*runnable* variant (falls back to the deterministic pool if
it names an unimplemented one). No LLM-authored training code executes through this
path. That gap is #17's job — "the agent receives only the seeded proposal, never
hand-built censored-head code" is a #17 acceptance criterion that would be undermined by
closing it here.
