#!/usr/bin/env bash
# Entry point of the Docker image (Dockerfile).
#
#   mcp [args]   start PostgreSQL inside the container, listening on localhost only, then run the
#                MCP server over stdio (`docker run -i`: without -i there is no stdin to read).
#   anything else   the PostgreSQL image's own entry point (by default, the server itself).
set -euo pipefail

if [ "${1:-}" = "mcp" ]; then
    shift
    # stdout carries the MCP messages: PostgreSQL's go to a log file and stderr.
    pg_ctl -w -s -l /tmp/postgresql.log -o "-c listen_addresses=localhost" start >&2
    exec /opt/lotofacil/.venv/bin/lotofacil mcp "$@"
fi

exec docker-entrypoint.sh "$@"
