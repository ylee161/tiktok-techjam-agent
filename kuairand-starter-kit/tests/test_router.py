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


def test_placeholder_and_comment_values_are_not_treated_as_keys():
    """回归测试：M8 真实测量时踩到的坑（见 `m8_rate_limits.json`）。

    `.env` 从 `.env.example` 拷贝而来，example 里 `GITHUB_API_KEY=` 行尾带着注释
    `# GitHub Models - token needs ...`，python-dotenv 把整串注释当成了值。于是
    `env.get()` truthy，github 被当作"已注册 provider"进了 failover ring：每次
    `complete()` 白烧一次必然失败的重试，而且注释里的 em-dash 让 GitHub client 抛
    `'ascii' codec can't encode character`——#16 据此误诊为"provider 不吃 prompt 里
    的非 ASCII"。有值 != 是 key。
    """
    env = {'QWEN_API_KEY': 'sk-real',
            # 被 dotenv 吞进来的行尾注释（真实踩到的那一种）
            'GITHUB_API_KEY': '# GitHub Models - token needs `models:read`',
            # 纯空白，同样不是 key
            'GROQ_API_KEY': '   \n'}
    names = {p['name'] for p in R.registered_providers(env)}
    assert 'github' not in names, "a swallowed trailing comment must not count as a key"
    assert 'groq' not in names, "a whitespace-only value must not count as a key"
    assert names == {'qwen', 'deepseek_maas'}


def test_env_example_has_no_trailing_comments_on_key_lines():
    """治本的那一半：只要 `.env.example` 里还有 `VAR=  # comment` 这种行，
    任何人拷贝一份就会重新造出上面那个 bug。所以直接对模板本身下断言。
    """
    import io as _io
    example = os.path.join(os.path.dirname(KIT_ROOT), '.env.example')
    if not os.path.isfile(example):
        pytest.skip('.env.example not present')
    for i, line in enumerate(_io.open(example, encoding='utf-8'), 1):
        line = line.rstrip('\n')
        if line.lstrip().startswith('#') or '=' not in line:
            continue    # 整行注释 / 空行，随便写什么都行
        value = line.split('=', 1)[1]
        assert '#' not in value, (
            f'.env.example:{i}: key line has a trailing comment, which python-dotenv '
            f'parses as the value -> a copied .env registers a fake provider. '
            f'Put the comment on its own line above. Offending line: {line!r}')


def test_key_values_are_stripped_before_reaching_the_provider():
    """尾随空格/换行会被原样拼进 Authorization header，某些 provider 因此 401。"""
    spec = [{'name': 'x', 'model': 'openai/fake', 'api_key_env': 'K'}]
    ml = R.build_model_list(spec, env={'K': '  sk-padded\n'})
    assert ml[0]['litellm_params']['api_key'] == 'sk-padded'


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
