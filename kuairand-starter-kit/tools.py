"""Findings-as-tools（决策 #13, issue #12）。

两个人类已经知道答案、但要留给 *agent 自己* 去发现的测量工具：

  test_label_hypothesis(expr) -> agreement_rate   # finding A：精确阈值标签规则
  measure_exposure_gap()      -> float            # finding B：曝光偏差有多大

两条硬约束：
  1. 两个工具都不依赖任何 agent/LLM 代码路径就能跑（纯函数，人类现在就能调用验证）。
  2. 具体的标签规则表达式（`long_view = 1[play_time_ms >= min(18000, duration_ms)]`）
     和曝光偏差的数字结论，**都不允许出现在任何 prompt 里**——只允许出现在这个
     文件的实现和注释里。prompt 只能提供"调用这个工具"的能力，不能提供答案。
     （§13 item 23 的 grep 检查见 preflight.py。）

只用训练窗口数据（<= 20220421）或规则-2 截断后的随机曝光日志，从不触碰隐藏 test。
"""
import collections

import firewall

TRAIN_END = 20220421   # 官方 train 窗口终点（含）


def _train_rows(data_dir):
    rows = firewall.load_raw_timestamped(data_dir, files=('log_standard_4_08_to_4_21_pure.csv',))
    return [r for r in rows if r[0] <= TRAIN_END]


def test_label_hypothesis(expr, data_dir='./KuaiRand-Pure/data', rows=None):
    """对训练集每一行求值 `expr`（一段 Python 表达式字符串，作用域里可以用
    `play_time_ms` 和 `duration_ms` 两个变量），把结果当作该行 long_view 的预测值，
    与真实 long_view 比较，返回 agreement_rate = 命中率。

    `expr` 求值结果为 None 的行不计入分母——这让 agent 能够表达"这一行的规则未定义，
    跳过它"（比如 duration_ms == 0 时），而不用改工具本身。

    已知规则（**不要把这行代码贴进任何 prompt** —— 只能让 agent 自己去猜、去调用、
    去读分数）:
        "None if duration_ms == 0 else (1 if play_time_ms >= min(18000, duration_ms) else 0)"
    在训练集 duration_ms > 0 的行上约 0.998 一致（真实测量：99.76%，见 issue #12）。
    不排除 duration_ms == 0 的朴素版本只有约 0.978（97.81%）——那 2.11% 的行是标签
    规则几乎全部的残差误差来源，这正是这个工具应该帮 agent 自己发现的东西。
    """
    rows = rows if rows is not None else _train_rows(data_dir)
    hit = total = 0
    for r in rows:
        duration_ms, play_time_ms, label = r[5], r[6], r[7]
        if label is None:
            continue  # 防火墙保护范围外没有这种行；防御性跳过
        pred = eval(expr, {'__builtins__': {'min': min, 'max': max}},
                    {'duration_ms': duration_ms, 'play_time_ms': play_time_ms})
        if pred is None:
            continue
        total += 1
        hit += int(bool(pred)) == int(label)
    return hit / total if total else 0.0


def measure_exposure_gap(data_dir='./KuaiRand-Pure/data'):
    """Finding B: 同一周（20220422-20220428）里，标准（有偏）曝光日志的 long_view
    比例，对比随机曝光日志（规则 2 截断，这一周整段都在合法窗口内）的 long_view 比例。
    返回两者之比——`标准 / 随机`。已知量（**不要贴进任何 prompt**）：0.3133 / 0.0806
    ≈ 3.9x，这就是"无偏信号只能当 veto、不能当目标"的实证依据（§5）：有偏流量里
    long_view 的基率本身就被曝光策略（推荐系统只把它认为用户会看的内容放出来）
    抬高了将近 4 倍，直接拿它当训练/选型目标会奖励"迎合曝光策略"而不是"内容更好"。
    """
    WEEK = (20220422, 20220428)
    biased = firewall.load(data_dir)['valid']  # data.load() 元组: (date,uid,vid,aid,tab,dur,label)
    rate_biased = sum(r[6] for r in biased) / len(biased)

    random_rows = firewall.load_random_log(data_dir)   # 已按规则 2 截断到 <=20220428
    week_random = [r for r in random_rows if WEEK[0] <= r['date'] <= WEEK[1]]
    rate_random = sum(r['label'] for r in week_random) / len(week_random)

    return rate_biased / rate_random if rate_random else float('inf')
