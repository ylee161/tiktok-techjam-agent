"""Populate a real ledger from real evaluate_candidate() runs (issue #11 Block 3:
ledger + cost accounting). Demonstrates parent_run_id lineage (run 0 = champion/base,
runs 1..N = candidates with parent_run_id pointing back at the champion they were
compared against), tokens_in/out logged per call (0 here -- no LLM involved yet, P1
has no chassis/agent), wall-clock and peak RSS per run.

Usage: python3 populate_p1_ledger.py [--out ledger_p1_demo.jsonl]
"""
import argparse

import harness
import ledger as _ledger


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data_dir', default='./KuaiRand-Pure/data')
    ap.add_argument('--out', default='ledger_p1_demo.jsonl')
    ap.add_argument('--epochs', type=int, default=15)
    ap.add_argument('--patience', type=int, default=3)
    a = ap.parse_args()

    import os
    if os.path.exists(a.out):
        os.remove(a.out)

    print("run 0: champion floor (base = fm)")
    champion = harness.evaluate_candidate(
        a.data_dir, variant='base', fold_scheme='production', epochs=a.epochs,
        patience=a.patience, ledger_path=a.out, run_id='0', parent_run_id=None,
        phase='p1_demo', iteration=0, hypothesis='champion floor: unmodified fm',
        tokens_in=0, tokens_out=0)
    print(f"  h_select={champion['h_select']:.4f} val_primary={champion['val_primary']:.4f} "
          f"veto={champion['veto']}")

    candidates = [
        ('honest_history', 'per-user history-count bucket, honest windowing'),
        ('cheat_popularity', 'per-video exposure-count bucket (expected to be vetoed)'),
    ]
    for i, (variant, hyp) in enumerate(candidates, start=1):
        print(f"run {i}: {variant}")
        r = harness.evaluate_candidate(
            a.data_dir, variant=variant, fold_scheme='production', epochs=a.epochs,
            patience=a.patience, champion_h_B=champion['h_B'], ledger_path=a.out,
            run_id=str(i), parent_run_id='0', phase='p1_demo', iteration=i,
            hypothesis=hyp, tokens_in=0, tokens_out=0)
        print(f"  h_select={r['h_select']:.4f} val_primary={r['val_primary']:.4f} "
              f"veto={r['veto']} veto_reason={r['veto_reason']}")

    rows = _ledger.read_all(a.out)
    print(f"\nledger has {len(rows)} rows at {a.out}")
    for row in rows:
        print(f"  run_id={row['run_id']} parent={row['parent_run_id']} "
              f"h_select={row['h_select']:.4f} val_primary={row['val_primary']:.4f} "
              f"veto={row['veto']} runtime_s={row['runtime_s']:.1f} "
              f"peak_memory_mb={row['peak_memory_mb']:.1f} "
              f"tokens_in={row['tokens_in']} tokens_out={row['tokens_out']}")


if __name__ == '__main__':
    main()
