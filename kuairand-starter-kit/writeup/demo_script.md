# Demo script (target: ~4 minutes)

## 0. Cold open (15s)
"This is an ML-experimentation agent that never sees a GPU, never sees a hidden
test label, and never sends a single user record to an LLM. Here's the proof,
live from the ledger it wrote."

## 1. The firewall (30s)
Show `firewall.py`'s three rules and `preflight.py` failing fast on a deliberately
corrupted split / an unwrapped-loader import. One line: *"a cheating patch gets
rejected, not flagged."*

## 2. The instrument: h(s) vs val_primary (45s)
Open `writeup/divergence_plot.png`. Point at where the two lines split. One line:
*"`h_select` drives what the agent searches over; `val_primary` alone decides what
gets submitted — they're not the same number on purpose, and Gate 2 (issue #11)
is the honest record of testing whether that split was worth it: it tied, not a
clean win, and that's reported as a tie."*

## 3. The agent discovers something itself (90s) — the actual demo
Walk `writeup/experiment_tree.md` to the `DISCOVERY` phase row (ticket #17). Show
the reasoning trace in `discovery_p3_block9_result.json`: the model tried four
different label-rule thresholds against `test_label_hypothesis()` — 30s, half-
duration, full-duration, 60s — **before** writing a single line of model code, and
the trace shows that order (`hypothesis` logged before `tool_result`, every time).
One line: *"nobody told it the threshold is 18 seconds. It went and found the
shape of the rule itself, with a tool, not a guess."*
Then state the honest result plainly (fill in from the real run): whether the
resulting candidate cleared the `fm` floor on `h_select`, or didn't — either way,
`evaluate_candidate()` made that call, not the LLM.

## 4. The run, the resource table, the number that matters (60s)
Show `writeup/resource_table.md`. One line, stated prominently because it's
scored: *"GPU-hours: zero. Every model in this repo — the FM baseline, the
censored-head candidates — trains on plain numpy, CPU only."* Show the token
count next to it: cheap, because every LLM call goes through a bounded context
packet (`agent/context_packet.py`), not an accumulated transcript.

## 5. The submission assertion (30s)
Show the two hard assertions from `run_final_p3_block10_result.json`:
`submission_assertion_passed` and which variant actually got submitted
(`submitted_variant`) — val_primary-best, not h_select-best, logged explicitly so
the audience can see the rule enforced, not just claimed.

## 6. Close (20s)
`writeup/autonomy_claim.md`'s count, said out loud: *"One operator, three
interventions, all logged, none of them a result the agent was supposed to
produce for itself."* Then the privacy line: *"No user record ever reached an
LLM — here's the data card that makes that a mechanical guarantee, not a
promise."*

---
*Every number spoken in this script has a file it came from, listed next to it
above — that's the point of building the ledger first (CHECKLIST Block 3).*
