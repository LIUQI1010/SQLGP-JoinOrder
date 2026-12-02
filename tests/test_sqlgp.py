"""Tests for the cost model, DP and the GP engine.

Run from the repository root:

    PYTHONHASHSEED=0 python -m unittest discover tests

``PYTHONHASHSEED=0`` is needed for the regression test, which checks that a
stored result in ``results/`` is reproduced exactly.
"""

import os
import unittest
from pathlib import Path

from sqlgp import (dp_optimize, job_cost, load_query_list, load_statistics, optimize,
                   restrict_to_tables, tables_in_sql, tpch_cost)

ROOT = Path(__file__).resolve().parent.parent

# A small chain A - B - C.
SEL = {frozenset(["A", "B"]): 1e-3, frozenset(["B", "C"]): 1e-2}
ROWS = {"A": 1000, "B": 5000, "C": 200}


def job_query(name):
    sel, rows = load_statistics(ROOT / "data/job/IMDB_FK_Selectivity.csv")
    tables = tables_in_sql(ROOT / f"data/job/queries/{name}.sql")
    return (tables,) + restrict_to_tables(sel, rows, tables)


class CostModelTest(unittest.TestCase):
    def test_cross_product_is_penalised(self):
        connected = ("join", ("join", "A", "B"), "C")
        cross = ("join", ("join", "A", "C"), "B")
        self.assertLess(job_cost(connected, SEL, ROWS)[1], job_cost(cross, SEL, ROWS)[1])

    def test_output_cardinality(self):
        rows, _ = job_cost(("join", "A", "B"), SEL, ROWS)
        self.assertAlmostEqual(rows, 1000 * 5000 * 1e-3)

    def test_single_table_costs_nothing(self):
        self.assertEqual(job_cost("A", SEL, ROWS), (1000, 0.0))


class DPTest(unittest.TestCase):
    def test_dp_is_a_lower_bound_for_gp(self):
        for cost_fn in (job_cost, tpch_cost):
            _, dp_cost, _ = dp_optimize(list(ROWS), SEL, ROWS, cost_fn=cost_fn)
            for variant in ("sqlgp", "baseline"):
                res = optimize(list(ROWS), SEL, ROWS, variant=variant, cost_fn=cost_fn, seed=1)
                self.assertGreaterEqual(res.best_cost, dp_cost * (1 - 1e-9))

    def test_dp_on_job_query(self):
        tables, sel, rows = job_query("1a")
        tree, cost, _ = dp_optimize(tables, sel, rows)
        self.assertAlmostEqual(cost, job_cost(tree, sel, rows)[1])


class EngineTest(unittest.TestCase):
    def test_result_is_a_valid_plan(self):
        tables, sel, rows = job_query("13a")
        res = optimize(tables, sel, rows, seed=3, query_name="13a")
        leaves = res.best_tree

        def flat(t):
            return [t] if isinstance(t, str) else flat(t[1]) + flat(t[2])

        self.assertEqual(sorted(flat(leaves)), sorted(tables))
        self.assertEqual(len(res.log), 51)  # generation 0 .. 50
        costs = [row[1] for row in res.log]
        self.assertEqual(costs[-1], res.best_cost)

    def test_same_seed_same_result(self):
        a = optimize(list(ROWS), SEL, ROWS, seed=7)
        b = optimize(list(ROWS), SEL, ROWS, seed=7)
        self.assertEqual(a.best_cost, b.best_cost)
        self.assertEqual(a.best_tree, b.best_tree)


@unittest.skipUnless(os.environ.get("PYTHONHASHSEED") == "0", "needs PYTHONHASHSEED=0")
class RegressionTest(unittest.TestCase):
    """Stored results that the current code reproduces exactly."""

    def test_job_1a(self):
        tables, sel, rows = job_query("1a")
        expected = {"sqlgp": 6610370.832591598, "baseline": 6663075.2040477805}
        for variant, cost in expected.items():
            res = optimize(tables, sel, rows, variant=variant, seed=1, query_name="1a")
            self.assertAlmostEqual(res.best_cost, cost, delta=cost * 1e-9)

    def test_tpch_q2(self):
        sel, rows = load_statistics(ROOT / "data/tpch/selectivity.csv")
        tables = load_query_list(ROOT / "data/tpch/queries.json")["tpch_q2_supply"]
        sel, rows = restrict_to_tables(sel, rows, tables)
        res = optimize(tables, sel, rows, cost_fn=tpch_cost, seed=1, query_name="tpch_q2_supply")
        self.assertAlmostEqual(res.best_cost, 10022152.366974663, delta=1.0)


if __name__ == "__main__":
    unittest.main()
