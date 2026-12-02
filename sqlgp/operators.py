"""Initialisation, variation and repair operators.

Two operator sets are provided:

* **SQLGP** (proposed method):
  - crossover: swap two subtrees that cover the same set of tables; if the
    parents share no such subtree, fall back to an order crossover (OX) on
    the leaf sequence that keeps each parent's tree shape;
  - mutation: pick an internal node and rebuild a random binary tree over
    the tables of its subtree.
* **Baseline** (early GP optimizer, Stillger & Spiliopoulou 1996):
  - crossover: the φ-crossover, which re-inserts a subtree of one parent
    into the other and rebuilds the remaining joins;
  - mutation: rotate a random internal node with its parent.
"""

import random

from deap import creator, gp

from .graph import build_greedy_connected_order, count_disconnected_joins
from .tree import (fill_leaves_with_order, get_all_tables, leaves_inorder, leaves_set,
                   parse_gp_str, to_tuple, tuple_to_expr_str)


def _individual(tree_tuple, pset):
    return creator.Individual(gp.PrimitiveTree.from_string(tuple_to_expr_str(tree_tuple), pset))


def _copy(individual):
    return creator.Individual(gp.PrimitiveTree(individual))


# ---------------------------------------------------------------------------
# Initialisation and repair
# ---------------------------------------------------------------------------

def random_tree_shape(table_list, rng):
    """Random binary tree using every table exactly once."""
    shuffled = rng.sample(table_list, len(table_list))

    def build(tables):
        if len(tables) == 1:
            return tables[0]
        split = rng.randint(1, len(tables) - 1)
        return ("JOIN", build(tables[:split]), build(tables[split:]))

    return build(shuffled)


def generate_connected_tree(pset, table_list, allowed_edges, rng):
    """Random tree shape whose leaves follow a connected (greedy) table order."""
    shape = random_tree_shape(table_list, rng)
    base = gp.PrimitiveTree.from_string(tuple_to_expr_str(shape), pset)
    shape = parse_gp_str(str(base))
    if len(leaves_inorder(shape)) != len(table_list):
        return base
    order = build_greedy_connected_order(table_list, allowed_edges)
    return gp.PrimitiveTree.from_string(
        tuple_to_expr_str(fill_leaves_with_order(shape, iter(order))), pset)


def repair_connected(individual, pset, table_list, allowed_edges):
    """If the tree contains a cross product, relabel its leaves with the greedy connected order."""
    shape = to_tuple(individual)
    if isinstance(shape, str):
        return _copy(individual)
    if len(leaves_inorder(shape)) != len(table_list):
        return _copy(individual)
    if count_disconnected_joins(shape, allowed_edges) == 0:
        return _copy(individual)
    order = build_greedy_connected_order(table_list, allowed_edges)
    return _individual(fill_leaves_with_order(shape, iter(order)), pset)


# ---------------------------------------------------------------------------
# SQLGP operators
# ---------------------------------------------------------------------------

def mutate_subtree_reorder(individual, pset, table_list, max_tries=10):
    """Rebuild a random internal subtree with a new shape over the same tables."""
    ind = gp.PrimitiveTree(individual)
    internal_idxs = [i for i, node in enumerate(ind) if getattr(node, "arity", 0) > 0]
    if not internal_idxs:
        return creator.Individual(ind),
    idx = random.choice(internal_idxs)
    sl = ind.searchSubtree(idx)
    sub_terms = [node.name for node in ind[sl] if getattr(node, "arity", 0) == 0]
    sub_terms = list(dict.fromkeys(sub_terms))
    if len(sub_terms) <= 1:
        return creator.Individual(ind),

    def build_expr(names):
        if len(names) == 1:
            return names[0]
        split = random.randint(1, len(names) - 1)
        return f"join_tables({build_expr(names[:split])}, {build_expr(names[split:])})"

    for _ in range(max_tries):
        new_order = random.sample(sub_terms, len(sub_terms))
        if new_order == sub_terms:
            new_order = sub_terms[1:] + sub_terms[:1]
        new_sub = gp.PrimitiveTree.from_string(build_expr(new_order), pset)
        test_ind = gp.PrimitiveTree(ind)
        test_ind[sl] = new_sub
        if str(test_ind) != str(ind):
            ind = test_ind
            break
    return creator.Individual(ind),


def _subtrees_with_paths(t):
    """All (path, subtree, leaf-set) triples of a tuple tree, in post-order."""
    out = []

    def rec(node, path):
        if isinstance(node, str):
            out.append((path, node, frozenset([node])))
            return frozenset([node])
        _, l, r = node
        s = rec(l, path + ('L',)) | rec(r, path + ('R',))
        out.append((path, node, s))
        return s

    rec(t, ())
    return out


