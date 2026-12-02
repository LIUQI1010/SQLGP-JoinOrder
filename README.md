# SQLGP: Genetic Programming for Join Order Optimization

This repository contains the code, data and results for the master's thesis
*Genetic Programming for Join Order Optimization in Relational Databases*
(Victoria University of Wellington, 2025).

A join order is represented as a binary GP tree whose leaves are the tables of
a query and whose internal nodes are `join_tables`. Two GP variants are compared:

| Variant    | Crossover                                                       | Mutation                                            |
|------------|-----------------------------------------------------------------|-----------------------------------------------------|
| `sqlgp`    | swap two subtrees covering the same table set; order crossover (OX) on the leaf sequence otherwise | rebuild a random subtree with a new shape over the same tables |
| `baseline` | φ-crossover (Stillger & Spiliopoulou, 1996)                     | rotation of a join node                             |

Both variants share the same initialisation, selection, cost model and
repair step (every plan is kept free of cross products where possible), so
the comparison isolates the effect of the genetic operators. A Selinger-style
dynamic programming optimiser (`dp`) gives the optimal bushy plan under the
same cost model as a reference.

## Setup

Python 3.13 was used.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
# All 33 JOB queries, SQLGP + baseline + DP, seeds 1..30
python run_experiments.py

# A few queries / methods / seeds
python run_experiments.py --queries 1a 13a --methods sqlgp dp --seeds 5

# TPC-H
python run_experiments.py --benchmark tpch --seeds 10

# Write somewhere other than results/
python run_experiments.py --queries 1a --out /tmp/runs
```

Then:

```bash
python analysis/summarize.py                     # results/job/summary.csv
python analysis/summarize.py --benchmark tpch    # results/tpch/summary.csv
python analysis/plot_convergence.py 13a 17a      # results/job/<q>/convergence.png
```

Using the package directly:

```python
from sqlgp import load_statistics, restrict_to_tables, tables_in_sql, optimize, dp_optimize

sel, rows = load_statistics("data/job/IMDB_FK_Selectivity.csv")
tables = tables_in_sql("data/job/queries/13a.sql")
sel, rows = restrict_to_tables(sel, rows, tables)

res = optimize(tables, sel, rows, variant="sqlgp", seed=1, query_name="13a")
print(res.best_cost, res.best_tree)

tree, cost, est_rows = dp_optimize(tables, sel, rows)
```

Tests:

```bash
PYTHONHASHSEED=0 python -m unittest discover tests
```

## Repository layout

```
sqlgp/                  the optimiser
  tree.py               tree representation and conversions
  graph.py              join graph helpers (edges, connectivity)
  cost.py               cost models: job_cost (JOB) and tpch_cost (TPC-H)
  operators.py          initialisation, repair, crossover and mutation operators
  engine.py             GP loop (optimize, GPConfig)
  dp.py                 dynamic programming reference optimiser
  data.py               loading statistics and queries
run_experiments.py      command-line entry point
analysis/               summary table, Wilcoxon tests, convergence plots
scripts/                postgres_explain.sh: PostgreSQL's plan for each JOB query
data/job/               IMDB statistics + 33 JOB queries (1a..33a)
data/tpch/              TPC-H statistics (SF 1) + 4 join queries
results/                stored results of the study (see below)
tests/
```

## Method details

**GP settings** (`GPConfig`): population 50, 50 generations, elitism 2,
crossover 0.3, mutation 0.6, tournament size 2.

**Cost model** (`sqlgp/cost.py`). For each join, a hash-join estimate:
building the smaller input, probing with the larger input and producing the
output, each at `cpu_tuple_cost = 0.01` per tuple, plus small shaping terms
(size imbalance, selectivity, intermediate size, depth, table size). The output
cardinality is `|L| · |R| · Π selectivity` over the join predicates between the
two inputs. A join without any predicate (a cross product) costs
`|L| · |R| · penalty`; during a run the penalty is increased linearly from 1e5
to 1e6 over the first 40 generations. `tpch_cost` has the same structure with
TPC-H specific terms (fact/dimension tables).

Two consequences are worth knowing when reading the results:

- DP only enumerates plans without cross products. When the estimated
  cardinality of an intermediate result is far below one row, a cross product
  with it is cheap even with the penalty, so the GP can return such a plan with
  a lower cost than the DP plan (11a–13a, 15a and 21a–31a in `summary.csv`).
- The best individual keeps the fitness it was assigned when it was first
  evaluated, so the reported `Best_Cost` of such a plan may be computed with a
  penalty below 1e6. `job_cost(tree, ...)` re-evaluates a plan with the
  final penalty.

**Statistics.** `data/job/IMDB_FK_Selectivity.csv` holds one row per
foreign-key join edge of the IMDB schema (`s_table, t_table, left_rows,
right_rows, selectivity`). `data/tpch/selectivity.csv` has the same format for
TPC-H at scale factor 1. The tables of a JOB query are read from the
`FROM ... AS ... JOIN ... AS ...` clauses of its SQL file.

**Reproducibility.** A run is determined by `(query_name, seed)`: every
initial individual is generated from its own RNG seeded with a hash of the
query name, the seed and its index. Some operators iterate over Python sets,
so `PYTHONHASHSEED` must be fixed as well; `run_experiments.py` sets it to 0
itself.

## Stored results

`results/<benchmark>/<query>/` contains, for each query:

| File                         | Content                                                                 |
|------------------------------|-------------------------------------------------------------------------|
| `sqlgp_results.csv`          | best plan and cost of every seed (JOB: seeds 1–30, TPC-H: seeds 1–10)   |
| `sqlgp_logs/seed<k>.csv`     | best plan of every generation of seed *k*                               |
| `baseline_results.csv`, `baseline_logs/` | the same for the baseline GP                                |
| `dp.txt`                     | DP plan and cost (JOB only)                                             |
| `plan_costs.csv`             | cost of the GP plans and of PostgreSQL's plan under the cost model; for 1a, 2a and 10a also measured PostgreSQL execution times (ms) |
| `*_all_runs.csv`             | earlier runs of the same seeds, where a query was run more than once    |

`results/<benchmark>/summary.csv` is produced by `analysis/summarize.py`.
Query 26a has no stored results.

The results were collected over several revisions of the code during the
study, including changes to the cost model. The per-seed files keep the last
run of every seed (the one its log belongs to). Re-running a query with the
current code reproduces many but not all of the stored numbers; to compare
against new changes, re-run the queries of interest rather than relying on
the stored values.
