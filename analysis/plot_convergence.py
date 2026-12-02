#!/usr/bin/env python3
"""Plot the convergence of SQLGP and the baseline GP for one or more queries.

For every generation the best cost found so far is taken from each seed's log;
the line is the median over seeds and the shaded band the inter-quartile range.

    python analysis/plot_convergence.py 13a 17a          # JOB queries
    python analysis/plot_convergence.py --benchmark tpch tpch_q4_full

Figures are written to ``results/<benchmark>/<query>/convergence.png``.
"""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

METHODS = [
    # (folder prefix, label, colour, line style)
    ("sqlgp", "SQLGP", "#257de0", "-"),
    ("baseline", "Baseline GP", "#f47230", "--"),
]


def load_curves(log_dir):
    """Matrix (seeds x generations) of the best cost per generation."""
    curves = []
    for path in sorted(log_dir.glob("seed*.csv")):
        with open(path, newline="") as f:
            curves.append([float(r["Best_Cost"]) for r in csv.DictReader(f)])
    if not curves:
        return None
    n = min(len(c) for c in curves)
    return np.minimum.accumulate(np.array([c[:n] for c in curves]), axis=1)


def plot_query(qdir, out_path):
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=150)
    lo, hi = np.inf, 0.0
    for prefix, label, color, style in METHODS:
        curves = load_curves(qdir / f"{prefix}_logs")
        if curves is None:
            continue
        gens = np.arange(curves.shape[1])
        q1, med, q3 = np.percentile(curves, [25, 50, 75], axis=0)
        ax.fill_between(gens, q1, q3, color=color, alpha=0.15, linewidth=0)
        ax.plot(gens, med, color=color, linestyle=style, linewidth=2,
                label=f"{label} (median of {curves.shape[0]} seeds)")
        lo, hi = min(lo, q1.min()), max(hi, q3.max())

    ax.set_title(f"Convergence on {qdir.name}", loc="left", fontsize=11)
    ax.set_xlabel("Generation")
    ax.set_ylabel("Best cost so far")
    if hi > 10 * lo:  # costs span more than an order of magnitude
        ax.set_yscale("log")
    else:
        ax.ticklabel_format(axis="y", style="sci", scilimits=(0, 0))
    ax.grid(axis="y", color="#e5e5e5", linewidth=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#9c9c9c")
    ax.tick_params(colors="#555555")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("queries", nargs="*", help="query names (default: all)")
    ap.add_argument("--benchmark", default="job", choices=["job", "tpch"])
    ap.add_argument("--results", type=Path, default=ROOT / "results")
    args = ap.parse_args()

    bench_dir = args.results / args.benchmark
    names = args.queries or sorted(p.name for p in bench_dir.iterdir() if (p / "sqlgp_logs").is_dir())
    for name in names:
        qdir = bench_dir / name
        if not qdir.is_dir():
            ap.error(f"no results for {name} in {bench_dir}")
        out = qdir / "convergence.png"
        plot_query(qdir, out)
        print(out)


if __name__ == "__main__":
    main()
