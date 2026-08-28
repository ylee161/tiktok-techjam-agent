"""h(s) harness —— evaluate_candidate() 的实现（issue #11, plan §5, §13）。

  h_select     = 0.35 * h_A + 0.65 * h_B，两折独立训练，recency-weighted，带 regression
                 guard（fold B 一旦退步，就不能靠 fold A 的均值把它拉回来）
  val_primary  = fold B 本身（train 4/8-4/21 -> score 4/22-4/28，就是官方 valid）
  unbiased     = 同一个（词表复用的）模型在规则-2 截断后的随机曝光日志上的分数
                 —— 只用来 veto，从不参与 h_select/val_primary
  veto         = True 当且仅当"赢在有偏 val"的幅度，在无偏日志上没有相应体现
                 （§13.15 的意思：赢的方式像是吃了曝光偏差，而不是模型真的更好）

生产折（evaluate_candidate 默认用这个，§5 "The fold design"）：
    fold A   train 04/08-04/14  ->  score 04/15-04/21
    fold B   train 04/08-04/21  ->  score 04/22-04/28   (== val_primary)

Gate-2 专用折（整体往前移 7 天，把官方 val 留出来当"裁判"，从不参与任一 selector）：
    proxy val_primary   train 04/08-04/14  ->  score 04/15-04/21
    proxy h_select f1   train 04/08-04/11  ->  score 04/12-04/14
    proxy h_select f2   == proxy val_primary 这次训练（复用，不必再训一次，§5 cost 分析）
    JUDGE                官方 val 04/22-04/28

每次 evaluate_candidate() 调用都会往 ledger 写一行（传了 ledger_path 才写）。
"""
import time
import tracemalloc
from collections import Counter

import numpy as np

import baseline as B
import evaluate as ev
import firewall
import ledger as _ledger

REGRESSION_EPS = 0.002           # 官方收敛/回归阈值（baseline_scores.json），不发明新数字
H_SELECT_WEIGHTS = (0.35, 0.65)  # (fold A, fold B) —— proposed，gate 2 用来确认
UNK_DUR = '__UNK_DUR__'          # 无 duration_ms 的行（随机日志）保证落 UNK 分桶

FIELDS = ['user_id', 'video_id', 'tab', 'dur_bucket']  # + 可选的变体列

PRODUCTION_FOLDS = {
    'A': {'train': (20220408, 20220414), 'score': (20220415, 20220421)},
    'B': {'train': (20220408, 20220421), 'score': (20220422, 20220428)},
}
GATE2_FOLDS = {
    'proxy_val_primary': {'train': (20220408, 20220414), 'score': (20220415, 20220421)},
    'f1':                {'train': (20220408, 20220411), 'score': (20220412, 20220414)},
    'judge':             {'train': (20220408, 20220421), 'score': (20220422, 20220428)},
}


def _in_window(rows, lo, hi):
    return [r for r in rows if lo <= r[0] <= hi]


def _uid(r):
    return r[2] if isinstance(r, tuple) else r['user_id']


def _vid(r):
    return r[3] if isinstance(r, tuple) else r['video_id']


def _tab(r):
    return r[4] if isinstance(r, tuple) else r['tab']


def _dur(r):
    return r[5] if isinstance(r, tuple) else None


def _label(r):
    return r[7] if isinstance(r, tuple) else r['label']


def _bucket_edges(vals, n=10):
    vals = np.asarray(vals, dtype=np.float64)
    if len(vals) == 0 or np.all(vals == vals[0]):
        return np.array([])
    return np.quantile(vals, np.linspace(0, 1, n + 1)[1:-1])


