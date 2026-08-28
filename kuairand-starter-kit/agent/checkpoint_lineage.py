"""哈希/血缘工具 —— 从 AOI-agent `shared/checkpoint_lineage.py` 搬运其领域无关的
哈希函数部分（`stable_json_sha256` / `text_sha256` / `file_sha256` /
`lineage_matches` 与 AOI 领域零耦合，原样搬）。源文件里 AOI 专属的
`acceptance_config_sha256()`（board 验收阈值）被替换成本仓库自己的
`config_hash()`（agent/config.py 的可复现性哈希），字段名对齐 `ledger.py`
SCHEMA 里的 `code_hash` / `config_hash` / `data_and_feature_manifest`。
"""
import hashlib
import json
from pathlib import Path
from typing import Any


def stable_json_sha256(value: Any) -> str:
    def _default(obj):
        if isinstance(obj, (set, frozenset)):
            try:
                return sorted(obj)
            except TypeError:
                return sorted(str(x) for x in obj)
        return str(obj)
    payload = json.dumps(value, sort_keys=True, separators=(',', ':'), default=_default)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def text_sha256(text: str) -> str:
    return hashlib.sha256((text or '').encode('utf-8')).hexdigest()


def file_sha256(path) -> str | None:
    path = Path(path)
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def config_hash(cfg_module) -> str:
    """给定一个 config 模块（如 `agent.config`），对它所有大写常量求稳定哈希——
    这是 ledger 行里 `config_hash` 字段的来源：同一份配置永远产生同一个哈希，
    换了任何一个预算/阈值常量都会体现为不同的 hash，可用于事后核对"这一行是在
    哪套配置下跑的"。
    """
    consts = {k: getattr(cfg_module, k) for k in dir(cfg_module)
              if k.isupper() and not k.startswith('_')}
    return stable_json_sha256(consts)


def script_lineage(script: str, data_dir=None, script_key: str = 'script_sha256') -> dict:
    out = {script_key: text_sha256(script)}
    if data_dir is not None:
        out['data_dir_sha256'] = stable_json_sha256(sorted(
            str(p) for p in Path(data_dir).glob('*.csv')))
    return out


def lineage_matches(saved: dict | None, current: dict, keys: list[str] | None = None) -> bool:
    if not isinstance(saved, dict):
        return False
    keys_to_check = keys or sorted(current.keys())
    return all(saved.get(k) == current.get(k) for k in keys_to_check)
