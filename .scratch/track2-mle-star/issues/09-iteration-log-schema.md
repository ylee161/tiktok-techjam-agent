# Iteration log schema

Type: prototype
Status: resolved
Blocked by: 07

## Question

Deliverable 3 requires, per iteration: hypothesis, code diff, resulting metrics, and any
error/recovery events — plus a summary of manual-intervention count. Under the settled
iteration unit (one outer-loop step), one log row = one ablation → target → best-of-K cycle,
with inner candidates as sub-rows.

Design the schema so it is simultaneously the submission artifact, the demo, and the
autonomy evidence. It must carry:
- the ablation output that *chose* the target block, and the reasoning — this is the direct
  evidence for Innovation ("what the agent identified as worth trying and why");
- the hypothesis and plan for the accepted candidate, plus the rejected inner candidates and
  their scores (rejections are evidence of real search, not noise — do not drop them);
- **both** scores every row: `h_select` and `val_primary`, so the divergence between what the
  agent believed and what the official metric said is visible and plottable. That divergence
  plot is probably the single strongest slide in the presentation;
- error and recovery events, and any `seek_help` escalation, tagged as intervention or not;
- cumulative token and GPU-hour spend from ticket 08.

Prototype it by hand-writing three fabricated rows first and asking whether they would
convince a judge. If they would not, the schema is wrong while it is still free to change.

## Answer

**Resolved by Block 3 (#11), 28 Aug — `ledger.SCHEMA`, populated by real runs, not
hand-written rows.**

The ticket asked to prototype with three fabricated rows first. That was skipped in
favour of something stronger: the schema was validated against **10 real rows** produced
by real runs across P1, P3 Block 9 and P3 Block 10 (`ledger_p1_demo.jsonl`,
`ledger_p3_block9_discovery.jsonl`, `ledger_p3_block10_final.jsonl`).

Every requirement in the body is carried:
- **Ablation output that chose the target block, plus reasoning** — the real
  `factorial_ablation()` table and `A_ablation`'s targeting decision.
- **Hypothesis + plan for the accepted candidate, and rejected inner candidates with
  their scores** — rejections are kept, not dropped; `parent_run_id` gives the lineage.
- **Both scores on every row** — `h_select` *and* `val_primary`, which is what makes
  `writeup/divergence_plot.png` generatable at all. Generated from these real rows.
- **Error/recovery events and `seek_help`** — `error_category`, and
  `loop_guard.seek_help()` tags `intervention_flag=True` only on a real operator answer
  (an auto-denied escalation is explicitly *not* an intervention, V-25).
- **Cumulative token/GPU spend** from #08 — same row.
- **`parent_run_id` lineage** -> `writeup/experiment_tree.md` generates from it.

Two real bugs were caught here rather than after a converged run, which is the whole
argument for doing this in P1:
1. numpy `float32` scores were being silently `str()`-ified into the JSON instead of
   stored as numbers — `ledger.py`'s serializer is now numpy-aware;
2. `chassis.py` double-logged ledger rows (found in P3 when components were first wired
   together).

Known cosmetic defect, logged not hidden: the Block 10 run's two SUBMISSION-phase rows
carry a stale `phase='REFINEMENT'` label (`make_full_live_iteration_fn` never read
`state['phase']` back). Fixed for future runs; that run's rows keep the wrong label.
Harmless to the champion/submission decision, which chassis tracks in `state`
independently of the ledger's `phase` column.
