# 10 — Verified data pipeline (loader + firewall + preflight)

**What to build:** a wrapped data loader over the installed KuaiRand-Pure CSVs, with a
data-integrity firewall in front of it, verified end-to-end by reproducing the organisers'
own random-baseline number.

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

- [ ] `preflight.py` runs against the installed KuaiRand-Pure data and asserts the
      random-baseline score is 0.4827 ± 0.001
- [ ] The wrapped loader exposes train/valid/test splits matching `data.py`'s `SPLITS`
      boundaries (2022-04-08–04-21 / 04-22–04-28 / 04-29–05-08) without reading the hidden
      test window during development
- [ ] A deliberately injected leakage bug (a feature computed over the full dataset
      instead of the train window) is caught and blocked by the firewall before it can
      produce a score
- [ ] The firewall's checks run automatically before any training/scoring code executes —
      not as an opt-in step
