# Stand up the baseline locally and self-check the harness

Type: task
Status: open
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

_(record here, then resolve)_
