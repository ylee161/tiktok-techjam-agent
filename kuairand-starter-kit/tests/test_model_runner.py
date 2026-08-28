"""ticket #17 — agent/model_runner.py: run an agent-authored `fit_predict` for real,
out-of-process, and feed its raw predictions through evaluate.py deterministically."""
import os
import sys

import numpy as np
import pytest

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT_ROOT)

from agent import model_runner  # noqa: E402

CONST_CODE = (
    "import numpy as np\n"
    "def fit_predict(train_rows, score_rows, seed=0):\n"
    "    return np.full(len(score_rows), 0.5, dtype=np.float64)\n"
)

CONST_CODE_WITH_UNBIASED = CONST_CODE + (
    "def predict_unbiased(rows):\n"
    "    return np.full(len(rows), 0.5, dtype=np.float64)\n"
)

SYNTAX_ERROR_CODE = "def fit_predict(train_rows, score_rows, seed=0:\n    pass\n"

RUNTIME_ERROR_CODE = (
    "def fit_predict(train_rows, score_rows, seed=0):\n"
    "    raise ValueError('boom')\n"
)

WRONG_LENGTH_CODE = (
    "import numpy as np\n"
    "def fit_predict(train_rows, score_rows, seed=0):\n"
    "    return np.zeros(3)\n"
)

BRACES_CODE = (
    "import numpy as np\n"
    "def fit_predict(train_rows, score_rows, seed=0):\n"
    "    d = {'a': 1, 'b': {'c': 2}}\n"
    "    f = f'{len(score_rows)} rows, {{literal braces}}'\n"
    "    return np.full(len(score_rows), 0.5, dtype=np.float64)\n"
)


def test_build_fold_script_survives_curly_braces_in_agent_code():
    """Regression test: an earlier draft used str.format() on the whole script, which
    a dict-literal or f-string in the agent's own code would corrupt. Plain
    concatenation (the actual implementation) must not have this problem."""
    script = model_runner.build_fold_script(BRACES_CODE, '/fake/data', (20220408, 20220414),
                                             (20220415, 20220421), 0, '/tmp/out.json', False)
    assert "{'a': 1, 'b': {'c': 2}}" in script
    assert "{literal braces}" in script
    compile(script, '<test>', 'exec')   # syntactically valid Python


@pytest.mark.slow
def test_run_fold_real_constant_model(data_dir):
    out, cat, result = model_runner.run_fold(CONST_CODE, data_dir, (20220408, 20220414),
                                              (20220415, 20220421), seed=0, need_unbiased=False)
    assert cat == 'none'
    assert len(out['scores']) > 0
    assert all(s == 0.5 for s in out['scores'])


@pytest.mark.slow
def test_run_fold_real_constant_model_with_unbiased(data_dir):
    out, cat, result = model_runner.run_fold(CONST_CODE_WITH_UNBIASED, data_dir,
                                              (20220408, 20220414), (20220415, 20220421),
                                              seed=0, need_unbiased=True)
    assert cat == 'none'
    assert out['unbiased_scores'] is not None
    assert len(out['unbiased_scores']) > 0


@pytest.mark.slow
def test_run_fold_classifies_syntax_error(data_dir):
    out, cat, result = model_runner.run_fold(SYNTAX_ERROR_CODE, data_dir, (20220408, 20220414),
                                              (20220415, 20220421), need_unbiased=False)
    assert out is None
    assert cat == 'syntax_error'


@pytest.mark.slow
def test_run_fold_classifies_runtime_error(data_dir):
    out, cat, result = model_runner.run_fold(RUNTIME_ERROR_CODE, data_dir, (20220408, 20220414),
                                              (20220415, 20220421), need_unbiased=False)
    assert out is None
    assert cat == 'runtime_error'
    assert 'boom' in result.stderr


@pytest.mark.slow
def test_run_fold_wrong_length_is_a_runtime_error(data_dir):
    out, cat, result = model_runner.run_fold(WRONG_LENGTH_CODE, data_dir, (20220408, 20220414),
                                              (20220415, 20220421), need_unbiased=False)
    assert out is None
    assert cat == 'runtime_error'


@pytest.mark.slow
def test_make_score_fn_computes_unbiased_primary_deterministically(data_dir):
    """The scoring itself (evaluate.py) runs in THIS process, not the agent's
    subprocess -- 'deterministic code owns evaluation' for the #17 path too."""
    score_fn = model_runner.make_score_fn(CONST_CODE_WITH_UNBIASED, data_dir)
    import firewall
    all_rows = firewall.load_raw_timestamped(data_dir)
    train_rows = [r for r in all_rows if 20220408 <= r[0] <= 20220414]
    score_rows = [r for r in all_rows if 20220415 <= r[0] <= 20220421]
    scores, unbiased = score_fn(train_rows, score_rows, 0)
    assert isinstance(scores, np.ndarray)
    assert len(scores) == len(score_rows)
    assert unbiased is not None
    assert 0.0 <= unbiased <= 1.0


@pytest.mark.slow
def test_make_score_fn_unbiased_none_when_not_defined(data_dir):
    score_fn = model_runner.make_score_fn(CONST_CODE, data_dir)
    import firewall
    all_rows = firewall.load_raw_timestamped(data_dir)
    train_rows = [r for r in all_rows if 20220408 <= r[0] <= 20220414]
    score_rows = [r for r in all_rows if 20220415 <= r[0] <= 20220421]
    scores, unbiased = score_fn(train_rows, score_rows, 0)
    assert unbiased is None


@pytest.mark.slow
def test_make_score_fn_raises_on_persistent_failure(data_dir):
    score_fn = model_runner.make_score_fn(RUNTIME_ERROR_CODE, data_dir)
    import firewall
    all_rows = firewall.load_raw_timestamped(data_dir)
    train_rows = [r for r in all_rows if 20220408 <= r[0] <= 20220414]
    score_rows = [r for r in all_rows if 20220415 <= r[0] <= 20220421]
    with pytest.raises(RuntimeError):
        score_fn(train_rows, score_rows, 0)
