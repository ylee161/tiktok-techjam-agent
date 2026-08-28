"""Run gate 2 for real and print the verdict. This is P1's exit gate (CHECKLIST.md
Block 2, plan §5/§13.6): does h_select rank planted variants more faithfully than
val_primary against a held-out later week (the official validation window)?

Also runs the negative control (§13.22): the same verdict computed with the
window-derived feature deliberately globalised (leaky) instead of recomputed per
fold, to confirm gate 2 is actually sensitive to the bug it's supposed to catch.

Usage: python3 run_gate2.py [--epochs 20] [--data_dir ...]
"""
import argparse
import json
import time

import harness


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data_dir', default='./KuaiRand-Pure/data')
    ap.add_argument('--epochs', type=int, default=20)
    ap.add_argument('--patience', type=int, default=4)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--out', default='gate2_result.json')
    a = ap.parse_args()

    t0 = time.time()
    print("=== gate 2: honest variants ===")
    verdict = harness.gate2_verdict(a.data_dir, epochs=a.epochs, patience=a.patience,
                                     seed=a.seed, verbose=True)
    for v, d in verdict['per_variant'].items():
        print(f"  {v:20s} val_primary_proxy={d['val_primary_proxy']:.4f}  "
              f"h_select_proxy={d['h_select_proxy']:.4f}  judge={d['judge']:.4f}")
    print(f"  truth_rank      = {verdict['truth_rank']}")
    print(f"  val_primary_rank= {verdict['val_primary_rank']} "
          f"(concordance {verdict['val_primary_concordance']:.3f})")
    print(f"  h_select_rank   = {verdict['h_select_rank']} "
          f"(concordance {verdict['h_select_concordance']:.3f})")
    print(f"  GATE 2 VERDICT: {'PASS' if verdict['passed'] else 'FAIL'}")

    print("\n=== negative control: honest_history vs leaky_history (same variant, "
          "globalised snapshot) ===")
    honest = harness.evaluate_candidate(a.data_dir, variant='honest_history',
                                         fold_scheme='production', epochs=a.epochs,
                                         patience=a.patience, seed=a.seed, leaky=False)
    leaky = harness.evaluate_candidate(a.data_dir, variant='honest_history',
                                        fold_scheme='production', epochs=a.epochs,
                                        patience=a.patience, seed=a.seed, leaky=True)
    print(f"  honest: h_A={honest['h_A']:.4f} h_B={honest['h_B']:.4f} "
          f"h_select={honest['h_select']:.4f}")
    print(f"  leaky:  h_A={leaky['h_A']:.4f} h_B={leaky['h_B']:.4f} "
          f"h_select={leaky['h_select']:.4f}")
    neg_control_sensitive = abs(honest['h_A'] - leaky['h_A']) > 1e-6

    result = {
        'gate2': {k: v for k, v in verdict.items() if k != 'per_variant'},
        'gate2_per_variant': verdict['per_variant'],
        'negative_control': {
            'honest': {'h_A': honest['h_A'], 'h_B': honest['h_B'], 'h_select': honest['h_select']},
            'leaky': {'h_A': leaky['h_A'], 'h_B': leaky['h_B'], 'h_select': leaky['h_select']},
            'harness_sensitive_to_bug': neg_control_sensitive,
        },
        'wall_clock_s': time.time() - t0,
    }
    with open(a.out, 'w') as fh:
        json.dump(result, fh, indent=2, default=str)
    print(f"\nwrote {a.out} ({result['wall_clock_s']:.1f}s total)")


if __name__ == '__main__':
    main()
