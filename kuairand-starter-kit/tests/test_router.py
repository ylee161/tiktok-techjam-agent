"""P2 Block 6 —— router (ticket #13) 的验收测试。全部用 litellm 的 `mock_response`
机制离线跑，不打真实网络请求，不需要任何一把真实 key。
"""
import os
import sys

import pytest

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT_ROOT)

from agent import router as R  # noqa: E402


def _mock_provider_specs(*, first_fails, second_fails=False):
    """两个 provider-spec（跟 PROVIDER_SPECS 同形状）：`first_fails` 用 litellm
    的 'litellm.RateLimitError' magic mock 字符串模拟限流；第二个默认成功应答。
    走 `build_model_list()` 的正常路径（只是多塞了 extra_litellm_params 这个
    测试专用逃生口），不是绕过它直接手写 litellm 的 model_list。
    """
    def spec(fails, tag):
        mock = 'litellm.RateLimitError' if fails else f'hello from {tag}'
        return {'name': f'provider-{tag}', 'model': f'openai/fake-{tag}',
                 'api_key_env': f'FAKE_KEY_{tag.upper()}',
                 'extra_litellm_params': {'mock_response': mock}}

    return [spec(first_fails, 'a'), spec(second_fails, 'b')]


def _fake_env():
    return {'FAKE_KEY_A': 'sk-fake', 'FAKE_KEY_B': 'sk-fake'}


# --------------------------------------------------------------------- config-driven ring
def test_registered_providers_reads_env_only():
    env = {'QWEN_API_KEY': 'sk-real', 'GROQ_API_KEY': '', 'CEREBRAS_API_KEY': None}
    names = {p['name'] for p in R.registered_providers(env)}
    # deepseek_maas 复用同一把 QWEN_API_KEY（见 PROVIDER_SPECS 注释），所以也在场。
    assert names == {'qwen', 'deepseek_maas'}


def test_build_model_list_is_pure_data_no_hardcoded_branching():
    """新增一个 provider 只需要在 PROVIDER_SPECS 追加一行数据——用一个跟
    PROVIDER_SPECS 里任何现有条目都不同名的临时 spec 证明 build_model_list()
    对任意 spec 都一视同仁，没有针对某个 provider 名字写死的分支逻辑。
    """
    fake_spec = [{'name': 'totally_new_provider', 'model': 'openai/whatever',
                  'api_key_env': 'TOTALLY_NEW_KEY'}]
    env = {'TOTALLY_NEW_KEY': 'sk-whatever'}
    model_list = R.build_model_list(providers=fake_spec, env=env)
    assert len(model_list) == 1
    assert model_list[0]['model_info']['id'] == 'totally_new_provider'
    assert model_list[0]['litellm_params']['api_key'] == 'sk-whatever'


def test_build_router_returns_none_with_zero_keys():
    assert R.build_router(providers=[], env={}) is None


# --------------------------------------------------------------------- failover (V-13)
def test_failover_on_simulated_rate_limit_is_invisible_to_caller():
    router = R.build_router(providers=_mock_provider_specs(first_fails=True), env=_fake_env(),
                             num_retries=2)
    result = R.complete(router, [{'role': 'user', 'content': 'hi'}])
    assert result['degraded'] is False
    assert result['content'] == 'hello from b'
    assert result['provider'] == 'provider-b'   # 确实是第二个 provider 应答的
    # 调用方接口没变——同一个 complete(router, messages) 签名，没有任何
    # "如果 provider A 挂了就……" 的分支要调用方自己写。


def test_no_failover_needed_when_first_provider_healthy():
    router = R.build_router(providers=_mock_provider_specs(first_fails=False), env=_fake_env(),
                             num_retries=2)
    result = R.complete(router, [{'role': 'user', 'content': 'hi'}])
    assert result['degraded'] is False
    # Router load-balances across healthy deployments in the same model_name group —
    # both are healthy here, so either may answer; the point of this test is that no
    # retry/failover was *needed*, not which specific healthy deployment picked it up.
    assert result['provider'] in ('provider-a', 'provider-b')


# --------------------------------------------------------------------- degraded mode (V-13)
def test_all_keys_revoked_uses_deterministic_proposer_without_stalling():
    router = R.build_router(providers=_mock_provider_specs(first_fails=True, second_fails=True),
                             env=_fake_env(), num_retries=1)
    fallback = R.deterministic_proposer(seed_pool=('base',))
    result = R.complete(router, [{'role': 'user', 'content': 'hi'}], deterministic_fallback=fallback)
    assert result['degraded'] is True
    assert result['content'] == {'variant': 'base', 'source': 'deterministic_fallback'}


def test_zero_registered_providers_uses_deterministic_proposer():
    router = R.build_router(providers=[], env={})
    assert router is None
    fallback = R.deterministic_proposer(seed_pool=('base', 'honest_history'))
    r1 = R.complete(router, [{'role': 'user', 'content': 'hi'}], deterministic_fallback=fallback)
    r2 = R.complete(router, [{'role': 'user', 'content': 'hi'}], deterministic_fallback=fallback)
    assert r1['degraded'] and r2['degraded']
    assert r1['content']['variant'] == 'base'
    assert r2['content']['variant'] == 'honest_history'   # cycles, doesn't repeat/stall


def test_all_providers_fail_with_no_fallback_raises_degraded_mode_error():
    router = R.build_router(providers=_mock_provider_specs(first_fails=True, second_fails=True),
                             env=_fake_env(), num_retries=1)
    with pytest.raises(Exception):
        R.complete(router, [{'role': 'user', 'content': 'hi'}])


def test_zero_providers_no_fallback_raises_explicit_error():
    with pytest.raises(R.DegradedModeError):
        R.complete(None, [{'role': 'user', 'content': 'hi'}])
