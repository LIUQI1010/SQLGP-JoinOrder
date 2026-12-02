"""Join-tree representation helpers.

A join tree is handled in two equivalent forms:

* a nested tuple ``("JOIN", left, right)`` whose leaves are table names
  (used for cost evaluation and structural operations), and
* a DEAP ``PrimitiveTree`` built from the expression string
  ``join_tables(left, right)`` (used by the evolutionary loop).
"""

from deap import gp


def join_tables(a, b):
    return ("JOIN", a, b)


def create_pset(table_list):
    """Primitive set: one binary join function, one terminal per table."""
    pset = gp.PrimitiveSet("MAIN", 0)
    pset.addPrimitive(join_tables, 2, name="join_tables")
    for table in table_list:
        pset.addTerminal(table, name=str(table))
    return pset


def parse_gp_str(expr_str):
    """Parse ``join_tables(a, join_tables(b, c))`` into a nested tuple."""
    expr_str = expr_str.strip()
    if not expr_str.startswith("join_tables"):
        return expr_str
    inside = expr_str[len("join_tables("):-1]
    depth = 0
    split_index = None
    for i, ch in enumerate(inside):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            split_index = i
            break
    left_str = inside[:split_index].strip()
    right_str = inside[split_index + 1:].strip()
    return ("JOIN", parse_gp_str(left_str), parse_gp_str(right_str))


def tuple_to_expr_str(t):
    """Inverse of :func:`parse_gp_str`."""
    if isinstance(t, str):
        return t
    _, l, r = t
    return f"join_tables({tuple_to_expr_str(l)}, {tuple_to_expr_str(r)})"


def to_tuple(individual):
    return parse_gp_str(str(individual))


def leaves_inorder(t):
    if isinstance(t, str):
        return [t]
    return leaves_inorder(t[1]) + leaves_inorder(t[2])


def leaves_set(t):
    if isinstance(t, str):
        return {t}
    _, l, r = t
    return leaves_set(l) | leaves_set(r)


def get_all_tables(subtree):
    if isinstance(subtree, str):
        return [subtree]
    if isinstance(subtree, tuple) and subtree[0] == "JOIN":
        return get_all_tables(subtree[1]) + get_all_tables(subtree[2])
    return []


def fill_leaves_with_order(shape_tuple, order_iter):
    """Keep the tree shape, relabel the leaves (left to right) from ``order_iter``."""
    if isinstance(shape_tuple, str):
        return next(order_iter)
    _, l, r = shape_tuple
    return ("JOIN",
            fill_leaves_with_order(l, order_iter),
            fill_leaves_with_order(r, order_iter))


def tree_depth(t):
    if isinstance(t, str):
        return 0
    return 1 + max(tree_depth(t[1]), tree_depth(t[2]))


def format_tree(t):
    """Human-readable form, e.g. ``((a ⋈ b) ⋈ c)``."""
    if isinstance(t, str):
        return t
    _, l, r = t
    return f"({format_tree(l)} ⋈ {format_tree(r)})"