# --------------------------------------------------------------------- 候选变体
def variant_extra_field(variant, fold_train_rows, all_rows_for_scope, fold_train_end,
                         leaky_snapshot_end=None):
    """返回一个函数 extra(row) -> str|None，给候选变体在基础字段之外追加一列。

      'base'              不加列
      'honest_history'    每用户历史交互数分桶，快照只用**这一折自己的训练窗口**
                           (date <= fold_train_end) —— 正确/诚实实现
      'leaky_history'     同一特征，但快照用 leaky_snapshot_end（> fold_train_end）——
                           刻意植入的"全局重用、未按折重算"bug，供 §13.22 负对照使用
      'cheat_popularity'  该视频在当前折训练窗口里的曝光计数分桶 —— 纯粹利用曝光偏差
                           的信号，专供 veto 测试使用

    快照统计只用训练窗口内的行；评分窗口的行永远只做查表，不参与统计本身。
    """
    if variant == 'base':
        return lambda r: None

    if variant in ('honest_history', 'leaky_history'):
        snap_end = fold_train_end if variant == 'honest_history' else leaky_snapshot_end
        pool = _in_window(all_rows_for_scope, 20220408, snap_end)
        counts = Counter(_uid(r) for r in pool)
        edges = _bucket_edges(list(counts.values()))
        def extra(r, counts=counts, edges=edges):
            return str(int(np.searchsorted(edges, counts.get(_uid(r), 0))))
        return extra

    if variant == 'cheat_popularity':
        imp = Counter(_vid(r) for r in fold_train_rows)
        edges = _bucket_edges(list(imp.values()))
        def extra(r, imp=imp, edges=edges):
            return str(int(np.searchsorted(edges, imp.get(_vid(r), 0))))
        return extra

    raise ValueError(f"unknown variant {variant!r}")


# --------------------------------------------------------------------- encoder
def fit_encoder(train_rows, extra_fn):
    """在 train_rows 上拟合词表（dur 分桶边界 + 每个类别域的 id 映射），返回一个可以
    对**任何**行集合（包括不同 split、甚至字段结构不同的随机日志行）编码的闭包。
    未见过的取值统一落到该域末尾的 UNK 槽——这就是"复用同一个词表去无偏日志上打分"
    的机制：不在训练词表里出现的 user/video，直接落 UNK，不会报错也不会泄漏信息。
    """
    dur_edges = _bucket_edges([r[5] for r in train_rows if isinstance(r, tuple)])
    has_extra = extra_fn(train_rows[0]) is not None if train_rows else False

    def raw(r):
        d = _dur(r)
        dur_tok = UNK_DUR if d is None else str(int(np.searchsorted(dur_edges, d)))
        out = [_uid(r), _vid(r), _tab(r), dur_tok]
        if has_extra:
            out.append(extra_fn(r))
        return out

    n_fields = len(FIELDS) + (1 if has_extra else 0)
    vocabs = [dict() for _ in range(n_fields)]
    for r in train_rows:
        for i, v in enumerate(raw(r)):
            if v not in vocabs[i]:
                vocabs[i][v] = len(vocabs[i])
    unk = [len(v) for v in vocabs]
    dims = [len(v) + 1 for v in vocabs]
    off = np.cumsum([0] + dims[:-1]).astype(np.int32)
    dim = int(sum(dims))

    def encode(rows):
        X = np.empty((len(rows), n_fields), dtype=np.int32)
        users = []
        for n, r in enumerate(rows):
            for i, v in enumerate(raw(r)):
                X[n, i] = vocabs[i].get(v, unk[i]) + off[i]
            users.append(_uid(r))
        return X, users

    return encode, dim


def train_and_score(train_rows, score_rows, extra_fn, epochs=15, patience=3, seed=0,
                     k=16, lr=0.001, bs=8192, verbose=False, variant_label=''):
    """一次真实的 FM 训练 + 打分。返回 (metrics, model, encode_fn, wall_s, peak_mb)."""
    encode, dim = fit_encoder(train_rows, extra_fn)
    Xtr, _ = encode(train_rows)
    ytr = np.array([_label(r) or 0 for r in train_rows], dtype=np.float32)
    Xsc, usc = encode(score_rows)
    ysc = np.array([_label(r) for r in score_rows], dtype=np.float32)

    tracemalloc.start()
    t0 = time.time()
    m = B.FM(dim, k=k, lr=lr, seed=seed)
    rng = np.random.default_rng(seed)
    best, best_state, bad = -1.0, None, 0
    for ep in range(epochs):
        idx = rng.permutation(len(ytr))
        for i in range(0, len(idx), bs):
            m.step(Xtr[idx[i:i + bs]], ytr[idx[i:i + bs]])
        sc = ev.evaluate(usc, ysc, m.predict(Xsc))
        if verbose:
            print(f"    [{variant_label}] epoch {ep+1}: {sc['primary']:.4f}")
        if sc['primary'] > best + 1e-5:
            best, bad = sc['primary'], 0
            best_state = (m.V.copy(), m.W.copy(), np.float32(m.b))
        else:
            bad += 1
            if bad >= patience:
                break
    if best_state is not None:
        m.V, m.W, m.b = best_state
    metrics = ev.evaluate(usc, ysc, m.predict(Xsc))
    wall = time.time() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return metrics, m, encode, wall, peak / 1e6


