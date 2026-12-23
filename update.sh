#!/usr/bin/env bash
# Fetch every new Lotofacil contest into data/raw/ as JSON.
# Does not touch the database: run rebuild.sh afterwards.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

uv sync --quiet --inexact
uv run lotofacil update --skip-load
