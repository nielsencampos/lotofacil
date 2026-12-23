#!/usr/bin/env bash
# Smoke test of the Docker image (Dockerfile), run as an MCP host runs it: `docker run -i --rm
# IMAGE mcp`, speaking MCP over its stdin and stdout. Passes when the server lists its tools and
# answers from the database inside the image, and when query_sql stops a query that takes too long
# and goes on answering. CI runs it on every pull request.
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

[[ "$(docker run --rm --entrypoint id "$image" -u)" != 0 ]] || fail "the image runs as root"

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

# One call that DuckDB's own timeout does not interrupt: the server has to kill its process.
send '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"query_sql","arguments":{"query":"select sleep_ms(20000)"}}}'
[[ "$(answer 5)" == *'took longer than'* ]] || fail "query_sql let a query run past its time"
# And one that DuckDB's memory limit does not stop: the operating system has to.
send '{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"query_sql","arguments":{"query":"select length(repeat(\u0027x\u0027, 3000000000))"}}}'
[[ "$(answer 6)" == *'more memory than'* ]] || fail "query_sql let a query take too much memory"
send '{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"query_sql","arguments":{"query":"select 6 * 7"}}}'
[[ "$(answer 7)" == *'42'* ]] || fail "query_sql does not answer after refusing a query"

# The report's code, imported only when asked for, has to work without matplotlib.
send '{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"report_tests","arguments":{}}}'
[[ "$(answer 8)" == *'adjusted_p_value'* ]] || fail "report_tests does not answer"

# Closing stdin ends the server, and the container with it.
exec {MCP[1]}>&-
wait "$MCP_PID"
echo "smoke test passed: $image"
