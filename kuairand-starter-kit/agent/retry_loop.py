"""retry_loop —— N 次重试 + repair path（ticket #14 明确要求；V-12 的三类强制
错误：forced syntax error / timeout / OOM，跑不崩，continue，不是从 AOI-agent
的 `RetryLoopAgent`（ADK BaseAgent，重跑整个 phase2→3→4 周期）直接搬的 ——
那个类深度耦合 ADK 的 event/escalate 语义和 AOI 的四阶段结构，不是这里要的
"跑一段候选脚本，坏了就分类、修、重试"这个更小的单元。这里是从零写的一个更
薄的重试原语，形状对齐 ticket 的验收标准。
"""
import logging
from dataclasses import dataclass, field
from typing import Callable, Optional

from agent import code_runner, config

logger = logging.getLogger(__name__)


@dataclass
class RetryOutcome:
    result: Optional[code_runner.RunResult]
    attempts: int
    error_categories: list = field(default_factory=list)   # 每次尝试的分类，成功那次是 'none'
    succeeded: bool = False
    gave_up: bool = False


def run_with_repair(script: str, repair_fn: Optional[Callable[[str, str], str]] = None,
                     max_attempts: int = config.RETRY_MAX_ATTEMPTS,
                     timeout: int = config.TIMEOUT_SECONDS,
                     env: Optional[dict] = None) -> RetryOutcome:
    """跑 `script`；失败就分类错误、（如果给了 repair_fn）尝试修复后重跑，最多
    `max_attempts` 次。**跑不崩** 是这个函数存在的唯一理由——不管脚本怎么坏，
    这个调用总会正常返回一个 RetryOutcome，而不是把异常甩给调用方，这样 chassis
    的外层循环不会因为一次候选脚本崩溃就整体停摆。

    repair_fn(script, error_category) -> new_script。不给就是"重试原样脚本"
    （对 timeout 这种偶发性错误有意义；对 syntax_error 这种确定性错误，不给
    repair_fn 会导致同样的错误重复 max_attempts 次直到放弃——这本身也是一种
    合法结果，`gave_up=True` 会体现出来）。
    """
    categories = []
    current = script
    for attempt in range(1, max_attempts + 1):
        result = code_runner.run_script(current, timeout=timeout, env=env)
        cat = code_runner.classify_error(result)
        categories.append(cat)
        if cat == 'none':
            return RetryOutcome(result=result, attempts=attempt,
                                 error_categories=categories, succeeded=True)
        logger.warning("attempt %d/%d failed (%s)", attempt, max_attempts, cat)
        if attempt < max_attempts and repair_fn is not None:
            try:
                current = repair_fn(current, cat)
            except Exception as e:
                logger.error("repair_fn raised, keeping script unchanged: %s", e)
    return RetryOutcome(result=result, attempts=max_attempts,
                         error_categories=categories, succeeded=False, gave_up=True)
