# 12 — Findings-as-tools

**What to build:** two deterministic tools, `test_label_hypothesis()` and
`measure_exposure_gap()`, verified against real data — so the agent can later discover and
argue findings A/B itself instead of being handed them as facts.

**Blocked by:** 10

**Status:** ready-for-agent

- [ ] `test_label_hypothesis(expr)` runs against real data and returns ~0.998 agreement
      for the known label rule
- [ ] `measure_exposure_gap()` runs against real data and returns the measured
      exposure-gap value
- [ ] Both tools are callable independent of any agent/LLM code path
- [ ] Neither the label rule nor the exposure-gap finding appears as a stated fact
      anywhere in an agent prompt

## Verified (28 Aug)

**Status: resolved.** Implemented as `kuairand-starter-kit/tools.py`, tested in
`kuairand-starter-kit/tests/test_tools.py` (real data, no LLM/agent code involved).

- [x] `test_label_hypothesis(expr)` runs against real data and returns ~0.998
      agreement for the known rule — **measured 0.9976** for
      `None if duration_ms == 0 else (1 if play_time_ms >= min(18000, duration_ms) else 0)`
      on train rows with `duration_ms > 0`. The naive version that doesn't special-case
      `duration_ms == 0` scores **0.9781** on all rows — the gap is the tool doing its
      job: an agent probing hypotheses would see this delta and be pointed at the
      2.11% zero-duration rows itself, the way finding A's write-up describes.
- [x] `measure_exposure_gap()` runs against real data and returns the measured gap —
      **3.8889**, matching finding B's 3.9× almost exactly (0.3133/0.0806 on the
      biased vs. random log's `long_view` rate over the same week, 20220422-20220428)
- [x] Both tools are callable independent of any agent/LLM code path — enforced by
      `test_tool_is_callable_without_any_agent_or_llm_code` (AST-scans `tools.py`'s
      imports for `litellm`/`openai`/`anthropic`/`agent`, asserts none are present)
- [x] The exact label rule appears in no prompt anywhere — `preflight.py`'s
      `check_label_rule_not_in_prompts()` greps every `*prompt*` file under
      `prompts/` and `agent/` for the label-rule pattern. No prompt infra exists yet
      (that's P2 Block 8), so this passes vacuously today; the mechanism is
      fixture-tested (`test_label_rule_literal_in_a_prompt_file_is_caught`) so it
      can't silently regress once prompts exist, and it's wired into
      `preflight.CHECKS` so every future preflight run re-checks it automatically.
