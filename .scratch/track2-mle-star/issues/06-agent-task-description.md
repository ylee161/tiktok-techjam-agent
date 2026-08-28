# What exactly is the agent told?

Type: grilling
Status: resolved
Blocked by: — (was 01; see Answer — the choice made is safe under every possible answer to 01)

## Question

The agent's `T_task` is the highest-leverage prompt in the system and the place where the
autonomy line is actually drawn. The starter-kit README contains, in one document: the pinned
task definition, the organizers' *tested dead ends*, the structural within-user invariance,
and a *ranked list of untried ideas*.

Settle what the agent receives:

1. **The README verbatim, dead ends and idea list included?** It is legitimately part of the
   task description and every team has it — so this is defensible and cheap. But then the
   agent's "insight" is partly quotation, and Innovation credit thins.
2. **Task definition only, idea list withheld?** Maximum honesty about what the agent
   discovered on its own — and the ablation module might rediscover the invariance itself,
   which is a genuinely strong demo. Costs iterations rediscovering known dead ends, which
   costs tokens (Feasibility) and time.
3. **A middle line** — give the pinned task definition and the *dead ends* (so it does not
   waste iterations on known-flat directions) but withhold the *ranked idea list* (so what it
   proposes is its own). This looks like the defensible answer, but it needs to be argued,
   not assumed, and whatever is chosen must be stated plainly in the write-up.

Whichever is chosen: the choice itself is a headline claim in the submission. Judges will ask.

Depends on ticket 01 item 7 — if interventions are self-reported, the credibility of the
whole autonomy story rests on being visibly strict here.

## Answer

**Option 2 — task definition only, dead ends *and* ranked idea list both withheld.**
The strictest of the three, stricter than the "defensible middle" this ticket predicted
would win. Settled by the implementation (#16) rather than by argument, and verifiable in
code rather than asserted:

`agent/context_packet.py::build_packet()` assembles, per iteration, exactly three things
from **current state**: the champion's status, summaries of the last
`RECENT_HISTORY_WINDOW = 3` iterations, and the block registry. Grepping `prompts.py` and
`context_packet.py` for the README's dead-ends table or its ranked untried-idea list
returns **nothing** — neither is anywhere in the prompt path. `A_retriever` reads a
static local corpus of 12 short recsys abstracts (`prompts.LOCAL_CORPUS`), not the
starter-kit README.

**Why this is the honest claim and not a costly purity stunt:** it is what makes #17's
result reportable at all. The agent reached its censored-regression hypothesis through 4
real `test_label_hypothesis()` tool calls (30 s / 80%-duration / 50%-duration / 60 s
thresholds, none of them the real rule), with its reasoning logged *before* each
agreement rate. That trace is only evidence of discovery because the answer was not in
the packet. The predicted cost was also paid honestly and is visible in the ledger: the
Block 10 run re-derived and re-confirmed `base` repeatedly rather than skipping known-flat
directions.

**On the dependency.** This ticket was marked blocked by 01 item 7 (who counts
interventions). It is not, in the end: option 2 is the *most* conservative choice, so it
stays defensible under every possible answer to that question. Unblocking it did not
require the webinar.

**Stated in the write-up**, as the ticket demanded it must be: `writeup/autonomy_claim.md`
and `writeup/data_card.md` (which documents that `build_packet()` never accepts a
`user_id` or a raw row — aggregate by construction, not by redaction).
