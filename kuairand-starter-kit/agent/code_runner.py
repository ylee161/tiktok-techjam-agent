"""code_runner —— subprocess + timeout（ticket #14 明确要求的组件）。

从 AOI-agent `shared/code_runner.py` 搬运 `RunResult` / `run_script` /
`run_script_file` 的核心（这部分本来就与 AOI 领域无关，是纯粹的"跑一段 Python
脚本、限时、抓 stdout/stderr/returncode"机制）。**没有搬运**源文件里的
`apply_debug_patches` / `_wrap_dataloader_datasets`（那是给 torch `DataLoader`
做 5% 抽样调试用的，AOI 的 CV 训练脚本专属，KuaiRand 候选脚本不需要，属于
#16 阶段如果真有需要再单独设计，不是本 ticket 的范围）。
"""
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from agent import config


@dataclass
class RunResult:
    returncode: int
    stdout: str
    stderr: str
    duration_ms: float
    timed_out: bool


def run_script(script: str, timeout: int = config.TIMEOUT_SECONDS,
                env: Optional[dict] = None) -> RunResult:
    with tempfile.NamedTemporaryFile(suffix='.py', mode='w', delete=False) as f:
        f.write(script)
        script_path = f.name
    try:
        return run_script_file(Path(script_path), timeout=timeout, env=env)
    finally:
        Path(script_path).unlink(missing_ok=True)


def run_script_file(path: Path, timeout: int = config.TIMEOUT_SECONDS,
                     env: Optional[dict] = None) -> RunResult:
    import os
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)

    start = time.monotonic()
    timed_out = False
    try:
        proc = subprocess.run(
            [sys.executable, str(path)],
            capture_output=True, text=True, timeout=timeout, env=merged_env,
        )
        returncode, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as e:
        timed_out = True
        returncode = -1
        raw_out, raw_err = e.stdout, e.stderr
        stdout = (raw_out.decode('utf-8', errors='replace')
                  if isinstance(raw_out, bytes) else raw_out) or ''
        stderr = (raw_err.decode('utf-8', errors='replace')
                  if isinstance(raw_err, bytes) else raw_err) or f"Script timed out after {timeout}s"

    duration_ms = (time.monotonic() - start) * 1000
    return RunResult(returncode=returncode, stdout=stdout, stderr=stderr,
                      duration_ms=duration_ms, timed_out=timed_out)


# --------------------------------------------------------------------- error classification
def classify_error(result: RunResult) -> str:
    """把一次 run_script 结果分类成 loop_guard/retry_loop 能识别的 error_category
    （ledger.py SCHEMA 里的字段名就叫这个）。V-12 明确要覆盖的三类：
    syntax_error / timeout / oom，剩下的归 runtime_error。
    """
    if result.timed_out:
        return 'timeout'
    if result.returncode == 0:
        return 'none'
    stderr = result.stderr or ''
    if 'SyntaxError' in stderr or 'IndentationError' in stderr:
        return 'syntax_error'
    if 'MemoryError' in stderr or result.returncode in (-9, 137):
        # -9 / 137 (128+SIGKILL)：subprocess 被 OOM killer 杀掉时常见的返回码，
        # 没有 Python 层的 traceback 可抓，只能靠返回码识别。
        return 'oom'
    return 'runtime_error'
