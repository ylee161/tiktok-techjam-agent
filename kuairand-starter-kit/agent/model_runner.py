"""model_runner —— ticket #17 的执行层：把 agent 自己写的一段 Python 源码，真的
跑成 `harness.evaluate_candidate(score_fn=...)` 能吃的一折训练+预测。

设计约束（跟标准规则 "Deterministic code owns evaluation" 对齐）：
  - agent 的代码只需要定义 `fit_predict(train_rows, score_rows, seed) -> scores`
    （可选再定义 `predict_unbiased(rows) -> scores`）——**预测**，不做任何指标计算。
  - 真正的 GAUC/nDCG 打分永远由 `evaluate.py` 算，且永远在**这个进程**里算
    （`make_score_fn()` 返回的闭包里），agent 的代码从头到尾看不到 `evaluate.py`。
  - 训练+预测本身在一个独立子进程里跑（复用 #14 的 `code_runner.run_script` +
    `agent/config.py` 的超时预算），不是因为不信任 agent，而是复用同一套
    "跑不崩"机制（V-12 的三类强制错误分类，此刻第一次真的有全新代码可能触发）。

行的形状（子进程里可用，来自 `firewall.load_raw_timestamped()` 的文档字符串）：
    train_rows / score_rows: (date, time_ms, user_id, video_id, tab,
                               duration_ms, play_time_ms, label) 元组列表
    predict_unbiased 收到的 rows（来自 `firewall.load_random_log()`）：
        {'date', 'user_id', 'video_id', 'tab', 'label'} 的 dict 列表——**没有**
        duration_ms/play_time_ms/time_ms，这是随机曝光日志本身的字段限制，不是
        本文件的取舍。
"""
import json
import os
import tempfile

import numpy as np

import evaluate as ev
import firewall
from agent import code_runner, config

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def build_fold_script(agent_code, data_dir, train_window, score_window, seed, out_path,
                       need_unbiased):
    """纯字符串拼接，**不用** `str.format`——agent 代码里几乎必然含大括号（dict
    字面量、f-string），塞进 `.format()` 模板会被误当成占位符炸掉。
    """
    header = (
        "import sys, json\n"
        "import numpy as np\n"
        f"sys.path.insert(0, {KIT_ROOT!r})\n"
        "import firewall  # noqa: E402\n\n"
        f"DATA_DIR = {data_dir!r}\n"
        f"TRAIN_LO, TRAIN_HI = {train_window[0]}, {train_window[1]}\n"
        f"SCORE_LO, SCORE_HI = {score_window[0]}, {score_window[1]}\n"
        f"SEED = {seed}\n"
        f"OUT_PATH = {out_path!r}\n"
        f"NEED_UNBIASED = {bool(need_unbiased)}\n\n"
        "all_rows = firewall.load_raw_timestamped(DATA_DIR)\n"
        "train_rows = [r for r in all_rows if TRAIN_LO <= r[0] <= TRAIN_HI]\n"
        "score_rows = [r for r in all_rows if SCORE_LO <= r[0] <= SCORE_HI]\n\n"
        "# ---- BEGIN AGENT CODE (fit_predict, optional predict_unbiased) ----\n"
    )
    footer = (
        "\n# ---- END AGENT CODE ----\n\n"
        "if 'fit_predict' not in dir():\n"
        "    raise RuntimeError('agent code must define fit_predict(train_rows, score_rows, seed)')\n\n"
        "scores = np.asarray(fit_predict(train_rows, score_rows, SEED), dtype=np.float64)\n"
        "if scores.shape[0] != len(score_rows):\n"
        "    raise RuntimeError(\n"
        "        f'fit_predict returned {scores.shape[0]} scores for {len(score_rows)} score_rows')\n\n"
        "out = {'scores': scores.tolist()}\n\n"
        "if NEED_UNBIASED:\n"
        "    fn = globals().get('predict_unbiased')\n"
        "    if fn is not None:\n"
        "        rand_rows = firewall.load_random_log(DATA_DIR)\n"
        "        u_scores = np.asarray(fn(rand_rows), dtype=np.float64)\n"
        "        if u_scores.shape[0] != len(rand_rows):\n"
        "            raise RuntimeError(\n"
        "                f'predict_unbiased returned {u_scores.shape[0]} scores for '\n"
        "                f'{len(rand_rows)} rows')\n"
        "        out['unbiased_scores'] = u_scores.tolist()\n"
        "    else:\n"
        "        out['unbiased_scores'] = None\n\n"
        "with open(OUT_PATH, 'w') as fh:\n"
        "    json.dump(out, fh)\n\n"
        "print('OK scores=%d unbiased=%s' % (\n"
        "    len(scores), 'yes' if out.get('unbiased_scores') else 'no'))\n"
    )
    return header + agent_code + footer


