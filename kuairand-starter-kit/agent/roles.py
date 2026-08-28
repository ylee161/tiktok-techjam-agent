"""六个角色（+ 可选第七个）的调用封装（ticket #16）。每个角色：

  1. 用 `context_packet.build_packet()` 从**当前 state**（不是累积转录）构造 packet
  2. `context_packet.assert_within_budget()` 在**每次调用前**检查 token 上限（V-19）
  3. 用 `agent.router.complete()` 真的打一次 LLM（走 #13 的 failover/degraded 机制）
  4. 解析返回内容——JSON 角色（A_init/A_coder/A_ens_planner）解析失败就退化到
     `router.deterministic_proposer()` 的同一个池子，不抛异常把整个循环打断
"""
import json
import logging

from agent import context_packet as CP
from agent import prompts
from agent import router as R

logger = logging.getLogger(__name__)


def _call(role_name, packet, router, deterministic_fallback=None, max_tokens=CP.DEFAULT_MAX_TOKENS,
          **complete_kwargs):
    system = prompts.SYSTEM_PROMPTS[role_name]
    packet_tokens = CP.assert_within_budget(packet, max_tokens=max_tokens)   # 每次调用前都查 —— V-19
    messages = [
        {'role': 'system', 'content': system},
        {'role': 'user', 'content': json.dumps(packet, sort_keys=True, default=str)},
    ]
    result = R.complete(router, messages, deterministic_fallback=deterministic_fallback,
                         **complete_kwargs)
    result['packet_tokens'] = packet_tokens
    result['role'] = role_name
    return result


def _parse_json_or_none(text):
    if not isinstance(text, str):
        return text if isinstance(text, dict) else None
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        # LLM 输出常常在 JSON 前后带解释性文字；尝试抓第一个 {...} 块。
        start, end = text.find('{'), text.rfind('}')
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                return None
        return None


# --------------------------------------------------------------------- A_retriever
def a_retriever(state, router, focus_hint='', **kw):
    packet = CP.build_packet(state, available_tools=prompts.AVAILABLE_TOOLS_DESCRIPTION)
    packet['corpus'] = prompts.LOCAL_CORPUS   # 只在这一个角色的 packet 里带语料——其余角色不需要
    packet['focus_hint'] = focus_hint
    fallback = lambda: {'relevant_ids': [], 'synthesis': 'no LLM available'}
    return _call('A_retriever', packet, router, deterministic_fallback=fallback, **kw)


# --------------------------------------------------------------------- A_init
def a_init(state, router, block_registry, runnable_variants, **kw):
    packet = CP.build_packet(state, block_registry=block_registry,
                              available_tools=prompts.AVAILABLE_TOOLS_DESCRIPTION)
    packet['runnable_variants'] = runnable_variants
    fallback_pool = R.deterministic_proposer(seed_pool=tuple(runnable_variants))
    result = _call('A_init', packet, router, deterministic_fallback=fallback_pool, **kw)
    parsed = result['content'] if result['degraded'] else _parse_json_or_none(result['content'])
    if not parsed or parsed.get('variant') not in runnable_variants:
        logger.warning("A_init produced an unusable hypothesis (%r); falling back to deterministic pool",
                        parsed)
        parsed = fallback_pool()
    result['hypothesis'] = {'variant': parsed['variant'],
                             'description': parsed.get('description', parsed['variant'])}
    return result


# --------------------------------------------------------------------- A_ablation
def a_ablation(state, router, ablation_result, **kw):
    packet = CP.build_packet(state)
    packet['ablation_rows'] = ablation_result['rows']
    # Without a fallback, a zero-key ring or an all-providers-down call would raise
    # here and take the whole outer iteration down with it — every other role has a
    # degraded-mode answer; this one needs one too (same "never stall the loop" logic
    # #13's deterministic_proposer exists for). The fallback just names the block with
    # the largest measured |delta_h_select| — a real, if unreasoned-about, answer.
    def fallback():
        rows = [r for r in ablation_result['rows'] if r.get('delta_h_select') is not None]
        best = max(rows, key=lambda r: abs(r['delta_h_select']), default=None)
        target = best['block'] if best else 'features'
        return f"no LLM available; largest measured delta is in the {target!r} block"
    return _call('A_ablation', packet, router, deterministic_fallback=fallback, **kw)


# --------------------------------------------------------------------- A_coder
def a_coder(state, router, hypothesis_text, runnable_variants, **kw):
    packet = CP.build_packet(state)
    packet['hypothesis_text'] = hypothesis_text
    packet['runnable_variants'] = runnable_variants
    fallback_pool = R.deterministic_proposer(seed_pool=tuple(runnable_variants))
    result = _call('A_coder', packet, router, deterministic_fallback=fallback_pool, **kw)
    parsed = result['content'] if result['degraded'] else _parse_json_or_none(result['content'])
    if not parsed or parsed.get('variant') not in runnable_variants:
        parsed = fallback_pool()
    result['hypothesis'] = {'variant': parsed['variant'],
                             'description': parsed.get('description', parsed['variant'])}
    return result


# --------------------------------------------------------------------- A_debugger
def a_debugger(state, router, error_category, **kw):
    packet = CP.build_packet(state)
    packet['error_category'] = error_category
    fallback = lambda: {'remediation': f"no LLM available; generic retry for {error_category}"}
    return _call('A_debugger', packet, router, deterministic_fallback=fallback, **kw)


# --------------------------------------------------------------------- A_ens_planner
def a_ens_planner(state, router, finalists, **kw):
    packet = CP.build_packet(state)
    packet['finalists'] = finalists
    fallback = lambda: {'plan': 'single_best', 'reasoning': 'no LLM available; default to safest choice'}
    result = _call('A_ens_planner', packet, router, deterministic_fallback=fallback, **kw)
    parsed = result['content'] if result['degraded'] else _parse_json_or_none(result['content'])
    result['plan'] = parsed if parsed else fallback()
    return result


# --------------------------------------------------------------------- A_summarize (optional 7th)
def a_summarize(state, router, recent_history, **kw):
    packet = {'recent_history': recent_history}
    fallback = lambda: f"{len(recent_history)} recent iterations, no LLM available for summary"
    return _call('A_summarize', packet, router, deterministic_fallback=fallback,
                 max_tokens=CP.DEFAULT_MAX_TOKENS, **kw)
