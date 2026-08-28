# §3b dataset-decision slide: bonus datasets declined, with arithmetic

**Decision: KuaiRand-1K and KuaiRand-27K are hard out of scope. Not "if there's
time" — declined now, with the numbers that make it a Feasibility answer rather
than a corner cut.**

## The arithmetic (from `AURA-TechJam2026-Plan (2).md` §3b, Table at line 234)

| dataset | rows | log CSV | video vocab | embedding table | Adam state | steady-state RAM | peak RAM to load |
|---|---|---|---|---|---|---|---|
| **Pure** (required, 100% of primary score) | ~1.44M | small | small | small | small | ~661 MB measured peak RSS (§ Known gaps in the plan) | — |
| **27K** | 322M | 6.45 GB | 35.1M | 2.24 GB | 6.73 GB | **13.18 GB** | **32.2 GB** |
| **1K** | (smaller than 27K, larger than Pure) | — | — | — | — | needs a loader rewrite | zero primary-score credit |

## Why 27K is a hard no

**Not on this machine, at any effort level.** 13.2 GB steady-state RAM on a 16 GB
machine leaves no headroom for the OS, the Python process itself, or a second
candidate training concurrently — and getting there requires a **32 GB transient
peak** while loading, which the machine doesn't have at all. This isn't "slow", it's
"does not run". Compute lane is CPU/MPS on one M4 / 16 GB (plan §2, Table row 1) —
there is no bigger machine to fall back to within this project's actual resources.

## Why 1K is a no, separately

1K would fit in memory, but scores **zero primary credit** — Pure is "required,
100% of the primary score" (plan §3b's own framing). Taking it on would mean
writing and maintaining a second loader path (1K's schema/vocab differs enough
from Pure to need real adaptation, not a drop-in) for a dataset that cannot move
the number being judged. That's hours spent on zero rubric return, the same
"cheapest rubric-per-hour" logic that put the ledger in P1 instead of retrofitting
it later (CHECKLIST Block 3).

## Cut order, if P1 had slipped (it didn't need to invoke this — logged for the record)

CHECKLIST's own standing rule: **bonus datasets → privacy extras → multi-task
heads → retrieval targeting**. Bonus datasets are first in the cut order for
exactly this reason — worst cost-to-score ratio of anything in the plan.

## Framing

This is presented as a **Feasibility answer with numbers**, not a scope
apology: given the machine actually available, running 27K isn't a corner cut, it's
an arithmetic fact (13.2 GB > available headroom, 32 GB transient > total RAM), and
1K's cost (a second loader) buys zero primary-score movement. Both closed 27 Aug,
logged in `AURA-TechJam2026-Plan (2).md` line 840 ("🟢 Bonus datasets (closed 27
Aug)") before P1 even started.
