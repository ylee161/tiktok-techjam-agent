# AURA — Devpost submission draft

## Inspiration

MLE-STAR-style agents (ablate → target the highest-impact block → refine
best-of-K) are usually judged on whether they can hill-climb a validation score.
We wanted to ask a sharper question: what happens when the thing the agent
optimizes *against* is itself under-verified? KuaiRand-Pure's validation split
carries the same exposure bias as the hidden test split — an agent that only ever
climbs biased validation can learn to exploit the *logging policy*, not the
content. So we built the instrument first (a temporal `h(s)` harness with an
unbiased-log veto), proved it on real data before writing a single line of agent
code, and only then let an LLM loose on it.

## What it does

An autonomous agent that proposes, trains, and evaluates real candidate models
for the KuaiRand-Pure within-user ranking task — GAUC + nDCG@5, no full-catalog
retrieval. It never grades its own work: `evaluate.py`'s deterministic scorer is
the only thing that ever computes a metric, and a veto mechanism rejects any
candidate that wins on biased validation without a corresponding gain on an
unbiased randomized-exposure log.

The centerpiece: given nothing but a one-paragraph research proposal (no
implementation, no formula), the agent used two deterministic tools to
empirically probe the dataset's label rule and exposure bias *before* writing a
line of model code — and the order in which it did that is provable from the
ledger, not just claimed.

## How we built it

Four dependency-ordered phases (P0 prerequisites, P1 the instrument, P2 the
agent, P3 discovery/run/story), documented block-by-block in `CHECKLIST.md` with
every claim backed by a measured number, not an assumption. The chassis
(phase machine, checkpoint/resume, retry+repair) is ported from an existing
internal agent repo; the router pools three free-tier LLM providers with
automatic failover and a fully-offline deterministic fallback so the loop never
stalls on a dead key.

## Challenges we ran into

- **Gate 2 tied, not passed.** The rolling-origin `h_select` metric was supposed
  to rank candidates more faithfully than plain validation. On real data it tied
  (concordance 0.333 = 0.333) — reported as a tie, flagged for a decision, not
  quietly re-run until it passed.
- **The veto's naive form was wrong.** An early implementation flagged the honest
  FM baseline as exploiting exposure bias against itself, because the unbiased
  log is *inherently* harder for every model, biased or not. Caught by running it
  against real data, not by inspection.
- **A parsed-but-unusable LLM reply isn't "no LLM available."** Building the
  agent's real tool-calling loop for ticket #17, a valid response that didn't
  match the required JSON shape was initially treated the same as a dead
  provider — discarding a genuine, on-topic attempt (the model had just spent
  four tool calls narrowing in on the actual label threshold) as if nothing had
  answered. Fixed by giving a real reply a real chance to reformat before
  degrading.

## Accomplishments we're proud of

Every number in this writeup traces to a ledger row — literally: `generate_writeup.py`
computes the resource table, the experiment tree, and the divergence plot from
`ledger.jsonl` files, nothing hand-typed. And the honesty discipline held under
real pressure: when Gate 2 tied instead of passing cleanly, the answer was to
flag it for a decision, not to quietly re-run it with different settings until it
looked better.

## What we learned

The two-score design (`h_select` for search, `val_primary` for submission) is
only as good as the evidence that they actually diverge usefully — and real data
is the only way to find out whether a clever-sounding metric idea survives
contact with an actual dataset.

## What's next for AURA

The real run's honest result points at two concrete next steps, not a vague
"more compute": (1) the agent's own censored-lognormal-regression candidate
(ticket #17) scored `h_select=0.5529` against `fm`'s `0.6069` — untuned, on a
single live attempt. Its sigma estimate is a fixed global constant (the code's
own simplification, visible in the saved candidate) rather than fitted per
user/video; that's the most likely lever, and a second discovery pass — or a
repair-style refinement loop over the same candidate, informed by the real
`h_select` it scored — is the cheapest next real experiment. (2) The final run
converged honestly at `fm` because every implemented, executable feature variant
had already been explored — real search headroom needs the `model`/`loss` blocks
actually implemented (censored head, listwise loss), which is exactly what (1)
would unlock. Both are logged as real, board-committable next steps, not
aspirational scope.
