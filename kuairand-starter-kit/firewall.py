"""数据完整性防火墙 —— AURA plan §7 三条规则的代码断言，而非君子协定。

  规则 1: 开发期任何代码路径都不能读到 date >= 20220429（隐藏 test 窗口）的 long_view。
          我们物理上持有 test 标签（随数据集一起下载），所以"agent 看不到 test"必须
          由我们自己的代码强制，而不是信任 agent 不去读。官方 data.py:load() 对所有行
          （包括 test）都读了 long_view，submit.py --split test 也是受支持路径，
          所以这条规则不能是"断言我们自己的代码"，而必须**包一层官方 loader**，在读取时
          把 test 窗口的标签置空。

  规则 2: 随机曝光日志（log_random_*.csv）按 date <= 20220428 截断 —— 它 1,186,059 行里
          有 897,721 行与 test 窗口同期（finding C），不截断就是变相偷看 test 分布。

  规则 3: video_features_statistic_pure.csv 默认排除 —— 未注明日期的聚合特征，可能
          跨越 test 期（finding D）。要用必须显式 allow=True，且要量化它能带来多少分。

这一层是 preflight.py 和 harness.py 共同的地基：evaluate_candidate() 只通过这里读数据，
不直接 import data.py。
"""
import ast
import os

import numpy as np

TEST_START = 20220429          # 隐藏 test 窗口起点（含）——规则 1 的边界
RANDOM_LOG_CUTOFF = 20220428   # 规则 2 的截断日期（含）
FORBIDDEN_BY_DEFAULT = {'video_features_statistic_pure.csv'}   # 规则 3

# data.py load() 返回的行元组: (date, user_id, video_id, author_id, tab, duration_ms, label)
_DATE, _UID, _VID, _AID, _TAB, _DUR, _LABEL = range(7)


class FirewallViolation(Exception):
    """规则被违反时抛出 —— 拒绝，不是打日志了事（V-3）。"""


# --------------------------------------------------------------------------- 规则 1
def load(data_dir, allow_test_labels=False):
    """包一层官方 data.load()。除非显式 allow_test_labels=True（只有最终冻结后的评分
    路径，例如 submit.py --score --split test，才允许传它），否则任何 date >=
    TEST_START 的行，其 label 字段都会被替换成 None —— 读到的永远不是真实标签。

    仍然暴露完整的行数与其它字段（user_id/video_id/...），因为 submit.py 对齐校验
    需要行序和数量，只有"标签"这一个维度是防火墙保护的对象。
    """
    import data as _official  # 唯一允许直接 import 官方 data.py 的地方
    splits = _official.load(data_dir)
    if allow_test_labels:
        return splits
    out = {}
    for name, rows in splits.items():
        out[name] = [_null_label_if_hidden(r) for r in rows]
    return out


def _null_label_if_hidden(row):
    if row[_DATE] >= TEST_START:
        return row[:_LABEL] + (None,)
    return row


def is_wrapped_loader_active(data_dir):
    """防火墙自检：包装是否真的在生效。preflight.py 用这个判断"firewall inactive"。"""
    splits = load(data_dir)
    hidden = [r for r in splits['test'] if r[_DATE] >= TEST_START]
    return len(hidden) > 0 and all(r[_LABEL] is None for r in hidden)


def load_raw_timestamped(data_dir, files=('log_standard_4_08_to_4_21_pure.csv',
                                           'log_standard_4_22_to_5_08_pure.csv'),
                          allow_test_labels=False):
    """给需要真实时间戳（而不只是 date）的调用方用的原始行读取器——主要是窗口派生
    特征（user_history_count 等）的因果性检查，以及 h(s) harness 的 fold 切分，两者
    都需要 date 粒度以下的先后顺序。仍然遵守规则 1：test 窗口的 label 默认置空。

    返回 (date, time_ms, user_id, video_id, tab, duration_ms, play_time_ms, label)
    元组列表，按 date 全局排序（同一 date 内保持文件读取顺序，用 time_ms 作为次级
    排序键）。play_time_ms 用于 finding A（标签规则）与未来的删失回归头，不受
    规则 1 限制（它不是 label 本身），但仍受"不读 test 窗口 label"的保护。
    """
    import csv
    rows = []
    for f in files:
        with open(os.path.join(data_dir, f)) as fh:
            for r in csv.DictReader(fh):
                date = int(r['date'])
                label = 1 if r['long_view'] != '0' else 0
                if date >= TEST_START and not allow_test_labels:
                    label = None
                rows.append((date, int(r['time_ms']), r['user_id'], r['video_id'],
                             r['tab'], float(r['duration_ms']), float(r['play_time_ms']),
                             label))
    rows.sort(key=lambda r: (r[0], r[1]))
    return rows


