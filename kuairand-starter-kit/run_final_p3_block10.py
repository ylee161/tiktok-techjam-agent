"""ticket #18 (P3 Block 10): the final run. Real champion floor, real live outer
iterations (chassis.run() + Block 8's make_full_live_iteration_fn), real
convergence-or-budget stop, real submission-selection assertions, real submission
file written from the champion's real retrained model.

⚠️ Budget note (Block 11's own requirement: label 50/6h as a planning assumption,
not a fact): `agent/config.py`'s OUTER_LOOP_MAX=50 / WALL_CLOCK_BUDGET_S=6h is
*itself* an unverified planning assumption (PDF: "Compute budget: TBD"). This
script additionally uses its OWN smaller session-scoped budget on top of that --
a real 6-hour unattended run doesn't fit an interactive review session. That's a
second, independent scoping decision, logged here explicitly, not silently
substituted for the plan's number.
"""
import os
import sys
import time
import json
import csv

sys.path.insert(0, '.')

# Deliberately-scoped-down real budget for THIS session's run (see module docstring).
# Set *before* importing agent.config (it reads these env vars at import time).
os.environ.setdefault('AURA_OUTER_LOOP_MAX', '8')
os.environ.setdefault('AURA_WALL_CLOCK_BUDGET_S', str(25 * 60))

from agent import router as R          # noqa: E402
from agent import run_iteration as RI  # noqa: E402
from agent import chassis              # noqa: E402
from agent import checkpoint_io        # noqa: E402
from agent import config               # noqa: E402
import harness                          # noqa: E402
import solution                         # noqa: E402
import ledger as _ledger                # noqa: E402

DATA_DIR = './KuaiRand-Pure/data'
CHECKPOINT_PATH = './checkpoint_p3_block10.json'
LEDGER_PATH = './ledger_p3_block10_final.jsonl'
SUBMISSION_PATH = './submission_p3_block10.csv'
SUBMISSION_VALID_PATH = './submission_p3_block10_valid.csv'   # for `submit.py --score --split valid`
FAST = dict(epochs=15, patience=3)   # production epochs (not the test-file FAST=8)


def write_submission_csv(path, rows, scores):
    """rows are harness's 8-tuple shape (date, time_ms, user_id, video_id, tab,
    duration_ms, play_time_ms, label) in `submit.py`'s official row order -- NOT
    `data.load()`'s 7-tuple shape, so the field indices here (r[2]/r[3]) differ from
    `submit.py.write_submission()`'s (x[1]/x[2]). Same CSV header/format either way,
    so `submit.py --check`/`--score` reads this file exactly as it would its own.
    """
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['row_id', 'user_id', 'video_id', 'score'])
        for i, (r, s) in enumerate(zip(rows, scores)):
            w.writerow([i, r[2], r[3], f"{float(s):.6g}"])


