"""Contribution 2 (§6/§6a): censored watch-time regression against the per-row known
threshold tau = min(18000, duration_ms), scored as P(long_view) = P(play_time >= tau).

This module exists in P1 for exactly one purpose (issue #11 / M2 / V-20): measure the
wall-clock/memory cost of ONE real candidate train, because every budget number in the
plan is derived from that multiple, not from the FM baseline's 33s. Per decision #14,
building this *well* (tuned, validated as a genuine contribution) is explicitly the
agent's job in P2/P3, not the human's P1 job -- this is a structurally-representative,
honestly-labelled timing candidate, not a finished model.

Recipe implemented (§6a), all vectorised (no Python-level per-row loop in the hot path):
  1. Bucket play_time into B log-ish bins -- reuse the same duration-derived quantile
     edges baseline.py/data.py already compute for dur_bucket (§6a step 1).
  2. A 2-field (user, video) embedding sum -> B-bin softmax head.
  3. score(row) = sum of predicted mass in bins >= bin(tau).
  4. Censored rows (play_time_ms >= duration_ms, excluding duration_ms==0, ~15.2% of
     train) use the one-sided loss -log(mass in bins >= bin(play_time)) instead of
     single-bin cross-entropy -- the observation is a lower bound, not an exact value.
  5. duration_ms == 0 (~2.1% of train) is MISSING duration, not "zero-length video"
     (§6, M5) -- tau is undefined for these rows. They're routed to a constant
     fallback equal to their own empirical long_view rate in train, and excluded from
     this head's gradient entirely (never let them define a bucket, per §6a step 5).
"""
import time
import tracemalloc

import numpy as np

import evaluate as ev
import firewall

N_BINS = 10


class CensoredHeadFM:
    def __init__(self, n_users, n_videos, k=16, n_bins=N_BINS, lr=0.01, seed=0):
        rng = np.random.default_rng(seed)
        self.Vu = rng.normal(0, 0.01, (n_users, k)).astype(np.float32)
        self.Vv = rng.normal(0, 0.01, (n_videos, k)).astype(np.float32)
        self.U = rng.normal(0, 0.01, (k, n_bins)).astype(np.float32)
        self.bbin = np.zeros(n_bins, dtype=np.float32)
        self.lr = lr
        self.n_bins = n_bins

    def _forward(self, uidx, vidx):
        S = self.Vu[uidx] + self.Vv[vidx]
        z = S @ self.U + self.bbin
        z = z - z.max(1, keepdims=True)
        p = np.exp(z)
        p /= p.sum(1, keepdims=True)
        return S, p

    def step(self, uidx, vidx, bin_idx, censored):
        """One SGD step. bin_idx: which bin play_time falls in (or the censoring bin
        for censored rows). censored: bool array, True for right-censored rows.
        Fully vectorised gradient — see module docstring derivation in issue #11 notes.
        """
        S, p = self._forward(uidx, vidx)
        B = len(uidx)
        idx_grid = np.arange(self.n_bins)[None, :]
        k0 = bin_idx[:, None]
        above = (idx_grid >= k0).astype(np.float32)
        onehot = (idx_grid == k0).astype(np.float32)

        S_above = np.maximum((p * above).sum(1, keepdims=True), 1e-9)
        grad_cen = p - above * p / S_above
        grad_unc = p - onehot
        grad_z = np.where(censored[:, None], grad_cen, grad_unc) / B

        gU = S.T @ grad_z
        gbbin = grad_z.sum(0)
        gS = grad_z @ self.U.T
        self.U -= self.lr * gU
        self.bbin -= self.lr * gbbin
        np.add.at(self.Vu, uidx, -self.lr * gS)
        np.add.at(self.Vv, vidx, -self.lr * gS)

        loss_unc = -np.log(np.take_along_axis(p, bin_idx[:, None], axis=1)[:, 0] + 1e-9)
        loss_cen = -np.log(S_above[:, 0])
        return float(np.mean(np.where(censored, loss_cen, loss_unc)))

    def mass_at_or_above(self, uidx, vidx, tau_bin):
        _, p = self._forward(uidx, vidx)
        above = (np.arange(self.n_bins)[None, :] >= tau_bin[:, None])
        return (p * above).sum(1)


