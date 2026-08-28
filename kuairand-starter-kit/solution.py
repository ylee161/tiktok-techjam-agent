"""solution.py —— block registry + factorial_ablation（ticket #15, V-24/M7）。

一个候选 solution 由 5 个固定 block 组成。`factorial_ablation()` **只**在这 5 个
block 上做消融——不多不少，这是 V-24 "enumerates exactly those and no others" 的
字面要求。做法是 one-at-a-time（CHECKLIST Block 5 自己写的 fallback 形状：
"factorial_ablation (fall back to one-at-a-time)"）——每个 block 换一次它已知的
候选实现，其余 4 个 block 保持当前实现不变，跟同一个 baseline 比。

三个 block（model 的两个候选、loss 的一个候选）目前只是 **staged**（写了
seed_hypothesis，没有实现代码）——ticket #15 只要求"staged"，真正实现是 #17
（agent 自己发现 censored head）和更远的工作。ablation 表里这些行诚实地标
`status='staged_not_implemented'`，不是悄悄跳过（跳过就不是"exactly 5 rows"了）。

⚠️ `censored_head.py` 已经存在（P1 为了测单次候选训练成本写的，见其文件头），但
**这里故意不把它接进 model block 的候选实现**——P3 Block 9（#17）的验收条款明确
要求"the agent receives only the seeded proposal, never hand-built censored-head
code"。把 P1 写好的代码接进 factorial_ablation() 会让 #17 的"agent 自己发现"变成
"读现成代码"，所以 model block 的 censored_watch_time_head 候选在这里只有
seed_hypothesis 文字，没有 impl_fn —— 这是有意的边界，不是漏做。

**P3 Block 9 (#17) 结果**：agent 真的用这段 seed_hypothesis 独立跑通了一次
discovery（`agent/discovery.py` + `agent/model_runner.py` + `harness.py` 的
`score_fn` 扩展点，见 issue #17）——真调用 `test_label_hypothesis()` 4 次、
真写代码（一个 censored lognormal regression，不是种子文字里的"bucketed"
写法，是它自己的设计）、真训练、真评分。但 `h_select=0.5529` 没能超过
`fm` floor 的 `0.6069`——这里仍然是 `implemented: False`，如实反映"没赢"，
不是流程没跑通。跑通的证据在 `discovery_p3_block9_result.json` /
`ledger_p3_block9_discovery.jsonl`。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness  # noqa: E402

BLOCK_REGISTRY = {
    'features': {
        'current': 'base',
        'candidates': [
            {'name': 'base', 'implemented': True},
            {'name': 'honest_history', 'implemented': True},
            {'name': 'cheat_popularity', 'implemented': True},  # veto bait, not a real proposal
        ],
    },
    'model': {
        'current': 'fm',
        'candidates': [
            {'name': 'fm', 'implemented': True},
            {'name': 'censored_watch_time_head', 'implemented': False, 'seed_hypothesis': (
                "duration_ms and play_time_ms encode more than a single long_view threshold "
                "throws away -- model watch-time directly as a censored regression (some rows "
                "only give a lower bound on watch time) and derive P(long_view) from the "
                "fitted distribution instead of one learned embedding-dot-product logit.")},
            {'name': 'sequence_head', 'implemented': False, 'seed_hypothesis': (
                "a user's own recent interaction sequence carries session-level intent a "
                "static user_id embedding can't -- attend over the last-N videos the user "
                "watched strictly before this row's timestamp instead of a flat user "
                "embedding.")},
        ],
    },
    'loss': {
        'current': 'pointwise_bce',
        'candidates': [
            {'name': 'pointwise_bce', 'implemented': True},
            {'name': 'listwise', 'implemented': False, 'seed_hypothesis': (
                "the eval metric (GAUC/nDCG@5) is a within-user ranking metric, but training "
                "optimises a pointwise per-row loss that never compares two impressions from "
                "the same user against each other -- try a listwise loss grouped by "
                "(user_id, request) so the training target matches the eval metric.")},
        ],
    },
    'training_loop': {
        'current': 'epoch_loop_early_stopping',
        'candidates': [{'name': 'epoch_loop_early_stopping', 'implemented': True}],
    },
    'scoring': {
        'current': 'gauc_ndcg5_mean',
        'candidates': [{'name': 'gauc_ndcg5_mean', 'implemented': True}],
        # 标准规则：Deterministic code owns evaluation, evaluate.py never modified.
        # 这个 block 永远只有一个候选——它在 registry 里出现是为了让"5 个 block"
        # 这句话对 factorial_ablation() 的输出成立，不是为了真的消融评分口径本身。
    },
}


def factorial_ablation(data_dir, champion_h_B=None, champion_unbiased=None, **eval_kwargs):
    """One-at-a-time ablation：跑一次 baseline（全部 block 用 current），然后对
    每个 block 依次换成它的下一个候选（其余 block 不变），记一行。返回值里
    `rows` 恰好有 `len(BLOCK_REGISTRY)` 条——V-24 的"one row per declared block"。
    """
    baseline = harness.evaluate_candidate(
        data_dir, variant=BLOCK_REGISTRY['features']['current'], fold_scheme='production',
        champion_h_B=champion_h_B, champion_unbiased=champion_unbiased, **eval_kwargs)

    rows = []
    for block_name, block in BLOCK_REGISTRY.items():
        alt = next((c for c in block['candidates'] if c['name'] != block['current']), None)
        if alt is None:
            rows.append({'block': block_name, 'candidate': block['current'],
                         'status': 'only_implementation', 'delta_h_select': 0.0})
            continue
        if not alt.get('implemented'):
            rows.append({'block': block_name, 'candidate': alt['name'],
                         'status': 'staged_not_implemented',
                         'seed_hypothesis': alt.get('seed_hypothesis'), 'delta_h_select': None})
            continue
        # Today only the 'features' block has a second *implemented* candidate —
        # this branch is the one that actually trains something.
        cand = harness.evaluate_candidate(
            data_dir, variant=alt['name'], fold_scheme='production',
            champion_h_B=champion_h_B, champion_unbiased=champion_unbiased, **eval_kwargs)
        rows.append({'block': block_name, 'candidate': alt['name'], 'status': 'ran',
                      'delta_h_select': cand['h_select'] - baseline['h_select']})

    assert len(rows) == len(BLOCK_REGISTRY), "one row per declared block, no more, no fewer"
    return {'baseline': baseline, 'rows': rows}


# --------------------------------------------------------------------- V-14: ablation sanity
def ablation_sanity_check(data_dir, epochs=8, seed=0):
    """"Reproduces the organisers' published 'no gain' static-feature result within
    noise" (V-14). This is the same measurement Firewall Rule 3's quantification
    already made for real (CHECKLIST P1 Block 1: video_features_statistic_pure.csv as
    an extra static feature gave test primary 0.5948 vs 0.5953 baseline, delta -0.0005,
    inside the baseline's own measured noise σ=0.0008) — re-run here at low epochs so
    #15 has its own fresh confirmation rather than only citing a P1 number.
    """
    import quantify_stat_leakage as qsl
    noise_sigma = 0.0008  # baseline_scores.json's std_over_5_seeds.test_GAUC-adjacent primary noise
    result = qsl.run(data_dir, epochs=epochs, seed=seed)
    within_noise = abs(result['delta']) <= 3 * noise_sigma
    return {**result, 'noise_sigma': noise_sigma, 'within_noise': within_noise}
