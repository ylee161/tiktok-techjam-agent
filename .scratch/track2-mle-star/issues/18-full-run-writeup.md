# 18 — Full convergence run + generated writeup

**What to build:** the final S3 deliverable — a full run to honest convergence (or the
T−12h clock), with every writeup artefact generated from the ledger rather than written
from memory.

**Blocked by:** 17

**Status:** resolved (28 Aug)

- [x] A full run either converges honestly at `|Δh_select| < 0.002` over `N=3`
      consecutive outer iterations, or is deliberately stopped at the T−12h clock,
      whichever comes first
- [x] The resource table (tokens spent, GPU-hours ≈ 0) is generated from the ledger, not
      hand-tallied
- [x] README, `program.md`, and the demo script are generated with numbers traceable to
      specific ledger rows
- [x] The h(s)-vs-`val_primary` divergence plot is produced from the ledger data

## What was built

`run_final_p3_block10.py` — the real final-run driver:

1. Real champion floor (`run_iteration.seed_champion_floor()`), pre-seeded into
   `chassis`'s checkpoint (chassis's own `_seed_champion_floor()` is a documented
   placeholder — see `agent/README.md`).
2. `chassis.run()` with `run_iteration.make_full_live_iteration_fn()` (Block 8's real
   `A_ablation`→`A_coder`→`run_iteration()` chain) as the outer loop, using a
   **deliberately session-scoped budget** (`OUTER_LOOP_MAX=8`, 25-minute wall-clock cap)
   layered on top of `agent/config.py`'s own unverified 50/6h planning assumption — a
   real 6-hour unattended run doesn't fit an interactive session; logged as its own
   scoping decision, not silently substituted.
3. Submission-selection assertions (V-17/V-21), run for real: log both the
   `val_primary`-best (submitted) and `h_select`-best (logged only) run, assert
   `val_primary(submitted) ≥ val_primary(fm)`, fall back to `fm` if it ever fails.
4. `harness.train_champion_and_score_submission()` — a new `harness.py` entry point
   that reproduces the champion's exact training procedure (same train window, same
   early-stopping window, same seed → bit-*close* reproduction of `val_primary`, not
   coincidentally) and predicts on `rows_for_submission()` (`submit.py`'s official row
   order — deliberately **not** `firewall.load_raw_timestamped()`'s order, which is a
   different sort and would have silently misaligned every row; verified empirically,
   100% mismatch on the real test split before this was caught).
5. Real subprocess calls to `submit.py --check --split test` and
   `--score --split valid`, output captured verbatim into the result JSON — not just
   asserted to "would pass."
6. `generate_writeup.py` — reads every real `ledger_*.jsonl` file and emits
   `writeup/resource_table.md`, `writeup/experiment_tree.md`, and
   `writeup/divergence_plot.png`, all from real ledger rows.

## Two real bugs found and fixed wiring this together (issue #14/#15/#16's components,
their first time actually running together end-to-end)

1. **`chassis.py` double-logged every outer iteration.** Every `run_iteration()`-based
   `iteration_fn` already writes its own ledger row via
   `harness.evaluate_candidate(ledger_path=...)`; `chassis.run()`'s REFINEMENT/SUBMISSION
   branches *also* appended a second row from the `iteration_fn`'s returned dict —
   producing two rows under the same `run_id` with **conflicting** `accepted` values
   (`evaluate_candidate()`'s own row: "not vetoed"; `run_iteration()`'s returned row:
   "became champion" — different semantics, same field name). This corrupted exactly
   what Block 11 depends on ("every number traceable to a ledger row"). Fixed with an
   explicit `_already_logged` marker every real `run_iteration()`-based `iteration_fn`
   now sets; `chassis._log_if_not_already()` only logs on its own behalf for the
   selftest fixture, which never logs itself. Caught running the real Block 10 run for
   real — killed it, fixed it, restarted from a clean checkpoint.
2. **`chassis.py`'s outer loop tracked convergence but never checked it.**
   `loop_guard.record_delta_and_check_convergence()` maintained `convergence_streak`
   correctly since #15, but `should_exit_outer()` (the actual exit condition) never
   read it — the loop would have run to budget exhaustion regardless of real
   convergence. Fixed before this run (`agent/loop_guard.py`); confirmed by this run's
   own `stop_reason="honest convergence"`, `convergence_streak=5` at stop, well under
   the 25-minute budget cap.

Also found and fixed, lower-severity: `make_full_live_iteration_fn()`/
`make_live_iteration_fn()` never passed `state['phase']` through to
`run_iteration(phase=...)`, so every ledger row from those paths was labeled
`phase='REFINEMENT'` even during chassis's own SUBMISSION phase. Fixed post-run for
future runs; this run's own 2 submission-phase ledger rows keep the stale label
(harmless to the actual champion/submission decision, which `chassis` tracks in
`state` independently of the ledger's phase column — flagged, not hidden).

## The real run's result (28 Aug)

- **Stop reason: honest convergence**, not budget — `convergence_streak=5`,
  `outer_iteration=2` (+ 2 reserved submission iterations), 966.9s total wall-clock.
- **Champion: the unmodified `fm` baseline** (`run_id=0`, `variant='base'`,
  `val_primary=0.6029`). Every real `A_ablation`→`A_coder` round-trip in this run
  either re-confirmed `base` or targeted a genuinely unimplemented block
  (censored-regression, listwise loss — #17's own scope boundary) and fell back to
  `base`. This is V-21's champion-floor safety property working as designed
  ("makes a negative delta structurally impossible"), not a failed search — the small
  session-scoped live search here (2 real outer iterations, only 3 implemented feature
  variants to choose among) simply never found anything that beat `fm` by ε.
- **Submission-selection assertion (V-17): both ranks logged.** Submitted = `val_primary`
  -best (`run_id=0`, `0.6029`); `h_select`-best (same run here, `0.6069`) logged but
  **not** the submission criterion.
- **V-21 assertion: passed.** `val_primary(submitted)=0.6029 ≥ val_primary(fm)=0.6029`
  (equal — the submission is `fm`).
- **`submit.py --check --split test`**: rc=0, 170,588 rows aligned.
- **`submit.py --score --split valid`**: rc=0, 124,909 rows, **GAUC 0.6691 | nDCG@5
  0.5367 | primary 0.6029** — reproduces this run's own champion-floor measurement
  exactly (same training procedure end to end, not a separately-tuned number).

## Reproducing

```bash
cd kuairand-starter-kit
python3 run_final_p3_block10.py     # the real final run (writes ledger_p3_block10_final.jsonl,
                                     # submission_p3_block10*.csv, run_final_p3_block10_result.json)
python3 generate_writeup.py         # regenerates writeup/ from every real ledger_*.jsonl file
```
