# 13 — Multi-provider LLM router with fallback

**What to build:** a LiteLLM Router wired across every registered free-tier key, with
automatic failover on rate-limit — verified with a simulated failure, not just wiring.

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

- [ ] The router holds every registered free-tier key (starting with the confirmed Qwen
      key) in one key ring
- [ ] A request against a provider that returns a simulated rate-limit error automatically
      fails over to the next provider in the ring
- [ ] Adding a newly registered provider requires no code change, only a config/key entry
- [ ] The failover is invisible to the caller — same interface, no special handling
      required upstream