def main():
    # 'github' excluded: see run_discovery_p3_block9.py's own note -- its litellm
    # provider path hit a real, repeatable 'ascii' codec error in this pipeline,
    # independent of prompt content. qwen + deepseek_maas already carried every real
    # live call in Block 8's own tests; router failover exists to route around a
    # flaky deployment, so exclude it at the source instead of hoping cooldown does.
    usable_providers = [p for p in R.registered_providers() if p['name'] != 'github']
    router = R.build_router(providers=usable_providers)
    print(f"registered providers: {[p['name'] for p in R.registered_providers()]}")
    print(f"session budget: OUTER_LOOP_MAX={config.OUTER_LOOP_MAX} "
          f"WALL_CLOCK_BUDGET_S={config.WALL_CLOCK_BUDGET_S}")

    t_start = time.time()

    # 1. real champion floor (V-21) -- iteration 0, run_id='0', parent_run_id=None
    print("seeding champion floor (fm baseline)...")
    seed = RI.seed_champion_floor(DATA_DIR, ledger_path=LEDGER_PATH, **FAST)
    print(f"  champion floor: val_primary={seed['champion_val_primary']:.4f} "
          f"h_select={seed['champion_h_select']:.4f}")
    fm_val_primary = seed['champion_val_primary']

    # 2. pre-seed chassis state with the REAL champion (chassis's own _seed_champion_floor
    #    is a no-op placeholder -- see chassis.py's docstring -- so we seed for real here
    #    and write it as the starting checkpoint chassis.run() resumes from).
    state = chassis.fresh_state()
    state.update({
        'phase': chassis.PHASE_REFINEMENT,
        'champion_run_id': seed['champion_run_id'],
        'champion_val_primary': seed['champion_val_primary'],
        'champion_h_B': seed['champion_h_B'],
        'champion_unbiased': seed['champion_unbiased'],
    })
    checkpoint_io.save_checkpoint(CHECKPOINT_PATH, state)

    # 3. real live outer loop: A_ablation -> A_coder -> run_iteration() each iteration,
    #    real FM trains, real LLM calls, real ledger rows (Block 8's own mechanism).
    iteration_fn = RI.make_full_live_iteration_fn(DATA_DIR, router, solution.BLOCK_REGISTRY,
                                                   ledger_path=LEDGER_PATH, **FAST)
    print("running chassis outer loop...")
    final_state = chassis.run(iteration_fn, checkpoint_path=CHECKPOINT_PATH, ledger_path=LEDGER_PATH)

    converged_honestly = final_state.get('convergence_streak', 0) >= config.CONVERGENCE_N
    stop_reason = ('honest convergence' if converged_honestly
                    else 'deliberate stop at session budget (outer_iteration/wall_clock cap)')
    print(f"outer loop stopped: {stop_reason}")
    print(f"  outer_iteration={final_state['outer_iteration']} "
          f"convergence_streak={final_state.get('convergence_streak', 0)} "
          f"elapsed={time.time() - t_start:.1f}s")

    # 4. Submission-selection assertion (V-17): submit val_primary-best, log BOTH ranks.
    champion_run_id = final_state['champion_run_id']
    champion_val_primary = final_state['champion_val_primary']
    rows_ledger = _ledger.read_all(LEDGER_PATH)
    champion_row = next((r for r in rows_ledger if r['run_id'] == champion_run_id), None)
    champion_variant = (champion_row.get('proposal_json') or {}).get('variant', 'base') \
        if champion_row else 'base'
    # h_select-best, for comparison/logging only -- never the submission criterion.
    scored_rows = [r for r in rows_ledger if r.get('h_select') is not None]
    h_select_best = max(scored_rows, key=lambda r: r['h_select'], default=None)

    print(f"champion (val_primary-best): run_id={champion_run_id} variant={champion_variant} "
          f"val_primary={champion_val_primary}")
    if h_select_best:
        print(f"h_select-best (NOT submitted, logged only): run_id={h_select_best['run_id']} "
              f"h_select={h_select_best['h_select']:.4f} val_primary={h_select_best['val_primary']}")

    # 5. V-21: assert val_primary(submitted) >= val_primary(fm); else submit the baseline
    #    and say so, plainly, not silently.
    assertion_passed = champion_val_primary is not None and champion_val_primary >= fm_val_primary
    if not assertion_passed:
        print(f"⚠️  ASSERTION FAILED: champion val_primary ({champion_val_primary}) < fm floor "
              f"({fm_val_primary}) -- submitting the fm baseline instead, and saying so here.")
        submit_variant = 'base'
        submit_val_primary_source = fm_val_primary
    else:
        submit_variant = champion_variant
        submit_val_primary_source = champion_val_primary

    print(f"training submission model (variant={submit_variant!r}) and scoring test split...")
    target_rows, scores = harness.train_champion_and_score_submission(
        DATA_DIR, variant=submit_variant, split='test', **FAST)
    write_submission_csv(SUBMISSION_PATH, target_rows, scores)
    print(f"  wrote {SUBMISSION_PATH} ({len(target_rows)} rows)")

    # Also write a valid-split submission -- CHECKLIST Block 10's V-9 explicitly wants
    # BOTH `submit.py --check --split test` (alignment on the real hidden split) AND
    # `submit.py --score --split valid` (reproduces our table) checked for real, and
    # test labels are null by design so only the valid split can be locally scored.
    valid_rows, valid_scores = harness.train_champion_and_score_submission(
        DATA_DIR, variant=submit_variant, split='valid', **FAST)
    write_submission_csv(SUBMISSION_VALID_PATH, valid_rows, valid_scores)
    print(f"  wrote {SUBMISSION_VALID_PATH} ({len(valid_rows)} rows)")

    # V-9: actually run `submit.py --check --split test` and `--score --split valid`
    # (not just imply they'd pass) -- real subprocess calls against the files just
    # written, output captured verbatim.
    import subprocess
    check_test = subprocess.run(
        [sys.executable, 'submit.py', SUBMISSION_PATH, '--check', '--split', 'test'],
        capture_output=True, text=True)
    score_valid = subprocess.run(
        [sys.executable, 'submit.py', SUBMISSION_VALID_PATH, '--score', '--split', 'valid'],
        capture_output=True, text=True)
    print(f"submit.py --check --split test: rc={check_test.returncode}\n{check_test.stdout}{check_test.stderr}")
    print(f"submit.py --score --split valid: rc={score_valid.returncode}\n{score_valid.stdout}{score_valid.stderr}")

    out = {
        'stop_reason': stop_reason,
        'converged_honestly': converged_honestly,
        'outer_iteration': final_state['outer_iteration'],
        'fm_val_primary': fm_val_primary,
        'champion_run_id': champion_run_id,
        'champion_variant': champion_variant,
        'champion_val_primary': champion_val_primary,
        'h_select_best_run_id': h_select_best['run_id'] if h_select_best else None,
        'h_select_best_h_select': h_select_best['h_select'] if h_select_best else None,
        'submission_assertion_passed': assertion_passed,
        'submitted_variant': submit_variant,
        'submitted_val_primary_source': submit_val_primary_source,
        'wall_clock_total_s': time.time() - t_start,
        'session_budget': {'OUTER_LOOP_MAX': config.OUTER_LOOP_MAX,
                            'WALL_CLOCK_BUDGET_S': config.WALL_CLOCK_BUDGET_S},
        'submit_check_test_passed': check_test.returncode == 0,
        'submit_check_test_output': (check_test.stdout + check_test.stderr).strip(),
        'submit_score_valid_passed': score_valid.returncode == 0,
        'submit_score_valid_output': (score_valid.stdout + score_valid.stderr).strip(),
    }
    with open('run_final_p3_block10_result.json', 'w') as fh:
        json.dump(out, fh, indent=2, default=str)
    print(json.dumps(out, indent=2, default=str))


if __name__ == '__main__':
    main()
