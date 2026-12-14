#!/usr/bin/env bash
# Bring up the PostgreSQL container (if needed), then load every JSON file
# in data/raw/ into transient.raw. Run update.sh first to fetch new contests.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

# The Docker image (Dockerfile) builds its database with this same script, against a server it
# started itself and with its environment already installed.
if [ -z "${LOTOFACIL_IMAGE_BUILD:-}" ]; then
    docker compose up -d --wait db
    uv sync --quiet --inexact
fi
uv run lotofacil init-db
uv run lotofacil load
