"""Evolutionary loop shared by SQLGP and the baseline GP.

The two variants differ only in their crossover and mutation operators
(see :mod:`sqlgp.operators`). Everything else — initialisation, repair,
fitness, selection, elitism and the cross-product penalty schedule — is
identical, so differences in the results come from the operators.
"""

import hashlib
import random
from copy import deepcopy
from dataclasses import dataclass

from deap import algorithms, base, creator, gp, tools

from . import operators as ops
from .cost import job_cost
from .graph import build_allowed_edges, build_greedy_connected_order
from .tree import create_pset, fill_leaves_with_order, get_all_tables, to_tuple, tuple_to_expr_str

if not hasattr(creator, "FitnessMin"):
    creator.create("FitnessMin", base.Fitness, weights=(-1.0,))
if not hasattr(creator, "Individual"):
    creator.create("Individual", gp.PrimitiveTree, fitness=creator.FitnessMin)

INVALID_FITNESS = 1e300
VARIANTS = ("sqlgp", "baseline")


@dataclass
class GPConfig:
    pop_size: int = 50
    generations: int = 50
    elite: int = 2
    cxpb: float = 0.3
    mutpb: float = 0.6
    tournament: int = 2
    penalty_start: float = 1e5      # cross-product penalty, annealed linearly ...
    penalty_end: float = 1e6        # ... up to this value
    anneal_until_gen: int = 40      # ... over the first N generations


@dataclass
class GPResult:
    best_cost: float
    best_tree: tuple
    log: list            # one row per generation: (generation, best_cost, tree_expr, tables)


def _init_seed(label, query_name, master_seed, idx):
    """Stable per-individual seed (independent of PYTHONHASHSEED)."""
    h = hashlib.md5(f"{label}|{query_name}|{master_seed}|{idx}".encode("utf-8")).digest()
    return int.from_bytes(h[:4], "big")


