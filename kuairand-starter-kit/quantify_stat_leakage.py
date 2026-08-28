"""Firewall rule 3 quantification: how much would we have gained by NOT excluding
video_features_statistic_pure.csv? (issue #10, plan finding D)

This is the one authorized, one-time use of allow_test_labels=True -- to honestly
measure "how much winning this would buy" and publish the number, not guess at it.
Day-to-day development must never call firewall.load() this way; it's allowed here
only because producing this number *is* the evidence behind the rule-3 decision, and
the training loop itself never reads this file.

Usage: python3 quantify_stat_leakage.py [--data_dir ...] [--epochs 20]
"""
import argparse
import time

import numpy as np

import baseline as B
import evaluate as ev
import firewall

STAT_FEATURE_COL = 'long_time_play_cnt'   # one of the undated aggregate columns --
                                           # if it spans the test window, this is the
                                           # most direct look-ahead channel


def _stat_bucket_map(data_dir, col=STAT_FEATURE_COL, n_bins=10):
    import csv
    vals = {}
    with firewall.open_data_file(data_dir, 'video_features_statistic_pure.csv', allow=True) as fh:
        for r in csv.DictReader(fh):
            try:
                vals[r['video_id']] = float(r[col])
            except ValueError:
                vals[r['video_id']] = 0.0
    edges = np.quantile(np.array(list(vals.values())), np.linspace(0, 1, n_bins + 1)[1:-1])
    return {v: str(int(np.searchsorted(edges, x))) for v, x in vals.items()}


def _encode_with_extra(splits, extra_map):
    dur_edges = np.quantile(np.array([x[5] for x in splits['train']]),
                             np.linspace(0, 1, 11)[1:-1])
    def raw(x):
        return [x[1], x[2], x[3], x[4], str(int(np.searchsorted(dur_edges, x[5]))),
                extra_map.get(x[2], 'UNK')]
    vocabs = [dict() for _ in range(6)]
    for x in splits['train']:
        for i, v in enumerate(raw(x)):
            if v not in vocabs[i]:
                vocabs[i][v] = len(vocabs[i])
    unk = [len(v) for v in vocabs]
    dims = [len(v) + 1 for v in vocabs]
    off = np.cumsum([0] + dims[:-1]).astype(np.int32)
    enc = {}
    for name, rows in splits.items():
        X = np.empty((len(rows), 6), dtype=np.int32)
        y = np.empty(len(rows), dtype=np.float32)
        users = []
        for n, x in enumerate(rows):
            for i, v in enumerate(raw(x)):
                X[n, i] = vocabs[i].get(v, unk[i]) + off[i]
            y[n] = x[6]
            users.append(x[1])
        enc[name] = (X, y, users)
    return enc, int(sum(dims))


def run(data_dir, epochs=20, seed=0):
    from baseline import run_fm

    print("=== baseline (5 fields, no stat) ===")
    splits_dev = firewall.load(data_dir)   # dev-mode: test labels nulled, structure only
    splits_scored = firewall.load(data_dir, allow_test_labels=True)  # sole authorized exception
    base = run_fm({'train': splits_dev['train'], 'valid': splits_dev['valid'],
                    'test': splits_scored['test']}, epochs=epochs, seed=seed, verbose=False)
    print(f"  valid primary {base['valid']['primary']:.4f} | "
          f"test primary {base['test']['primary']:.4f}")

    print("=== +stat column (video_features_statistic_pure.csv, no date) ===")
    extra_map = _stat_bucket_map(data_dir)
    enc, dim = _encode_with_extra(splits_scored, extra_map)
    Xtr, ytr, _ = enc['train']; Xva, yva, uva = enc['valid']; Xte, yte, ute = enc['test']
    m = B.FM(dim, k=16, lr=0.001, seed=seed)
    rng = np.random.default_rng(seed)
    best, state, bad = -1, None, 0
    for ep in range(epochs):
        idx = rng.permutation(len(ytr))
        for i in range(0, len(idx), 8192):
            m.step(Xtr[idx[i:i + 8192]], ytr[idx[i:i + 8192]])
        p = ev.evaluate(uva, yva, m.predict(Xva))['primary']
        if p > best + 1e-5:
            best, bad, state = p, 0, (m.V.copy(), m.W.copy(), np.float32(m.b))
        else:
            bad += 1
            if bad >= 4:
                break
    m.V, m.W, m.b = state
    with_stat_valid = ev.evaluate(uva, yva, m.predict(Xva))
    with_stat_test = ev.evaluate(ute, yte, m.predict(Xte))
    print(f"  valid primary {with_stat_valid['primary']:.4f} | "
          f"test primary {with_stat_test['primary']:.4f}")

    print("\n=== result ===")
    delta = with_stat_test['primary'] - base['test']['primary']
    print(f"  baseline (5 fields)         test primary {base['test']['primary']:.4f}")
    print(f"  +stat column (violates fw)  test primary {with_stat_test['primary']:.4f}")
    print(f"  delta = {delta:+.4f}  ({'gain' if delta > 0 else 'no gain / loss'} from "
          f"including the excluded file)")
    return {'baseline_test_primary': base['test']['primary'],
            'with_stat_test_primary': with_stat_test['primary'], 'delta': delta}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--data_dir', default='./KuaiRand-Pure/data')
    ap.add_argument('--epochs', type=int, default=20)
    ap.add_argument('--seed', type=int, default=0)
    a = ap.parse_args()
    t0 = time.time()
    run(a.data_dir, epochs=a.epochs, seed=a.seed)
    print(f"\n({time.time()-t0:.1f}s total)")
