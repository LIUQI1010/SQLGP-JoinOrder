#!/usr/bin/env python3
"""Run SQLGP, the baseline GP and/or dynamic programming on the benchmark queries.

Examples
--------
    python run_experiments.py                              # all JOB queries, all methods, 30 seeds
    python run_experiments.py --queries 1a 2a --methods sqlgp --seeds 5
    python run_experiments.py --benchmark tpch --seeds 10

Output (per query, under ``results/<benchmark>/<query>/``):
    sqlgp_results.csv     best plan of every seed
    sqlgp_logs/           best plan per generation, one file per seed
    baseline_results.csv  same for the baseline GP
    baseline_logs/
    dp.txt                optimal plan found by dynamic programming
"""

import argparse
import csv
import os
import sys
from pathlib import Path

# Set operations inside the operators iterate in hash order; fix the hash seed
# so that a given (query, seed) pair always produces the same run.
if os.environ.get("PYTHONHASHSEED") != "0":
    os.environ["PYTHONHASHSEED"] = "0"
    os.execv(sys.executable, [sys.executable] + sys.argv)

from sqlgp import (COST_MODELS, dp_optimize, format_tree, load_query_list, load_statistics,
                   optimize, restrict_to_tables, tables_in_sql, tuple_to_expr_str)

ROOT = Path(__file__).resolve().parent

BENCHMARKS = {
    "job": {
        "statistics": ROOT / "data/job/IMDB_FK_Selectivity.csv",
        "queries": ROOT / "data/job/queries",
    },
    "tpch": {
        "statistics": ROOT / "data/tpch/selectivity.csv",
        "queries": ROOT / "data/tpch/queries.json",
    },
}

RESULT_HEADER = ["Query", "Seed", "Best_Cost", "Best_Join_Tree_Str", "Table_Order"]
LOG_HEADER = ["Seed", "Generation", "Best_Cost", "Best_Join_Tree_Str", "Used_Tables"]


def load_queries(benchmark):
    src = BENCHMARKS[benchmark]["queries"]
    if src.suffix == ".json":
        return load_query_list(src)
    files = sorted(src.glob("*.sql"), key=lambda p: (len(p.stem), p.stem))
    return {p.stem: tables_in_sql(p) for p in files}


def run_gp(variant, name, tables, sel, rows, cost_fn, seeds, out_dir):
    log_dir = out_dir / f"{variant}_logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / f"{variant}_results.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(RESULT_HEADER)
        for seed in seeds:
            res = optimize(tables, sel, rows, variant=variant, cost_fn=cost_fn,
                           seed=seed, query_name=name)
            writer.writerow([name, seed, res.best_cost, tuple_to_expr_str(res.best_tree),
                             ",".join(_leaves(res.best_tree))])
            with open(log_dir / f"seed{seed}.csv", "w", newline="") as lf:
                lw = csv.writer(lf)
                lw.writerow(LOG_HEADER)
                lw.writerows((seed,) + row for row in res.log)


def run_dp(tables, sel, rows, cost_fn, out_dir):
    tree, cost, est_rows = dp_optimize(tables, sel, rows, cost_fn=cost_fn)
    with open(out_dir / "dp.txt", "w") as f:
        f.write(f"Plan: {format_tree(tree)}\nTree: {tuple_to_expr_str(tree)}\n"
                f"Rows: {est_rows}\nCost: {cost}\n")
    return cost


def _leaves(t):
    return [t] if isinstance(t, str) else _leaves(t[1]) + _leaves(t[2])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--benchmark", choices=sorted(BENCHMARKS), default="job")
    ap.add_argument("--queries", nargs="*", help="query names, e.g. 1a 2a (default: all)")
    ap.add_argument("--methods", nargs="+", choices=["sqlgp", "baseline", "dp"],
                    default=["sqlgp", "baseline", "dp"])
    ap.add_argument("--seeds", type=int, default=30, help="run seeds 1..N (default 30)")
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    args = ap.parse_args()

    cfg = BENCHMARKS[args.benchmark]
    full_sel, full_rows = load_statistics(cfg["statistics"])
    cost_fn = COST_MODELS[args.benchmark]
    queries = load_queries(args.benchmark)
    names = args.queries or list(queries)
    unknown = [q for q in names if q not in queries]
    if unknown:
        ap.error(f"unknown queries: {unknown}")
    seeds = range(1, args.seeds + 1)

    for name in names:
        tables = queries[name]
        sel, rows = restrict_to_tables(full_sel, full_rows, tables)
        out_dir = args.out / args.benchmark / name
        out_dir.mkdir(parents=True, exist_ok=True)
        print(f"{name}: {len(tables)} tables, {len(sel)} join edges", flush=True)
        for method in args.methods:
            if method == "dp":
                cost = run_dp(tables, sel, rows, cost_fn, out_dir)
                print(f"  dp       cost={cost:,.0f}", flush=True)
            else:
                run_gp(method, name, tables, sel, rows, cost_fn, seeds, out_dir)
                print(f"  {method:8} done ({len(seeds)} seeds)", flush=True)


if __name__ == "__main__":
    main()
