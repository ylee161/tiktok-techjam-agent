"""discovery —— ticket #17：把 solution.py 里 `censored_watch_time_head` 的
`seed_hypothesis` 文本变成一个真的跑起来的候选，全过程只喂给 LLM 那段种子文本，
从不喂 `censored_head.py`（那是 P1 为了测成本写的，本文件故意不 import 它）。

三步，每一步都是真调用，不是摆设：
  1. `run_discovery()` —— 多轮工具调用循环：LLM 先说"为什么调用"（reasoning），
     再看到 `tools.test_label_hypothesis()` / `tools.measure_exposure_gap()` 的真实
     返回值——这个顺序本身就是 ticket #17 "ledger shows the hypothesis before the
     agreement rate" 的字面落地（`trace` 列表里 'hypothesis' 条目排在对应的
     'tool_result' 条目前面），最后提出一段候选代码。
  2. `_sanity_check_and_repair()` —— 真的跑一次（fold A，便宜），失败就把
     stderr 喂回 LLM 要求修复，最多 `max_repair_attempts` 次——复用 #14 的
     error 分类（V-12），不是新发明一套。
  3. `discover_and_build_score_fn()` —— 把验证过至少能跑的代码包成
     `harness.evaluate_candidate(score_fn=...)` 认识的形状
     （`agent/model_runner.make_score_fn()`）。

跟其它角色一样：degraded mode（零 key / 全员失败）不让循环卡死，但也不伪装成
真的发现——退化桩代码是一个永远打不赢 champion 的常数预测器（见
`_DEGRADED_STUB_CODE`），degraded=True 会一路带到 ledger 行里。
"""
import json
import logging
import re

from agent import model_runner
from agent import prompts
from agent import router as R

logger = logging.getLogger(__name__)

MAX_TOOL_CALLS = 4
MAX_REPAIR_ATTEMPTS = 3
LLM_CALL_TIMEOUT_S = 45   # per-request cap passed to litellm -- without this, a stalled
                           # provider + litellm Router's own retry/backoff can hang a
                           # single R.complete() call for many minutes with zero visible
                           # progress (observed running the real #17 pipeline). 45s (not
                           # a tighter value): real observed per-call latency on these
                           # free-tier providers varies enough that 30s produced
                           # spurious timeouts on calls that would have succeeded given
                           # a few more seconds -- also observed running this pipeline.

_DEGRADED_STUB_CODE = (
    "import numpy as np\n\n"
    "def fit_predict(train_rows, score_rows, seed=0):\n"
    "    # degraded mode: no LLM available to author a real candidate. A constant\n"
    "    # score can never beat the champion on val_primary -- by design, not by\n"
    "    # accident: a degraded run must not silently masquerade as a discovery.\n"
    "    return np.full(len(score_rows), 0.5, dtype=np.float64)\n"
)

DISCOVERY_TOOLS = ('test_label_hypothesis', 'measure_exposure_gap')


def _parse_json_or_none(text):
    if not isinstance(text, str):
        return text if isinstance(text, dict) else None
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        start, end = text.find('{'), text.rfind('}')
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                return None
        return None


def _extract_fenced_code_proposal(text):
    """Fallback for when the model's `propose_code` response isn't valid JSON.
    Real bug, hit running #17 against real providers: a full Python module
    (docstrings, quotes, newlines) escaped correctly inside a single JSON string
    is genuinely hard for a free-tier model to produce reliably over several
    turns -- every reformat retry failing here, even though the model clearly
    understood the task (see the real trace in issue #17: four well-grounded
    tool calls, then repeated JSON escaping failures on the code itself).
    Models are extensively trained on markdown code fences; extracting one
    directly is far more robust than demanding perfectly-escaped JSON for
    multi-line code. Returns `{'code': ..., 'description': ...}` or None.
    """
    if not isinstance(text, str):
        return None
    m = re.search(r'```(?:python)?\s*\n(.*?)\n```', text, re.DOTALL)
    if not m:
        return None
    code = m.group(1)
    if 'fit_predict' not in code:
        return None
    before = text[:m.start()].strip()
    after = text[m.end():].strip()
    description = (before or after or 'agent-authored candidate (extracted from a code fence)')[:300]
    return {'code': code, 'description': description}


