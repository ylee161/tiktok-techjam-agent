"""One-off driver for ticket #17 (P3 Block 9): run the real discovery pipeline once
against real data, with a real LLM, and save the full result (trace, code, measured
scores) to `discovery_p3_block9_result.json` for the issue writeup. Not a test --
tests/test_discovery.py::test_discovery_end_to_end_real_or_skip covers the
pytest-integrated version of this same path.
"""
import json
import sys
import time

sys.path.insert(0, '.')

from agent import router as R
from agent import run_iteration as RI

SEED_HYPOTHESIS = (
    "duration_ms and play_time_ms encode more than a single long_view threshold "
    "throws away -- model watch-time directly as a censored regression (some rows "
    "only give a lower bound on watch time) and derive P(long_view) from the "
    "fitted distribution instead of one learned embedding-dot-product logit.")

DATA_DIR = './KuaiRand-Pure/data'
LEDGER_PATH = './ledger_p3_block9_discovery.jsonl'
FAST = dict(epochs=15, patience=3)   # production epochs, not the test-file FAST=8


def main():
    all_providers = R.registered_providers()
    print(f"registered providers: {[p['name'] for p in all_providers]}")
    # 'github' excluded here: its litellm provider path throws
    # `'ascii' codec can't encode character '—'` on every call attempted in this
    # run (confirmed: not our content -- the outgoing system prompt and json.dumps()'d
    # packet are both verified pure-ASCII already; json.dumps() without
    # ensure_ascii=False can't emit a raw non-ASCII byte in the first place). This
    # looks like a litellm/provider-side issue independent of prompt content, not
    # something #17's own code controls. qwen and deepseek_maas already produced real,
    # well-grounded reasoning traces in earlier attempts at this same run (see
    # discovery_p3_block9_result.json's git history / issue #17) -- routing around the
    # one flaky deployment is exactly what the router's failover exists for.
    usable_providers = [p for p in all_providers if p['name'] != 'github']
    router = R.build_router(providers=usable_providers)
    if router is None:
        print("WARNING: no provider keys registered, this will run fully degraded")

    t0 = time.time()
    print("seeding champion floor (fm baseline)...")
    seed = RI.seed_champion_floor(DATA_DIR, ledger_path=LEDGER_PATH, **FAST)
    print(f"  champion floor: val_primary={seed['champion_val_primary']:.4f} "
          f"h_select={seed['champion_h_select']:.4f} ({time.time()-t0:.1f}s)")

    state = dict(seed)
    state['outer_iteration'] = 1

    # Rebuild the router right before the first LLM call: champion floor training
    # is ~65s of pure-CPU work with zero network activity, and every real hang
    # observed running this pipeline (vs. an isolated single-call diagnostic script,
    # which always resolved in 1-6s) happened on the FIRST call immediately after
    # that idle stretch -- consistent with a stale pooled HTTP connection that the
    # server already closed. A fresh router means a fresh connection pool.
    router = R.build_router(providers=usable_providers)

    print("running discovery (tool-grounded LLM code authoring)...")
    t1 = time.time()
    fn = RI.make_discovery_iteration_fn(DATA_DIR, router, SEED_HYPOTHESIS,
                                         ledger_path=LEDGER_PATH, max_repair_attempts=2, **FAST)
    row = fn(state)
    print(f"  discovery+eval took {time.time()-t1:.1f}s")

    out = {
        'seed_hypothesis': SEED_HYPOTHESIS,
        'champion_floor': {'val_primary': seed['champion_val_primary'],
                            'h_select': seed['champion_h_select']},
        'row': {k: v for k, v in row.items() if k != 'harness_result'},
        'harness_result': row.get('harness_result'),
        'wall_clock_total_s': time.time() - t0,
    }
    with open('discovery_p3_block9_result.json', 'w') as fh:
        json.dump(out, fh, indent=2, default=str)

    print(json.dumps({k: v for k, v in out['row'].items() if k not in ('trace', 'discovery_code')},
                      indent=2, default=str))
    print(f"\nfull result -> discovery_p3_block9_result.json")
    print(f"ledger -> {LEDGER_PATH}")


if __name__ == '__main__':
    main()
