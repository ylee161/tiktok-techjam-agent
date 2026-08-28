# AURA — an autonomous ML research agent for KuaiRand-Pure

**TikTok TechJam 2026 · Track 2**

An autonomous ML-experimentation agent built on the MLE-STAR chassis (ablate →
target the highest-impact block → refine best-of-K) and pointed at
KuaiRand-Pure's within-user ranking task (`GAUC` + `nDCG@5`). The submission is
**the agent, not the model** — the original contribution is `h(s)`, a
rolling-origin temporal score with an unbiased-log veto, that redefines what
every candidate the agent considers is judged against.

> *"We didn't change what the agent searches. We changed what it believes."*

## Where to actually start reading

This root README is a map, not the content. The real entry points:

| File | What it is |
|---|---|
| [`kuairand-starter-kit/PROJECT_README.md`](kuairand-starter-kit/PROJECT_README.md) | **Start here.** The submission-facing README: what was built, how to run it, links into the full writeup. |
| [`CHECKLIST.md`](CHECKLIST.md) | The full phase-by-phase build log (P0–P3) — every claim backed by a real measurement, every gap flagged rather than hidden. |
| [`PLAN.md`](PLAN.md) | The build plan: the task as it actually is (vs. what the problem-statement PDF says), the score geometry, the `h(s)` design. |
| [`kuairand-starter-kit/writeup/`](kuairand-starter-kit/writeup/) | Generated writeup — `program.md`, `devpost.md`, `demo_script.md`, `data_card.md`, the experiment tree and divergence plot — all regenerated from real ledger files, nothing hand-invented. |

## Repo layout

```
.
├── PLAN.md                      # the build plan — the "why"
├── CHECKLIST.md                 # the build log — the "did", with every number verified
├── CLAUDE.md                    # agent-skill wiring for this repo (issue tracker, triage, domain docs)
├── .env.example                 # template for LLM provider keys — copy to .env, never commit .env
├── .scratch/track2-mle-star/    # issue tracker: PRD + numbered tickets (see docs/agents/issue-tracker.md)
├── docs/agents/                 # how coding-agent skills should navigate this repo
└── kuairand-starter-kit/
    ├── README.md                 # organizer-provided starter kit README — left as-is
    ├── PROJECT_README.md         # our submission-facing README — start here
    ├── data.py, evaluate.py      # organizer-authoritative task definition — never modified
    ├── agent/                    # the router, chassis, and live agent-role prompts
    ├── *.py                      # harness, firewall, ledger, tools, discovery + final runs
    ├── ledger_*.jsonl            # real run logs — the source of every cited number
    └── writeup/                  # generated program description, Devpost story, demo script
```

## Setup

```bash
cp .env.example .env      # fill in whichever LLM provider key(s) you have registered
```

`.env` is gitignored and must never be committed — see `.env.example` for the
supported providers (Qwen/MaaS, Groq, Cerebras, Gemini, OpenRouter, GitHub
Models, DeepSeek) and the LiteLLM wiring notes for each. With zero keys
registered, every LLM-backed path degrades to a deterministic fallback rather
than stalling (`kuairand-starter-kit/agent/router.py`).

The KuaiRand-Pure dataset itself is not committed (see `.gitignore`) — download
it per `kuairand-starter-kit/README.md`.

## Running it

```bash
cd kuairand-starter-kit
python3 -m pytest -q -m "not slow"   # fast suite (mocked LLM calls, real small trains)
python3 -m pytest -q                 # everything, including real end-to-end (slow)

python3 run_discovery_p3_block9.py   # agent discovers the censored-head candidate
python3 run_final_p3_block10.py      # the final run + submission
python3 generate_writeup.py          # regenerate writeup/ from the real ledgers
python3 audit_standing_rules.py      # verify the 7 standing rules, read-only, seconds
```

## Status

Full suite green: **149 fast + 19 slow = 168/168, 0 failures**. Final champion
after live search is the unmodified `fm` baseline (`GAUC 0.6691 | nDCG@5 0.5367
| primary 0.6029` on valid) — the search ran, found nothing that beat it by ε
within its scoped-down budget, and correctly kept the floor rather than
regressing. See `CHECKLIST.md`'s Block 10/11 entries for the full honest
account, including logged gaps.