_ASCII_REPLACEMENTS = {
    '—': '-', '–': '-',              # em dash, en dash
    '‘': "'", '’': "'",              # curly single quotes
    '“': '"', '”': '"',              # curly double quotes
    '…': '...',                            # ellipsis
}


def _ascii_sanitize(text):
    """Real bug, hit running #17 against real providers: GitHub Models' litellm
    provider raises `'ascii' codec can't encode character` on a plain em-dash
    (issue #16 found the same class of bug in *static* prompt/corpus text and
    fixed it there with an ASCII-only guard test). This loop's multi-turn
    conversation is a code path Block 8 never had: the model's OWN prior reply
    (which can contain any punctuation an LLM naturally uses) gets echoed back
    into a later request, which the router may route to a different provider --
    so static-text linting alone can't cover it. Sanitize anything we echo back
    instead of trusting either the model's output or which provider answers next.
    """
    if not isinstance(text, str):
        return text
    for bad, good in _ASCII_REPLACEMENTS.items():
        text = text.replace(bad, good)
    return text.encode('ascii', errors='replace').decode('ascii')


def _call_tool(tool_name, args, data_dir):
    import tools   # local import: keep tools.py's "no agent/LLM import" property honest
    if tool_name == 'test_label_hypothesis':
        return tools.test_label_hypothesis(args.get('expr', 'False'), data_dir=data_dir)
    if tool_name == 'measure_exposure_gap':
        return tools.measure_exposure_gap(data_dir=data_dir)
    raise ValueError(f"unknown tool {tool_name!r}")


