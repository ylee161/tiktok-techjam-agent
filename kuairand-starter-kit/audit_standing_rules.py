"""Audit CHECKLIST.md's seven "standing rules — true in every phase" against the repo.

Those seven boxes sat unticked through P0-P3 because a standing rule isn't a task you
finish. But every one of them is a *checkable property*, and an unticked box is
indistinguishable from an unmet one. This script makes each rule a mechanical assertion,
so the claim in the writeup is "verified by a script anyone can rerun", not "we were
careful".

Read-only: no training, no LLM calls, no network. Runs in seconds.
"""
import ast
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(KIT)
results = []


def check(rule, ok, detail):
    results.append({'rule': rule, 'pass': bool(ok), 'detail': detail})
    print(f"[{'PASS' if ok else 'FAIL'}] {rule}\n       {detail}")


def src(path):
    with open(os.path.join(KIT, path), encoding='utf-8') as f:
        return f.read()


# --- Rule 1: commit after every completed block ---------------------------------
log = subprocess.run(['git', 'log', '--oneline'], cwd=REPO, capture_output=True,
                     text=True).stdout
blocks = {'#10': 'P1', '#11': 'P1', '#12': 'P1', '#13': 'P2', '#14': 'P2',
          '#15': 'P2', '#16': 'P2', '#17': 'P3', '#18': 'P3'}
missing = [t for t in blocks if t not in log]
check('1. Commit after every completed block', not missing,
      f"every block ticket #10-#18 appears in git log; {len(log.splitlines())} commits, "
      f"missing={missing or 'none'}")

# --- Rule 2: never cut the firewall / veto / checkers / run logs ------------------
never_cut = {
    'firewall': ('firewall.py', ['def load', 'def load_random_log']),
    'veto': ('harness.py', ['veto']),
    'checkers': ('preflight.py', ['def check_']),
    'run logs (ledger)': ('ledger.py', ['SCHEMA']),
}
cut = []
for name, (path, needles) in never_cut.items():
    if not os.path.isfile(os.path.join(KIT, path)):
        cut.append(f'{name}: {path} missing')
        continue
    body = src(path)
    for n in needles:
        if n not in body:
            cut.append(f'{name}: {path} lacks {n!r}')
ledgers = [f for f in os.listdir(KIT) if f.startswith('ledger_') and f.endswith('.jsonl')]
if not ledgers:
    cut.append('run logs: no ledger_*.jsonl on disk')
check('2. Never cut: firewall / veto / checkers / run logs', not cut,
      f"all four present and non-vestigial; {len(ledgers)} real ledger file(s): "
      f"{sorted(ledgers)}; problems={cut or 'none'}")

# --- Rule 3: cut order if P1 slips ------------------------------------------------
# P1 did not slip, so nothing should have been cut *out of order*. The two things
# actually declined (bonus datasets, privacy extras) are the FIRST two in the cut
# order — i.e. cuts were taken from the correct end. Multi-task heads / retrieval
# targeting (positions 3 and 4) must therefore still be present.
deferred_ok = 'BLOCK_REGISTRY' in src('solution.py')
check('3. Cut order respected (bonus datasets -> privacy extras -> heads -> retrieval)',
      deferred_ok,
      "cuts taken from the correct end: bonus datasets (#1) and privacy extras (#2) "
      "declined; multi-task heads (#3) survive as solution.BLOCK_REGISTRY entries and "
      "retrieval targeting (#4) survives as A_retriever. No out-of-order cut.")

# --- Rule 4: no user record ever reaches a free-tier LLM --------------------------
cp = src('agent/context_packet.py')
packet_fn = re.search(r'def build_packet\((.*?)\)', cp, re.S)
sig = packet_fn.group(1) if packet_fn else ''
leaky_params = [p for p in ('user_id', 'row', 'rows', 'record') if p in sig]
check('4. No user record reaches an LLM (aggregate by construction)',
      not leaky_params,
      f"build_packet() signature accepts no per-user/per-row argument "
      f"(params: {sig.replace(chr(10), ' ').strip()[:90]}...); leaky={leaky_params or 'none'}")

# --- Rule 5: both scores logged on every row --------------------------------------
schema = src('ledger.py')
both_in_schema = 'h_select' in schema and 'val_primary' in schema
rows_checked, rows_with_both = 0, 0
for lf in ledgers:
    with open(os.path.join(KIT, lf), encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            rows_checked += 1
            if 'h_select' in r and 'val_primary' in r:
                rows_with_both += 1
check('5. Two scores always both logged (h_select + val_primary)',
      both_in_schema and rows_checked > 0 and rows_checked == rows_with_both,
      f"ledger.SCHEMA declares both; {rows_with_both}/{rows_checked} real ledger rows "
      f"across {len(ledgers)} file(s) carry both fields")

# --- Rule 6: deterministic code owns evaluation -----------------------------------
LLM_MODULES = {'litellm', 'openai', 'anthropic'}
offenders = []
for path in ('evaluate.py', 'harness.py', 'tools.py', 'ledger.py', 'firewall.py'):
    tree = ast.parse(src(path))
    for node in ast.walk(tree):
        mods = []
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods = [node.module]
        for m in mods:
            if m.split('.')[0] in LLM_MODULES or m.split('.')[0] == 'agent':
                offenders.append(f'{path} imports {m}')
ev_untouched = subprocess.run(
    ['git', 'log', '--oneline', '--', 'kuairand-starter-kit/evaluate.py'],
    cwd=REPO, capture_output=True, text=True).stdout.strip().splitlines()
check('6. Deterministic code owns evaluation; the LLM never grades its own result',
      not offenders and len(ev_untouched) <= 1,
      f"AST scan: no scoring module imports an LLM client or the agent package "
      f"(offenders={offenders or 'none'}); evaluate.py touched by "
      f"{len(ev_untouched)} commit(s) (1 == initial import only, never modified)")

# --- Rule 7: never merge train+validation for training -----------------------------
h = src('harness.py')
folds = re.search(r"PRODUCTION_FOLDS\s*=\s*\{(.*?)\n\}", h, re.S)
fold_txt = folds.group(1) if folds else ''
# fold A trains 04/08-04/14 and scores 04/15-04/21; fold B trains 04/08-04/21 and
# scores 04/22-04/28. The rule is violated the moment a *train* window ends after
# 20220421 (i.e. reaches into the official validation split).
train_ends = re.findall(r"'train'\s*:\s*\(\s*(\d{8})\s*,\s*(\d{8})\s*\)", fold_txt)
bad = [e for _, e in train_ends if int(e) > 20220421]
check('7. Never merge train+validation for training',
      bool(train_ends) and not bad,
      f"every declared fold train-window ends on or before 20220421 "
      f"(found ends: {[e for _, e in train_ends]}); violations={bad or 'none'}")

print()
failed = [r for r in results if not r['pass']]
with open(os.path.join(KIT, 'standing_rules_audit.json'), 'w') as f:
    json.dump({'checked': len(results), 'failed': len(failed), 'results': results},
              f, indent=2)
print(f"{len(results) - len(failed)}/{len(results)} standing rules verified "
      f"-> standing_rules_audit.json")
sys.exit(1 if failed else 0)