def _replace_at_path(t, path, new_subtree):
    if not path:
        return new_subtree
    _, l, r = t
    if path[0] == 'L':
        return ("JOIN", _replace_at_path(l, path[1:], new_subtree), r)
    return ("JOIN", l, _replace_at_path(r, path[1:], new_subtree))


def _swap_matching_subtrees(ind1, ind2, pset, forbid_full=True, prefer_largest=True,
                            min_leaf_count=2):
    t1, t2 = to_tuple(ind1), to_tuple(ind2)
    leaves1 = frozenset(leaves_inorder(t1))
    if leaves1 != frozenset(leaves_inorder(t2)):
        return None

    m1, m2 = {}, {}
    for path, subtree, s in _subtrees_with_paths(t1):
        m1.setdefault(s, []).append((path, subtree))
    for path, subtree, s in _subtrees_with_paths(t2):
        m2.setdefault(s, []).append((path, subtree))

    candidates = set(m1) & set(m2)
    if forbid_full:
        candidates.discard(leaves1)
    if min_leaf_count is not None and min_leaf_count > 1:
        candidates = {s for s in candidates if len(s) >= min_leaf_count}
    if not candidates:
        return None

    key = max(candidates, key=len) if prefer_largest else random.choice(list(candidates))
    path1, sub1 = random.choice(m1[key])
    path2, sub2 = random.choice(m2[key])
    return (_individual(_replace_at_path(t1, path1, sub2), pset),
            _individual(_replace_at_path(t2, path2, sub1), pset))


def _internal_subtrees(t):
    out = []

    def rec(node):
        if isinstance(node, str):
            return
        out.append(node)
        rec(node[1])
        rec(node[2])

    rec(t)
    return out


def _random_subtree_span(t, forbid_full=True):
    """Leaf-index span [a, b) covered by a random internal subtree."""
    full_leaves = leaves_inorder(t)
    total = len(full_leaves)
    candidates = [sub for sub in _internal_subtrees(t)
                  if not forbid_full or len(leaves_inorder(sub)) < total]
    if not candidates:
        a = random.randrange(total)
        return (a, a + 1)
    sub_leaves = leaves_inorder(random.choice(candidates))
    a = full_leaves.index(sub_leaves[0])
    return (a, a + len(sub_leaves))


def _order_crossover(order1, order2, span):
    size = len(order1)
    a, b = span
    hole = set(order1[a:b])
    res = [None] * size
    res[a:b] = order1[a:b]
    idx = b
    for e in order2:
        if e not in hole:
            if idx >= size:
                idx = 0
            res[idx] = e
            idx += 1
    return res


def _shape_preserving_ox(ind1, ind2, pset, forbid_full_subtree=True):
    shape1, shape2 = to_tuple(ind1), to_tuple(ind2)
    order1, order2 = leaves_inorder(shape1), leaves_inorder(shape2)
    span1 = _random_subtree_span(shape1, forbid_full=forbid_full_subtree)
    span2 = _random_subtree_span(shape2, forbid_full=forbid_full_subtree)
    child1 = fill_leaves_with_order(shape1, iter(_order_crossover(order1, order2, span1)))
    child2 = fill_leaves_with_order(shape2, iter(_order_crossover(order2, order1, span2)))
    return _individual(child1, pset), _individual(child2, pset)


def crossover_matching_or_ox(ind1, ind2, pset, forbid_full=True, prefer_largest=True,
                             min_leaf_count=3, forbid_full_subtree=True):
    """SQLGP crossover: matching-subtree swap, with shape-preserving OX as fallback."""
    try:
        res = _swap_matching_subtrees(ind1, ind2, pset, forbid_full=forbid_full,
                                      prefer_largest=prefer_largest,
                                      min_leaf_count=min_leaf_count)
        if res is not None:
            return res
    except Exception:
        pass
    return _shape_preserving_ox(ind1, ind2, pset, forbid_full_subtree=forbid_full_subtree)


# ---------------------------------------------------------------------------
# Baseline operators (early GP optimizer)
# ---------------------------------------------------------------------------

def _get_at_path(t, path):
    if not path:
        return t
    _, l, r = t
    return _get_at_path(l if path[0] == 'L' else r, path[1:])


def _internal_paths(t, path=()):
    if isinstance(t, str):
        return []
    _, l, r = t
    return [path] + _internal_paths(l, path + ('L',)) + _internal_paths(r, path + ('R',))


