# Ask the organizers — Track 2 webinar, 28 Aug 2:00–2:45pm SGT

Type: task
Status: open
Blocked by: —

⏰ **TIME-CRITICAL — the webinar is tomorrow.** Everything below is either unspecified
("TBD") or self-contradictory in the problem statement, and each answer changes the build.

## Question

Get authoritative answers to the seven open questions that the PDF and starter kit leave
unresolved or contradict each other on.

## The list

1. **Compute budget.** The Limits table literally says "Compute budget: TBD". What is it —
   wall-clock, GPU-hours, token cap, or all three? This gates whether the bonus benchmarks
   are attemptable at all.
2. **Metric contradiction.** The prose table says NDCG@10 / Recall@50 with `click` as the
   positive label; `evaluate.py` and `data.py` pin GAUC / nDCG@5 with `long_view`. Confirm
   the starter kit is authoritative. (Ask this one first — the largest single risk to the
   whole build is planning off the prose.)
3. **Final submission selection.** §2.2 says "the submission the agent designates as final";
   §2.6 says "the validation-best checkpoint at that point". Which governs?
4. **Iteration unit for ε=0.002 / N=3.** If an agent runs a nested loop, does an "iteration"
   mean one inner candidate or one outer refinement cycle? Under the strict reading a
   nested-loop agent converges after three failed candidates.
5. **Random-exposure log.** Is `log_random_4_22_to_5_08_pure.csv` permitted during
   development, and must it be clamped to ≤ 20220428 given it overlaps the hidden-test
   window (4/29–5/08)?
6. **Pre-existing code.** May a team reuse an agent framework it built before the event, with
   disclosure? (Also tracked as ticket 02 — ask here first, it is the cheapest channel.)
7. **Intervention counting.** Autonomy is "measured primarily by the number of manual
   interventions". Who counts them, and what counts — restarting a crashed run, fixing a
   host env issue, topping up an API key, a `seek_help` escalation the agent itself raised?

## Answer

_(record answers here, then resolve)_