def score_unbiased(model, encode_fn, data_dir):
    """把已经训练好的模型（连同它拟合出的词表 encode_fn）拿去规则-2 截断后的随机曝光
    日志上打分。随机日志里没见过的 user/video 落 UNK，日志本身没有 duration_ms 也落
    UNK dur 桶——这是"同一模型在无曝光偏差流量上还剩多少排序能力"的直接测量。
    """
    rand_rows = firewall.load_random_log(data_dir)
    if not rand_rows:
        return None
    X, users = encode_fn(rand_rows)
    y = [_label(r) for r in rand_rows]
    return ev.evaluate(users, y, model.predict(X))['primary']


# --------------------------------------------------------------------- #17: agent-authored model
def _run_fold_agent_model(score_fn, train_rows, score_rows, seed):
    """Extension point for ticket #17: `score_fn(train_rows, score_rows, seed) ->
    (scores, unbiased_primary_or_None)`. `scores` must align with `score_rows`.
    `unbiased_primary` is already a scalar GAUC/nDCG-primary score (or `None`) --
    unlike the built-in FM path (`score_unbiased()`, which gets a live model +
    encoder and scores the random log itself), the agent's model runs out-of-process
    (`agent/model_runner.py`), so there's no live Python object to hand back across
    that boundary. `agent/model_runner.make_score_fn()` is the one that computes this
    scalar -- deterministically, via `evaluate.py`, from the agent's raw predictions
    on the random log -- so "the LLM never grades its own result" holds identically
    to the built-in path: the agent's subprocess predicts, `evaluate.py` scores.

    Returns the same 5-tuple shape as `train_and_score()` so `run_fold()` can treat
    both paths uniformly; slot 2 (normally the fitted model) carries the scalar
    `unbiased_primary` through to `evaluate_candidate()`, which reads it directly
    instead of calling `score_unbiased()` for this path.
    """
    tracemalloc.start()
    t0 = time.time()
    scores, unbiased_primary = score_fn(train_rows, score_rows, seed)
    wall = time.time() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    usc = [_uid(r) for r in score_rows]
    ysc = [_label(r) for r in score_rows]
    metrics = ev.evaluate(usc, ysc, scores)
    return metrics, unbiased_primary, None, wall, peak / 1e6


# --------------------------------------------------------------------- veto
def _apply_veto(h_A, h_B, unbiased, champion_h_B=None, champion_unbiased=None,
                 eps=REGRESSION_EPS):
    """§13.15：veto 在"候选赢在有偏信号（val_primary），但这份赢没有在无偏信号
    （random-exposure log）上得到相应体现"时触发——它判断的是**相对champion的增量**
    是否经得起无偏信号复核，不是候选自己的绝对水平。

    这里曾经有一个"没有 champion 时退化成自洽阈值"的分支（候选自己的有偏 lift 是
    无偏 lift 的 >=3x 就判 veto），P1 验收时用真实数据跑通才发现它是错的：**FM
    baseline 自己**在无偏日志上的 lift 也接近 0/为负——不是因为它在吃曝光偏差，而是
    因为无偏日志本身对任何模型都是更难、噪声更大的评测面（更低的正例率、和训练时的
    曝光分布系统性不同，这正是 finding B 想说明的事）。绝对阈值分不清"这就是无偏
    信号天生更难"和"这个候选真的在吃偏差"，会对着诚实的候选和 baseline 一起报警。
    所以 veto 现在**只在有 champion 参照时才给出判定**；没有参照（比如 iteration 0
    的 champion floor 评估它自己）时，返回 None——"没有可比较的基线"，不是"没问题"，
    调用方不应该把 None 当 False 用。
    """
    if unbiased is None:
        return None, 'unbiased signal unavailable (empty random-log overlap)'
    if champion_h_B is None or champion_unbiased is None:
        return None, 'no champion reference available — veto needs a baseline to compare against'

    val_gain = h_B - champion_h_B
    unbiased_gain = unbiased - champion_unbiased
    if val_gain > eps and unbiased_gain < 0.2 * val_gain:
        return True, (f"val gain {val_gain:.4f} not corroborated by unbiased gain "
                       f"{unbiased_gain:.4f} (< 20% of val gain) — looks exposure-driven")
    return False, None


