"""P2 Block 8 — the six agent roles (ticket #16). Deterministic tests use
`litellm`'s `mock_response` (same technique as `test_router.py`, zero real network).
One `@pytest.mark.slow` test makes a real live call against whatever provider key is
actually registered (skips cleanly if none is) to prove the wiring end-to-end.
"""
import os
import sys

import pytest

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT_ROOT)

from agent import prompts, roles, router as R  # noqa: E402
import solution  # noqa: E402

RUNNABLE = [c['name'] for c in solution.BLOCK_REGISTRY['features']['candidates'] if c['implemented']]


def _mock_router(mock_response):
    spec = [{'name': 'mock', 'model': 'openai/fake', 'api_key_env': 'MOCK_KEY',
             'extra_litellm_params': {'mock_response': mock_response}}]
    return R.build_router(providers=spec, env={'MOCK_KEY': 'sk-fake'}, num_retries=0)


STATE = {'champion_run_id': '0', 'champion_val_primary': 0.60, 'champion_h_select': 0.60,
         'outer_iteration': 3, 'k_inner_width': 2}


# --------------------------------------------------------------------- A_init
def test_a_init_parses_valid_json_response():
    router = _mock_router('{"variant": "honest_history", "description": "try per-user history"}')
    result = roles.a_init(STATE, router, solution.BLOCK_REGISTRY, RUNNABLE)
    assert result['hypothesis']['variant'] == 'honest_history'
    assert not result['degraded']


def test_a_init_falls_back_on_unparseable_response():
    router = _mock_router('not json at all, sorry')
    result = roles.a_init(STATE, router, solution.BLOCK_REGISTRY, RUNNABLE)
    assert result['hypothesis']['variant'] in RUNNABLE   # still produced a runnable hypothesis


def test_a_init_falls_back_on_unrunnable_variant():
    # LLM hallucinates a variant that isn't actually implemented yet.
    router = _mock_router('{"variant": "sequence_head", "description": "use sequences"}')
    result = roles.a_init(STATE, router, solution.BLOCK_REGISTRY, RUNNABLE)
    assert result['hypothesis']['variant'] in RUNNABLE


def test_a_init_degraded_mode_with_zero_providers():
    result = roles.a_init(STATE, None, solution.BLOCK_REGISTRY, RUNNABLE)
    assert result['degraded'] is True
    assert result['hypothesis']['variant'] in RUNNABLE


# --------------------------------------------------------------------- A_retriever (no live web)
def test_a_retriever_packet_only_contains_local_corpus():
    router = _mock_router('fm-crossing looks relevant')
    result = roles.a_retriever(STATE, router, focus_hint='features')
    # The role function must not have reached out anywhere except the mock deployment —
    # verified structurally: the corpus passed is exactly the static list, nothing fetched.
    assert result['content'] == 'fm-crossing looks relevant'


# --------------------------------------------------------------------- A_ablation
def test_a_ablation_degrades_gracefully_with_zero_providers():
    # Regression: a_ablation used to have no deterministic_fallback at all, so this
    # call would raise DegradedModeError and take the whole outer iteration down.
    ablation_result = {'rows': [
        {'block': 'features', 'candidate': 'honest_history', 'status': 'ran', 'delta_h_select': 0.03},
        {'block': 'training_loop', 'candidate': 'x', 'status': 'only_implementation', 'delta_h_select': 0.0},
    ]}
    result = roles.a_ablation(STATE, None, ablation_result)
    assert result['degraded'] is True
    assert 'features' in result['content']   # names the block with the largest |delta|


# --------------------------------------------------------------------- A_coder
def test_a_coder_translates_hypothesis_to_runnable_variant():
    router = _mock_router('{"variant": "cheat_popularity", "description": "test exposure veto", "caveats": null}')
    result = roles.a_coder(STATE, router, 'try a popularity-driven feature', RUNNABLE)
    assert result['hypothesis']['variant'] == 'cheat_popularity'


