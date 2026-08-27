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