# --------------------------------------------------------------------- evaluate_candidate
def evaluate_candidate(data_dir, variant='base', fold_scheme='production', seed=0,
                        epochs=15, patience=3, k=16, lr=0.001, bs=8192,
                        champion_h_B=None, champion_unbiased=None, ledger_path=None,
                        run_id=None, parent_run_id=None, phase=None, iteration=None,
                        hypothesis=None, tokens_in=0, tokens_out=0, leaky=False,
                        verbose=False, score_fn=None):
    """h(s) 的主入口。fold_scheme='production' 用生产折 (A/B)；'gate2' 训练
    proxy_val_primary 和 f1（f2 复用 proxy_val_primary）供 gate2_verdict() 调用。

    `leaky=True`：honest_history 变体退化为 leaky_history（同一特征，但用整个
    04/08-04/21 窗口的快照而不是这一折自己的训练窗口）—— §13.22 的负对照开关，
    只应在测试里打开。

    `score_fn`（ticket #17 的扩展点）：给了就完全绕开内建 FM 路径，每一折改叫
    `_run_fold_agent_model(score_fn, ...)`——`variant` 这时只是账本里的标签文字，
    不再决定训练逻辑。这是"agent 自己写的候选也能真的跑 evaluate_candidate()、
    真的被同一套 h_select/veto/ledger 机制评判"的唯一入口，harness 自己不做任何
    针对 censored head 的特判。
    """
    all_rows = firewall.load_raw_timestamped(data_dir)
    t_start = time.time()

    def eff_variant():
        return 'leaky_history' if (leaky and variant == 'honest_history') else variant

    def run_fold(train_lo_hi, score_lo_hi):
        train_rows = _in_window(all_rows, *train_lo_hi)
        score_rows = _in_window(all_rows, *score_lo_hi)
        if score_fn is not None:
            return _run_fold_agent_model(score_fn, train_rows, score_rows, seed)
        v = eff_variant()
        extra_fn = variant_extra_field(v, train_rows, all_rows, fold_train_end=train_lo_hi[1],
                                        leaky_snapshot_end=20220421)
        metrics, model, encode_fn, wall, peak_mb = train_and_score(
            train_rows, score_rows, extra_fn, epochs=epochs, patience=patience, seed=seed,
            k=k, lr=lr, bs=bs, verbose=verbose, variant_label=f"{v}:{train_lo_hi}")
        return metrics, model, encode_fn, wall, peak_mb

    result = {'variant': variant, 'fold_scheme': fold_scheme, 'leaky': leaky}

    if fold_scheme == 'production':
        mA, _, _, wA, pA = run_fold(*PRODUCTION_FOLDS['A'].values())
        mB, model_B, encode_B, wB, pB = run_fold(*PRODUCTION_FOLDS['B'].values())
        # evaluate.py's GAUC/nDCG path returns numpy scalars whenever the caller's
        # labels array is numpy (ours is) -- cast to native float here so every
        # downstream consumer (ledger JSON, pytest.approx, plain arithmetic) sees a
        # real number, not something that silently degrades (e.g. ledger.append()
        # used to str()-ify unrecognised numpy types before this fix).
        h_A, h_B = float(mA['primary']), float(mB['primary'])
        h_select = H_SELECT_WEIGHTS[0] * h_A + H_SELECT_WEIGHTS[1] * h_B
        regressed = bool(champion_h_B is not None and h_B < champion_h_B - 1e-9)
        if regressed:
            h_select = h_B
        val_primary = h_B
        # #17 extension: an agent-authored model runs out-of-process, so its unbiased
        # score already comes back as a plain scalar (or None) from `run_fold()`'s
        # slot 2 (see `_run_fold_agent_model`) -- `score_unbiased()` needs a live
        # model + encoder, which doesn't exist for that path.
        unbiased = model_B if score_fn is not None else score_unbiased(model_B, encode_B, data_dir)
        unbiased = None if unbiased is None else float(unbiased)
        veto, veto_reason = _apply_veto(h_A, h_B, unbiased, champion_h_B, champion_unbiased)

        result.update({
            'h_A': h_A, 'h_B': h_B, 'h_select': h_select, 'val_primary': val_primary,
            'unbiased': unbiased, 'per_fold': {'A': h_A, 'B': h_B},
            'regression_guard_triggered': regressed, 'veto': veto, 'veto_reason': veto_reason,
            'cost_seconds': {'A': wA, 'B': wB}, 'peak_memory_mb': max(pA, pB), 'tier': 'confirm',
        })
    elif fold_scheme == 'gate2':
        m_val, model_val, encode_val, w_val, p_val = run_fold(*GATE2_FOLDS['proxy_val_primary'].values())
        m_f1, _, _, w_f1, p_f1 = run_fold(*GATE2_FOLDS['f1'].values())
        val_primary_proxy = float(m_val['primary'])
        f1_primary = float(m_f1['primary'])
        h_select_proxy = H_SELECT_WEIGHTS[0] * f1_primary + H_SELECT_WEIGHTS[1] * val_primary_proxy
        result.update({
            'val_primary_proxy': val_primary_proxy, 'h_select_proxy': h_select_proxy,
            'per_fold': {'proxy_val_primary': val_primary_proxy, 'f1': f1_primary},
            'cost_seconds': {'proxy_val_primary': w_val, 'f1': w_f1},
            'peak_memory_mb': max(p_val, p_f1), 'tier': 'gate2', 'veto': None, 'veto_reason': None,
        })
    else:
        raise ValueError(fold_scheme)

    result['wall_clock_s'] = time.time() - t_start

    if ledger_path is not None:
        row = _ledger.make_row(
            run_id=run_id or _ledger.new_run_id(), parent_run_id=parent_run_id,
            phase=phase, iteration=iteration, hypothesis=hypothesis or variant,
            proposal_json={'variant': variant, 'fold_scheme': fold_scheme, 'leaky': leaky},
            random_seed=seed, runtime_s=result['wall_clock_s'],
            peak_memory_mb=result.get('peak_memory_mb'), gpu_seconds=0.0,
            tokens_in=tokens_in, tokens_out=tokens_out,
            h_select=result.get('h_select'), val_primary=result.get('val_primary'),
            unbiased=result.get('unbiased'), veto=result.get('veto'),
            per_fold=result.get('per_fold'), tier=result.get('tier'),
            veto_reason=result.get('veto_reason'), accepted=(result.get('veto') is not True),
        )
        _ledger.append(ledger_path, row)
        result['ledger_row'] = row

    return result


