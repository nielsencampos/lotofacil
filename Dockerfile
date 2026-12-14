# The whole project in one image: PostgreSQL 19 with the database already built from data/raw/
# (every dbt layer, the read-only role) and the MCP server. Nothing to set up after a pull:
#
#   docker run -i --rm ghcr.io/nielsencampos/lotofacil mcp         # MCP server over stdio
#   docker run --rm -p 127.0.0.1:5432:5432 ghcr.io/nielsencampos/lotofacil   # PostgreSQL only
#
# The database is built while the image is built: rebuild.sh runs against a PostgreSQL started
# inside this build step (all its dbt tests included), so the image holds the data as of its last
# contest. The Debian base
# (not Alpine, as in docker-compose.yml) is for Python's wheels; PostgreSQL is the same 19.
# Every version is pinned (no latest): PostgreSQL 19.0 on Debian trixie, uv 0.13.15.
FROM postgres:19.0-trixie

LABEL org.opencontainers.image.source="https://github.com/nielsencampos/lotofacil" \
      org.opencontainers.image.description="Lotofácil data (PostgreSQL, dbt bronze/silver/gold) with its read-only MCP server" \
      org.opencontainers.image.licenses="MIT"

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /usr/local/bin/uv
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# The base image declares /var/lib/postgresql a volume, and what a build step writes to a
# volume is thrown away: the built database lives elsewhere.
ENV PGDATA=/opt/lotofacil/pgdata \
    UV_PYTHON=/usr/bin/python3 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/lotofacil/.venv \
    UV_FROZEN=1 \
    UV_NO_SYNC=1 \
    UV_NO_CACHE=1 \
    LOTOFACIL_IMAGE_BUILD=1 \
    POSTGRES_HOST=localhost \
    POSTGRES_PORT=5432 \
    POSTGRES_DB=lotofacil \
    POSTGRES_USER=lotofacil \
    POSTGRES_PASSWORD=lotofacil \
    MCP_POSTGRES_PASSWORD=lotofacil_reader \
    MCP_LANGUAGE=en \
    LOTOFACIL_DATA_DIR=data/raw \
    DBT_PROFILES_DIR=dbt

WORKDIR /opt/lotofacil
RUN chown postgres:postgres /opt/lotofacil
USER postgres

# Runtime dependencies and the mcp extra only (no dev or notebook groups), cached apart from
# the code and the data.
COPY --chown=postgres:postgres pyproject.toml uv.lock README.md ./
RUN uv sync --no-dev --extra mcp --no-install-project
COPY --chown=postgres:postgres . .
RUN uv sync --no-dev --extra mcp

# Build the database: the same rebuild.sh as on a workstation, against a server that lives only
# for this step. Remote connections need the password (scram-sha-256); the passwords are the
# public defaults of .env.example, so only publish the port on 127.0.0.1.
RUN initdb --username="$POSTGRES_USER" --pwfile=<(printf '%s\n' "$POSTGRES_PASSWORD") \
        --auth-local=trust --auth-host=scram-sha-256 >/dev/null \
    && echo "host all all all scram-sha-256" >> "$PGDATA/pg_hba.conf" \
    && pg_ctl -w -s -l /tmp/build.log -o "-c listen_addresses=localhost" start \
    && createdb --username="$POSTGRES_USER" "$POSTGRES_DB" \
    && ./rebuild.sh \
    && pg_ctl -w -s stop \
    && rm -rf dbt/target dbt/logs /tmp/build.log

ENTRYPOINT ["docker/entrypoint.sh"]
CMD ["postgres"]
