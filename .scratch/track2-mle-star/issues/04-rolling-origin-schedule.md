# Design the rolling-origin fold schedule

Type: prototype
Status: resolved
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

**Resolved by Block 2 (#11), 28 Aug — settled *and* measured, with one honest caveat.**

1. **How many folds / what windows.** **Two**, not three — 14 days of train is too tight
   for three informative prefixes. `harness.PRODUCTION_FOLDS`:
   - fold A: train `04/08-04/14` -> score `04/15-04/21`
   - fold B: train `04/08-04/21` -> score `04/22-04/28`
2. **Aggregate or worst-case.** Neither pure form: a **recency-weighted blend**,
   `h_select = 0.35*h_A + 0.65*h_B` (`harness.H_SELECT_WEIGHTS`), plus a **regression
   guard** — if fold B regresses, fold A's mean cannot drag it back up. That is the
   worst-case instinct of "min" without min's noise on two folds. Unit-tested: an
   impossibly high champion `h_B` pins `h_select` to `h_B`, not to the blend.
3. **Does official 4/22-4/28 join the folds or stay held out?** It **is** fold B, and
   fold B *is* `val_primary`. It is therefore not additionally held out — the honest
   final check is instead structural: `val_primary` (not `h_select`) governs the
   submission, asserted at write time (V-17). Both scores are logged on every ledger row
   so the divergence stays visible.
4. **Cost multiplier.** Measured, not assumed: 2 folds ~ 2x one train. FM baseline is
   ~33 s/fold; the one real agent-authored candidate measured **9.0 s / 108 MB**, i.e.
   **0.27x** the FM baseline — *cheaper*, not the "multiples of" the plan assumed (M2,
   `m2_censored_head_result.json`). The logged-fallback path exists anyway
   (`loop_guard.lower_k()`), but no run has needed it.

**The caveat this ticket asked for directly.** Its last paragraph says: prototype it and
ask whether rolling-origin `h_select` really ranks planted variants more faithfully than
plain `val_primary` — *"if it does not, the spine is wrong."* It was run for real (Gate 2,
`gate2_result.json`, 3 variants, ~7 min of real FM training) and the answer was a **tie**:
concordance 0.333 for both against the judge fold's truth ranking. Not a pass, not a
clean fail. Carried forward as an accepted risk on the operator's call — see #11's
"P1 exit-gate decision" and CHECKLIST P1. So: the schedule is settled and built; its
*claimed benefit over plain validation remains unproven on this dataset*.
