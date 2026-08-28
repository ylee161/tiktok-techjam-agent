"""JSON checkpoint 的原子读写 —— 从 AOI-agent `shared/checkpoint_io.py` 原样搬运
（这个文件在源仓库里已经是零 AOI 耦合的纯基础设施，改动只有：路径类型放宽到
str|Path，去掉了源仓库里未用到的 numpy 特判以外的东西保留不变）。

原子写：先写 `<path>.tmp`，再 `os.replace()` 换名。`os.replace` 在同一文件系统内
是原子操作，所以"写到一半被 kill -9"不会产生一个损坏的半文件覆盖掉上一个好的
checkpoint —— 要么整份新内容生效，要么完全没发生，旧 checkpoint 原样留着。这是
V-11（resume 正确性）成立的前提。
"""
import json
import os
from pathlib import Path


class _CheckpointEncoder(json.JSONEncoder):
    def default(self, obj):
        try:
            import numpy as np
            if isinstance(obj, np.integer):
                return int(obj)
            if isinstance(obj, np.floating):
                return float(obj)
            if isinstance(obj, np.ndarray):
                return obj.tolist()
        except ImportError:
            pass
        raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def save_checkpoint(path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data, indent=2, cls=_CheckpointEncoder), encoding='utf-8')
    os.replace(tmp, path)


def load_checkpoint(path) -> dict:
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (json.JSONDecodeError, OSError) as e:
        raise RuntimeError(f"Checkpoint at {path} is unreadable or corrupt: {e}") from e


def checkpoint_exists(path) -> bool:
    return Path(path).is_file()
