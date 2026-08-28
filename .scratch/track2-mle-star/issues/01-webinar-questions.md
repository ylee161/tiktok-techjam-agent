# Ask the organizers — Track 2 webinar, 28 Aug 2:00–2:45pm SGT

Type: task
Status: ready-for-human
Blocked by: —

⏰ **TIME-CRITICAL — the webinar is TODAY, 28 Aug, 14:00–14:45 SGT.**
**`ready-for-human`: nothing in this ticket is agent-actionable — only the operator can
attend and ask.** Retriaged 28 Aug from `open`, so it stops reading as unclaimed work on
the frontier when it is in fact the single item blocking on a person. Everything below is either unspecified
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

## Priority order if time runs short (updated 28 Aug, after the build landed)

The build is now complete through P3, which changes which answers still matter:

1. **Q2 — metric contradiction** (prose NDCG@10/Recall@50/`click` vs starter kit
   GAUC/nDCG@5/`long_view`). **Ask first.** Everything measured in this repo assumes the
   starter kit is authoritative. If it is not, the whole results table is against the
   wrong metric. Highest-consequence question by a wide margin.
2. **Q1 — compute budget** ("TBD"). The 50-iteration / 6-hour figure is currently a
   *labelled planning assumption* (see #08). An answer converts it into a fact and would
   justify a longer final run than the session-scoped one Block 10 used.
3. **Q3 — final submission selection** (§2.2 "agent designates" vs §2.6
   "validation-best checkpoint"). We implemented §2.6 and assert it at write time (V-17).
   If §2.2 governs, that assertion needs revisiting.
4. **Q7 — intervention counting.** `writeup/autonomy_claim.md` claims "one operator,
   three interventions" under our own stated definition. Confirming the organizers' rule
   makes that claim safe rather than merely well-argued.
5. **Q5 — random-exposure log legality.** We clamp it to <= 20220428 already (V-4), which
   is the conservative reading. An answer only ever relaxes our position.
6. **Q6 — pre-existing code.** Exposure now small — see ticket 02's partial answer
   (infra-only reuse, everything AURA-specific written during the event).
7. **Q4 — iteration unit for eps/N.** We implemented the outer-cycle reading; the run
   converged honestly at `convergence_streak=5`, comfortably clear of either reading.

## Answer

_(record answers here, then resolve)_