def optimize(tables, selectivity_map, table_rows, *, variant="sqlgp", cost_fn=job_cost,
             seed=None, query_name="query", config=None):
    """Run one GP optimisation of the join order of ``tables``.

    ``query_name`` and ``seed`` together determine the initial population, so
    the same pair always gives the same run.
    """
    if variant not in VARIANTS:
        raise ValueError(f"variant must be one of {VARIANTS}")
    cfg = config or GPConfig()

    if seed is not None:
        random.seed(seed)

    table_list = list(dict.fromkeys(tables))
    if len(table_list) < 2:
        raise ValueError("a join query needs at least two tables")

    base_rows = dict(table_rows)
    allowed_edges = build_allowed_edges(selectivity_map, table_list)
    pset = create_pset(table_list)

    toolbox = base.Toolbox()
    toolbox.register("clone", deepcopy)

    counter = {"i": 0}

    def make_tree():
        i = counter["i"]
        counter["i"] += 1
        rng = random.Random(_init_seed("INIT", query_name, int(seed if seed is not None else 0), i))
        return ops.generate_connected_tree(pset, table_list, allowed_edges, rng)

    toolbox.register("expr", make_tree)
    toolbox.register("individual", tools.initIterate, creator.Individual, toolbox.expr)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)

    state = {"penalty": cfg.penalty_start}

    def valid_leafset(tree):
        used = get_all_tables(tree)
        return len(used) == len(table_list) and set(used) == set(table_list)

    def repair_leafset(tree):
        """Relabel leaves so that every table appears exactly once; None if impossible."""
        try:
            for order in (build_greedy_connected_order(table_list, allowed_edges), table_list):
                fixed = fill_leaves_with_order(tree, iter(order))
                if valid_leafset(fixed):
                    return fixed
        except Exception:
            pass
        return None

    def as_valid_tuple(individual):
        tree = to_tuple(individual)
        if valid_leafset(tree):
            return tree
        fixed = repair_leafset(tree)
        return fixed if fixed is not None else tree

    def evaluate(individual):
        try:
            tree = to_tuple(individual)
            if not valid_leafset(tree):
                tree = repair_leafset(tree)
                if tree is None:
                    return (INVALID_FITNESS,)
            _, total = cost_fn(tree, selectivity_map, base_rows,
                               allowed_edges=allowed_edges, disconnect_penalty=state["penalty"])
            if total != total or total in (float("inf"), float("-inf")):
                return (INVALID_FITNESS,)
            return (float(total),)
        except Exception as e:
            print(f"[eval error] {query_name} seed={seed}: {e}")
            return (INVALID_FITNESS,)

    toolbox.register("evaluate", evaluate)
    toolbox.register("select", tools.selTournament, tournsize=cfg.tournament)
    if variant == "sqlgp":
        toolbox.register("mate", ops.crossover_matching_or_ox, pset=pset)
        toolbox.register("mutate", ops.mutate_subtree_reorder, pset=pset, table_list=table_list)
    else:
        toolbox.register("mate", ops.crossover_phi, pset=pset, allowed_edges=allowed_edges)
        toolbox.register("mutate", ops.mutate_rotation, pset=pset, table_list=table_list)

    def legalize(ind):
        """Repair an offspring: remove cross products if possible, then fix its leaf set."""
        try:
            ind = ops.repair_connected(ind, pset, table_list, allowed_edges)
        except Exception:
            ind = creator.Individual(gp.PrimitiveTree(ind))
        tree = to_tuple(ind)
        if valid_leafset(tree):
            return ind
        fixed = repair_leafset(tree)
        if fixed is not None:
            return creator.Individual(gp.PrimitiveTree.from_string(tuple_to_expr_str(fixed), pset))
        return creator.Individual(gp.PrimitiveTree(ind))

    def legalize_initial(ind):
        try:
            ind2 = ops.repair_connected(ind, pset, table_list, allowed_edges)
        except Exception:
            ind2 = creator.Individual(gp.PrimitiveTree(ind))
        if not valid_leafset(to_tuple(ind2)):
            return creator.Individual(gp.PrimitiveTree(ind))
        return ind2

    def fitness_key(x):
        return x.fitness.values[0] if x.fitness.valid else float("inf")

    def log_row(gen, pop):
        best = min(pop, key=fitness_key)
        cost = best.fitness.values[0] if best.fitness.valid else evaluate(best)[0]
        tree = as_valid_tuple(best)
        return (gen, cost, tuple_to_expr_str(tree), ",".join(get_all_tables(tree)))

    # generation 0
    pop = toolbox.population(n=cfg.pop_size)
    pop = [legalize_initial(ind) for ind in pop]
    for ind, fit in zip(pop, map(toolbox.evaluate, pop)):
        ind.fitness.values = fit
    hof = tools.HallOfFame(1)
    hof.update(pop)
    log = [log_row(0, pop)]

    def penalty_at(gen):
        if gen >= cfg.anneal_until_gen:
            return cfg.penalty_end
        return cfg.penalty_start + (cfg.penalty_end - cfg.penalty_start) * (gen / float(cfg.anneal_until_gen))

    for gen in range(1, cfg.generations + 1):
        state["penalty"] = penalty_at(gen)

        parents = toolbox.select(pop, k=len(pop))
        offspring = algorithms.varOr(parents, toolbox, lambda_=len(pop), cxpb=cfg.cxpb, mutpb=cfg.mutpb)
        offspring = [legalize(ind) for ind in offspring]
        for ind, fit in zip(offspring, map(toolbox.evaluate, offspring)):
            ind.fitness.values = fit
        pop = offspring

        if len(hof) > 0:
            inj = min(cfg.elite, len(hof), len(pop))
            pop[:inj] = [deepcopy(h) for h in hof[:inj]]
        hof.update(pop)
        log.append(log_row(gen, pop))

    best = hof[0]
    best_cost = best.fitness.values[0] if best.fitness.valid else evaluate(best)[0]
    return GPResult(best_cost=best_cost, best_tree=as_valid_tuple(best), log=log)