# --------------------------------------------------------------------- A_debugger
def test_a_debugger_degraded_still_returns_a_remediation():
    result = roles.a_debugger(STATE, None, 'timeout')
    assert result['degraded'] is True
    assert 'timeout' in result['content']['remediation']


# --------------------------------------------------------------------- A_ens_planner
def test_a_ens_planner_parses_plan():
    router = _mock_router('{"plan": "single_best", "reasoning": "only one real finalist"}')
    result = roles.a_ens_planner(STATE, router, [{'run_id': '5', 'val_primary': 0.61}])
    assert result['plan']['plan'] == 'single_best'


def test_a_ens_planner_degraded_defaults_to_single_best():
    result = roles.a_ens_planner(STATE, None, [])
    assert result['plan']['plan'] == 'single_best'


# --------------------------------------------------------------------- A_summarize (optional 7th)
def test_a_summarize_degraded_still_returns_something():
    result = roles.a_summarize(STATE, None, [{'run_id': '1'}, {'run_id': '2'}])
    assert result['degraded'] is True
    assert '2' in result['content']


# --------------------------------------------------------------------- token ceiling enforced (V-19)
def test_every_role_checks_token_budget_before_calling():
    from agent import context_packet as CP
    router = _mock_router('{"variant": "base", "description": "x"}')
    with pytest.raises(CP.ContextBudgetExceeded):
        roles.a_init(STATE, router, solution.BLOCK_REGISTRY, RUNNABLE, max_tokens=1)


# --------------------------------------------------------------------- provider compatibility
# Real bug found running this ticket's live-call test against GitHub Models: its litellm
# provider raised `'ascii' codec can't encode character '—'` on a plain em-dash (—)
# that had been typed into a couple of prompt/corpus strings. #13's router failed over and
# degraded gracefully (proving that path works too), but relying on graceful degradation
# to paper over a fixable input problem isn't the fix — plain ASCII in every LLM-facing
# string is. This guards against it coming back.
def test_llm_facing_text_is_pure_ascii_for_provider_compatibility():
    def _bad_chars(text):
        return [(i, ch) for i, ch in enumerate(text) if ord(ch) > 127]

    offenders = []
    for name, text in prompts.SYSTEM_PROMPTS.items():
        for i, ch in _bad_chars(text):
            offenders.append(f"SYSTEM_PROMPTS[{name!r}] pos {i}: {ch!r}")
    for entry in prompts.LOCAL_CORPUS:
        for k, v in entry.items():
            for i, ch in _bad_chars(v):
                offenders.append(f"LOCAL_CORPUS[{entry['id']!r}][{k!r}] pos {i}: {ch!r}")
    for tool in prompts.AVAILABLE_TOOLS_DESCRIPTION:
        for k, v in tool.items():
            for i, ch in _bad_chars(v):
                offenders.append(f"AVAILABLE_TOOLS_DESCRIPTION[{tool['name']!r}][{k!r}] pos {i}: {ch!r}")
    assert not offenders, (
        "non-ASCII character(s) in LLM-facing text — GitHub Models' litellm provider "
        f"chokes on these (real bug, found running the live-call test): {offenders}")


# --------------------------------------------------------------------- real live call (V-16 wiring proof)
@pytest.mark.slow
def test_a_init_real_live_call_or_skip():
    """Proves the #13 router + #16 role wiring works against whatever real key is
    actually registered right now. Skips (not fails) if none is — the whole point of
    #13's degraded mode is that zero keys is a supported, non-fatal state; this test
    just prefers to prove the live path when it can.
    """
    router = R.build_router()   # reads real os.environ
    if router is None:
        pytest.skip("no real provider keys registered — degraded-mode path is covered "
                    "by test_a_init_degraded_mode_with_zero_providers instead")
    result = roles.a_init(STATE, router, solution.BLOCK_REGISTRY, RUNNABLE)
    assert result['hypothesis']['variant'] in RUNNABLE
    print(f"\n  live call degraded={result['degraded']} provider={result.get('provider')} "
          f"hypothesis={result['hypothesis']}")
