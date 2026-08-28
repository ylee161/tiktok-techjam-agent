"""Multi-provider LLM router with fallback (ticket #13).

设计要点对齐验收条款：
  - 所有已注册 key 放进同一个 litellm `Router`，同一个 `model_name` 分组
    （`MODEL_GROUP`）——failover 是 litellm Router 内部做的（deployment 冷却 +
    组内重试），调用方只认识 `complete()` 这一个入口，看不到具体是哪个
    provider 应答的（"invisible to the caller"）。
  - 新增一个已注册 provider：在 `PROVIDER_SPECS` 里加一行数据 + 在 `.env` 填
    对应的 key，`complete()`/`build_router()` 都不用改（"config/key entry,
    not a code change"）。
  - 零 key 或全员失败：`complete()` 落到 `deterministic_fallback`（默认是
    `deterministic_proposer()`），跑不停摆，且这次调用被标成 `degraded=True`
    方便 ledger 记录（ledger.py SCHEMA 里没有专门字段，落在 `proposal_json`
    里的 `source` 字段区分）。
"""
import itertools
import logging
import os
import time
from pathlib import Path

from litellm import Router

logger = logging.getLogger(__name__)

# `.env.example`'s own instructions say "copy to .env (gitignored, never committed)".
# `registered_providers()`/`build_router()` read `os.environ`, so that file has to
# actually be loaded into the process env somewhere — do it once here at import time
# rather than expecting every caller (chassis, tests, a plain REPL) to remember to
# `source .env` first. `override=False`: a real shell-exported var always wins over
# the file, so CI/production env injection isn't silently clobbered.
try:
    from dotenv import load_dotenv
    _REPO_ROOT_ENV = Path(__file__).resolve().parent.parent.parent / '.env'
    if _REPO_ROOT_ENV.is_file():
        load_dotenv(_REPO_ROOT_ENV, override=False)
except ImportError:
    pass   # python-dotenv not installed: fall back to whatever's already in os.environ

MODEL_GROUP = 'aura-proposer'

# 每行是一个已知 provider 的 litellm 接线方式。key 从环境变量读——没有值的行
# 会被 registered_providers() 自动跳过，不需要手动注释掉。
# Qwen 走 MaaS 网关的 openai-compatible 模式（.env.example 顶部注释解释了为什么
# 不能用内置的 "dashscope/" 前缀）；DeepSeek 复用同一网关（同一把 key），不是
# litellm 内置的 "deepseek/" provider（那个只认 api.deepseek.com 自己的 key）。
_QWEN_MAAS_BASE = 'https://llm-6in7zy1s7bld9bzl.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1'
PROVIDER_SPECS = [
    {'name': 'qwen', 'model': 'openai/qwen3.7-max', 'api_key_env': 'QWEN_API_KEY',
     'api_base': _QWEN_MAAS_BASE},
    {'name': 'groq', 'model': 'groq/llama-3.3-70b-versatile', 'api_key_env': 'GROQ_API_KEY'},
    {'name': 'cerebras', 'model': 'cerebras/llama3.1-70b', 'api_key_env': 'CEREBRAS_API_KEY'},
    {'name': 'gemini', 'model': 'gemini/gemini-2.0-flash', 'api_key_env': 'GEMINI_API_KEY'},
    {'name': 'openrouter', 'model': 'openrouter/meta-llama/llama-3.3-70b-instruct:free',
     'api_key_env': 'OPENROUTER_API_KEY'},
    {'name': 'github', 'model': 'github/gpt-4o-mini', 'api_key_env': 'GITHUB_API_KEY'},
    # 同一把 Qwen key，网关上的 DeepSeek 模型槽位 —— 供 Block 5 chassis port 的
    # DeepSeek 依赖使用，见 .env.example 底部注释。模型 slug 待在网关上确认。
    {'name': 'deepseek_maas', 'model': 'openai/deepseek-v4-flash', 'api_key_env': 'QWEN_API_KEY',
     'api_base': _QWEN_MAAS_BASE},
]


def _is_real_key(value):
    """一个环境变量有值 != 它是一把可用的 key。

    真实踩到的坑（M8 测量时发现，见 `m8_rate_limits.json`）：`.env` 是从
    `.env.example` 拷来的，而 example 里 `GITHUB_API_KEY=` 那一行后面跟着行尾
    注释 `# GitHub Models — token needs \\`models:read\\``。python-dotenv 把这
    整串注释当成了值，于是 `env.get(...)` truthy，`registered_providers()` 就
    把 github 当成"已注册 provider"塞进 Router 的 ring 里。

    后果有两层，都不是理论上的：
      1. 每次 `complete()` 都会在这个必然失败的 deployment 上白烧一次重试；
      2. 那串注释里的 em-dash 让 GitHub 的 client 抛
         `'ascii' codec can't encode character '\\u2014'` —— #16 把这个错误
         **误诊**成了"GitHub Models provider 不吃 prompt 里的非 ASCII 字符"，
         并据此加了 `discovery._ascii_sanitize` 和一个 ASCII guard test。用一个
         纯 ASCII 的 prompt 复现同样的报错就能证明 prompt 从来不是原因：em-dash
         在 **key 本身** 里。那个 sanitizer 无害且仍然保留（对着免费 provider
         发纯 ASCII 是合理的防御），但真正的病因是这里。

    所以：空白、以 `#` 开头（被吞掉的注释）都不算 key。宁可少认一个 provider，
    也不要把一个必然失败的 deployment 混进 failover ring 里冒充可用容量。
    """
    if not value:
        return False
    v = value.strip()
    return bool(v) and not v.startswith('#')


