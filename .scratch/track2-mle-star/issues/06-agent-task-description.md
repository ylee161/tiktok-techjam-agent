# What exactly is the agent told?

Type: grilling
Status: open
Blocked by: 01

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

_(record here, then resolve)_
