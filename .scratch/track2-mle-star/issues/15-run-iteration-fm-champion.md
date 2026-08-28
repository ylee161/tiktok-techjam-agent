# 15 — run_iteration(): one full outer-loop step, fm-seeded champion

**What to build:** the `run_iteration()` seam — one outer-loop step, from a hypothesis to a
logged, scored run that correctly updates the champion — with iteration 0 seeded as the
unmodified `fm` baseline. A stubbed/fixture hypothesis stands in for a live LLM call here;
ticket 16 replaces the stub.

**Blocked by:** 11, 14 — both now cleared (11 landed with gate 2 tied, accepted on the
operator's authority same as P0/P1; 14 done, see issue #14).

**Status:** resolved

## What was built

- `kuairand-starter-kit/agent/run_iteration.py`: `seed_champion_floor()` (V-21),
  `run_iteration()`, `make_iteration_fn()` (the chassis adapter).
- `kuairand-starter-kit/solution.py`: `BLOCK_REGISTRY` (V-24/M7) — 5 declared blocks
  (features / model / loss / training_loop / scoring), `factorial_ablation()` (one-at-
  a-time, one row per block, no more no fewer), `ablation_sanity_check()` (V-14).

`seed_champion_floor()` deliberately does **not** copy the `fm` number out of
`baseline_scores.json` — it calls `harness.evaluate_candidate(variant='base', ...)`
itself, so the champion floor is measured under the exact same train/eval code path
every later candidate goes through (no cross-run hyperparameter drift between "the
baseline" and "a candidate").

`censored_head.py` (P1's already-working, real censored watch-time head — see its own
file header) is **deliberately not wired into `solution.py`'s `model` block as a runnable
candidate** — it's declared `implemented: False` with only a `seed_hypothesis` string.
Ticket #17's acceptance criterion is "the agent receives only the seeded proposal, never
hand-built censored-head code" — wiring P1's finished implementation in here would let
#17's agent skip the actual discovery. This is a scope boundary, not an oversight.

## Verification (all real, no mocks on the harness call path where it matters —
`tests/test_run_iteration.py` 8/8, `tests/test_solution.py` 7/7)

- [x] Iteration 0's champion is seeded as the unmodified `fm` baseline with `run_id = 0`
      and `parent_run_id = null` — `test_seed_champion_floor_uses_run_id_zero_and_no_parent`
      (mocked harness call, checks the call contract) +
      `test_champion_floor_end_to_end_real` (`@slow`, real FM train)
- [x] `run_iteration()` accepts a parent run + a hypothesis and produces a new `run_id`,
      scored via `evaluate_candidate()` and logged as a ledger row —
      `test_run_iteration_end_to_end_real_with_ledger` (`@slow`, real FM train + real
      ledger, confirms 2 rows: champion-floor row then this iteration's)
- [x] The champion updates only when the new run beats `fm + ε` on `val_primary`,
      otherwise the previous champion is retained —
      `test_run_iteration_replaces_champion_when_beating_epsilon`,
      `test_run_iteration_keeps_champion_when_under_epsilon` (deterministic, monkeypatched
      `harness.evaluate_candidate` so the *logic* is tested in isolation from FM training
      noise — the training path itself is already `test_harness.py`'s job)
- [x] Extra, not originally asked for but load-bearing: champion **never** replaces on a
      vetoed candidate even when it beats ε on val_primary —
      `test_run_iteration_never_replaces_champion_when_vetoed` ("never cut the veto" is a
      standing rule; this is where that rule actually bites in the champion-update path)
- [x] Convergence bookkeeping (`|Δh_select|` across consecutive iterations) is wired even
      though it isn't expected to trigger yet —
      `test_run_iteration_wires_convergence_bookkeeping`
- [x] `K = 2` written explicitly in `config.py`, logged, lowerable by the budget manager as
      a logged decision — `agent/config.py:K_INNER_WIDTH`, `agent/loop_guard.py:lower_k()`
      appends to `state['k_decisions']`, `tests/test_chassis.py:test_lower_k_logs_the_decision`
- [x] `solution.py` declares an explicit block registry; `factorial_ablation` enumerates
      exactly those and no others; the ablation table has one row per declared block —
      **V-24, M7** — `test_block_registry_declares_exactly_five_blocks`,
      `test_factorial_ablation_produces_one_row_per_declared_block` (real FM train, 5-row
      table asserted every run)
- [x] Seed proposals staged: censored watch-time head (§6a) · listwise loss · sequences —
      `solution.BLOCK_REGISTRY['model']`/`['loss']`, each carrying a `seed_hypothesis`
      string and `implemented: False` — deliberately not runnable yet, see scope note above
- [x] Ablation sanity: reproduces the organisers' published "no gain" static-feature result
      within noise — **V-14** — `test_ablation_sanity_check_within_noise` (`@slow`, real
      re-measurement via `quantify_stat_leakage.py`, independent of the P1 number already
      on record in CHECKLIST Block 1)

## Deliberately not done here (belongs to #16 / #17)

- The hypothesis source is still a fixture pool (`agent/run_iteration.py:SEED_HYPOTHESIS_POOL`,
  cycling over the runnable variants) — #16 replaces this with a live LLM call via
  `agent.router`.
- No LLM-authored code executes through this path — `model`/`loss` block candidates stay
  `implemented: False` until #17.
