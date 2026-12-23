# The MCP server with the data inside: data/lotofacil.duckdb (gold and silver) as committed, not
# built here. Nothing to set up after a pull:
#
#   docker run -i --rm ghcr.io/nielsencampos/lotofacil mcp
#
# CI's dbt job checks that the file matches what data/raw/ gives, so building the image only
# installs Python packages. Every version is pinned (no latest): the images below, and the
# packages by uv.lock, with their hashes. Only wheels are installed (--only-binary): a package with
# none for this Python stops the build, instead of being compiled here or left without its C code.
FROM python:3.15.3-slim-trixie AS base

FROM base AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /usr/local/bin/uv
WORKDIR /opt/lotofacil
COPY pyproject.toml uv.lock ./
# The server alone: without dbt, which builds the database, and matplotlib, which draws the report.
RUN uv export --quiet --frozen --no-dev --extra mcp --no-emit-project \
        --prune dbt-core --prune dbt-duckdb --prune matplotlib --output-file /tmp/requirements.txt \
    && uv venv --quiet \
    && uv pip install --no-cache --only-binary :all: --require-hashes --compile-bytecode \
        -r /tmp/requirements.txt
# What .dockerignore lets through: the code, the yml files with the descriptions, the database.
COPY . .
RUN python -m compileall -q src

FROM base
LABEL org.opencontainers.image.source="https://github.com/nielsencampos/lotofacil" \
      org.opencontainers.image.description="Lotofácil data (DuckDB, dbt silver/gold) with its read-only MCP server" \
      org.opencontainers.image.licenses="MIT"
COPY --from=build /opt/lotofacil /opt/lotofacil
WORKDIR /opt/lotofacil
ENV PATH=/opt/lotofacil/.venv/bin:$PATH \
    PYTHONPATH=/opt/lotofacil/src
# root owns the files, so the server cannot change its own code or data.
USER nobody
ENTRYPOINT ["python", "-m", "lotofacil.cli"]
CMD ["mcp"]
