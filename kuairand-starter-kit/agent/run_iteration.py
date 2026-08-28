"""run_iteration() —— ticket #15 的核心交付：一次真实的外层迭代，从 hypothesis
到 evaluate_candidate() 打分到 champion 更新，全部真跑（`harness.evaluate_candidate`
真的训练 FM，不是假数据）。唯一还没接真的地方是 hypothesis 的**来源**——这里接受
一个 stubbed/fixture hypothesis（下面的 `SEED_HYPOTHESIS_POOL`），#16 会把它换成
`agent.router.complete()` 的真实 LLM 输出；`run_iteration()` 本身的契约（parent
run + hypothesis -> 新 run_id -> ledger 行 -> champion 更新）不因此改变。
"""
import itertools
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import harness  # noqa: E402
import ledger as _ledger  # noqa: E402

from agent import loop_guard, model_runner  # noqa: E402

logger = logging.getLogger(__name__)

# #15 验收条款里的 "stubbed/fixture hypothesis"：循环喂 harness.py 里*已经实现*的
# feature variant。censored_watch_time_head / listwise / sequence_head（solution.py
# 里 staged 的三个真候选）在这里故意不出现——它们没有可运行的实现，用它们当
# fixture 会假装 run_iteration() 验证过还不存在的代码路径。
SEED_HYPOTHESIS_POOL = (
    {'variant': 'honest_history', 'description': 'per-user history count, honest per-fold snapshot'},
    {'variant': 'base', 'description': 're-confirm the fm floor (no feature change)'},
)


def seed_champion_floor(data_dir, ledger_path=None, **eval_kwargs):
    """V-21：iteration 0 的 champion 是未修改的 fm baseline，`run_id='0'`，
    `parent_run_id=None`。用 harness 自己的口径（`evaluate_candidate(variant='base')`）
    跑一次，而不是照抄 `baseline_scores.json` 里独立测出的数字——这样往后每一次
    候选比较，都是跟"同一套训练/评分流程下的 fm"比，不是跟一个可能用了不同
    epoch/lr 设置的历史数字比。
    """
    result = harness.evaluate_candidate(
        data_dir, variant='base', fold_scheme='production', run_id='0', parent_run_id=None,
        phase='INIT', iteration=0, hypothesis='fm baseline (champion floor)',
        ledger_path=ledger_path, **eval_kwargs)
    return {
        'champion_run_id': '0', 'champion_h_B': result['h_B'],
        'champion_val_primary': result['val_primary'], 'champion_unbiased': result['unbiased'],
        'champion_h_select': result['h_select'], 'fm_seed_result': result,
    }


def run_iteration(data_dir, hypothesis, state, ledger_path=None, run_id=None,
                   phase='REFINEMENT', **eval_kwargs):
    """一次外层迭代。`hypothesis` 是 `{'variant': <harness.py 已知的 variant 名>,
    'description': ...}`；`state` 至少要有 `champion_run_id`/`champion_h_B`/
    `champion_val_primary`/`champion_unbiased`（`seed_champion_floor()` 的返回值
    可以直接摊平进 state）。champion 只在新 run 的 val_primary 超过
    `champion_val_primary + ε` **且没被 veto** 时才更新（veto=True 直接不接受，
    不看分数——"never cut the veto"是标准规则）；否则保留原 champion，不是报错。
    """
    variant = hypothesis['variant']
    run_id = run_id or _ledger.new_run_id()
    parent_run_id = state.get('champion_run_id')
    iteration = state.get('outer_iteration', 0)

    result = harness.evaluate_candidate(
        data_dir, variant=variant, fold_scheme='production',
        champion_h_B=state.get('champion_h_B'), champion_unbiased=state.get('champion_unbiased'),
        run_id=run_id, parent_run_id=parent_run_id, phase=phase, iteration=iteration,
        hypothesis=hypothesis.get('description', variant), ledger_path=ledger_path, **eval_kwargs)

    replace = (
        result['veto'] is not True
        and loop_guard.champion_should_replace(result['val_primary'],
                                                state.get('champion_val_primary', float('-inf')))
    )
    if replace:
        state['champion_run_id'] = run_id
        state['champion_h_B'] = result['h_B']
        state['champion_val_primary'] = result['val_primary']
        state['champion_unbiased'] = result['unbiased']

    converged = loop_guard.record_delta_and_check_convergence(state, result['h_select'])

    return {
        'run_id': run_id, 'parent_run_id': parent_run_id, 'phase': phase, 'iteration': iteration,
        'hypothesis': hypothesis.get('description', variant), 'h_select': result['h_select'],
        'val_primary': result['val_primary'], 'veto': result['veto'], 'accepted': replace,
        'converged': converged, 'error_category': 'none', 'harness_result': result,
        # evaluate_candidate() already wrote its own ledger row above when ledger_path
        # was given -- chassis.run() must not append a second, differently-shaped row
        # under the same run_id (real bug, found running #18 for real; see
        # chassis._log_if_not_already()'s docstring).
        '_already_logged': ledger_path is not None,
    }


