"""Loading of table statistics, join selectivities and queries."""

import csv
import json
import re

_TABLE_PATTERN = re.compile(
    r'(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+AS\s+[a-zA-Z_][a-zA-Z0-9_]*', re.IGNORECASE)


def load_statistics(csv_path):
    """Read a selectivity file.

    Required columns: ``s_table, t_table, left_rows, right_rows, selectivity``.
    Returns ``(selectivity_map, table_rows)`` where ``selectivity_map`` is keyed
    by ``frozenset({table1, table2})``.
    """
    selectivity_map, table_rows = {}, {}
    with open(csv_path, newline="") as f:
        for row in csv.DictReader(f):
            t1, t2 = row['s_table'].strip(), row['t_table'].strip()
            selectivity_map[frozenset([t1, t2])] = float(row['selectivity'])
            table_rows[t1] = int(row['left_rows'])
            table_rows[t2] = int(row['right_rows'])
    return selectivity_map, table_rows


def tables_in_sql(sql_path):
    """Distinct base tables of a query written as ``FROM t AS x JOIN u AS y ...``, sorted."""
    with open(sql_path) as f:
        return sorted(set(_TABLE_PATTERN.findall(f.read())))


def load_query_list(json_path):
    """Read ``{query_name: [table, ...]}`` (table order is kept)."""
    with open(json_path) as f:
        return json.load(f)


def restrict_to_tables(selectivity_map, table_rows, tables):
    """Keep only the statistics that involve ``tables``."""
    target = set(tables)
    sel = {k: v for k, v in selectivity_map.items() if k.issubset(target)}
    rows = {t: table_rows[t] for t in target if t in table_rows}
    return sel, rows
