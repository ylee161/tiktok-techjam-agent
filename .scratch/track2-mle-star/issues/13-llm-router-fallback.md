# 13 — Multi-provider LLM router with fallback

**What to build:** a LiteLLM Router wired across every registered free-tier key, with
automatic failover on rate-limit — verified with a simulated failure, not just wiring.

**Blocked by:** None — can start immediately.

**Status:** resolved (ring wiring + failover + degraded mode verified; M8's live TPM/RPM
measurement is only done for the one real key we have — see note below)

## What was built

`kuairand-starter-kit/agent/router.py`: `PROVIDER_SPECS` is a plain data list (name,
litellm model string, api-key env var, optional api_base) covering all 7 slots from
`.env.example` (Qwen confirmed real; Groq/Cerebras/Gemini/OpenRouter/GitHub Models/the
Qwen-gateway DeepSeek slot registered-but-empty per the operator's P0 call). Every
registered key lands in one `litellm.Router` under a single `model_name` group
(`aura-proposer`) — that single grouping is what makes failover automatic and invisible.
`complete()` is the one call surface; `deterministic_proposer()` is the zero-network
fallback that keeps the loop alive when the ring is empty or every deployment fails.

## Verification (all real, all passing — `kuairand-starter-kit/tests/test_router.py`, 9/9)

Uses litellm's built-in `mock_response` mechanism (including the
`'litellm.RateLimitError'` magic string) — exercises the real `Router` failover/cooldown
code path with zero real network calls and zero real keys needed for the test suite.

- [x] The router holds every registered free-tier key (starting with the confirmed Qwen
      key) in one key ring — `test_registered_providers_reads_env_only` confirms both
      Qwen-keyed slots (qwen + the shared DeepSeek-on-Qwen-gateway slot) register off one
      env var; `PROVIDER_SPECS` lists all 7
- [x] A request against a provider that returns a simulated rate-limit error automatically
      fails over to the next provider in the ring (V-13) —
      `test_failover_on_simulated_rate_limit_is_invisible_to_caller`: `complete()` returns
      `provider == 'provider-b'` and `degraded == False` after provider-a's simulated
      `RateLimitError`, using the exact same call as the healthy-first-try case
      (`test_no_failover_needed_when_first_provider_healthy`) — no branch the caller has
      to write
- [x] With **all** keys revoked, the deterministic proposer keeps the loop alive, logged
      as degraded (V-13) — `test_all_keys_revoked_uses_deterministic_proposer_without_stalling`,
      `test_zero_registered_providers_uses_deterministic_proposer` (confirms the fallback
      cycles through the seed pool across repeated degraded calls rather than repeating or
      stalling)
- [x] Adding a provider is a config/key entry, not a code change —
      `test_build_model_list_is_pure_data_no_hardcoded_branching` builds a router off a
      throwaway provider spec that shares no name with anything in `PROVIDER_SPECS`,
      proving `build_model_list()` has no per-provider-name branching to update

## M8 — TPM/RPM ceilings (partially open, by design)

`agent/router.py:measure_rate_limit()` exists and fires real timed requests against a
named deployment in a live router. **Not run against real providers here** — only Qwen
has a real key (per the P0 operator call to not register more right now); every other
provider slot is empty, so measuring "actual ceilings" for them would be fabricating
numbers for keys that don't exist yet. Once more keys land, run
`measure_rate_limit(router, provider_id, n_requests=5)` per provider and record the
result — until then, "the router defence is untested arithmetic" stays partially true for
6 of 7 slots, and the writeup (CHECKLIST P3 Block 11) should say so rather than implying
full coverage.