# --------------------------------------------------------------------- step 1: tool-grounded discovery
def run_discovery(router, seed_hypothesis, data_dir, max_tool_calls=MAX_TOOL_CALLS, **complete_kwargs):
    """Multi-turn loop. Returns a dict with `code`, `description`, `trace` (ordered list
    of hypothesis/tool_call/tool_result/code_proposal entries), token totals, `degraded`,
    `provider`.
    """
    complete_kwargs.setdefault('timeout', LLM_CALL_TIMEOUT_S)
    system = prompts.SYSTEM_PROMPTS['A_discover']
    packet = {'seed_proposal': seed_hypothesis, 'available_tools':
              [t for t in prompts.AVAILABLE_TOOLS_DESCRIPTION if t['name'] in DISCOVERY_TOOLS]}
    messages = [
        {'role': 'system', 'content': system},
        {'role': 'user', 'content': json.dumps(packet, sort_keys=True)},
    ]
    trace = []
    tokens_in = tokens_out = 0
    tool_calls_made = 0
    degraded_any = False
    provider = None

    def fallback():
        return {'action': 'propose_code', 'code': _DEGRADED_STUB_CODE,
                'description': 'degraded mode: no LLM available'}

    max_reformat_retries = 3   # a real (non-degraded) reply that fails to parse, or tries
                                # to call a tool after exhausting the tool-call budget, gets
                                # a real chance to correct itself before this is treated as
                                # degraded -- neither case is the same thing as "no LLM"
    reformat_retries_left = max_reformat_retries

    for _turn in range(max_tool_calls + 2 + max_reformat_retries):
        result = R.complete(router, messages, deterministic_fallback=fallback, **complete_kwargs)
        provider = provider or result.get('provider')
        tokens_in += result.get('tokens_in', 0)
        tokens_out += result.get('tokens_out', 0)
        parsed = result['content'] if result['degraded'] else _parse_json_or_none(result['content'])

        if not isinstance(parsed, dict) and not result['degraded']:
            # Strict JSON parse failed -- before treating this as unusable, check for
            # a fenced code block with a real fit_predict in it. See
            # `_extract_fenced_code_proposal()`'s docstring: this is a real, observed
            # failure mode (correct reasoning, JSON-escaping the code itself is what
            # breaks), not a hypothetical.
            fenced = _extract_fenced_code_proposal(result['content'])
            if fenced is not None:
                parsed = {'action': 'propose_code', **fenced}

        redirect_msg = None
        if not isinstance(parsed, dict) or 'action' not in parsed:
            redirect_msg = ('your last response was not the required strict-JSON action object. '
                             'Respond again with ONLY a JSON object matching the '
                             '{"action": "call_tool", ...} or {"action": "propose_code", ...} '
                             'shape - no prose, no markdown fences.')
        elif parsed.get('action') == 'call_tool' and tool_calls_made >= max_tool_calls:
            # It still wants to investigate, but it's out of tool-call budget -- tell
            # it so explicitly rather than silently discarding a genuine attempt as if
            # it were unusable. Without this, a model that used its full tool budget
            # productively (see issue #17's real run) gets thrown away on the very
            # next turn for trying to call one more tool it doesn't know it's out of.
            redirect_msg = (f"you have used all {max_tool_calls} of your tool calls. You must "
                             f"now respond with {{\"action\": \"propose_code\", \"code\": ..., "
                             f"\"description\": ...}} - no more call_tool actions.")

        if redirect_msg is not None:
            if result['degraded'] or reformat_retries_left <= 0:
                logger.warning("A_discover produced an unusable response (%r); falling back", parsed)
                parsed = fallback()
                degraded_any = True
            else:
                # A real reply came back but needs correcting -- give it a real chance
                # to comply instead of silently discarding a genuine attempt as if no
                # LLM had answered at all.
                reformat_retries_left -= 1
                messages.append({'role': 'assistant', 'content': _ascii_sanitize(str(result['content']))})
                messages.append({'role': 'user', 'content': json.dumps({'error': redirect_msg})})
                continue

        degraded_any = degraded_any or result['degraded']

        if parsed['action'] == 'call_tool' and tool_calls_made < max_tool_calls:
            tool_name = parsed.get('tool')
            # The stated `reasoning` is logged BEFORE the tool result -- this ordering
            # is the literal V-23/#17 requirement ("ledger shows the hypothesis before
            # the agreement rate"): the model commits to *why* it's calling the tool
            # first, the empirical answer only lands in the trace after.
            trace.append({'type': 'hypothesis', 'text': parsed.get('reasoning', '')})
            trace.append({'type': 'tool_call', 'tool': tool_name, 'args': parsed.get('args', {})})
            try:
                tool_result = _call_tool(tool_name, parsed.get('args', {}) or {}, data_dir)
            except Exception as e:
                tool_result = f"tool error: {e}"
            trace.append({'type': 'tool_result', 'tool': tool_name, 'result': tool_result})
            tool_calls_made += 1
            assistant_echo = result['content'] if not result['degraded'] else json.dumps(parsed)
            messages.append({'role': 'assistant', 'content': _ascii_sanitize(str(assistant_echo))})
            messages.append({'role': 'user', 'content': json.dumps({'tool_result': tool_result})})
            continue

        code = parsed.get('code') if parsed.get('action') == 'propose_code' else None
        if not code:
            code = _DEGRADED_STUB_CODE
            degraded_any = True
        trace.append({'type': 'code_proposal', 'description': parsed.get('description', '')})
        return {'code': code, 'description': parsed.get('description', 'agent-authored candidate'),
                'trace': trace, 'tool_calls_made': tool_calls_made, 'degraded': degraded_any,
                'provider': provider, 'tokens_in': tokens_in, 'tokens_out': tokens_out}

    trace.append({'type': 'code_proposal', 'description': 'exhausted discovery turns'})
    return {'code': _DEGRADED_STUB_CODE, 'description': 'exhausted discovery turns without a proposal',
            'trace': trace, 'tool_calls_made': tool_calls_made, 'degraded': True,
            'provider': provider, 'tokens_in': tokens_in, 'tokens_out': tokens_out}