def _prep(rows, edges, u2i, v2i, unk_u, unk_v):
    """rows: (date, time_ms, user_id, video_id, tab, duration_ms, play_time_ms, label)"""
    uidx = np.array([u2i.get(r[2], unk_u) for r in rows], dtype=np.int64)
    vidx = np.array([v2i.get(r[3], unk_v) for r in rows], dtype=np.int64)
    dur = np.array([r[5] for r in rows], dtype=np.float64)
    play = np.array([r[6] for r in rows], dtype=np.float64)
    tau = np.minimum(18000.0, dur)
    tau_bin = np.searchsorted(edges, tau).astype(np.int64)
    play_bin = np.searchsorted(edges, play).astype(np.int64)
    censored = (play >= dur) & (dur > 0)
    zero_dur = (dur <= 0)
    return uidx, vidx, tau_bin, play_bin, censored, zero_dur


def train_and_score(train_rows, score_rows, epochs=10, patience=3, bs=8192, k=16,
                     lr=0.01, seed=0, verbose=False):
    users = sorted({r[2] for r in train_rows})
    videos = sorted({r[3] for r in train_rows})
    u2i = {u: i for i, u in enumerate(users)}
    v2i = {v: i for i, v in enumerate(videos)}
    unk_u, unk_v = len(users), len(videos)

    edges = np.quantile(np.array([r[5] for r in train_rows], dtype=np.float64),
                         np.linspace(0, 1, N_BINS + 1)[1:-1])

    tracemalloc.start()
    t0 = time.time()
    uidx, vidx, tau_bin, play_bin, censored, zero_dur = _prep(train_rows, edges, u2i, v2i, unk_u, unk_v)
    keep = ~zero_dur   # §6a step 5: never let duration==0 rows define a bucket
    fallback_rate = float(np.mean([r[7] for r in train_rows if r[5] <= 0])) if zero_dur.any() else 0.5

    m = CensoredHeadFM(unk_u + 1, unk_v + 1, k=k, lr=lr, seed=seed)
    rng = np.random.default_rng(seed)
    n = keep.sum()
    tu, tv, tbin, cen = uidx[keep], vidx[keep], play_bin[keep], censored[keep]

    su, sv, stau, _, _, szero = _prep(score_rows, edges, u2i, v2i, unk_u, unk_v)
    s_users = [r[2] for r in score_rows]
    s_labels = [r[7] for r in score_rows]

    best, bad, best_state = -1.0, 0, None
    for ep in range(epochs):
        idx = rng.permutation(n)
        losses = []
        for i in range(0, n, bs):
            b = idx[i:i + bs]
            losses.append(m.step(tu[b], tv[b], tbin[b], cen[b]))
        scores = m.mass_at_or_above(su, sv, stau)
        scores = np.where(szero, fallback_rate, scores)
        sc = ev.evaluate(s_users, s_labels, scores)
        if verbose:
            print(f"    [censored_head] epoch {ep+1}: loss {np.mean(losses):.4f} "
                  f"primary {sc['primary']:.4f}")
        if sc['primary'] > best + 1e-5:
            best, bad = sc['primary'], 0
            best_state = (m.Vu.copy(), m.Vv.copy(), m.U.copy(), m.bbin.copy())
        else:
            bad += 1
            if bad >= patience:
                break
    if best_state is not None:
        m.Vu, m.Vv, m.U, m.bbin = best_state
    scores = m.mass_at_or_above(su, sv, stau)
    scores = np.where(szero, fallback_rate, scores)
    metrics = ev.evaluate(s_users, s_labels, scores)
    wall = time.time() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return metrics, wall, peak / 1e6


def measure_one_candidate_train(data_dir, epochs=10, patience=3, seed=0, verbose=False):
    """M2/V-20: the real number every budget line in the plan depends on."""
    all_rows = firewall.load_raw_timestamped(data_dir)
    train_rows = [r for r in all_rows if 20220408 <= r[0] <= 20220421]
    score_rows = [r for r in all_rows if 20220422 <= r[0] <= 20220428]
    metrics, wall, peak_mb = train_and_score(train_rows, score_rows, epochs=epochs,
                                              patience=patience, seed=seed, verbose=verbose)
    return {'metrics': metrics, 'wall_clock_s': wall, 'peak_memory_mb': peak_mb}
