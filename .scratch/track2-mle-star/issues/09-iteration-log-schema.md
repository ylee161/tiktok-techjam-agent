# Iteration log schema

Type: prototype
Status: open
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

_(record here, then resolve)_
