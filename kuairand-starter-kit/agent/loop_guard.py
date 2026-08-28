"""loop_guard —— 预算硬停 + 收敛簿记 + seek_help 升级超时。

*形状*从 AOI-agent `shared/loop_guard.py` 照搬（should_exit_outer /
no_improve 追踪 / budget 检查这套结构本身是领域无关的），但字段从 AOI 的
ng_recall/miss_rate/overkill_rate 换成本仓库的词汇：h_select 驱动收敛判断，
val_primary 驱动 champion 替换（标准规则里反复强调的"两个分数从不混用"）。
"""
import time

from agent import config


# --------------------------------------------------------------------- 预算硬停 (V-10)
def should_exit_outer(state: dict) -> bool:
    """外层循环该不该停：预算耗尽（迭代数或墙钟）就停，除非还有 reserved
    submission 迭代没用——那部分不算在这个判断里，chassis 会在预算耗尽后单独
    强制跑完 reserved 迭代（见 chassis.py 的 `_enter_submission_if_exhausted`）。

    ticket #18 (V-16) 的第三个停止条件：**诚实收敛**——连续
    `config.CONVERGENCE_N` 次 `|Δh_select| <= CONVERGENCE_EPSILON`。
    `record_delta_and_check_convergence()` 早在 #15/#16 就已经在每次迭代后
    维护 `state['convergence_streak']`，但在这个补丁之前 chassis 的外层循环
    从不读它——收敛只被*记录*，从不被*执行*，会一路空转到预算耗尽才停，
    这不是 V-16 要的"诚实收敛，不是撞到预算才停"。
    """
    if state.get('outer_iteration', 0) >= config.OUTER_LOOP_MAX:
        return True
    elapsed = current_elapsed_s(state)
    if elapsed >= config.WALL_CLOCK_BUDGET_S:
        return True
    if state.get('convergence_streak', 0) >= config.CONVERGENCE_N:
        return True
    return False


def refinement_budget_exhausted(state: dict) -> bool:
    """refinement 阶段自己的预算是否已经用完（总预算减去为 submission 保留的
    2 次）。这是"人为耗尽 refinement 阶段"负测试要触发的条件——即便这个函数
    返回 True，chassis 仍然保证会跑完 reserved 的 2 次 submission 迭代。
    """
    refinement_cap = config.OUTER_LOOP_MAX - config.RESERVED_SUBMISSION_ITERATIONS
    return state.get('outer_iteration', 0) >= refinement_cap


def current_elapsed_s(state: dict) -> float:
    """墙钟必须跨 resume 正确累加——checkpoint 里存的是"resume 之前已经花掉的
    秒数"（`elapsed_before_s`），加上"这次进程启动到现在"的秒数，而不是从
    `run_started_at`（本次进程的开始时间）算到现在——那样会在每次 resume 时
    把之前的时间算丢，这正是 V-11 明确要求"carried-over wall-clock is correct"
    要防的 bug。
    """
    before = state.get('elapsed_before_s', 0.0)
    since = time.monotonic() - state.get('_process_start_monotonic', time.monotonic())
    return before + since


# --------------------------------------------------------------------- 收敛簿记 (ticket #15 会用到)
def record_delta_and_check_convergence(state: dict, new_h_select: float) -> bool:
    """记一次新的 h_select，更新连续"小 delta"计数，返回是不是已经收敛
    （连续 CONVERGENCE_N 次 |Δh_select| <= CONVERGENCE_EPSILON —— V-16）。
    即使现在还不会真的触发（#15/#16 还没接上真实 h_select），这个簿记本身
    要先接好，ticket #15 的验收条款也是这么写的。
    """
    prev = state.get('last_h_select')
    state['last_h_select'] = new_h_select
    if prev is None:
        state['convergence_streak'] = 0
        return False
    delta = abs(new_h_select - prev)
    state.setdefault('delta_history', []).append(delta)
    if delta <= config.CONVERGENCE_EPSILON:
        state['convergence_streak'] = state.get('convergence_streak', 0) + 1
    else:
        state['convergence_streak'] = 0
    return state['convergence_streak'] >= config.CONVERGENCE_N


def champion_should_replace(new_val_primary: float, champion_val_primary: float) -> bool:
    """champion 替换判据：新分必须超过 champion + ε（组织方 ε=0.002，标准规则
    #12 决策），而且比较的是 val_primary，不是 h_select——两个分数各司其职。
    """
    return new_val_primary > champion_val_primary + config.CONVERGENCE_EPSILON


# --------------------------------------------------------------------- K（内层宽度）预算管理
def lower_k(state: dict, new_k: int, reason: str) -> int:
    """预算管理器降低 K（决策 #9：K=2 起步，写在 `config.K_INNER_WIDTH`，但允许
    在预算压力下降低——**必须是 logged decision，不能默默改**）。每次调用都往
    `state['k_decisions']` 追加一条 {from, to, reason, iteration}，chassis 的
    checkpoint 会把这个列表原样存下来，事后能重放"K 什么时候、为什么被降过"。
    """
    old_k = state.get('k_inner_width', config.K_INNER_WIDTH)
    if new_k >= old_k:
        raise ValueError(f"lower_k must decrease K (from {old_k} to {new_k})")
    state['k_inner_width'] = new_k
    state.setdefault('k_decisions', []).append({
        'from': old_k, 'to': new_k, 'reason': reason,
        'iteration': state.get('outer_iteration', 0),
    })
    return new_k


def current_k(state: dict) -> int:
    return state.get('k_inner_width', config.K_INNER_WIDTH)


# --------------------------------------------------------------------- seek_help 升级超时 (V-25)
def seek_help(state: dict, question: str, fallback_fn, get_operator_answer=None,
              timeout_s: float = config.SEEK_HELP_TIMEOUT_S) -> dict:
    """升级一个问题给操作员；`get_operator_answer()` 是一个可选的轮询回调
    （真实场景里是查一个 answer 队列/文件），在 `timeout_s` 内没有答案就
    **自动拒绝**并调用 `fallback_fn()` 让跑继续——不停摆是唯一的正确行为。

    返回一条要写进 ledger 的记录：{'question','answered_by','answer',
    'intervention_flag','waited_s'}。`intervention_flag=True` 只在操作员
    真的应答了才置 True——自动拒绝不算人工干预（这也是 O3 webinar 问题在
    问的"自己发起的 seek_help 算不算干预"，这里的立场是：算，除非是自动拒绝）。
    """
    start = time.monotonic()
    while time.monotonic() - start < timeout_s:
        if get_operator_answer is not None:
            answer = get_operator_answer()
            if answer is not None:
                return {'question': question, 'answered_by': 'operator', 'answer': answer,
                        'intervention_flag': True, 'waited_s': time.monotonic() - start}
        else:
            break   # 没给轮询回调（比如单测里）就直接判超时，不空转
    fallback = fallback_fn()
    return {'question': question, 'answered_by': 'auto-deny', 'answer': fallback,
            'intervention_flag': False, 'waited_s': time.monotonic() - start}