class AgentCodeFoldError(RuntimeError):
    """Agent 产出的代码在**某一折**上跑挂了。

    为什么需要一个专门的异常类型而不是裸 `RuntimeError`：discovery 只在 **fold A**
    (`PRODUCTION_FOLDS['A']`, train 04/08-04/14) 上验证过候选代码能跑通，但
    `evaluate_candidate()` 之后还要在 **fold B** (train 04/08-04/21，两倍的训练数据)
    和 unbiased log 上再跑。在 A 上收敛的代码完全可能在 B 上数值发散——真实踩到过：
    `overflow encountered in multiply` -> 空的 scores 数组 -> `IndexError`。

    这个异常沿着 `evaluate_candidate()` 一路冒泡出去，会**绕过** V-12 的
    "runs, doesn't crash" 契约：champion floor 不更新、ledger 一行都不写、整个外层
    迭代直接崩掉。调用方要能把它和"我们自己的 bug"区分开，才能把它降级成一条
    `error_category` 行，所以带上 `.error_category`（code_runner.classify_error() 的
    输出，词表和 ledger SCHEMA 一致）。
    """

    def __init__(self, message, error_category='runtime_error'):
        super().__init__(message)
        self.error_category = error_category


def run_fold(agent_code, data_dir, train_window, score_window, seed=0, need_unbiased=False,
             timeout=None):
    """跑一折。成功返回 `(out_dict, 'none', RunResult)`；失败返回
    `(None, error_category, RunResult)` —— error_category 是
    `code_runner.classify_error()` 的四类之一，调用方（`discovery.py`）拿它去驱动
    repair-then-retry，而不是让异常直接把外层循环打崩（V-12 的同一条准则）。
    """
    timeout = timeout if timeout is not None else config.TIMEOUT_SECONDS
    with tempfile.TemporaryDirectory() as td:
        out_path = os.path.join(td, 'out.json')
        script = build_fold_script(agent_code, data_dir, train_window, score_window, seed,
                                    out_path, need_unbiased)
        result = code_runner.run_script(script, timeout=timeout)
        cat = code_runner.classify_error(result)
        if cat != 'none':
            return None, cat, result
        try:
            with open(out_path) as fh:
                out = json.load(fh)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            return None, 'runtime_error', result
        return out, 'none', result


# --------------------------------------------------------------------- #18: submission scoring
def build_submission_script(agent_code, data_dir, train_window, target_rows_path, out_path):
    """Same idea as `build_fold_script()`, but for the final-submission path: the
    target rows are read verbatim from `target_rows_path` (written by the caller as
    `harness.rows_for_submission()`'s exact list) instead of being re-derived by
    date-window filtering. That distinction matters here specifically: submission
    rows must stay in `submit.py`'s official CSV row order, which a fresh
    `firewall.load_raw_timestamped()` reload-and-resort would NOT reproduce (see
    `harness.rows_for_submission()`'s docstring) -- `build_fold_script()`'s
    window-inference approach is correct for `evaluate_candidate()`'s own metrics
    (order-insensitive, harness computes usc/ysc from the identically-reconstructed
    window itself) but wrong here.
    """
    header = (
        "import sys, json\n"
        "import numpy as np\n"
        f"sys.path.insert(0, {KIT_ROOT!r})\n"
        "import firewall  # noqa: E402\n\n"
        f"DATA_DIR = {data_dir!r}\n"
        f"TRAIN_LO, TRAIN_HI = {train_window[0]}, {train_window[1]}\n"
        f"TARGET_ROWS_PATH = {target_rows_path!r}\n"
        f"OUT_PATH = {out_path!r}\n\n"
        "all_rows = firewall.load_raw_timestamped(DATA_DIR)\n"
        "train_rows = [r for r in all_rows if TRAIN_LO <= r[0] <= TRAIN_HI]\n"
        "with open(TARGET_ROWS_PATH) as fh:\n"
        "    score_rows = [tuple(r) for r in json.load(fh)]\n\n"
        "# ---- BEGIN AGENT CODE (fit_predict) ----\n"
    )
    footer = (
        "\n# ---- END AGENT CODE ----\n\n"
        "if 'fit_predict' not in dir():\n"
        "    raise RuntimeError('agent code must define fit_predict(train_rows, score_rows, seed)')\n\n"
        "scores = np.asarray(fit_predict(train_rows, score_rows, 0), dtype=np.float64)\n"
        "if scores.shape[0] != len(score_rows):\n"
        "    raise RuntimeError(\n"
        "        f'fit_predict returned {scores.shape[0]} scores for {len(score_rows)} score_rows')\n\n"
        "with open(OUT_PATH, 'w') as fh:\n"
        "    json.dump({'scores': scores.tolist()}, fh)\n\n"
        "print('OK submission scores=%d' % len(scores))\n"
    )
    return header + agent_code + footer


