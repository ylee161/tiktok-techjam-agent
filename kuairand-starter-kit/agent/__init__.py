"""P2 chassis（决策 #14）—— phase machine + checkpoint/resume + retry + loop guard。

来源：`github.com/ylee161/AOI-agent`（我们自己的仓库）在 90 分钟时间盒内的一次真实
clone + 检视（见 `.scratch/track2-mle-star/issues/14-chassis-checkpoint-resume.md` 里
记录的决策）。判断结果是**混合路径**，不是纯粹二选一：

  - `checkpoint_io.py`、`code_runner.py` 的 subprocess+timeout 核心、
    `checkpoint_lineage.py` 的哈希工具 —— 与 AOI（板卡缺陷检测）领域完全无耦合，
    直接搬运/轻改。
  - phase 1-4 的 LLM 角色本身（`phase1_init` 等）、`google-adk` 的
    `SequentialAgent`/`LoopAgent` 编排 —— 深度耦合 AOI 领域提示词和 ADK 框架，
    这部分工作属于 #16（live agent prompts，还没到，需要先有 #13 router），
    不是 #14 chassis 的范围。#14 只需要"phase machine 能跑、能 checkpoint、
    能 resume"这个骨架，不需要 ADK。
  - `loop_guard.py` 的*形状*（should_exit_inner/outer、no_improve 追踪、
    budget 检查）照搬，但字段名从 AOI 的 ng_recall/miss_rate/overkill_rate
    换成本仓库的 h_select/val_primary（`ledger.py` SCHEMA 已经在用这套词汇）。

结论记录：走"port"路径而非"from scratch"，因为确实搬运了可复用代码；但不是
"AOI-agent 原样跑起来"，而是抽取其中与领域无关的基础设施。见该 issue 文件里的
完整记录（这是一次记录在案的决策，不是悄悄选的）。
"""
