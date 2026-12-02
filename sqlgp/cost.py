"""Cost models used as GP fitness.

Both functions take a nested-tuple join tree and return
``(estimated_output_rows, total_cost)``; the GP minimises ``total_cost``.

The models follow a hash-join style estimate: every join pays for building
the smaller input, probing with the larger input and producing its output
(``cpu_tuple_cost`` per tuple), plus a few small shaping terms. Output
cardinality is ``|L| * |R| * prod(selectivity of edges between L and R)``.

A join whose inputs share no join predicate (a cross product) is charged
``|L| * |R| * penalty`` instead of the normal join cost, so cross products
are always far more expensive than any connected alternative.
"""

from .graph import build_allowed_edges
from .tree import leaves_inorder, tree_depth

CPU_TUPLE_COST = 0.01


def _crossing_selectivity(left_tabs, right_tabs, selectivity_map, allowed_edges):
    total_selectivity = 1.0
    has_edge = False
    for lt in left_tabs:
        for rt in right_tabs:
            key = frozenset([lt, rt])
            if key in allowed_edges:
                total_selectivity *= selectivity_map.get(key, 1.0)
                has_edge = True
    return total_selectivity, has_edge


def job_cost(tree, selectivity_map, table_rows, allowed_edges=None, disconnect_penalty=1e6):
    """Cost model used for the JOB (IMDB) experiments."""
    if isinstance(tree, str):
        return table_rows.get(tree, 1), 0.0

    if allowed_edges is None:
        allowed_edges = build_allowed_edges(selectivity_map, list(table_rows.keys()))

    c = CPU_TUPLE_COST

    def rec(node):
        if isinstance(node, str):
            rows = table_rows.get(node, 1)
            return rows, rows * 1.0

        _, left, right = node
        left_rows, left_cost = rec(left)
        right_rows, right_cost = rec(right)

        left_tabs = leaves_inorder(left)
        right_tabs = leaves_inorder(right)
        total_selectivity, has_edge = _crossing_selectivity(
            left_tabs, right_tabs, selectivity_map, allowed_edges)

        if not has_edge:
            penalty_cost = left_rows * right_rows * disconnect_penalty
            return penalty_cost, penalty_cost

        build_rows = min(left_rows, right_rows)
        probe_rows = max(left_rows, right_rows)
        result_rows = left_rows * right_rows * total_selectivity

        build_cost = build_rows * c
        probe_cost = probe_rows * c
        output_cost = result_rows * c

        size_ratio = max(left_rows, right_rows) / max(min(left_rows, right_rows), 1)
        imbalance_penalty = (size_ratio - 1) * c * 0.08

        selectivity_factor = max(0.001, total_selectivity)
        selectivity_penalty = (1.0 / selectivity_factor - 1.0) * c * 0.05

        intermediate_factor = (result_rows / 1000000.0) * c * 0.025

        depth_penalty = tree_depth(node) * c * 0.025

        table_penalty = 0
        for table in left_tabs + right_tabs:
            rows = table_rows.get(table, 1)
            if rows > 10000000:
                table_penalty += c * 0.03
            elif rows > 1000000:
                table_penalty += c * 0.02
            elif rows > 100000:
                table_penalty += c * 0.015
            elif rows > 1000:
                table_penalty += c * 0.01
            else:
                table_penalty += c * 0.005

        hash_penalty = build_rows / 100000.0 * c * 0.008

        join_type_penalty = 0
        if (len(left_tabs) == 1 and len(right_tabs) > 1) or \
           (len(right_tabs) == 1 and len(left_tabs) > 1):
            join_type_penalty -= c * 0.008
        if len(left_tabs) > 1 and len(right_tabs) > 1:
            join_type_penalty += c * 0.015

        connection_bonus = 0
        if total_selectivity > 0.01:
            connection_bonus -= c * 0.05
        elif total_selectivity < 0.0001:
            connection_bonus += c * 0.05

        join_cost = (build_cost + probe_cost + output_cost +
                     imbalance_penalty + selectivity_penalty +
                     intermediate_factor + depth_penalty + table_penalty +
                     hash_penalty + join_type_penalty + connection_bonus)

        return result_rows, left_cost + right_cost + join_cost

    result_rows, total_cost = rec(tree)
    return result_rows, float(total_cost)


TPCH_SMALL_TABLES = ('region', 'nation', 'customer', 'supplier', 'part')
TPCH_FACT_TABLES = ('lineitem', 'orders', 'partsupp')


def tpch_cost(tree, selectivity_map, table_rows, allowed_edges=None, disconnect_penalty=1e6):
    """Cost model used for the TPC-H experiments (same structure, TPC-H specific terms)."""
    if isinstance(tree, str):
        return table_rows.get(tree, 1), 0.0

    if allowed_edges is None:
        allowed_edges = build_allowed_edges(selectivity_map, list(table_rows.keys()))

    c = CPU_TUPLE_COST

    def rec(node):
        if isinstance(node, str):
            rows = table_rows.get(node, 1)
            scan_cost = rows * 1.0
            if rows > 1000000:
                scan_cost *= 1.2
            return rows, scan_cost

        _, left, right = node
        left_rows, left_cost = rec(left)
        right_rows, right_cost = rec(right)

        left_tabs = leaves_inorder(left)
        right_tabs = leaves_inorder(right)
        total_selectivity, has_edge = _crossing_selectivity(
            left_tabs, right_tabs, selectivity_map, allowed_edges)

        if not has_edge:
            penalty_cost = left_rows * right_rows * disconnect_penalty
            return penalty_cost, penalty_cost

        build_rows = min(left_rows, right_rows)
        probe_rows = max(left_rows, right_rows)
        result_rows = left_rows * right_rows * total_selectivity

        build_cost = build_rows * c
        probe_cost = probe_rows * c
        output_cost = result_rows * c

        size_ratio = max(left_rows, right_rows) / max(min(left_rows, right_rows), 1)
        if size_ratio > 100:
            imbalance_penalty = (size_ratio / 100.0) * c * 0.3
        else:
            imbalance_penalty = (size_ratio - 1) * c * 0.1

        selectivity_factor = max(0.001, total_selectivity)
        selectivity_penalty = (1.0 / selectivity_factor - 1.0) * c * 0.15

        all_tables = left_tabs + right_tabs
        large_table_penalty = 0
        if 'lineitem' in all_tables:
            large_table_penalty += c * 0.2
        if 'orders' in all_tables:
            large_table_penalty += c * 0.1
        if 'partsupp' in all_tables:
            large_table_penalty += c * 0.05

        star_bonus = 0
        left_has_small = any(t in TPCH_SMALL_TABLES for t in left_tabs)
        right_has_small = any(t in TPCH_SMALL_TABLES for t in right_tabs)
        left_has_fact = any(t in TPCH_FACT_TABLES for t in left_tabs)
        right_has_fact = any(t in TPCH_FACT_TABLES for t in right_tabs)
        if (left_has_small and right_has_fact) or (right_has_small and left_has_fact):
            star_bonus = -c * 0.1

        depth_penalty = tree_depth(node) * c * 0.05
        intermediate_factor = (result_rows / 10000000.0) * c * 0.08

        join_cost = (build_cost + probe_cost + output_cost +
                     imbalance_penalty + selectivity_penalty +
                     large_table_penalty + star_bonus +
                     depth_penalty + intermediate_factor)

        return result_rows, left_cost + right_cost + join_cost

    result_rows, total_cost = rec(tree)
    return result_rows, float(total_cost)


COST_MODELS = {"job": job_cost, "tpch": tpch_cost}
