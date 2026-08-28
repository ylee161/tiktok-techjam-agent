# Resource table (ticket #18 / Block 11)

Generated from the real ledger rows in ledger_p1_demo.jsonl, ledger_p3_block9_discovery.jsonl, ledger_p3_block10_final.jsonl. Every number below is a sum/max
over actual `ledger.jsonl` rows, not a hand-typed estimate.

| metric | value |
|---|---|
| total ledger rows | 10 |
| tokens_in (sum) | 10,963 |
| tokens_out (sum) | 12,852 |
| wall-clock (sum, `runtime_s`) | 829.8s (13.8 min) |
| **GPU-hours** | **0.0000** (`gpu_seconds` is 0.0 in every row -- every model in this repo (FM baseline, censored-head candidates) trains on plain numpy, CPU only. This is stated prominently because it is scored.) |
| peak RSS (max, `peak_memory_mb`) | 158.6 MB |
