"""issue #12 — findings as tools, not facts."""
import pytest

import preflight
import tools


def test_known_label_rule_agrees_about_998(data_dir):
    rows = tools._train_rows(data_dir)
    nonzero = [r for r in rows if r[5] > 0]
    agreement = tools.test_label_hypothesis(
        "None if duration_ms == 0 else (1 if play_time_ms >= min(18000, duration_ms) else 0)",
        rows=nonzero)
    assert agreement == pytest.approx(0.9976, abs=0.003)


def test_naive_rule_including_zero_duration_is_worse(data_dir):
    """duration_ms == 0 rows are 89% of the rule's residual error (plan §6) — a naive
    hypothesis that doesn't special-case them should score meaningfully lower."""
    rows = tools._train_rows(data_dir)
    naive = tools.test_label_hypothesis(
        "1 if play_time_ms >= min(18000, duration_ms) else 0", rows=rows)
    assert naive == pytest.approx(0.9781, abs=0.003)
    assert naive < 0.99


def test_tool_is_callable_without_any_agent_or_llm_code():
    """No LLM client, no agent chassis import anywhere in tools.py."""
    import ast
    import inspect
    src = inspect.getsource(tools)
    tree = ast.parse(src)
    forbidden = {'litellm', 'openai', 'anthropic', 'agent'}
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split('.')[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split('.')[0])
    assert not (imported & forbidden)


def test_measure_exposure_gap_matches_finding_b(data_dir):
    gap = tools.measure_exposure_gap(data_dir)
    assert gap == pytest.approx(3.9, abs=0.3)


# --------------------------------------------------------------------- V-23
def test_label_rule_not_in_prompts_passes_vacuously_today():
    preflight.check_label_rule_not_in_prompts()


def test_label_rule_literal_in_a_prompt_file_is_caught(tmp_path):
    prompts_dir = tmp_path / 'prompts'
    prompts_dir.mkdir()
    (prompts_dir / 'ablation_prompt.md').write_text(
        "hint: long_view = 1 if play_time_ms >= min(18000, duration_ms) else 0")
    with pytest.raises(preflight.PreflightFailure):
        preflight.check_label_rule_not_in_prompts(repo_root=str(tmp_path))