def registered_providers(env=None):
    env = env if env is not None else os.environ
    return [p for p in PROVIDER_SPECS if _is_real_key(env.get(p['api_key_env']))]


def build_model_list(providers=None, env=None):
    env = env if env is not None else os.environ
    providers = providers if providers is not None else registered_providers(env)
    model_list = []
    for p in providers:
        # `.strip()`：`.env` 里 key 后面的尾随空格/换行会被原样拼进 Authorization
        # header，某些 provider 会因此 401。和 `_is_real_key()` 同一个教训。
        params = {'model': p['model'], 'api_key': env[p['api_key_env']].strip()}
        if p.get('api_base'):
            params['api_base'] = p['api_base']
        # 测试/夹具专用逃生口：一个 spec 想额外塞 litellm_params（比如
        # `mock_response`），加在这里，不需要 build_model_list 认识每一个可能
        # 的 litellm 参数名。生产 provider spec 从不用它。
        params.update(p.get('extra_litellm_params', {}))
        model_list.append({'model_name': MODEL_GROUP, 'litellm_params': params,
                            'model_info': {'id': p['name']}})
    return model_list


def build_router(providers=None, env=None, num_retries=None, **router_kwargs):
    """零已注册 provider 时返回 None —— 调用方（`complete()`）把 None 当作
    "直接进 degraded mode" 的信号，而不是构造一个空 Router 然后让它报错。
    """
    model_list = build_model_list(providers, env)
    if not model_list:
        return None
    n = num_retries if num_retries is not None else max(1, len(model_list) - 1)
    return Router(model_list=model_list, num_retries=n, **router_kwargs)


class DegradedModeError(RuntimeError):
    """所有 provider 都失败、且没给 deterministic_fallback 时抛出。"""


def deterministic_proposer(seed_pool=('honest_history', 'cheat_popularity', 'base')):
    """零 LLM 可用时的兜底提案器 —— 不碰网络，从预置的种子变体池里循环吐提案。
    #16 会把真正的 LLM 提案接进来；这里只保证"一个 key 都不能用时循环也不会
    卡死"（ticket #13 第三条验收条款，V-13）。返回一个可重复调用的闭包。
    """
    cycle = itertools.cycle(seed_pool)

    def _next():
        return {'variant': next(cycle), 'source': 'deterministic_fallback'}
    return _next


def complete(router, messages, deterministic_fallback=None, **kwargs):
    """统一入口。`router=None`（零 key）或本次调用所有 deployment 都失败，就
    退化到 `deterministic_fallback()`；否则走 litellm Router 的正常 completion
    （组内 cooldown + 重试对这里完全透明）。返回统一形状的 dict，调用方不用
    分支处理"这是真 LLM 答案还是兜底答案"，除非它自己想看 `degraded` 字段。
    """
    if router is None:
        if deterministic_fallback is None:
            raise DegradedModeError("no provider keys registered and no fallback given")
        logger.warning("degraded mode: zero registered providers")
        return {'degraded': True, 'content': deterministic_fallback(), 'provider': None,
                'tokens_in': 0, 'tokens_out': 0}
    try:
        resp = router.completion(model=MODEL_GROUP, messages=messages, **kwargs)
        provider_id = getattr(resp, '_hidden_params', {}).get('model_id')
        usage = getattr(resp, 'usage', None)
        # 账本的 tokens_in/tokens_out 字段（V-19 的 cost accounting 那一半）从这里来——
        # degraded 调用没有真实 LLM 用量，是 0，不是 None（None 会被误读成"没测量"）。
        tokens_in = getattr(usage, 'prompt_tokens', 0) if usage else 0
        tokens_out = getattr(usage, 'completion_tokens', 0) if usage else 0
        return {'degraded': False, 'content': resp.choices[0].message.content,
                'provider': provider_id, 'tokens_in': tokens_in, 'tokens_out': tokens_out}
    except Exception as e:
        if deterministic_fallback is None:
            raise
        logger.warning("degraded mode: all providers failed (%s)", e)
        return {'degraded': True, 'content': deterministic_fallback(), 'provider': None,
                'tokens_in': 0, 'tokens_out': 0}


# --------------------------------------------------------------------- M8: TPM/RPM ceilings
def measure_rate_limit(router, provider_id, n_requests=5, messages=None, **kwargs):
    """对着 router 里某一个具体 deployment（`model_info.id == provider_id`）打
    `n_requests` 个最小请求，记录每次的墙钟延迟和是否命中 rate-limit 错误。
    返回粗测的 RPM 上限估计（不是精确压测——只是把"这条防线是未测算术"变成
    "至少有一个真实测量点"，M8 的要求）。router 里没有这个 provider_id 就跳过
    （返回 None），不假装测了一个没接的 provider。
    """
    messages = messages or [{'role': 'user', 'content': 'ping'}]
    ids = {d['model_info']['id'] for d in router.model_list if 'model_info' in d}
    if provider_id not in ids:
        return None
    latencies, errors = [], 0
    for _ in range(n_requests):
        t0 = time.monotonic()
        try:
            router.completion(model=MODEL_GROUP, messages=messages,
                               model_info={'id': provider_id}, **kwargs)
        except Exception:
            errors += 1
        latencies.append(time.monotonic() - t0)
    mean_latency = sum(latencies) / len(latencies) if latencies else float('inf')
    return {
        'provider_id': provider_id, 'n_requests': n_requests, 'errors': errors,
        'mean_latency_s': mean_latency,
        'estimated_rpm_ceiling': (60.0 / mean_latency) if mean_latency > 0 else None,
    }