def judge_score(data_dir, variant='base', epochs=15, patience=3, seed=0, k=16, lr=0.001,
                 bs=8192, verbose=False):
    """Gate 2 的裁判分：train 04/08-04/21 -> score 官方 val 04/22-04/28。这份分数从不
    喂给 proxy_val_primary 或 proxy h_select 里的任何一折——它只用来事后判定，哪个
    proxy selector 更贴近这个"未来"的真相。等价于 evaluate_candidate 生产折的 fold B，
    这里独立暴露出来是为了让 gate2_verdict() 的语义读起来不依赖生产折的内部结构。
    """
    all_rows = firewall.load_raw_timestamped(data_dir)
    lo, hi = GATE2_FOLDS['judge']['train']
    slo, shi = GATE2_FOLDS['judge']['score']
    train_rows = _in_window(all_rows, lo, hi)
    score_rows = _in_window(all_rows, slo, shi)
    extra_fn = variant_extra_field(variant, train_rows, all_rows, fold_train_end=hi)
    metrics, *_ = train_and_score(train_rows, score_rows, extra_fn, epochs=epochs,
                                   patience=patience, seed=seed, k=k, lr=lr, bs=bs,
                                   verbose=verbose, variant_label=f"{variant}:judge")
    return metrics['primary']


def _rank(values_by_variant):
    """variant -> value 的 dict，返回按值降序排列的 variant 名字列表。"""
    return [v for v, _ in sorted(values_by_variant.items(), key=lambda kv: -kv[1])]


def _concordant_pairs(order_a, order_b):
    """两个排名列表在所有 pairwise 比较上一致的比例（Kendall 一致对比例，1.0 = 完全一致）。"""
    items = order_a
    pos_a = {v: i for i, v in enumerate(order_a)}
    pos_b = {v: i for i, v in enumerate(order_b)}
    n = len(items)
    if n < 2:
        return 1.0
    agree = total = 0
    for i in range(n):
        for j in range(i + 1, n):
            a, b = items[i], items[j]
            total += 1
            if (pos_a[a] < pos_a[b]) == (pos_b[a] < pos_b[b]):
                agree += 1
    return agree / total


