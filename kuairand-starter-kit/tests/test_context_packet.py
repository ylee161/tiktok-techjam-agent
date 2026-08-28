"""P2 Block 8 — bounded context packet (ticket #16, V-19). Pure logic, no LLM/data needed."""
import os
import sys

import pytest

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT_ROOT)

from agent import context_packet as CP  # noqa: E402


def test_packet_is_bounded_not_accumulated_transcript():
    """Packet size must not grow unboundedly with iteration count — feed it a long
    fake history and confirm only the last RECENT_HISTORY_WINDOW entries survive."""
    long_history = [{'run_id': str(i), 'hypothesis': f'h{i}', 'h_select': 0.5,
                      'val_primary': 0.5, 'accepted': False, 'veto': None}
                     for i in range(500)]
    packet = CP.build_packet({'outer_iteration': 500}, recent_history=long_history)
    assert len(packet['recent_history']) == CP.RECENT_HISTORY_WINDOW
    assert packet['recent_history'][-1]['run_id'] == '499'   # kept the *most recent*, not the oldest


def test_packet_summarizes_iterations_not_full_ledger_rows():
    row = {'run_id': 'x', 'hypothesis': 'h', 'h_select': 0.6, 'val_primary': 0.6,
           'accepted': True, 'veto': False, 'proposal_json': {'huge': 'blob' * 1000},
           'checker_results': ['a'] * 1000}
    packet = CP.build_packet({}, recent_history=[row])
    summarized = packet['recent_history'][0]
    assert 'proposal_json' not in summarized
    assert 'checker_results' not in summarized


def test_packet_size_does_not_grow_with_iteration_count():
    one_row = {'run_id': '1', 'hypothesis': 'h', 'h_select': 0.5, 'val_primary': 0.5,
               'accepted': False, 'veto': None}
    # Both histories already meet/exceed the window, so both get capped to the same
    # RECENT_HISTORY_WINDOW size — the point is packet size is flat once past that
    # point, not that a single-item history equals a 10000-item one.
    small_history = [one_row] * CP.RECENT_HISTORY_WINDOW
    huge_history = [one_row] * 10000
    p_small = CP.build_packet({}, recent_history=small_history)
    p_huge = CP.build_packet({}, recent_history=huge_history)
    assert CP.count_tokens(str(p_small)) == CP.count_tokens(str(p_huge))


def test_assert_within_budget_raises_over_ceiling():
    huge_packet = {'blob': 'x' * 100000}
    with pytest.raises(CP.ContextBudgetExceeded):
        CP.assert_within_budget(huge_packet, max_tokens=100)


def test_assert_within_budget_passes_under_ceiling():
    small_packet = {'a': 1}
    n = CP.assert_within_budget(small_packet, max_tokens=1000)
    assert n > 0


def test_count_tokens_is_a_real_positive_estimate():
    assert CP.count_tokens('hello world') > 0
    assert CP.count_tokens('hello world ' * 100) > CP.count_tokens('hello world')
