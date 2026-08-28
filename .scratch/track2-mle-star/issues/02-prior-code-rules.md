# May the team reuse the pre-existing AOI-agent repo?

Type: task
Status: needs-info
Blocked by: 01

## Question

Neither the tracks PDF nor the starter kit states a rule on pre-existing code. The entire
port plan — ≈11k reusable LOC and roughly two of three build days — rests on the answer.
Check the official TechJam / Devpost rules, and confirm at the webinar (ticket 01, item 6).

Three outcomes to plan for:
- **Allowed with disclosure** → port proceeds; disclosure goes in the README and the Devpost
  write-up, stated plainly rather than buried.
- **Allowed only if rewritten during the event** → the AOI repo becomes a *reference*, and
  the team rebuilds the chassis from it. Costs roughly a day. Still far ahead of cold-start.
- **Disallowed** → fall back to a minimal from-scratch chassis. The map's h(s) spine survives;
  the port scope in ticket 05 does not.

This is a hard gate. Do not start ticket 05 before it resolves.

## Answer

_(record here, then resolve)_

## Answer (partial — 28 Aug)

Still **`needs-info`**: only the organizers can answer the rule itself, and it is item 6
on ticket 01's webinar list. But the *exposure* to that answer is now much smaller than
this ticket assumed when it was written, so it is no longer the "hard gate" the last line
calls it.

**What actually got reused.** #14's 90-minute time-box produced a **hybrid**, not the
wholesale port ticket 05 planned:

- **Ported** — `checkpoint_io`, the `code_runner` core, `retry_loop`,
  `shared/checkpoint_lineage.py`: zero-AOI-coupling infrastructure, a few hundred LOC.
- **Built from scratch during the event** — the phase machine (`agent/chassis.py`), the
  loop guard, the router, the h(s) harness, the firewall, the ledger, every agent role
  and prompt. That is the substance of the submission.

**So, against this ticket's own three outcomes:**
- *Allowed with disclosure* -> nothing to change; the disclosure is already written
  (`PROJECT_README.md`, issue #14's decision record).
- *Allowed only if rewritten during the event* -> **already effectively satisfied.** The
  reused portion is generic infrastructure; everything AURA-specific was written here.
- *Disallowed outright* -> cost is now **hours, not a day**: reimplement four small infra
  modules. The h(s) spine, the firewall, the agent, and the run are untouched.

**Action for the operator:** still ask item 6 at the webinar, and keep the disclosure
paragraph in the write-up either way. Do **not** treat this as blocking anything — the
ticket-05 port scope it was gating was superseded on 27 Aug (`05` is
`resolved — superseded`).
