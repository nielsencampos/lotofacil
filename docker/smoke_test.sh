#!/usr/bin/env bash
# Smoke test of the Docker image (Dockerfile), run as an MCP host runs it: `docker run -i --rm
# IMAGE mcp`, speaking MCP over its stdin and stdout. Passes when the server lists its tools and
# answers from the database built into the image, query_sql included. CI runs it on every pull
# request.
#
#   docker/smoke_test.sh lotofacil:test
set -euo pipefail

image="${1:?usage: docker/smoke_test.sh IMAGE}"
out=""
fail() {
    echo "smoke test failed: $1" >&2
    printf '%s\n' "$out" >&2
    exit 1
}

coproc MCP { timeout 120 docker run -i --rm "$image" mcp; }
send() { printf '%s\n' "$1" >&"${MCP[1]}"; }
# Reads stdout until the answer with this id; every line must be an MCP message, since anything
# else on stdout would break a host.
answer() {
    local line
    while IFS= read -r line <&"${MCP[0]}"; do
        out+="$line"$'\n'
        [[ "$line" == '{"jsonrpc":"2.0"'* ]] || fail "stdout has a line that is not MCP"
        if [[ "$line" == *"\"id\":$1,"* ]]; then
            printf '%s' "$line"
            return
        fi
    done
    fail "no answer to request $1"
}

send '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"smoke-test","version":"1"}}}'
answer 1 > /dev/null
send '{"jsonrpc":"2.0","method":"notifications/initialized"}'
send '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
[[ "$(answer 2)" == *'"report_tests"'* ]] || fail "no tool list"
send '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_contest","arguments":{"contest_nbr":1}}}'
[[ "$(answer 3)" == *'2003-09-29'* ]] || fail "contest 1 is not in the database"
send '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"query_sql","arguments":{"query":"select draw_dt from gold.cube_contest where contest_nbr = 2"}}}'
[[ "$(answer 4)" == *'2003-10-06'* ]] || fail "query_sql does not answer"

# Closing stdin ends the server, and the container with it.
exec {MCP[1]}>&-
wait "$MCP_PID"
echo "smoke test passed: $image"