def _rotate_with_parent(t, target_path):
    if not target_path:
        return None
    parent_path = target_path[:-1]
    is_left = target_path[-1] == 'L'
    parent = _get_at_path(t, parent_path)
    if isinstance(parent, str):
        return None
    _, A, B = parent
    target = A if is_left else B
    if isinstance(target, str):
        return None
    _, x, y = target
    if is_left:
        new_parent = ("JOIN", x, ("JOIN", y, B))   # right rotation
    else:
        new_parent = ("JOIN", ("JOIN", A, x), y)   # left rotation
    return _replace_at_path(t, parent_path, new_parent)


def mutate_rotation(individual, pset, table_list, max_tries=10):
    """Baseline mutation: rotate a random non-root internal node with its parent."""
    t = to_tuple(individual)
    paths = [p for p in _internal_paths(t) if len(p) > 0]
    if not paths:
        return _copy(individual),
    for _ in range(max_tries):
        new_t = _rotate_with_parent(t, random.choice(paths))
        if new_t is not None and tuple_to_expr_str(new_t) != tuple_to_expr_str(t):
            return _individual(new_t, pset),
    return _copy(individual),


def _postorder_join_descriptors(t):
    """(left leaf-set, right leaf-set) of every join node, in post-order."""
    out = []

    def rec(n):
        if isinstance(n, str):
            return
        _, l, r = n
        rec(l)
        rec(r)
        out.append((frozenset(leaves_set(l)), frozenset(leaves_set(r))))

    rec(t)
    return out


def _phi_rebuild(nodelist, trees):
    """φ operator: combine the trees in ``trees`` following the join descriptors."""
    pool = {}

    def push(tree):
        pool.setdefault(frozenset(leaves_set(tree)), []).append(tree)

    def pop_exact(key):
        lst = pool.get(key, [])
        return lst.pop() if lst else None

    for t in trees:
        push(t)
    for (lset, rset) in nodelist:
        A = pop_exact(lset)
        B = pop_exact(rset)
        if A is None or B is None:
            return None
        push(("JOIN", A, B))

    leftover = None
    for lst in pool.values():
        for el in lst:
            if leftover is not None:
                return None
            leftover = el
    return leftover


def _random_proper_subtree(t):
    subs = []

    def rec(n, is_root):
        if isinstance(n, str):
            return
        _, l, r = n
        if not is_root:
            subs.append(n)
        rec(l, False)
        rec(r, False)

    rec(t, True)
    return random.choice(subs) if subs else None


def crossover_phi(ind1, ind2, pset, allowed_edges, max_tries=40, min_leaf_count=2):
    """Baseline φ-crossover; only accepts offspring without cross products.

    NG1 = φ(postorder(T1) − postorder(S2), {S2} ∪ (leaves(T1) − leaves(S2))), and
    symmetrically for NG2. Returns copies of the parents if no valid pair is found.
    """
    T1, T2 = to_tuple(ind1), to_tuple(ind2)
    if frozenset(leaves_inorder(T1)) != frozenset(leaves_inorder(T2)):
        return _copy(ind1), _copy(ind2)
    all_leaves = set(leaves_inorder(T1))

    def valid_leafset(tree):
        used = get_all_tables(tree)
        return len(used) == len(set(used)) and set(used) == all_leaves

    for _ in range(max_tries):
        S1 = _random_proper_subtree(T1)
        S2 = _random_proper_subtree(T2)
        if S1 is None or S2 is None:
            continue
        if min_leaf_count is not None and (len(leaves_set(S1)) < min_leaf_count
                                           or len(leaves_set(S2)) < min_leaf_count):
            continue

        desc_S2 = set(_postorder_join_descriptors(S2))
        nodelist1 = [d for d in _postorder_join_descriptors(T1) if d not in desc_S2]
        trees1 = [S2] + [t for t in leaves_set(T1) - leaves_set(S2)]

        desc_S1 = set(_postorder_join_descriptors(S1))
        nodelist2 = [d for d in _postorder_join_descriptors(T2) if d not in desc_S1]
        trees2 = [S1] + [t for t in leaves_set(T2) - leaves_set(S1)]

        NG1 = _phi_rebuild(nodelist1, trees1)
        NG2 = _phi_rebuild(nodelist2, trees2)
        if NG1 is None or NG2 is None:
            continue
        if not (valid_leafset(NG1) and valid_leafset(NG2)):
            continue
        if count_disconnected_joins(NG1, allowed_edges) != 0:
            continue
        if count_disconnected_joins(NG2, allowed_edges) != 0:
            continue
        return _individual(NG1, pset), _individual(NG2, pset)

    return _copy(ind1), _copy(ind2)