def score_submission_rows(agent_code, data_dir, train_window, target_rows, timeout=None):
    """Trains `agent_code` on `train_window` (same window `evaluate_candidate()`'s
    fold B / val_primary uses) and predicts on `target_rows` (already in
    `submit.py`'s official order -- pass `harness.rows_for_submission()`'s output
    directly). Returns a plain `np.ndarray`, aligned 1:1 with `target_rows`; raises
    on any failure rather than returning an error tuple -- this is the final
    submission path, there's no retry/repair step left to fall back on.
    """
    timeout = timeout if timeout is not None else config.TIMEOUT_SECONDS
    with tempfile.TemporaryDirectory() as td:
        target_path = os.path.join(td, 'target_rows.json')
        out_path = os.path.join(td, 'out.json')
        with open(target_path, 'w') as fh:
            json.dump(list(target_rows), fh)
        script = build_submission_script(agent_code, data_dir, train_window, target_path, out_path)
        result = code_runner.run_script(script, timeout=timeout)
        cat = code_runner.classify_error(result)
        if cat != 'none':
            raise AgentCodeFoldError(
                f"submission scoring failed ({cat}): {result.stderr[-2000:]}", cat)
        with open(out_path) as fh:
            out = json.load(fh)
        return np.asarray(out['scores'], dtype=np.float64)


def make_score_fn(agent_code, data_dir, timeout=None):
    """把已经验证过至少跑成功一次的 `agent_code` 包成
    `harness.evaluate_candidate(score_fn=...)` 要的形状：
    `score_fn(train_rows, score_rows, seed) -> (scores, unbiased_primary_or_None)`.

    `unbiased_primary` 在**这个进程**里用 `evaluate.py` 从子进程回传的原始预测分数
    算出来——子进程自己从不调用 `evaluate.py`，"deterministic code owns evaluation"
    对 agent 产出的候选和内建候选一视同仁。
    """
    def _score_fn(train_rows, score_rows, seed):
        out, cat, result = run_fold(agent_code, data_dir,
                                     (train_rows[0][0], train_rows[-1][0]),
                                     (score_rows[0][0], score_rows[-1][0]),
                                     seed=seed, need_unbiased=True, timeout=timeout)
        if cat != 'none':
            # 带上分类，让上层能把它降级成一条 error_category 账本行而不是崩掉整个
            # 迭代——discovery 只在 fold A 上验证过这段代码，fold B 的数据量是两倍。
            raise AgentCodeFoldError(
                f"agent model fold failed ({cat}): {result.stderr[-2000:]}", cat)
        scores = np.asarray(out['scores'], dtype=np.float64)
        unbiased_primary = None
        if out.get('unbiased_scores') is not None:
            rand_rows = firewall.load_random_log(data_dir)
            users = [r['user_id'] for r in rand_rows]
            labels = [r['label'] for r in rand_rows]
            unbiased_primary = ev.evaluate(users, labels, out['unbiased_scores'])['primary']
        return scores, unbiased_primary
    return _score_fn