# --------------------------------------------------------------------------- 规则 2
def load_random_log(data_dir, filename='log_random_4_22_to_5_08_pure.csv',
                     cutoff=RANDOM_LOG_CUTOFF):
    """读随机曝光日志，只返回 date <= cutoff 的行（默认 20220428）。
    这是 h(s) 无偏 veto 信号唯一被允许读取的数据源。
    """
    import csv
    rows = []
    with open(os.path.join(data_dir, filename)) as fh:
        for r in csv.DictReader(fh):
            date = int(r['date'])
            if date <= cutoff:
                rows.append({
                    'date': date, 'user_id': r['user_id'], 'video_id': r['video_id'],
                    'tab': r['tab'],
                    'label': 1 if r['long_view'] != '0' else 0,
                })
    return rows


# --------------------------------------------------------------------------- 规则 3
def open_data_file(data_dir, filename, allow=False):
    """打开数据目录下的任意 CSV，除非文件名在 FORBIDDEN_BY_DEFAULT 里且 allow=False。"""
    if filename in FORBIDDEN_BY_DEFAULT and not allow:
        raise FirewallViolation(
            f"{filename} 默认被防火墙规则 3 排除（未注明日期的聚合特征，可能跨越 test "
            f"期）。要用必须显式 open_data_file(..., allow=True)，并把带来的增益量化发布。")
    return open(os.path.join(data_dir, filename))


# --------------------------------------------------------------------- unwrapped-loader 检查
def check_unwrapped_loader_not_importable(repo_root, agent_dirs=('agent',)):
    """preflight 用: 扫描 agent 代码目录，若有文件直接 `import data` /
    `from data import ...`（绕过本防火墙）就失败。返回违规文件列表（空 = 通过）。

    P1 阶段 agent/ 目录本身可能还没有真实代码（P2 才会有），这个检查在那种情况下
    应当"vacuously pass"——机制必须存在且被 fixture 测过，而不是等 P2 才补。
    """
    violations = []
    for d in agent_dirs:
        full = os.path.join(repo_root, d)
        if not os.path.isdir(full):
            continue
        for dirpath, _, filenames in os.walk(full):
            for fn in filenames:
                if not fn.endswith('.py'):
                    continue
                path = os.path.join(dirpath, fn)
                if _imports_raw_data_module(path):
                    violations.append(os.path.relpath(path, repo_root))
    return violations


def _imports_raw_data_module(path):
    with open(path) as fh:
        try:
            tree = ast.parse(fh.read(), filename=path)
        except SyntaxError:
            return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(a.name == 'data' for a in node.names):
                return True
        elif isinstance(node, ast.ImportFrom):
            if node.module == 'data':
                return True
    return False


# --------------------------------------------------------------------- leakage checker (V-8)
class LeakageError(FirewallViolation):
    """窗口派生特征读到了不该读的数据（未来窗口，或非因果的同用户未来交互）。"""


def user_history_count(rows, as_of_window_end, causal=True):
    """每行的"该用户此前交互次数"特征——一个典型的窗口派生历史特征。

    rows: 可迭代的 (date, time_ms, user_id, ...) 结构，至少要有 date/time_ms/user_id。
    as_of_window_end: 本 fold 训练窗口的结束日期（含）。只应使用 date <= 该值的数据。
    causal=True（正确实现）: 对每一行，只统计"同用户 且 (date,time_ms) 严格早于该行"的
        交互次数——这是 §13 item 8 要求的"每个历史特征严格早于该行时间戳"。
    causal=False（刻意植入的 bug，用于 gate 2 的负对照 §13.22）: 直接用整个窗口内该用户
        的交互总数（包含同一天甚至同一时刻的"未来"交互），不做时间先后过滤。
    """
    rows = list(rows)
    windowed = [r for r in rows if r[0] <= as_of_window_end]
    by_user = {}
    for r in windowed:
        by_user.setdefault(r[2], []).append(r)

    out = []
    if causal:
        for r in windowed:
            uid = r[2]
            cnt = sum(1 for o in by_user[uid] if (o[0], o[1]) < (r[0], r[1]))
            out.append(cnt)
    else:
        totals = {uid: len(v) for uid, v in by_user.items()}
        for r in windowed:
            # 未来泄漏：直接用该用户在整个窗口(含未来行)里的总交互数，
            # 而不是"此刻之前"的交互数——每一行都能看到自己未来的信息。
            out.append(totals[r[2]] - 1)
    return windowed, out


def assert_causal_history_feature(rows, as_of_window_end, feature_values, sample=2000,
                                   seed=0):
    """校验一批已经算好的 user_history_count 值，确认它们等于"因果重算"的结果。
    不等就说明特征穿越了未来（或用了窗口外的数据）——拒绝，抛 LeakageError。
    """
    windowed, correct = user_history_count(rows, as_of_window_end, causal=True)
    if len(feature_values) != len(windowed):
        raise LeakageError(
            f"特征长度 {len(feature_values)} 与窗口内行数 {len(windowed)} 不一致 —— "
            f"很可能用了窗口外(未来)的行。")
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(windowed), size=min(sample, len(windowed)), replace=False)
    bad = [i for i in idx if feature_values[i] != correct[i]]
    if bad:
        i = bad[0]
        raise LeakageError(
            f"第 {i} 行的历史特征值 {feature_values[i]} != 因果重算值 {correct[i]}。"
            f"该特征读到了未来数据或窗口外数据（{len(bad)}/{len(idx)} 个抽样行不匹配）。")
    return True
