#!/usr/bin/env bash
# Rebuild everything from data/raw/: loads every JSON file into a new work database, builds and
# tests every dbt layer (seeds, bronze, silver, gold) and, only if every test passes, publishes
# gold and silver to data/lotofacil.duckdb. Safe to run any time: data/raw/ is the source of truth
# and nothing is incremental.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

uv sync --quiet --inexact
rm -f dbt/target/build.duckdb
uv run lotofacil load
uv run dbt build --project-dir dbt --profiles-dir dbt
uv run lotofacil publish
