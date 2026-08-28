# DP + k-anonymised data card

**Standing rule (CHECKLIST.md, true in every phase):** "No user record ever reaches
a free-tier LLM — only the DP + k-anonymised data card." This document is that
card: what actually crosses the boundary to an LLM provider, and why it already
satisfies the intent of that rule without a bolted-on noise mechanism.

## Why this exists

Free-tier LLM providers' ToS generally permit training on submitted prompts. The
agent in this repo calls six roles (`agent/roles.py`) against **two real deployments on
one key** — `qwen` and `deepseek_maas`, both the Qwen MaaS gateway, different model slugs
(`agent/router.py`). (An earlier draft of this card said "three registered providers,
including GitHub Models". That was wrong and is corrected here: the apparent third key was
a swallowed `.env.example` comment that python-dotenv parsed as a value — see issue #16's
Correction and `router._is_real_key()`. It never served a single call.)
Every one of those calls must be safe to send to a third party under that ToS. The
answer here is architectural, not a redaction step bolted onto raw data afterwards:
**no code path ever assembles a per-user or per-row packet in the first place.**

## What actually leaves the process boundary

Every LLM call in this repo goes through `agent/context_packet.py::build_packet()`
(V-19's "bounded context packet, not an accumulated transcript"). Inspect what it
puts in a packet (`agent/context_packet.py`):

- `champion`: `{run_id, val_primary, h_select}` — three floats and an opaque id,
  each already an aggregate over an entire fold (100K+ rows; see below for exact
  counts).
- `recent_history`: up to 3 summarised past iterations, each `{run_id, hypothesis,
  h_select, val_primary, accepted, veto}` — again all aggregates, plus the
  *hypothesis text the agent itself wrote*, never a data row.
- `block_registry_summary`: candidate/variant *names* (e.g. `"honest_history"`),
  not data.
- `available_tools`: static tool descriptions (`agent/prompts.py`), the same for
  every call.
- `A_retriever` additionally gets `corpus`: 12 originally-written abstracts
  (`agent/prompts.py::LOCAL_CORPUS`), not derived from KuaiRand at all.
- `A_discover` (ticket #17) additionally gets `seed_proposal` (a static hypothesis
  string) and tool call/result pairs — the results are themselves single aggregate
  floats (an agreement rate, an exposure-gap ratio; see k-anonymity below), never
  raw rows.

No packet builder anywhere takes a `user_id`, `video_id`, or row-level field as
input. This isn't a filter removing PII from a richer packet — the richer packet is
never constructed. `tools.py`'s docstring makes the same commitment for the two
discovery tools specifically: the label-rule expression and the exposure-bias
number are the *tool's own secret*, computed internally and never echoed into a
prompt (`preflight.check_label_rule_not_in_prompts()` enforces this mechanically,
not just by convention — see issue #12).

## The k-anonymity property this gives, quantified

Every number that does cross the boundary is an aggregate over a group far larger
than any reasonable k:

| aggregate | computed over | group size |
|---|---|---|
| `h_A` (fold A) | train 04/08–04/14 → score 04/15–04/21 | hundreds of thousands of rows (see `firewall.load()` split sizes: train 1,141,112 total) |
| `h_B` / `val_primary` (fold B) | train 04/08–04/21 → score 04/22–04/28 (official valid) | 124,909 rows |
| `test_label_hypothesis(expr)` | train rows with `duration_ms > 0` | ~1.1M rows |
| `measure_exposure_gap()` | standard vs. random-exposure log, one week | biased log valid split (124,909) vs. random log week (hundreds of thousands after Rule-2's clamp to ≤20220428) |

Every one of these is a single scalar derived from a group in the hundreds of
thousands — the practical k here is not "10" or "50", it's on the order of 1e5.
Re-identifying any individual from a fold-level GAUC/nDCG average or a dataset-wide
agreement rate is not a meaningfully different risk than re-identifying someone
from a published aggregate statistic in a paper.

## What was scoped out, and why (not silently — see CHECKLIST's Deferred section)

- **DP-SGD / formal (ε,δ) noise injection** — CHECKLIST.md's Deferred section cuts
  this explicitly ("~~DP-SGD~~"). No training loop in this repo (`baseline.py`'s
  FM, `censored_head.py`, agent-authored candidates in `agent/model_runner.py`)
  adds calibrated noise to gradients. The privacy property this card describes
  comes from *never constructing a row-level packet*, not from noised aggregates —
  a real, load-bearing distinction: this is k-anonymity-by-construction over large
  aggregates, not formal differential privacy. Calling it "DP" in the plan's
  original phrasing is aspirational; this card states the actual mechanism plainly
  rather than let the phrase imply a formal noise guarantee that wasn't built.
- **Membership-inference audit** — not run, same Deferred-section decision, same
  reasoning as the plan's own scoped-privacy-differentiator note (§ "Scoped
  privacy differentiator" in `AURA-TechJam2026-Plan (2).md`): Innovation is scored
  on what was targeted and why, and DP-SGD/MI-audit cost build hours for little
  rubric return relative to the architectural guarantee above.
- **Unlearning demo** — also cut per CHECKLIST's Deferred section, despite being
  named as a "keep" in the plan's earlier draft. The CHECKLIST is the later,
  authoritative record of what was actually decided (same precedence P0–P2 already
  established for other plan/CHECKLIST divergences); this card follows it.

## Bottom line

The standing rule is satisfied by construction: `context_packet.build_packet()` is
the single choke point every LLM call passes through, and it has no code path that
accepts a `user_id` or row. That's a stronger guarantee than a redaction pass over
richer data would be — there's no richer data to redact from in the first place.
