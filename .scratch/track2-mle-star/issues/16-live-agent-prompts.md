# 16 — Live agent-role prompts replace the stub

**What to build:** real free-tier LLM calls from the agent-role prompts, routed through
ticket 13, producing a real code diff that flows through `run_iteration()` end-to-end — no
more fixture stub.

**Blocked by:** 15, 13

**Status:** ready-for-agent

- [ ] `A_ablation` reads a real ablation table (`h_select` and `val_primary` per block)
      and produces a targeting decision via a live free-tier call through the router
- [ ] `A_coder` produces a real code diff (`K=2` inner candidates) via a live call,
      replacing the ticket 15 stub
- [ ] The live-generated diff flows through `run_iteration()` end-to-end (scored, logged,
      champion check) with no stub anywhere in the path
- [ ] Each call stays within a bounded context packet, not an accumulated transcript
- [ ] Token/cost accounting for each call appears in the ledger row