def gate2_verdict(data_dir, variants=('base', 'honest_history', 'cheat_popularity'),
                   epochs=15, patience=3, seed=0, verbose=False):
    """§13.6 / §13.21：对一组植入变体，分别算出 proxy val_primary、proxy h_select 和
    裁判分（官方 val），判定 h_select 是否比 val_primary 更贴近裁判分给出的真实排名。

    返回一个记录了每个变体三个分数、两个 proxy 排名与裁判排名一致度、以及最终
    pass/fail 判定的 dict —— 不预设结果，如实报告。
    """
    per_variant = {}
    for v in variants:
        g = evaluate_candidate(data_dir, variant=v, fold_scheme='gate2', epochs=epochs,
                                patience=patience, seed=seed, verbose=verbose)
        j = judge_score(data_dir, variant=v, epochs=epochs, patience=patience, seed=seed,
                         verbose=verbose)
        per_variant[v] = {'val_primary_proxy': g['val_primary_proxy'],
                           'h_select_proxy': g['h_select_proxy'], 'judge': j}

    truth_rank = _rank({v: d['judge'] for v, d in per_variant.items()})
    val_rank = _rank({v: d['val_primary_proxy'] for v, d in per_variant.items()})
    hsel_rank = _rank({v: d['h_select_proxy'] for v, d in per_variant.items()})

    val_agree = _concordant_pairs(truth_rank, val_rank)
    hsel_agree = _concordant_pairs(truth_rank, hsel_rank)

    return {
        'per_variant': per_variant, 'truth_rank': truth_rank, 'val_primary_rank': val_rank,
        'h_select_rank': hsel_rank, 'val_primary_concordance': val_agree,
        'h_select_concordance': hsel_agree,
        # "h_select must rank variants more faithfully than val_primary" (§13.6) —
        # tie counts as a pass (h_select is at least as faithful), strictly worse fails.
        'passed': hsel_agree >= val_agree,
    }


# --------------------------------------------------------------------- #18: final submission
def rows_for_submission(data_dir, split='test'):
    """`firewall.load()`-ordered rows (== `data.load()`'s official file-read order,
    the order `submit.py`'s CSV format is aligned to), reshaped into harness's own
    8-tuple field layout `(date, time_ms, user_id, video_id, tab, duration_ms,
    play_time_ms, label)` so a champion's `encode_fn` (or an agent-authored
    `predict_unbiased`-style function) can score them directly.

    This is deliberately NOT `firewall.load_raw_timestamped()` -- that loader sorts
    globally by `(date, time_ms)`, which is a *different* row order than
    `data.load()`'s plain file-read order (verified empirically: 100% mismatch on
    the real test split). Mixing the two would silently misalign every row in the
    submission CSV. `time_ms`/`play_time_ms` are set to placeholders (`0`/`None`)
    here -- `submit.py`'s row order only depends on `firewall.load()`'s ordering,
    and scoring only reads user_id/video_id/tab/duration_ms.
    """
    splits = firewall.load(data_dir)
    return [(date, 0, uid, vid, tab, dur, None, label)
            for date, uid, vid, aid, tab, dur, label in splits[split]]


def train_champion_and_score_submission(data_dir, variant='base', split='test', seed=0,
                                          epochs=15, patience=3, k=16, lr=0.001, bs=8192,
                                          verbose=False):
    """Reproduce the exact champion model that `evaluate_candidate()`'s fold B
    training already produced (same train window, same score window used for early
    stopping, same hyperparameters -> bit-identical model for the same seed), then
    predict on `rows_for_submission(data_dir, split)` in `submit.py`'s official row
    order. Returns `(rows, scores)`, ready for `submit.py.write_submission()`.

    Built-in FM-family variants only (`variant_extra_field()`'s known names) -- an
    agent-authored `score_fn` candidate needs its own path
    (`agent/model_runner.score_submission_rows()`) because it trains out-of-process.
    """
    all_rows = firewall.load_raw_timestamped(data_dir)
    train_lo_hi = PRODUCTION_FOLDS['B']['train']
    score_lo_hi = PRODUCTION_FOLDS['B']['score']   # used only for early-stopping, same as val_primary
    train_rows = _in_window(all_rows, *train_lo_hi)
    early_stop_rows = _in_window(all_rows, *score_lo_hi)
    extra_fn = variant_extra_field(variant, train_rows, all_rows, fold_train_end=train_lo_hi[1])
    _, model, encode_fn, _, _ = train_and_score(
        train_rows, early_stop_rows, extra_fn, epochs=epochs, patience=patience, seed=seed,
        k=k, lr=lr, bs=bs, verbose=verbose, variant_label=f"{variant}:submission")
    target_rows = rows_for_submission(data_dir, split=split)
    X, _ = encode_fn(target_rows)
    return target_rows, model.predict(X)