# --------------------------------------------------------------------- step 2: sanity check + repair
def repair_code_with_llm(router, code, error_category, stderr, **complete_kwargs):
    complete_kwargs.setdefault('timeout', LLM_CALL_TIMEOUT_S)
    messages = [
        {'role': 'system', 'content': prompts.SYSTEM_PROMPTS['A_discover_repair']},
        {'role': 'user', 'content': json.dumps({
            'previous_code': _ascii_sanitize(code),
            'error_category': error_category,
            'stderr_tail': _ascii_sanitize((stderr or '')[-3000:])})},
    ]
    fallback = lambda: {'code': code}   # can't repair without an LLM -- caller sees no change, gives up
    result = R.complete(router, messages, deterministic_fallback=fallback, **complete_kwargs)
    parsed = result['content'] if result['degraded'] else _parse_json_or_none(result['content'])
    new_code = (parsed or {}).get('code') or code
    return new_code, result


def _sanity_check_and_repair(router, code, data_dir, train_window, score_window,
                              max_repair_attempts=MAX_REPAIR_ATTEMPTS, timeout=None):
    """Runs `code` once (cheap: one fold, no unbiased scoring). On failure, feeds the
    stderr back to the LLM and retries, up to `max_repair_attempts` times. Returns
    `(final_code, ok, error_category, tokens_in, tokens_out)`.
    """
    tokens_in = tokens_out = 0
    current = code
    for attempt in range(1, max_repair_attempts + 1):
        out, cat, result = model_runner.run_fold(current, data_dir, train_window, score_window,
                                                   seed=0, need_unbiased=False, timeout=timeout)
        if cat == 'none':
            return current, True, 'none', tokens_in, tokens_out
        logger.warning("discovery sanity check attempt %d/%d failed (%s)",
                        attempt, max_repair_attempts, cat)
        if attempt < max_repair_attempts:
            new_code, llm_result = repair_code_with_llm(router, current, cat, result.stderr)
            tokens_in += llm_result.get('tokens_in', 0)
            tokens_out += llm_result.get('tokens_out', 0)
            if new_code == current:
                break   # repair produced no change (degraded or LLM gave up) -- no point retrying
            current = new_code
    return current, False, cat, tokens_in, tokens_out


# --------------------------------------------------------------------- step 3: full pipeline
def discover_and_build_score_fn(router, seed_hypothesis, data_dir, train_window, score_window,
                                 max_tool_calls=MAX_TOOL_CALLS,
                                 max_repair_attempts=MAX_REPAIR_ATTEMPTS, timeout=None,
                                 **complete_kwargs):
    """The full #17 pipeline. Returns a dict:
      score_fn        -- ready for `harness.evaluate_candidate(score_fn=...)`, or None
                          if no runnable candidate was produced
      code, description, trace, degraded, provider, tokens_in, tokens_out
      repair_attempts, error_category ('none' on success)
    """
    disc = run_discovery(router, seed_hypothesis, data_dir, max_tool_calls=max_tool_calls,
                          **complete_kwargs)
    code, ok, cat, r_tokens_in, r_tokens_out = _sanity_check_and_repair(
        router, disc['code'], data_dir, train_window, score_window,
        max_repair_attempts=max_repair_attempts, timeout=timeout)

    out = {
        'code': code, 'description': disc['description'], 'trace': disc['trace'],
        'degraded': disc['degraded'], 'provider': disc['provider'],
        'tokens_in': disc['tokens_in'] + r_tokens_in, 'tokens_out': disc['tokens_out'] + r_tokens_out,
        'repair_attempts': max_repair_attempts if not ok else None,
        'error_category': 'none' if ok else cat,
        'score_fn': None,
    }
    if ok:
        out['score_fn'] = model_runner.make_score_fn(code, data_dir, timeout=timeout)
    return out
