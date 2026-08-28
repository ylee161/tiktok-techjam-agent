"""Append-only 迭代账本 —— AURA plan §8 的 schema，一行一次 evaluate_candidate() 调用
（外层迭代的子行是 inner candidate，用 parent_run_id 串成树）。

存储格式：JSONL，一行一条记录，只 append 不改写——这本身就是防篡改证据链的一部分。
"""
import json
import os
import threading
import time
import uuid

import numpy as np


def _json_default(o):
    """json.dumps 的 fallback。踩过的坑：numpy.float32/float64（evaluate.py 的
    GAUC/nDCG 计算路径里，只要 labels 是 numpy 数组而不是纯 Python list，primary
    分数就会是 numpy 标量）如果直接落到 `default=str`，会被静默字符串化成
    `"0.6069372"`，账本里的 h_select/val_primary 就从数字变成了字符串——这是一个
    真实踩到的 bug（issue #11 P1 验收时发现），不是假设。这里显式把 numpy 标量转回
    原生 Python number，其它真正无法序列化的类型才退回 str()。
    """
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return str(o)

SCHEMA = [
    'run_id', 'parent_run_id', 'timestamp', 'phase', 'iteration',
    'hypothesis', 'proposal_json', 'code_hash', 'config_hash',
    'data_and_feature_manifest', 'random_seed',
    'runtime_s', 'peak_memory_mb', 'gpu_seconds', 'tokens_in', 'tokens_out',
    'h_select', 'val_primary', 'unbiased', 'veto', 'per_fold', 'tier',
    'firewall_result', 'checker_results', 'veto_reason',
    'accepted', 'error_category', 'intervention_flag',
]

_lock = threading.Lock()


def new_run_id():
    return uuid.uuid4().hex[:12]


def make_row(**kwargs):
    """按 SCHEMA 构造一行，缺的字段填 None（append-only 的每一行都有全部列，即使
    有些字段这一次用不上——列固定是这个账本能被当成表格分析的前提）。
    未知字段名会报错，防止悄悄漂移出 schema。
    """
    row = {k: None for k in SCHEMA}
    row.setdefault('run_id', new_run_id())
    row.setdefault('timestamp', time.time())
    unknown = set(kwargs) - set(SCHEMA)
    if unknown:
        raise ValueError(f"未知账本字段（不在 schema 里）: {sorted(unknown)}")
    row.update(kwargs)
    return row


def append(path, row):
    """append 一行到账本文件。线程安全（chassis 之后可能并发调）。不做任何改写，
    只做追加 —— 这是"每次 evaluate_candidate() 调用都被 durably 记录"的落地方式。
    """
    with _lock:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'a') as fh:
            fh.write(json.dumps(row, default=_json_default) + '\n')
    return row


def read_all(path):
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]
