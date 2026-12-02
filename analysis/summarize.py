#!/usr/bin/env python3
"""Summarise SQLGP vs. the baseline GP (and DP) for every query of a benchmark.

Reads ``results/<benchmark>/<query>/{sqlgp,baseline}_results.csv`` and ``dp.txt``
and writes ``results/<benchmark>/summary.csv``.

For each query the two GP variants are compared seed by seed with a two-sided
Wilcoxon signed-rank test (runs with the same seed start from the same
initial population, so the samples are paired).

    python analysis/summarize.py                 # JOB
    python analysis/summarize.py --benchmark tpch
"""

import argparse
import csv
import math
import re
import statistics
from pathlib import Path

from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parent.parent

COLUMNS = ["Query", "Tables", "DP_Cost",
           "SQLGP_Best", "SQLGP_Median", "SQLGP_Mean", "SQLGP_Std",
           "Baseline_Best", "Baseline_Median", "Baseline_Mean", "Baseline_Std",
           "Median_Improvement_Pct", "Wins", "Ties", "Losses", "Wilcoxon_p"]


def read_costs(path):
    """Return {seed: cost} and the number of tables in the plans."""
    costs, n_tables = {}, 0
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            costs[int(row["Seed"])] = float(row["Best_Cost"])
            n_tables = len(row["Table_Order"].split(","))
    return costs, n_tables


def read_dp_cost(path):
    if not path.exists():
        return None
    m = re.search(r"^Cost:\s*([0-9.eE+-]+)", path.read_text(), re.M)
    return float(m.group(1)) if m else None


def paired_test(a, b, rel_tol=1e-9):
    """Wins/ties/losses of a vs. b (lower is better) and the Wilcoxon p-value."""
    wins = ties = losses = 0
    for x, y in zip(a, b):
        if math.isclose(x, y, rel_tol=rel_tol):
            ties += 1
        elif x < y:
            wins += 1
        else:
            losses += 1
    if wins + losses == 0:
        return wins, ties, losses, float("nan")
    return wins, ties, losses, float(wilcoxon(a, b, zero_method="wilcox").pvalue)


def describe(values):
    return (min(values), statistics.median(values), statistics.mean(values),
            statistics.stdev(values) if len(values) > 1 else 0.0)


def summarize_query(qdir):
    gp, n_tables = read_costs(qdir / "sqlgp_results.csv")
    base, _ = read_costs(qdir / "baseline_results.csv")
    seeds = sorted(set(gp) & set(base))
    a = [gp[s] for s in seeds]
    b = [base[s] for s in seeds]
    gp_stats, base_stats = describe(a), describe(b)
    improvement = (base_stats[1] - gp_stats[1]) / base_stats[1] * 100
    return [qdir.name, n_tables, read_dp_cost(qdir / "dp.txt"),
            *gp_stats, *base_stats, improvement, *paired_test(a, b)]


def query_dirs(bench_dir):
    def key(p):
        m = re.match(r"(\d+)", p.name)
        return (int(m.group(1)) if m else math.inf, p.name)
    dirs = [p for p in bench_dir.iterdir()
            if (p / "sqlgp_results.csv").exists() and (p / "baseline_results.csv").exists()]
    return sorted(dirs, key=key)


def fmt(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    if isinstance(v, float):
        return f"{v:.3g}" if abs(v) < 1 else f"{v:,.0f}"
    return str(v)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--benchmark", default="job", choices=["job", "tpch"])
    ap.add_argument("--results", type=Path, default=ROOT / "results")
    args = ap.parse_args()

    bench_dir = args.results / args.benchmark
    rows = [summarize_query(q) for q in query_dirs(bench_dir)]

    out = bench_dir / "summary.csv"
    with open(out, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        writer.writerows(rows)

    shown = ["Query", "Tables", "DP_Cost", "SQLGP_Median", "Baseline_Median",
             "Median_Improvement_Pct", "Wins", "Ties", "Losses", "Wilcoxon_p"]
    idx = [COLUMNS.index(c) for c in shown]
    table = [shown] + [[fmt(r[i]) if c != "Median_Improvement_Pct" else f"{r[i]:.2f}"
                        for c, i in zip(shown, idx)] for r in rows]
    widths = [max(len(r[i]) for r in table) for i in range(len(shown))]
    for r in table:
        print("  ".join(cell.rjust(w) for cell, w in zip(r, widths)))
    print(f"\nwritten to {out}")


if __name__ == "__main__":
    main()