def make_iteration_fn(data_dir, hypothesis_pool=SEED_HYPOTHESIS_POOL, ledger_path=None,
                       **eval_kwargs):
    """把 `run_iteration()` 包成 `agent.chassis.run()` 要的 `iteration_fn(state) ->
    dict` 形状。`hypothesis_pool` 循环喂——这是 #15 的 fixture 路径。
    `make_live_iteration_fn()`（下面）是 #16 的真实路径：同一个 `run_iteration()`
    契约，hypothesis 来源换成一次真实 LLM 调用，不是循环器。
    """
    cycle = itertools.cycle(hypothesis_pool)

    def _fn(state):
        return run_iteration(data_dir, next(cycle), state, ledger_path=ledger_path, **eval_kwargs)
    return _fn


# --------------------------------------------------------------------- #16: live LLM hypothesis source
def make_live_iteration_fn(data_dir, router, block_registry, runnable_variants=None,
                            ledger_path=None, **eval_kwargs):
    """#16 的交付：把 hypothesis 来源从 `SEED_HYPOTHESIS_POOL` 循环器换成
    `agent.roles.a_init()` 的一次真实 LLM 调用（走 #13 的 router，rate-limit 时
    自动 failover，全员失败时退化到 `router.deterministic_proposer()`——不管
    LLM 端发生什么，`run_iteration()` 后面的契约都不变，"no stub left in the
    path" 指的是 hypothesis 的*来源*不再是写死的池子，不是"永远拿到 LLM 答案"）。
    """
    from agent import roles   # 延迟 import：避免 chassis/run_iteration 的最小依赖链
    # 拉 solution.py 拉着 harness/firewall 依赖，只有真的要走 live 路径的调用方才付这个代价
    if runnable_variants is None:
        import solution
        runnable_variants = [c['name'] for c in solution.BLOCK_REGISTRY['features']['candidates']
                              if c['implemented']]

    def _fn(state):
        init_result = roles.a_init(state, router, block_registry, runnable_variants)
        hypothesis = init_result['hypothesis']
        row = run_iteration(data_dir, hypothesis, state, ledger_path=ledger_path,
                             phase=state.get('phase', 'REFINEMENT'),
                             tokens_in=init_result.get('tokens_in', 0),
                             tokens_out=init_result.get('tokens_out', 0), **eval_kwargs)
        row['llm_degraded'] = init_result['degraded']
        row['llm_provider'] = init_result.get('provider')
        return row
    return _fn


