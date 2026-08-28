"""P2 chassis 的可配置常量。每个数字都在注释里标了来源和置信度 —— 见
`AURA-TechJam2026-Plan (2).md` §2（"UNVERIFIED — treat as unknown" 的那张表）。
"""
import os

# --- 迭代宽度（决策 #9，已确认） ---
# K 是内层候选宽度。计划从未在任何代码里写死过 K，这是它第一次落地——写在这里，
# 而不是从别处继承，且预算管理器降低它时必须是"logged decision"，不能默默改。
K_INNER_WIDTH = 2

# --- 收敛规则（baseline_scores.json 已确认为真） ---
CONVERGENCE_EPSILON = 0.002     # champion 替换阈值 = 组织方自己的 ε，不发明新数字
CONVERGENCE_N = 3               # 连续 N 次 |Δh_select| <= EPSILON 才算收敛

# --- 预算（⚠️ UNVERIFIED —— PDF 写的是 "Compute budget: TBD"，50/6h 不出现在
#     任何官方文档里，只是 AURA plan 自己的规划假设。O2 webinar 问题会敲定真数字。
#     ticket #14 的验收条款仍然要求这个硬停，所以先按假设值实现，可通过环境变量
#     覆盖，且 writeup 必须把它标注成"planning assumption"而非事实（CHECKLIST
#     P3 Block 11 的要求）。） ---
OUTER_LOOP_MAX = int(os.environ.get('AURA_OUTER_LOOP_MAX', 50))
WALL_CLOCK_BUDGET_S = float(os.environ.get('AURA_WALL_CLOCK_BUDGET_S', 6 * 3600))
RESERVED_SUBMISSION_ITERATIONS = 2   # 最后 2 次哪怕 refinement 被人为耗尽也要留出来 —— V-10

# --- code_runner ---
TIMEOUT_SECONDS = int(os.environ.get('AURA_CODE_TIMEOUT_S', 600))

# --- retry_loop ---
RETRY_MAX_ATTEMPTS = int(os.environ.get('AURA_RETRY_MAX_ATTEMPTS', 3))

# --- seek_help 升级超时（V-25：无人应答就自动拒绝，跑不停摆） ---
SEEK_HELP_TIMEOUT_S = float(os.environ.get('AURA_SEEK_HELP_TIMEOUT_S', 300))

# --- checkpoint ---
DEFAULT_CHECKPOINT_PATH = os.environ.get('AURA_CHECKPOINT_PATH', './run_checkpoint.json')
DEFAULT_LEDGER_PATH = os.environ.get('AURA_LEDGER_PATH', './ledger.jsonl')
