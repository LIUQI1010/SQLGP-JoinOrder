"""Query-graph utilities: join edges, connectivity checks and greedy ordering."""

from .tree import leaves_inorder


def build_allowed_edges(selectivity_map, table_list):
    """Join edges (frozenset pairs) whose both endpoints are in ``table_list``."""
    tables = set(table_list)
    return {pair for pair in selectivity_map.keys() if all(t in tables for t in pair)}


def has_edge_between(left_tabs, right_tabs, allowed_edges):
    for l in left_tabs:
        for r in right_tabs:
            if frozenset([l, r]) in allowed_edges:
                return True
    return False


def count_disconnected_joins(tree, allowed_edges):
    """Number of join nodes whose two inputs share no join predicate (cross products)."""
    if isinstance(tree, str):
        return 0
    _, L, R = tree
    bad = 0 if has_edge_between(leaves_inorder(L), leaves_inorder(R), allowed_edges) else 1
    return bad + count_disconnected_joins(L, allowed_edges) + count_disconnected_joins(R, allowed_edges)


def build_greedy_connected_order(table_list, allowed_edges, start=None):
    """Deterministic connected ordering of the tables.

    Starts from the table with the highest degree, then repeatedly appends the
    remaining table with the most join edges to the tables already chosen.
    Ties are broken by the order of ``table_list``.
    """
    tabs = list(dict.fromkeys(table_list))
    if not tabs:
        return []

    deg = {t: 0 for t in tabs}
    for a in tabs:
        for b in tabs:
            if a != b and frozenset([a, b]) in allowed_edges:
                deg[a] += 1

    if start in deg:
        cur = start
    else:
        max_deg = max(deg.values()) if deg else 0
        cur = next((t for t in tabs if deg[t] == max_deg), tabs[0])

    used = [cur]
    remain = [t for t in tabs if t != cur]

    while remain:
        candidates = [t for t in remain
                      if any(frozenset([t, u]) in allowed_edges for u in used)]
        if candidates:
            best_score = -1
            best_idx = 0
            for i, t in enumerate(candidates):
                score = sum(1 for u in used if frozenset([t, u]) in allowed_edges)
                if score > best_score:
                    best_score = score
                    best_idx = i
            next_t = candidates[best_idx]
        else:
            next_t = remain[0]

        used.append(next_t)
        remain = [t for t in remain if t != next_t]

    return used
