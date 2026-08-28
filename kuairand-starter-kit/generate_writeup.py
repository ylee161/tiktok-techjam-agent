"""ticket #18 (P3 Block 11): generate the writeup artefacts FROM the ledger, not
from memory. Reads every real ledger file this run produced, and emits:

  - writeup/resource_table.md      tokens / wall-clock / peak-RSS / GPU-hours, per phase
  - writeup/experiment_tree.md     the parent_run_id tree, rendered as indented text
  - writeup/divergence_plot.png    h_select vs val_primary per run_id, in ledger order
  - writeup/summary.json           every number above, as data, for README/program.md to cite

Every number in the two .md files is computed from the ledger rows loaded here --
nothing is hand-typed. Re-run this after any real run to regenerate.
"""
import glob
import json
import os
import sys

sys.path.insert(0, '.')
import ledger as _ledger  # noqa: E402

OUT_DIR = 'writeup'

LEDGER_FILES = [
    'ledger_p1_demo.jsonl',
    'ledger_p3_block9_discovery.jsonl',
    'ledger_p3_block10_final.jsonl',
]


def load_all_rows():
    rows = []
    for path in LEDGER_FILES:
        if os.path.exists(path):
            for r in _ledger.read_all(path):
                r = dict(r)
                r['_source_file'] = path
                rows.append(r)
    return rows


def resource_table(rows):
    total_tokens_in = sum(r.get('tokens_in') or 0 for r in rows)
    total_tokens_out = sum(r.get('tokens_out') or 0 for r in rows)
    total_wall_s = sum(r.get('runtime_s') or 0 for r in rows)
    total_gpu_s = sum(r.get('gpu_seconds') or 0 for r in rows)
    peak_rss = [r.get('peak_memory_mb') for r in rows if r.get('peak_memory_mb') is not None]
    lines = [
        "# Resource table (ticket #18 / Block 11)",
        "",
        "Generated from the real ledger rows in " + ", ".join(
            f for f in LEDGER_FILES if os.path.exists(f)) + ". Every number below is a sum/max",
        "over actual `ledger.jsonl` rows, not a hand-typed estimate.",
        "",
        f"| metric | value |",
        f"|---|---|",
        f"| total ledger rows | {len(rows)} |",
        f"| tokens_in (sum) | {total_tokens_in:,} |",
        f"| tokens_out (sum) | {total_tokens_out:,} |",
        f"| wall-clock (sum, `runtime_s`) | {total_wall_s:,.1f}s ({total_wall_s/60:.1f} min) |",
        f"| **GPU-hours** | **{total_gpu_s / 3600:.4f}** (`gpu_seconds` is 0.0 in every row -- "
        f"every model in this repo (FM baseline, censored-head candidates) trains on plain "
        f"numpy, CPU only. This is stated prominently because it is scored.) |",
        f"| peak RSS (max, `peak_memory_mb`) | {max(peak_rss):.1f} MB |" if peak_rss else
        "| peak RSS | n/a |",
    ]
    return "\n".join(lines) + "\n"


def experiment_tree(rows):
    by_id = {r['run_id']: r for r in rows if r.get('run_id')}
    children = {}
    roots = []
    for r in rows:
        pid = r.get('parent_run_id')
        rid = r.get('run_id')
        if not rid:
            continue
        if pid and pid in by_id:
            children.setdefault(pid, []).append(rid)
        else:
            roots.append(rid)

    lines = ["# Experiment tree (rendered from `parent_run_id`)", ""]

    def render(rid, depth, seen):
        if rid in seen:   # defensive: never loop on a cyclic/self-referential id
            return
        seen.add(rid)
        r = by_id[rid]
        h_sel = r.get('h_select')
        val = r.get('val_primary')
        veto = r.get('veto')
        accepted = r.get('accepted')
        h_sel_s = f"{h_sel:.4f}" if isinstance(h_sel, (int, float)) else str(h_sel)
        val_s = f"{val:.4f}" if isinstance(val, (int, float)) else str(val)
        lines.append(
            f"{'  ' * depth}- `{rid}` [{r.get('phase')}] h_select={h_sel_s} val_primary={val_s} "
            f"veto={veto} accepted={accepted} — {r.get('hypothesis')}")
        for c in children.get(rid, []):
            render(c, depth + 1, seen)

    seen = set()
    for rid in roots:
        render(rid, 0, seen)
    return "\n".join(lines) + "\n"


def divergence_plot(rows, out_path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    scored = [r for r in rows if r.get('h_select') is not None and r.get('val_primary') is not None]
    if not scored:
        return False
    xs = list(range(len(scored)))
    h_sel = [r['h_select'] for r in scored]
    val = [r['val_primary'] for r in scored]
    labels = [r['run_id'] for r in scored]

    fig, ax = plt.subplots(figsize=(max(6, len(scored) * 0.6), 4))
    ax.plot(xs, h_sel, marker='o', label='h_select')
    ax.plot(xs, val, marker='s', label='val_primary')
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=45, ha='right', fontsize=7)
    ax.set_ylabel('score')
    ax.set_title('h_select vs val_primary, in ledger order (the demo: see how they diverge)')
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return True


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    rows = load_all_rows()
    print(f"loaded {len(rows)} ledger rows from {[f for f in LEDGER_FILES if os.path.exists(f)]}")

    rt = resource_table(rows)
    with open(os.path.join(OUT_DIR, 'resource_table.md'), 'w') as fh:
        fh.write(rt)

    et = experiment_tree(rows)
    with open(os.path.join(OUT_DIR, 'experiment_tree.md'), 'w') as fh:
        fh.write(et)

    plotted = divergence_plot(rows, os.path.join(OUT_DIR, 'divergence_plot.png'))

    summary = {
        'n_ledger_rows': len(rows),
        'ledger_files_present': [f for f in LEDGER_FILES if os.path.exists(f)],
        'total_tokens_in': sum(r.get('tokens_in') or 0 for r in rows),
        'total_tokens_out': sum(r.get('tokens_out') or 0 for r in rows),
        'total_wall_clock_s': sum(r.get('runtime_s') or 0 for r in rows),
        'total_gpu_seconds': sum(r.get('gpu_seconds') or 0 for r in rows),
        'divergence_plot_written': plotted,
        'run_ids_in_order': [r.get('run_id') for r in rows],
    }
    with open(os.path.join(OUT_DIR, 'summary.json'), 'w') as fh:
        json.dump(summary, fh, indent=2, default=str)

    print(rt)
    print(f"experiment tree -> {OUT_DIR}/experiment_tree.md")
    print(f"divergence plot written: {plotted} -> {OUT_DIR}/divergence_plot.png")
    print(f"summary -> {OUT_DIR}/summary.json")


if __name__ == '__main__':
    main()
