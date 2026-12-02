"""Exhaustive dynamic-programming join ordering (Selinger style, bushy trees).

Used as the reference optimum for queries that are small enough to enumerate.
Splits without a join predicate between the two sides are skipped, so the
result contains no cross products whenever the query graph is connected.
"""

from itertools import combinations

from .cost import job_cost
from .graph import build_allowed_edges, has_edge_between


def dp_optimize(tables, selectivity_map, table_rows, cost_fn=job_cost, disconnect_penalty=1e6):
    """Return ``(best_tree, best_cost, estimated_rows)`` over all bushy join trees."""
    if not tables:
        raise ValueError("tables must not be empty")

    tables = tuple(sorted(tables))
    n = len(tables)
    allowed_edges = build_allowed_edges(selectivity_map, list(table_rows.keys()))

    def cost(tree):
        return cost_fn(tree, selectivity_map, table_rows, allowed_edges, disconnect_penalty)

    dp = {}
    for t in tables:
        dp[frozenset([t])] = {'tree': t, 'cost': cost(t)[1], 'rows': table_rows.get(t, 1)}

    for size in range(2, n + 1):
        for subset in combinations(tables, size):
            subset_key = frozenset(subset)
            best = None
            for left_size in range(1, size):
                for left_tuple in combinations(subset, left_size):
                    left_key = frozenset(left_tuple)
                    right_key = subset_key - left_key
                    if not right_key or not has_edge_between(left_key, right_key, allowed_edges):
                        continue
                    left, right = dp.get(left_key), dp.get(right_key)
                    if left is None or right is None:
                        continue
                    candidate = ('JOIN', left['tree'], right['tree'])
                    rows, total = cost(candidate)
                    if best is None or total < best['cost']:
                        best = {'tree': candidate, 'cost': float(total), 'rows': float(rows)}

            if best is None:
                # no connected split exists for this subset: fall back to a cross product
                left_key = frozenset([subset[0]])
                candidate = ('JOIN', dp[left_key]['tree'], dp[subset_key - left_key]['tree'])
                rows, total = cost(candidate)
                best = {'tree': candidate, 'cost': float(total), 'rows': float(rows)}

            dp[subset_key] = best

    best = dp[frozenset(tables)]
    return best['tree'], best['cost'], best['rows']
