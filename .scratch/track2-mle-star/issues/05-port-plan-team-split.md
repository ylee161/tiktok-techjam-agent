# Port scope and the 4-way team split

Type: grilling
Status: resolved — superseded
Blocked by: — (unblocked by supersession; the 4-way split it planned no longer exists)

## Question

Turn the reuse assessment in ticket 00 into an owned work plan: which AOI-agent files get
rewritten, in what order, and who owns each of the four lanes across 3 days.

Sketch to grill against (four lanes, one per person):
- **Chassis lane** — port `config.py`, `data_split.py` → temporal split, `labels.py`,
  strip AOI vocabulary from prompts. Owns "the agent starts and runs end-to-end."
- **Scorer lane** — `script_template.py` → numpy/torch tabular, recalibrate `metric_guard` /
  `acceptance_scoring` / `metrics_parser` to GAUC / nDCG@5, wire the ticket 07 h(s) harness.
- **Search lane** — retarget `retriever_agent` and `baseline_coder_agent` at recsys
  literature; own the corpus question currently sitting in the map's fog.
- **Evidence lane** — the iteration log schema (ticket 09), cost accounting (ticket 08),
  intervention counting, and the Devpost/README deliverables. This lane owns 30% of the
  rubric (Impact 20% + Presentation 10%) and is the one teams habitually under-staff.

Points of tension worth grilling:
- Lanes 1 and 2 are serially coupled — the scorer cannot be wired until the chassis runs.
  Does lane 2 build the harness standalone (ticket 07) to break the dependency?
- Is a full-day integration buffer reserved, or is day 3 assumed to be productive?
- What is the abort criterion if the port stalls — at what hour do you fall back, and to what?

## Answer

**Superseded, not answered.** The build moved to a solo operating model (`AURA-TechJam2026-Plan (2).md`
§4 decision #14: "build the instrument, not the model") — there is no team to split a port
across, so the question this ticket asks no longer has a referent. The four lanes above don't
map onto four people; they collapse into the dependency-ordered stages in §10:

- **Chassis lane + Search lane** → folded into **S2** (the agent), alongside the router and
  prompts. AOI-agent port is time-boxed at 90 min with a from-scratch fallback, not a
  per-lane owner decision.
- **Scorer lane** → became **S1** (the instrument) — the `h(s)` harness, ledger, firewall,
  and tools, built *before* S2 rather than serially coupled to a chassis lane, which resolves
  this ticket's own "lanes 1 and 2 are serially coupled" tension by removing the coupling:
  S1 has no dependency on S2 at all (§10's dependency graph).
- **Evidence lane** → the log schema is now an S1 deliverable (ticket 09 is answered by S1,
  not by a dedicated owner); the Devpost/README/story writing is S3.

No abort-criterion or integration-buffer question survives either — §10 replaces "day 3
assumed productive" with an explicit S1 exit gate (gate 2) and a 90-minute AOI-agent
time-box, both hour-denominated rather than day-denominated.
