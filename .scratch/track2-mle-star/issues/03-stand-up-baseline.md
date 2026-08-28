# Stand up the baseline locally and self-check the harness

Type: task
Status: resolved
Blocked by: —

## Question

Nothing downstream can be measured until the official numbers reproduce on the team's own
machines. Fully AFK-able; assign to one person, ~1 hour.

## Steps

```bash
cd kuairand-starter-kit
wget https://zenodo.org/records/10439422/files/KuaiRand-Pure.tar.gz
tar xzf KuaiRand-Pure.tar.gz
python3 baseline.py --model random   # MUST give primary ≈ 0.4753 (±0.001)
python3 baseline.py --model pop      # expect primary ≈ 0.5715
python3 baseline.py --model fm       # expect primary ≈ 0.5946 test / 0.6016 valid, ~40s
python3 submit.py --make  --split test  submission.csv
python3 submit.py --check --split test  submission.csv
python3 submit.py --score --split valid submission.csv
```

The README is explicit: if `--model random` does not land at ≈0.475, **the harness is
broken — fix it before anything else.**

## What to record in the answer

- Confirmed FM valid/test numbers and actual wall-clock on the M4.
- Whether `log_random_4_22_to_5_08_pure.csv` is present in the download, its row count, and
  its date distribution (needed by ticket 04's veto guard).
- Per-user impression-count distribution in train — this sizes the rolling-origin folds and
  tells you whether sequence modelling (organizers' idea #2) is even viable.
- Wall-clock for one full `data.load()` + `encode()`, since the agent will pay it per candidate.

## Answer

**Resolved by Block 1 (#10), 28 Aug — reproduced on our own machine.**

The three self-checks all land, and the ticket's own "if random != 0.475 the harness is
broken" tripwire passes:

| model | our valid `primary` | our test `primary` | published |
|---|---|---|---|
| `random` | **0.4827** | — | 0.4834 valid / 0.4753 test (`baseline_scores.json`) |
| `pop` | **0.5807** | — | 0.5807 valid / 0.5715 test |
| `fm` | **0.6016** | **0.5946** | 0.6016 valid / 0.5946 test |

Note the ticket body quoted the **test**-split figures (0.4753 / 0.5715) while CHECKLIST
V-1 asserts the **valid**-split ones (0.4834 / 0.5807). Both are correct for their split
— not a contradiction; `baseline_scores.json` carries both. Assert against 0.4834 on
valid; 0.4827 sits inside the ±0.001 band.

`submit.py --check --split test` (170,588 rows aligned) and `--score --split valid`
(124,909 rows -> GAUC 0.6691 | nDCG@5 0.5367 | primary 0.6029) were both run for real as
subprocesses during Block 10 (#18) — V-9.

Superseded in practice by #10, which went well past this ticket's scope (the firewall,
`preflight.py`, the leakage checker). This ticket stayed `open` as bookkeeping drift; it
was answered the moment #10 landed.