def make_full_live_iteration_fn(data_dir, router, block_registry, runnable_variants=None,
                                 ledger_path=None, **eval_kwargs):
    """#16's own ticket wording (issue #16, not just the CHECKLIST summary): "A_ablation
    reads a real ablation table ... and produces a targeting decision", then "A_coder
    produces a real diff ... replacing the ticket 15 stub", and "token/cost accounting
    for each call appears in the ledger row". This is that fuller chain:
    factorial_ablation() (real training, computed once and cached per iteration_fn
    instance — re-running it every single outer iteration would mean 2 extra real FM
    trains per iteration just to decide where to look next, which the ticket doesn't
    ask for) -> A_ablation (targeting decision) -> A_coder (turns the decision into a
    concrete runnable variant) -> run_iteration(), with both calls' token usage summed
    into the ledger row's tokens_in/tokens_out.
    """
    from agent import roles
    if runnable_variants is None:
        import solution as _solution
        runnable_variants = [c['name'] for c in _solution.BLOCK_REGISTRY['features']['candidates']
                              if c['implemented']]

    cache = {}

    def _fn(state):
        if 'ablation' not in cache:
            import solution as _solution
            cache['ablation'] = _solution.factorial_ablation(
                data_dir, champion_h_B=state.get('champion_h_B'),
                champion_unbiased=state.get('champion_unbiased'), **eval_kwargs)
        ablation_call = roles.a_ablation(state, router, cache['ablation'])
        targeting_text = (ablation_call['content'] if not ablation_call['degraded']
                           else str(ablation_call['content']))

        coder_call = roles.a_coder(state, router, targeting_text, runnable_variants)
        hypothesis = coder_call['hypothesis']

        tokens_in = ablation_call.get('tokens_in', 0) + coder_call.get('tokens_in', 0)
        tokens_out = ablation_call.get('tokens_out', 0) + coder_call.get('tokens_out', 0)

        row = run_iteration(data_dir, hypothesis, state, ledger_path=ledger_path,
                             phase=state.get('phase', 'REFINEMENT'),
                             tokens_in=tokens_in, tokens_out=tokens_out, **eval_kwargs)
        row['llm_degraded'] = coder_call['degraded']
        row['llm_provider'] = coder_call.get('provider')
        row['ablation_degraded'] = ablation_call['degraded']
        row['ablation_provider'] = ablation_call.get('provider')
        return row
    return _fn


