"""Bounded context packet builder (ticket #16, V-19).

标准规则第五条的字面要求："Every iteration starts from a bounded context packet, not
an accumulated transcript." 这个模块是那条规则的落地：`build_packet()` 只从
**当前** state 里取"champion 现状 + 最近 N 次迭代摘要 + block registry 现状"，
从不把逐轮的完整对话历史堆进去——迭代 50 的 packet 大小应该和迭代 2 的差不多，
不随迭代数线性增长。

`assert_within_budget()` 在**每次调用**（每个 role 每次真正打给 LLM 之前）都要
过一遍——V-19 明确要求"before every call"，不是"总共检查一次"。
"""
import json

try:
    import tiktoken
    _ENC = tiktoken.get_encoding('cl100k_base')
except Exception:   # 离线/未安装：退化成字符数/4 的粗估，仍然是一个真实上界检查
    _ENC = None

DEFAULT_MAX_TOKENS = 4000
RECENT_HISTORY_WINDOW = 3   # 只带最近 N 次迭代的摘要，不是全部历史


def count_tokens(text: str) -> int:
    if _ENC is not None:
        return len(_ENC.encode(text))
    return max(1, len(text) // 4)


class ContextBudgetExceeded(RuntimeError):
    """packet 序列化后超过 token 上限时抛出——调用方必须在真正打 LLM 之前处理它
    （截断摘要、缩小历史窗口），不能悄悄把超长 packet 发出去。
    """


def _summarize_iteration(row: dict) -> dict:
    """把一条完整的 ledger 行压成"摘要"——只留 role 决策真正用得上的字段，
    不带 proposal_json/checker_results 这类可能很大的东西。这就是"摘要"而不是
    "转录"的具体含义。
    """
    return {
        'run_id': row.get('run_id'), 'hypothesis': row.get('hypothesis'),
        'h_select': row.get('h_select'), 'val_primary': row.get('val_primary'),
        'accepted': row.get('accepted'), 'veto': row.get('veto'),
    }


def build_packet(state: dict, block_registry=None, available_tools=None,
                  recent_history=None, max_tokens: int = DEFAULT_MAX_TOKENS) -> dict:
    """从当前 state（不是完整账本）构造一个 packet。`recent_history` 若给出，
    只取最后 `RECENT_HISTORY_WINDOW` 条并摘要化——调用方（chassis/run_iteration）
    负责不要把整本账本传进来，这个函数只负责"就算传多了，也只用最后几条"。
    """
    history = list(recent_history or [])[-RECENT_HISTORY_WINDOW:]
    packet = {
        'champion': {
            'run_id': state.get('champion_run_id'),
            'val_primary': state.get('champion_val_primary'),
            'h_select': state.get('champion_h_select'),
        },
        'outer_iteration': state.get('outer_iteration', 0),
        'k_inner_width': state.get('k_inner_width'),
        'recent_history': [_summarize_iteration(r) for r in history],
        'block_registry_summary': _summarize_registry(block_registry) if block_registry else None,
        'available_tools': available_tools or [],
    }
    return packet


def _summarize_registry(block_registry: dict) -> dict:
    return {name: {'current': b['current'],
                    'candidate_names': [c['name'] for c in b['candidates']]}
            for name, b in block_registry.items()}


def assert_within_budget(packet: dict, max_tokens: int = DEFAULT_MAX_TOKENS) -> int:
    """序列化 packet，数 token，超预算就抛 ContextBudgetExceeded（不是警告）。
    返回实际 token 数，方便调用方记进 ledger 的 tokens_in 估算。
    """
    text = json.dumps(packet, sort_keys=True, default=str)
    n = count_tokens(text)
    if n > max_tokens:
        raise ContextBudgetExceeded(
            f"packet is {n} tokens, over the {max_tokens}-token ceiling — "
            f"shrink recent_history or the registry summary before calling the LLM")
    return n
