#!/usr/bin/env bash
# Print PostgreSQL's chosen plan for every JOB query.
#
# Usage: scripts/postgres_explain.sh <database> [query ...]
#   scripts/postgres_explain.sh imdb            # all queries
#   scripts/postgres_explain.sh imdb 1a 13a     # selected queries
#
# Requires psql and an IMDB database loaded as described in the JOB benchmark.
set -euo pipefail

db="${1:?usage: $0 <database> [query ...]}"
shift
dir="$(cd "$(dirname "$0")/.." && pwd)/data/job/queries"

if [ "$#" -eq 0 ]; then
  set -- $(ls "$dir" | sed 's/\.sql$//' | sort -n)
fi

for q in "$@"; do
  echo "========== $q =========="
  psql -d "$db" -X -q -c "EXPLAIN (VERBOSE) $(cat "$dir/$q.sql")"
done