# --------------------------------------------------------------------- #17: discovered model candidate
def make_discovery_iteration_fn(data_dir, router, seed_hypothesis, ledger_path=None,
                                 max_tool_calls=4, max_repair_attempts=3, **eval_kwargs):
    """#17's own hypothesis source: `agent.discovery`'s tool-grounded code-authoring
    loop, targeting the model block's seeded `censored_watch_time_head` proposal.
    Unlike `make_full_live_iteration_fn()` (which only ever *picks* among
    already-implemented feature variants), this can produce a genuinely new candidate
    that has never run before. `run_iteration()`'s champion-replace contract (only
    accept on beating fm + epsilon on val_primary, never on a vetoed candidate) is
    unchanged -- this function only supplies where the candidate itself comes from.

    Discovery runs once, at construction time, not once per call -- #17 asks for
    "the agent's own iteration" (singular), not a cycling proposer. The returned
    `_fn` evaluates that one candidate against `state` when called.
    """
    from agent import discovery

    built = discovery.discover_and_build_score_fn(
        router, seed_hypothesis, data_dir, harness.PRODUCTION_FOLDS['A']['train'],
        harness.PRODUCTION_FOLDS['A']['score'], max_tool_calls=max_tool_calls,
        max_repair_attempts=max_repair_attempts)

    def _fn(state):
        run_id = _ledger.new_run_id()
        parent_run_id = state.get('champion_run_id')
        iteration = state.get('outer_iteration', 0)

        if built['score_fn'] is None:
            # Discovery never produced a runnable candidate after every repair
            # attempt -- log the failure as its own ledger row (V-12's "runs,
            # doesn't crash" contract) and leave the champion untouched, exactly
            # like a vetoed or losing candidate would.
            row = _ledger.make_row(
                run_id=run_id, parent_run_id=parent_run_id, phase='DISCOVERY',
                iteration=iteration, hypothesis=built['description'],
                proposal_json={'trace': built['trace'], 'variant': 'agent_censored_head',
                                'code': built['code']},
                tokens_in=built['tokens_in'], tokens_out=built['tokens_out'],
                error_category=built['error_category'], accepted=False)
            if ledger_path:
                _ledger.append(ledger_path, row)
            return {'run_id': run_id, 'parent_run_id': parent_run_id, 'phase': 'DISCOVERY',
                    'iteration': iteration, 'hypothesis': built['description'],
                    'h_select': None, 'val_primary': None, 'veto': None, 'accepted': False,
                    'converged': False, 'error_category': built['error_category'],
                    'llm_degraded': built['degraded'], 'llm_provider': built['provider'],
                    'trace': built['trace'], 'discovery_code': built['code'],
                    '_already_logged': bool(ledger_path)}

        try:
            result = harness.evaluate_candidate(
                data_dir, variant='agent_censored_head', fold_scheme='production',
                score_fn=built['score_fn'], champion_h_B=state.get('champion_h_B'),
                champion_unbiased=state.get('champion_unbiased'), run_id=run_id,
                parent_run_id=parent_run_id, phase='DISCOVERY', iteration=iteration,
                hypothesis=built['description'], tokens_in=built['tokens_in'],
                tokens_out=built['tokens_out'], ledger_path=ledger_path, **eval_kwargs)
        except model_runner.AgentCodeFoldError as e:
            # discovery 只在 **fold A** 上验证过这段代码跑得通；evaluate_candidate()
            # 还要在 fold B（两倍训练数据）和 unbiased log 上再跑它。在 A 上收敛
            # 不代表在 B 上收敛——真实踩到过：`overflow encountered in multiply`
            # 之后 predict_unbiased 返回空数组，IndexError。
            #
            # 这一支之前不存在，异常直接冒泡出 `_fn`，把整个外层迭代打崩：champion
            # floor 不更新、ledger 一行不写、V-12 的 "runs, doesn't crash" 契约被
            # 完全绕过。**"代码在某一折上跑挂了"是候选自己的失败，不是流水线的失败**
            # ——和上面 `score_fn is None` 那一支同样处理：记一行带 error_category
            # 的账，champion 原封不动，循环继续。
            logger.warning("agent candidate failed on a later fold (%s): %s",
                            e.error_category, e)
            row = _ledger.make_row(
                run_id=run_id, parent_run_id=parent_run_id, phase='DISCOVERY',
                iteration=iteration, hypothesis=built['description'],
                proposal_json={'trace': built['trace'], 'variant': 'agent_censored_head',
                                'code': built['code'], 'fold_failure': str(e)[-2000:]},
                tokens_in=built['tokens_in'], tokens_out=built['tokens_out'],
                error_category=e.error_category, accepted=False)
            if ledger_path:
                _ledger.append(ledger_path, row)
            return {'run_id': run_id, 'parent_run_id': parent_run_id, 'phase': 'DISCOVERY',
                    'iteration': iteration, 'hypothesis': built['description'],
                    'h_select': None, 'val_primary': None, 'veto': None, 'accepted': False,
                    'converged': False, 'error_category': e.error_category,
                    'llm_degraded': built['degraded'], 'llm_provider': built['provider'],
                    'trace': built['trace'], 'discovery_code': built['code'],
                    '_already_logged': bool(ledger_path)}

        replace = (
            result['veto'] is not True
            and loop_guard.champion_should_replace(result['val_primary'],
                                                    state.get('champion_val_primary', float('-inf')))
        )
        if replace:
            state['champion_run_id'] = run_id
            state['champion_h_B'] = result['h_B']
            state['champion_val_primary'] = result['val_primary']
            state['champion_unbiased'] = result['unbiased']

        converged = loop_guard.record_delta_and_check_convergence(state, result['h_select'])

        return {
            'run_id': run_id, 'parent_run_id': parent_run_id, 'phase': 'DISCOVERY',
            'iteration': iteration, 'hypothesis': built['description'],
            'h_select': result['h_select'], 'val_primary': result['val_primary'],
            'veto': result['veto'], 'accepted': replace, 'converged': converged,
            'error_category': 'none', 'harness_result': result,
            'llm_degraded': built['degraded'], 'llm_provider': built['provider'],
            'trace': built['trace'], 'discovery_code': built['code'],
            '_already_logged': ledger_path is not None,
        }
    return _fn
