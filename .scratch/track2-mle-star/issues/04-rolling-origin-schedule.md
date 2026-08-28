# Design the rolling-origin fold schedule

Type: prototype
Status: open
Blocked by: 03

## Question

`h(s)` is a rolling-origin temporal aggregate — but the training window is only 14 days
(20220408–20220421), which is a tight budget to carve folds from. Settle:

1. **How many folds, and what windows?** Candidate: 3 folds of (train ≤ day D, validate on
   the following 7 days), origins walked forward. With 14 days that means short training
   prefixes for the early folds — check whether fold 1 has enough data to be informative at
   all, or whether 2 folds is the honest maximum.
2. **Aggregate or worst-case?** Mean across folds rewards average robustness; min rewards
   worst-case stability under drift. Min is the more honest defence against a test week the
   agent never sees, but is noisier on few folds.
3. **Does the official 4/22–4/28 validation split join the folds, or stay held out?** Holding
   it out keeps an honest final check but costs a fold's worth of data.
4. **What is the cost multiplier?** `h(s)` now trains K models per candidate instead of one.
   At FM's ~40s that is trivial; for a torch sequence model it is not. Establish the per-fold
   cost ceiling above which the agent falls back to fewer folds — and make that fallback a
   logged decision, not a silent one.

Prototype it standalone against the FM baseline before any agent wiring: does rolling-origin
`h(s)` actually rank a set of known-good and known-bad variants more faithfully than plain
validation primary does? If it does not, the spine is wrong and the map needs redrawing.

## Answer

**Q3 resolved:** the official 4/22–4/28 validation split **stays held out** — never
merged into training. Confirmed by domain expert: training on train+validation combined
causes a dramatic performance drop, not a marginal one. Applies to both the
rolling-origin `h(s)` fold training and the final submission model. Recorded as decision
#8 in `PLAN.md` §3.

Q1, Q2, Q4 remain open.
