"""P2 Block 7 — solution.py block registry + factorial_ablation (ticket #15, V-24/M7,
V-14). `test_factorial_ablation_*` does real FM training (2 evaluate_candidate calls at
FAST settings); `test_ablation_sanity_check_within_noise` is marked slow (two full-size
trains via quantify_stat_leakage.py).
"""
import os
import sys

import pytest

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT_ROOT)

import solution as S  # noqa: E402

FAST = dict(epochs=8, patience=2)


# --------------------------------------------------------------------- registry shape (V-24)
def test_block_registry_declares_exactly_five_blocks():
    assert set(S.BLOCK_REGISTRY) == {'features', 'model', 'loss', 'training_loop', 'scoring'}


def test_every_block_has_a_current_implementation_listed_among_its_candidates():
    for name, block in S.BLOCK_REGISTRY.items():
        names = {c['name'] for c in block['candidates']}
        assert block['current'] in names, f"{name}: current={block['current']!r} not in candidates"


def test_scoring_block_is_immutable_single_candidate():
    # "Deterministic code owns evaluation" / "never modify evaluate.py" — scoring must
    # never carry a second, alternative candidate.
    assert len(S.BLOCK_REGISTRY['scoring']['candidates']) == 1


def test_staged_candidates_carry_a_seed_hypothesis_not_an_implementation():
    for block in S.BLOCK_REGISTRY.values():
        for c in block['candidates']:
            if not c['implemented']:
                assert 'seed_hypothesis' in c and c['seed_hypothesis']


# --------------------------------------------------------------------- factorial_ablation (real, FAST)
def test_factorial_ablation_produces_one_row_per_declared_block(data_dir):
    result = S.factorial_ablation(data_dir, **FAST)
    assert len(result['rows']) == len(S.BLOCK_REGISTRY) == 5
    blocks_seen = {r['block'] for r in result['rows']}
    assert blocks_seen == set(S.BLOCK_REGISTRY)


def test_factorial_ablation_only_features_block_actually_ran(data_dir):
    result = S.factorial_ablation(data_dir, **FAST)
    by_block = {r['block']: r for r in result['rows']}
    assert by_block['features']['status'] == 'ran'
    assert by_block['features']['delta_h_select'] is not None
    for name in ('training_loop', 'scoring'):
        assert by_block[name]['status'] == 'only_implementation'
    for name in ('model', 'loss'):
        assert by_block[name]['status'] == 'staged_not_implemented'
        assert by_block[name]['delta_h_select'] is None


# --------------------------------------------------------------------- V-14
@pytest.mark.slow
def test_ablation_sanity_check_within_noise(data_dir):
    result = S.ablation_sanity_check(data_dir, epochs=8)
    assert result['within_noise'], (
        f"static-feature delta {result['delta']:+.4f} exceeds 3x baseline noise "
        f"({3*result['noise_sigma']:.4f}) — the organisers' 'no gain' result did not "
        f"reproduce at these settings")
