# 18 — Full convergence run + generated writeup

**What to build:** the final S3 deliverable — a full run to honest convergence (or the
T−12h clock), with every writeup artefact generated from the ledger rather than written
from memory.

**Blocked by:** 17

**Status:** ready-for-agent

- [ ] A full run either converges honestly at `|Δh_select| < 0.002` over `N=3`
      consecutive outer iterations, or is deliberately stopped at the T−12h clock,
      whichever comes first
- [ ] The resource table (tokens spent, GPU-hours ≈ 0) is generated from the ledger, not
      hand-tallied
- [ ] README, `program.md`, and the demo script are generated with numbers traceable to
      specific ledger rows
- [ ] The h(s)-vs-`val_primary` divergence plot is produced from the ledger data
