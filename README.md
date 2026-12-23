<p align="center">
  <img src="docs/assets/logo-wordmark.svg" alt="lotofacil logo: a 5x5 grid of 25 balls with 15 lit up, next to the name, the tagline Data pipeline and statistics, Lotofácil, and Python, dbt, DuckDB and MCP" width="480">
</p>

# lotofacil

**English** · [Português (Brasil)](README.pt-BR.md) · [Español (Latinoamérica)](README.es-419.md)

[![CI](https://github.com/nielsencampos/lotofacil/actions/workflows/ci.yml/badge.svg)](https://github.com/nielsencampos/lotofacil/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)
![dbt](https://img.shields.io/badge/dbt-1.12+-FF694B.svg?logo=dbt&logoColor=white)
![DuckDB 2.0+](https://img.shields.io/badge/DuckDB-2.0+-FFF000.svg?logo=duckdb&logoColor=black)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
![Claude](https://img.shields.io/badge/Claude-claude--code-D97757?logo=anthropic&logoColor=white)

Descriptive stats for Lotofácil, a Brazilian lottery: dbt medallion on DuckDB, trilingual report, read-only MCP.

> [!IMPORTANT]
> **A study project, not a way to win.** This is a data engineering and descriptive
> statistics project, for research and learning. It does not predict results and does
> not improve anyone's chances: every draw is independent of the ones before it.
>
> A simple bet picks 15 of the 25 numbers, and there are C(25,15) = 3,268,760 possible
> draws, so the chance of hitting all 15 is 1 in 3,268,760. The odds for each prize tier:
>
> | Hits | Chance per simple bet |
> |-----:|----------------------:|
> | 15   | 1 in 3,268,760        |
> | 14   | 1 in ~21,792          |
> | 13   | 1 in ~692             |
> | 12   | 1 in ~60              |
> | 11   | 1 in ~11.4            |
>
> Play responsibly: lotteries are for adults (18+), bet only what you can afford to
> lose, and look for help if it stops being fun.

It fetches draw results from the public Caixa API, stores the raw responses
as JSON, loads them into DuckDB, and models them with dbt: a typed
`bronze` layer, a `silver` star schema (dimensions and facts) and a `gold`
layer of five tables shaped for a reader (one wide cube per contest, contest
similarity, ball frequency, ball gap and ball quintets). See
[ROADMAP.md](ROADMAP.md) for what comes next.

## Statistics report

The [statistics report](https://nielsencampos.github.io/lotofacil/)
([em português](https://nielsencampos.github.io/lotofacil/pt-br/),
[en español](https://nielsencampos.github.io/lotofacil/es-419/)) is written for
readers who don't code. It checks whether the draws look fair (ball
frequency, odd and even, the sum of the balls, runs, with Holm's correction),
compares the odds with the winners reported per tier, shows how much of the
money collected goes back as prizes and what a bet returns, and compares
similar contests with what chance predicts.

It reads only the gold tables and needs no network:

```bash
uv run lotofacil report           # writes docs/report/index.html (English), pt-br/ and es-419/
uv run lotofacil report --check   # what CI runs: fails if the committed report is out of date
```

The report is committed, so every data update shows up in it, and a GitHub
Pages workflow (`.github/workflows/pages.yml`) publishes `docs/report/`. Its
texts are in `src/lotofacil/report/texts/` (one TOML file per language) and
its calculations, with tests in `tests/`, in `src/lotofacil/report/`.

## MCP server

`lotofacil mcp` lets an MCP host (Claude Desktop, Claude Code, an IDE) query the
gold and silver tables, read-only, over the
[Model Context Protocol](https://modelcontextprotocol.io). It talks over stdio,
so nothing listens on a port, and it needs only the `mcp` extra: the database
comes with the repository.

```bash
uv sync --extra mcp
```

Then register it with the host, giving the path to this folder. In Claude Code:

```bash
claude mcp add lotofacil -- uv run --directory /path/to/lotofacil --extra mcp lotofacil mcp
```

In Claude Desktop, the same command goes in `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "lotofacil": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/lotofacil", "--extra", "mcp", "lotofacil", "mcp"]
    }
  }
}
```

Without cloning the repository, the
[Docker image](#docker-image) runs the same server with the database inside.

What it offers:

- **Tools**: `describe_tables`, `read_table` (one table, with columns, filters
  and ordering, at most 500 rows), `get_contest`, `ball_stats`,
  `similar_contests`, `quintet_count`, `report_tests` (the report's fairness
  tests, with Holm-adjusted p-values) and `query_sql` (one `select` of the host's
  own over gold and silver, for what the others do not answer).
- **Prompts**, in the language of `MCP_LANGUAGE`, that a person picks in the
  host: `describe_contest`, `explain_report_section` (one section of the
  statistics report), `sales_vs_prize` (the money collected against the
  accumulated prize, the weekday and holidays) and `check_a_claim` (a claim about
  past draws, checked as a test stated up front and corrected for the number of
  comparisons). Each asks for description or validation, never a prediction.
- **Resources**: `lotofacil://rules` (the ground rules and the known data
  limits), `lotofacil://schema/gold` and `lotofacil://schema/silver` (every
  table and column, described).

It opens `data/lotofacil.duckdb`, which holds gold and silver and nothing else,
read-only and with a 5-second timeout. DuckDB is cut off from every other file,
the network and extensions, and its settings are locked, so a query cannot loosen
any of it.

`query_sql` does not check the SQL text for forbidden words. DuckDB says whether
it is one query, and the 500-row cap goes on top of the result, whatever the text
says. The query runs in a process of its own, with limits set by the operating
system, because DuckDB's settings do not hold the time or the memory in every
case: a single function call can sleep past the timeout or allocate past the
memory limit. On Linux the system caps the process's address space (2 GB), its CPU
time and the size of any file it writes (zero). macOS does not enforce the
address space and Windows has none of these limits, so the memory limit is weaker
there. On every system the server kills the process when its time is up.
`tests/test_mcp_server.py` tries every bypass it knows against the real database.
With free SQL the host's model can compute anything, so there the ground rules are
advice to the host, not something the server enforces.

`MCP_LANGUAGE` (`en`, `pt-BR` or `es-419`), in the environment or in `.env`, picks
the language of the table and column descriptions. The texts the host's model
reads carry the ground rules: frequencies and gaps describe the past and say
nothing about the next draw. The code is in `src/lotofacil/mcp_server/`, the
tests in `tests/test_mcp_server.py` and `tests/test_mcp_contract.py`, which checks only
what an MCP host sees, whatever the database engine; what comes next is in the
[ROADMAP](ROADMAP.md).

## Docker image

The image `ghcr.io/nielsencampos/lotofacil` holds the MCP server and the committed
database file, `data/lotofacil.duckdb`. Nothing to install or build after a pull;
it needs only Docker. Running the project from a clone needs no Docker at all.

It talks over stdio. The `-i` is required: without it the container
gets no stdin and the server cannot hear the host.

```bash
docker run -i --rm ghcr.io/nielsencampos/lotofacil:3.0.1 mcp
```

In Claude Code:

```bash
claude mcp add lotofacil -- docker run -i --rm ghcr.io/nielsencampos/lotofacil:3.0.1 mcp
```

In Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "lotofacil": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "ghcr.io/nielsencampos/lotofacil:3.0.1", "mcp"]
    }
  }
}
```

`-e MCP_LANGUAGE=pt-BR` (or `es-419`) before the image name picks the language of
the descriptions, and `--rm` throws away the container when the host closes it.

To query the tables from your own tools you do not need the image: open
[`data/lotofacil.duckdb`](data/lotofacil.duckdb) with any DuckDB client.

Tags:

| Tag | What it is |
|---|---|
| `3.0.1` | Version 3.0.1 with the latest data published for it: the one in the commands above. |
| `3.0.1-c<contest>` | Version 3.0.1 with the data up to that contest. Published once and never changed: use it to pin the data too. |
| `latest` | The latest version and data. |

The [package page](https://github.com/nielsencampos/lotofacil/pkgs/container/lotofacil)
lists the published tags. Docker keeps using the copy it already has, so run
`docker pull` with the same tag to get newer data.

The `Dockerfile` pins every version it uses (the base image, `uv` and, through
`uv.lock`, the Python packages), and Dependabot proposes updates to them. The image
copies the committed file and does not build the database: that file only exists
after every dbt test passed, and CI checks that it matches `data/raw/`. CI builds
the image on every pull request and `docker/smoke_test.sh` talks to it as an MCP
host would (the `docker` job). `.github/workflows/docker.yml` publishes it after
every merge to `main` that changes the data, the code or the image, so a data
update republishes it in the same flow.

## Architecture

```
Caixa API --> data/raw/*.json --> transient.raw --> bronze --> silver --> gold --> data/lotofacil.duckdb
       update.sh             load               dbt        dbt        dbt    publish
                                  |-------- dbt/target/build.duckdb ---------|
```

- **Source**: `https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/{contest_number}`
  (omit the contest number to get the latest draw; a non-existent contest
  number returns an HTTP error).
- **`data/raw/`**: one JSON file per contest (e.g. `data/raw/1.json`,
  `data/raw/2.json`, ...), kept as the raw, versioned source of truth. There
  is no "list all contests" endpoint, so the updater asks the API for its
  latest contest and fetches the missing ones, from the first one not saved yet
  up to that number. An API error is a failure, not the end of the list.
- **DuckDB**: the database is a file, with no server to start. There are two:
  - `dbt/target/build.duckdb` is the work file, with every layer. `rebuild.sh`
    creates it from scratch and git ignores it.
  - `data/lotofacil.duckdb` is committed and has only silver and gold (5.8 MB). The
    report, the notebooks and the MCP server read this one. `lotofacil publish`
    writes it from the work file once every dbt test has passed.
- **`transient.raw`**: each contest's JSON payload in a `JSON` column, keyed by
  contest number. Python loads it (`lotofacil load`), not dbt.
- **dbt (bronze layer)**: one table per JSON attribute that holds real data —
  typed and renamed to English, but with no business logic, joins, or
  derived columns:
  - `draws`: every scalar attribute of the payload (dates, amounts, flags,
    etc). Fields that carry no information (always null, always the same
    value, or redundant with `contest_number`) are dropped — the reasons are
    listed in the header of `dbt/models/bronze/draws.sql`.
  - `ball_draws`, `prize_tiers`, `winning_municipalities`: each unnests one
    of the payload's list/object attributes. `listaDezenas` (redundant with
    `dezenasSorteadasOrdemSorteio`) and the list attributes that are always
    empty/null (`listaDezenasSegundoSorteio`, `listaResultadoEquipeEsportiva`)
    are skipped.
  - `ball_names`, `ball_orders` (dbt seeds): static dictionaries unrelated
    to any specific contest — ball number (1-25) -> name, and draw position
    (1-15) -> name. `ball_draws` joins to both.
  - `holidays` (dbt seed): Brazilian national holidays from 2003 through next
    year, feeding `dim_date`. It is generated from BrasilAPI
    (`uv run lotofacil holidays`) and committed, so builds need no network;
    re-run it about once a year to extend the calendar.
  - `bet_prices` (dbt seed): the price of the minimum bet over time, keyed by
    the first contest sold at it, with the source of each change. The API
    does not send the price; the report needs it for the value of a bet.

  Every bronze table/seed has a primary key, enforced by dbt tests: `not_null`
  with `unique` or, for composite keys, with a small custom generic test
  (`unique_combination_of_columns`, in `dbt/macros/`), since dbt's built-in
  `unique` test only covers one column. Bronze has no foreign keys; the silver
  layer does (below).
  Every table/column has an English description in the dbt yml files, and
  `persist_docs` writes them into the database as real comments, which
  `duckdb_tables()` and `duckdb_columns()` list. `transient.raw` isn't
  dbt-managed, so its comments are set directly in `sql/schema.sql`.

- **dbt (silver layer)**: a star schema built from bronze, cleaned and
  renamed with the thesaurus below.

  ```mermaid
  erDiagram
      dim_contest }o--|| dim_location : dim_location_id
      dim_contest }o--|| dim_date : "draw_dim_date_id"
      dim_contest }o--|| dim_date : "next_draw_dim_date_id"
      fact_contest_summary ||--|| dim_contest : dim_contest_id
      fact_ball_draws }o--|| dim_contest : dim_contest_id
      fact_ball_draws }o--|| dim_draw_position : dim_draw_position_id
      fact_ball_draws }o--|| dim_ball : dim_ball_id
      fact_prize_tiers }o--|| dim_contest : dim_contest_id
      fact_prize_tiers }o--|| dim_prize_tier : dim_prize_tier_id
      fact_winning_municipalities }o--|| dim_contest : dim_contest_id
      fact_winning_municipalities }o--|| dim_location : dim_location_id
  ```

  - **Keys**: every dimension has a `dim_*_id` primary key and every fact a
    `fact_*_id`; facts reference dimensions only through `dim_*_id` (no raw
    dates, no repeated names). The natural key of each table stays unique. Ids
    are the natural number when there is one (`dim_contest_id` = contest
    number, `dim_ball_id` = ball number), `yyyymmdd` for `dim_date_id`, and a
    deterministic numeric md5 of the natural key for `dim_location_id` and the
    `fact_*_id`s (`dbt/macros/numeric_md5.sql`) — unlike `row_number()` they
    don't shift between rebuilds, and they stay under 2^53 so
    JavaScript/Excel/BI tools don't round them. Each `fact_*_id` hashes the
    grain only (e.g. contest + draw position, not the ball), so a corrected
    result doesn't change the row's id.
  - **Import CTEs**: every model brings each table it reads in through its
    own leading `with` CTE (named after the source, selecting only the
    columns used), and joins/aggregates off those CTEs, never off a bare
    `{{ ref(...) }}` inside a `from`/`join`. Keeps each model self-documenting
    about exactly which columns it depends on.
  - **`dim_location`** is shared by draws (venue + city + state) and winning
    tickets (city + state only, venue `---NAO SE APLICA---`).
    **`dim_date`** has one row per calendar day, from the first contest to
    the latest `next_draw_date`, with year/semester/quarter/bimester/month/ISO
    week, Portuguese day and month names, and flags, including national
    holidays (from the `holidays` seed).
    `dim_contest` references it twice (`draw_dim_date_id`,
    `next_draw_dim_date_id`), a role-playing dimension.
  - **Text normalization** (`dbt/macros/normalize_texts.sql`): upper + trim +
    DuckDB's `strip_accents()`, with ordinals, dashes and curly quotes turned
    into plain characters, blanks filled as `---NAO INFORMADO---`, online sales (`--`/`XX`, "canal
    eletrônico") canonicalized to `XX`, truncated states `C`/`G` fixed to
    `CE`/`GO`, and known typos/variants of draw venues mapped to 5 canonical
    venue names (a blank venue is `---NAO INFORMADO---`; winning tickets, which
    have no venue, get `---NAO SE APLICA---`). An `accepted_values` test on `dim_location.location_nm` fails when
    a new, unmapped venue shows up, so it gets a conscious decision. The
    same macros are used by every model that touches these columns —
    otherwise the joins between them would silently stop matching.
  - **Thesaurus** (column suffixes): `_id` key, `_nbr` number, `_nm` name,
    `_cd` code, `_dt` date, `_flg` boolean flag, `_desc` description, `_amt`
    decimal amount, `_qtty` integer quantity, `_pct` percentage (0-100),
    `_avg` decimal average.
  - **Tags** let you select groups of models regardless of folder: `bronze`,
    `silver`, `gold`, `dim`, `fact`, `cube`, `similarity`, `frequency`, `gap`,
    `quintet`, `dictionary` (the seeds), e.g. `dbt run --select tag:dim` or
    `dbt build --select tag:silver,tag:fact`.
  - Primary keys, unique keys and foreign keys (24, 10 and 11 of them, over every
    layer) are enforced by dbt tests, not by constraints in the database: the
    indexes DuckDB creates for them would take the committed file from 5.8 MB to
    18.9 MB. A broken key fails `rebuild.sh` before the file is published.

- **dbt (gold layer)**: tables built only from silver and shaped for a reader
  instead of for modeling, each independent of the others (see the data model
  below). `cube_contest` is one wide row per contest, queried without joins;
  `similar_contests` is a bridge of contest pairs that drew nearly the same
  15 balls; `ball_frequency` is one row per ball with its share of the balls
  drawn, as a percentage, over several windows; `ball_gap` is one row per
  ball with how many contests since it last came out, and how that compares
  with its own history; `ball_quintets` is one row per possible 5-ball
  combination, how many contests drew all 5 together.

Fetching and building are independent: `update.sh` only talks to the Caixa API and
writes to `data/raw/`; `rebuild.sh` only reads `data/raw/` and writes the two
database files. Everything runs on your machine via
[uv](https://docs.astral.sh/uv/), with no Docker and no server.

`data/raw/` is the source of truth and nothing is incremental: every run rebuilds
every table from scratch. Both database files can be deleted at any time;
`./rebuild.sh` brings them back.

## Project layout

```
data/raw/               Raw JSON files fetched from the API (1.json, 2.json, ...)
data/lotofacil.duckdb   The database: silver and gold, written by lotofacil publish
src/lotofacil/          Python package: API client, fetch/load/publish logic, report, MCP server, CLI
sql/schema.sql          transient.raw table DDL
dbt/                    dbt Core project (bronze + silver + gold models, seeds, macros)
Dockerfile              Image with the MCP server and the database file (docker/: its scripts and smoke test)
update.sh               Fetches new contests into data/raw/
rebuild.sh              lotofacil load + dbt build + lotofacil publish: full rebuild in one step
scripts/                Generators of the data dictionary and the notebooks, LanguageTool check of the pt-BR and es-419 docs
tests/                  Tests (pytest) of the report's statistics and formatting, of the API and holidays clients (fake HTTP, no network) and of the MCP server
notebooks/              The statistics report step by step, one Jupyter notebook per language (generated)
docs/assets/            Visual identity (logo)
docs/DATA_DICTIONARY.md Every table and column, generated from the dbt yml files
docs/report/            The statistics report (generated by lotofacil report, published by Pages)
docs/SESSION_PROMPT.md  Prompt to paste at the start of a session with an AI assistant
CLAUDE.md               Project rules for AI assistants
.claude/skills/         Review skills for AI assistants (ponytail-review, ponytail-audit)
.pre-commit-config.yaml Checks run on every commit and in CI
.github/workflows/      CI (lint, text, dbt, docker), Pages, the Docker image, the manual data update
.actrc                  Pins the runner image for local CI runs via act
.env                    Local settings, optional (gitignored)
```

## Requirements

- [uv](https://docs.astral.sh/uv/) (runs the Python pipeline and dbt). DuckDB comes
  as a Python package, with nothing else to install.
- Docker only to use the [Docker image](#docker-image) or
  [`act`](#running-it-locally-with-act).

## Getting started

The database is in the repository, so after a clone `data/lotofacil.duckdb` is ready
to use: by the report, by the notebooks, by the MCP server or by any DuckDB client.
To bring in new contests and rebuild it:

1. Fetch new contests:

   ```bash
   ./update.sh
   ```

   Asks the API for its latest contest and fetches every one not yet in
   `data/raw/` (starting from 1 the first time). A contest the API has not
   published in full yet (the prizes, the winning cities or the date of the
   next draw still missing, for example) is left for the next run, and an API
   error fails the command instead of reading as "nothing new". Run it again
   any time to pick up newly drawn contests (see
   [Updating the data](#updating-the-data)).

2. Build every layer and publish the database:

   ```bash
   ./rebuild.sh
   ```

   Loads every JSON file in `data/raw/` into a new work file, runs `dbt build`
   (seeds, models and tests) and, only if every test passes, writes silver and gold
   to `data/lotofacil.duckdb`. If something fails, the published file stays as it
   was. Safe to re-run any time.

   The published file's bytes change on every run, even when its tables do not. If
   you changed no data, model or description, undo it with
   `git restore data/lotofacil.duckdb` instead of committing it.

The settings (paths, API addresses, the MCP server's language) have defaults that
work as they are. To change one, copy `.env.example` to `.env`, which is gitignored.

> [!NOTE]
> **Upgrading to version 3.0.0?** DuckDB replaced PostgreSQL, so the project no longer
> runs a container or a database server. Remove what the old version left:
> `docker compose down -v` before you update the code or, after it, the `db` container
> and the `pgdata` volume by hand (`docker ps -a` and `docker volume ls` show their
> names). Nothing is lost: everything comes from `data/raw/`.
>
> `load.sh`, `lotofacil init-db` and the `lotofacil_reader` role are gone, and the
> `POSTGRES_*` and `MCP_POSTGRES_PASSWORD` lines in `.env` are ignored. The Docker image
> no longer serves PostgreSQL on port 5432: it has only the MCP server.

## CLI reference

`update.sh` and `rebuild.sh` wrap the common cases, but each step is
also available directly via `uv run lotofacil <command>`:

```bash
uv run lotofacil update                         # fetch new contests + load every file in data/raw/
uv run lotofacil update --skip-load             # fetch new contests only (what update.sh runs)

uv run lotofacil fetch --contest 3783           # fetch one specific contest
uv run lotofacil fetch --start 3700 --end 3783  # fetch a specific range
uv run lotofacil fetch --latest                 # fetch only the most recent contest

uv run lotofacil load                           # load every JSON file in data/raw/ into the work file
uv run lotofacil publish                        # write silver and gold, as dbt built them, to data/lotofacil.duckdb
uv run lotofacil publish --check                # write nothing; fail if the tables of the two files differ

uv run lotofacil holidays                       # rebuild dbt/seeds/holidays.csv from BrasilAPI

uv run lotofacil report                         # build the statistics report from the gold tables

uv run --extra mcp lotofacil mcp                # serve gold and silver to an MCP host over stdio
```

## Data model

| Layer   | Model                       | Grain                                      | Primary key                          |
|---------|-----------------------------|---------------------------------------------|---------------------------------------|
| raw     | `transient.raw`             | one row per contest (JSON)                   | `contest_number`                      |
| bronze  | `draws`                     | one row per contest, scalar attributes only, typed | `contest_number`                |
| bronze  | `ball_draws`                | one row per contest x draw position (1-15), typed  | `(contest_number, draw_order)`  |
| bronze  | `prize_tiers`               | one row per contest x prize tier, typed      | `(contest_number, prize_tier_number)` |
| bronze  | `winning_municipalities`    | one row per contest x winning municipality, typed | `(contest_number, winner_index)` |
| bronze  | `ball_names` (seed)         | static: one row per ball number (1-25)       | `number`                              |
| bronze  | `ball_orders` (seed)        | static: one row per draw position (1-15)     | `draw_order`                          |
| bronze  | `holidays` (seed)           | static: one row per national holiday date    | `holiday_date`                        |
| bronze  | `bet_prices` (seed)         | static: one row per price of the minimum bet | `first_contest_number`                |
| silver  | `dim_contest`               | one row per contest                          | `dim_contest_id` (= contest number)   |
| silver  | `dim_location`              | one row per (venue, city, state)             | `dim_location_id` (numeric md5)       |
| silver  | `dim_date`                  | one row per calendar day                     | `dim_date_id` (`yyyymmdd`)            |
| silver  | `dim_ball`                  | one row per ball number (1-25)               | `dim_ball_id`                         |
| silver  | `dim_draw_position`         | one row per draw position (1-15)             | `dim_draw_position_id`                |
| silver  | `dim_prize_tier`            | one row per prize tier (5)                   | `dim_prize_tier_id` (= hits, 11-15)   |
| silver  | `fact_contest_summary`      | one row per contest (monetary measures)      | `fact_contest_summary_id`             |
| silver  | `fact_ball_draws`           | one row per contest x draw position          | `fact_ball_draw_id`                   |
| silver  | `fact_prize_tiers`          | one row per contest x prize tier             | `fact_prize_tier_id`                  |
| silver  | `fact_winning_municipalities` | one row per contest x winning municipality | `fact_winning_municipality_id`        |

Gold is the consumption layer: tables shaped for a reader, built only from
silver, with no key of their own beyond the natural one.

| Layer   | Model                       | Grain                                      | Primary key                          |
|---------|-----------------------------|---------------------------------------------|---------------------------------------|
| gold    | `cube_contest`              | one row per contest, everything in one place | `contest_nbr`                         |
| gold    | `similar_contests`          | one row per pair of contests sharing 13+ balls | `(contest_a_nbr, contest_b_nbr)`   |
| gold    | `ball_frequency`            | one row per ball (1-25)                      | `ball_nbr`                            |
| gold    | `ball_gap`                  | one row per ball (1-25)                      | `ball_nbr`                            |
| gold    | `ball_quintets`              | one row per possible 5-ball combination     | `(ball_1_nbr .. ball_5_nbr)`          |

Every column of every table is described in the
[data dictionary](docs/DATA_DICTIONARY.md), generated from the dbt yml files.

`cube_contest` carries the draw date and place, the drawn balls as two integer
arrays (`balls_draw_order` in the order they came out, `balls_sorted` in numeric
order), the winners and prize of each tier (`tier_15_*` ... `tier_11_*`), the
winning municipalities of the 15-hit tier (`tier_15_winning_locations`, a list
of structs; the source doesn't label the tier, but the list only exists for contests
with a 15-hit winner, and tiers 11-14 have no location data), and the money
measures, including the price of a bet when the contest was sold
(`bet_price_amt`). Because those municipalities' winners don't always add up to
`tier_15_winner_qtty` in the source (79 contests differ), both are shown as sent
rather than reconciled.

`similar_contests` finds contests whose 15 drawn balls nearly or exactly match
another contest's, `contest_a_nbr` always the earlier one. The cut is 13+
shared balls, not the lowest prize tier (11): two random contests already
share ~9 balls by chance, so 11+ is already ~11% of the ~7.5M possible pairs
(about 789k of them) and not meaningfully similar, while 13+ is a tail of
about 11k pairs worth looking at (as of contest 3861, 10,819 share 13 and 369
share 14; none share all 15 yet, against about 2.3 expected by chance -- the
report compares them). The singular test `similar_contests_no_identical_draws`
warns, without failing the build, when a pair shares all 15. Draw date,
venue (`location_nm`/`city_nm`/`state_cd`) and the tier-15 winner info
(`tier_15_winner_qtty`, `tier_15_winning_municipality_qtty`,
`tier_15_winning_locations`) are unfolded per contest
(`contest_a_*`/`contest_b_*`) the same way `cube_contest` unfolds them, so
the pair reads without a join back to it.

`ball_frequency` has, per ball, its share of the balls drawn (not of the
contests) over a set of cumulative windows by draw order -- the last 1
(`last_contest_pct`, necessarily 0 or 100/15 = 6.6667 since one draw picks 15
of the 25 balls), 2, 3, 5, 10, 15 and 25 contests taken together
(`last_2_contests_pct` is the last 2 contests as a whole, not the
second-to-last contest alone; same pattern through `last_25_contests_pct`) --
plus the last 1/2/3/5/10 calendar years back from the most recent draw
(`last_1_year_pct` ... `last_10_years_pct`) and the whole history
(`total_pct`). Each window's 25 percentages always sum to 100.

`ball_gap` has, per ball, `current_gap_qtty` (contests since its last
appearance, 0 if it came out in the most recent contest) next to
`max_gap_qtty` and `avg_gap_avg` (the longest and average gap it has ever had
between two consecutive appearances). They describe the past only: a long gap
does not make a ball more likely in the next contest. `max_gap_qtty`/`avg_gap_avg` only
count closed gaps, so a ball can be mid-record (`current_gap_qtty` bigger
than its own `max_gap_qtty`) until that gap closes.

`ball_quintets` has one row per possible 5-ball combination out of the 25
(C(25,5) = 53,130), with `together_qtty`/`together_pct`: how many contests
(and what share) drew all 5 of them together. 5, not 2, because two 15-of-25
draws always share at least 15 + 15 - 25 = 5 balls -- a mathematical floor,
not a coincidence -- which makes a specific quintet's ~5.65%-per-contest
chance a more meaningful unit to look at than a pair's ~35% (close to
uniform across all 300 pairs, mostly noise). Every combination is included,
even ones that never happened (`together_qtty = 0`), not just the observed
ones.

## Notebooks

`notebooks/` rebuilds the statistics report step by step, one notebook per
language (`report.en.ipynb`, `report.pt-BR.ipynb`, `report.es-419.ipynb`). For
each section of the report it shows the query to gold, the table it returns,
and the same numbers, tables and charts, computed by the report's own
functions; a cell checks that they match `uv run lotofacil report`. After the
report comes one query for each silver and gold table, with the description
of the table and its columns from the dbt yml files. The notebooks are
committed with their outputs, so they can be read on GitHub, where only the
interactive tables (itables, which need Jupyter) do not show.

```bash
uv sync --group notebook
uv run jupyter lab               # then open notebooks/report.en.ipynb, .pt-BR or .es-419
```

They read `data/lotofacil.duckdb`. `scripts/notebooks.py` writes
them: the code cells are in the script, the markdown in
`scripts/notebooks.en.toml` (and `.pt-BR`, `.es-419`), and the table
descriptions come from the dbt yml files. Change those, not the `.ipynb`
files, then rewrite and run all three:

```bash
uv run python scripts/notebooks.py           # reads data/lotofacil.duckdb
uv run python scripts/notebooks.py --check   # what pre-commit runs: no database needed
```

`pandas` and `itables` (paginated, searchable tables) are part of the
`notebook` group.

Two gotchas when exploring the database from a notebook:

- Open the file with `duckdb.connect("data/lotofacil.duckdb", read_only=True)`. Any
  number of processes can read it at once, but one connection open for writing
  keeps all the others out, the MCP server included.
- `update.sh`/`rebuild.sh` sync with `uv sync --inexact`, so they don't remove
  the `notebook` group; a plain `uv sync` does.

## Linting

```bash
uv run pre-commit install           # once: run the checks on every commit
uv run pre-commit run --all-files   # run them on the whole tree
```

The hooks run the versions pinned in `uv.lock`, so Dependabot keeps them
current:

- **codespell** checks English spelling in code, comments and docs. The
  Brazilian Portuguese and Latin American Spanish files (`*.pt-BR.*`,
  `*.es-419.*`) are skipped, since its dictionary is English-only.
- **Ruff** lints and formats Python with a 100-character line length,
  including the code cells of `notebooks/`. `data/` (raw JSON) is excluded.
- **sqlfluff** lints the dbt models and tests (DuckDB dialect, jinja
  templater with dbt builtins, so it needs no database): lower-case keywords,
  explicit `as` on aliases, 100 columns. `uv run sqlfluff fix <file>` fixes
  most findings. Jinja loops it cannot lay out are fenced with
  `-- noqa: disable=...`; `dbt/macros/` is not linted.

The Brazilian Portuguese and Latin American Spanish texts (`*.pt-BR.md`,
`*.es-419.md`, `*pt-BR.toml` and `*es-419.toml`) get a grammar and spelling check
with [LanguageTool](https://languagetool.org) instead, since codespell is
English-only. It needs Java 17 or newer, so it runs in CI and on demand, not
on every commit:

```bash
scripts/languagetool.sh --background   # downloads LanguageTool 6.6 into .cache/ once, starts it
uv run python scripts/check_text.py    # checks every pt-BR and es-419 .md and .toml
```

`scripts/text_check.toml` lists what LanguageTool gets wrong here (tool
names, dev jargon such as `commit` and `join`), each with its reason, shared
or per language. Spanish goes through LanguageTool's `es`, which has no Latin
American variant. Add
only false positives there, never a real error. If port 8081 is taken, set
`LANGUAGETOOL_PORT` for the server and `LANGUAGETOOL_URL` for the check.

## CI

`.github/workflows/ci.yml` runs on every pull request and on every push to
`main`. Every job except `docker` installs with `uv sync --locked` (`lint` and `dbt` add the
`mcp` extra, and `dbt` the `notebook` group), so a `pyproject.toml` change without the matching `uv.lock`
fails fast.

- **`lint`**: `uv run pre-commit run --all-files` (codespell, Ruff, sqlfluff,
  the data dictionary check, and the notebook check: their cells match
  `scripts/notebooks.py`, every code cell ran without error and no output
  holds a local path), then `uv run pytest`.
- **`text`**: starts LanguageTool (cached between runs) and checks the pt-BR
  and es-419 docs with `scripts/check_text.py`.
- **`dbt`**: builds and tests every layer from the JSON files already committed
  under `data/raw/` (no calls to the Caixa API), checks with
  `lotofacil publish --check` that the committed `data/lotofacil.duckdb` has the
  same tables, then runs `uv run pytest -m database` (the MCP server's tools and
  limits against the real database) and `lotofacil report --check`, so the
  committed report always matches the data, and finally `scripts/notebooks.py`,
  which runs the three report notebooks top to bottom and fails on any error (their
  outputs are not compared).
- **`docker`**: builds the [Docker image](#docker-image) and runs `docker/smoke_test.sh`, an
  MCP conversation over stdio with the container. Nothing is pushed.

`.github/workflows/docker.yml` publishes the image to GitHub Packages after a
merge to `main` that changes the data, the code or the image. It can also be run
by hand from the Actions tab, on `main` only: on any other branch it publishes nothing.

`.github/workflows/pages.yml` publishes `docs/report/` to GitHub Pages when it
changes on `main`.

### Updating the data

New contests come in by hand, from a machine in Brazil:

```bash
./update.sh                      # fetch the new contests into data/raw/
./rebuild.sh                     # build, test and publish data/lotofacil.duckdb
uv run lotofacil report          # rebuild docs/report/
uv run python scripts/notebooks.py   # rerun notebooks/
```

Then commit `data/raw/`, `data/lotofacil.duckdb`, `docs/report/` and `notebooks/` on a
branch and open a pull request; Pages publishes the report once it is merged. Commit
the database file once per update: each version adds 0.2 to 0.35 MB to the git
history.

> [!NOTE]
> **The scheduled update is off.** Version 1.2.0 shipped
> `.github/workflows/update-data.yml` to do all of this on GitHub every day,
> but the Caixa API answers GitHub's hosted runners with **`403 Forbidden`**.
> A diagnostic run showed that the Azion firewall in front of `caixa.gov.br`
> blocks them by origin: even the site's home page returns 403, browser
> headers make no difference, and the same call from a machine in Brazil
> returns 200. So the workflow is manual only and disabled in the Actions
> settings. A self-hosted runner, a proxy in Brazil or a third-party mirror
> of the API would get around it; none is used, the last one because
> `data/raw/` must be exactly what the Caixa sent.

The workflow is kept in case that changes. When enabled and run from the
Actions tab, it fetches the new contests, builds and tests them the way the
`dbt` job does, rebuilds the report, reruns the notebooks and opens a `data/contest-<number>` pull
request with auto-merge. It stops if a `data/*` pull request is still open
and never pushes to `main`. It opens the pull request with a GitHub App token
(events made with `GITHUB_TOKEN` start no other workflows, so CI would not run
on it), which needs, once:

- A GitHub App with read and write access to `Contents` and `Pull requests`,
  installed on this repository only, with its client ID in the Actions
  variable `UPDATER_APP_CLIENT_ID` and a private key in the secret
  `UPDATER_APP_PRIVATE_KEY`.
- `Allow auto-merge` (and `Automatically delete head branches`) in the
  repository settings.
- A branch ruleset on `main` requiring the `lint`, `text`, `dbt` and `docker`
  checks.

### Releasing

1. On a branch, set the new version in `pyproject.toml`, in `dbt/dbt_project.yml` and
   in the image tags of the [Docker image](#docker-image) section of the three
   READMEs (`tests/test_readme.py` fails if one is left behind). Then run `uv lock`,
   which updates the project's own version in `uv.lock`.
2. Open a pull request with only that and merge it once CI passes. Do it last: a
   `<version>-c<contest>` image is published only once, so changes merged after it
   need a new version or a new contest to get a fixed tag.
3. Wait for the `Docker image` workflow to finish on `main`. Until then the commands in the
   README point to a tag that does not exist yet.
4. Check on the
   [package page](https://github.com/nielsencampos/lotofacil/pkgs/container/lotofacil)
   that `<version>`, `<version>-c<contest>` and `latest` are there.
5. Create an annotated tag `v<version>` on that commit of `main` and push it.
6. Publish the GitHub release from the tag, titled `v<version> — <summary>`, with the
   notes in English, Portuguese and Spanish: what is new, what to do when upgrading
   and the link comparing it with the previous version.

### Running it locally with `act`

[`act`](https://github.com/nektos/act) runs GitHub Actions workflows locally
in Docker, so you can validate CI changes before pushing:

```bash
act -l              # list the jobs act discovers
act -j lint
act -j dbt
```

`.actrc` pins the runner image (`catthehacker/ubuntu:act-latest`) so `act`
doesn't prompt you to pick one. Note: `act`'s runner images bundle Node.js
because most GitHub Actions (like `actions/checkout`) are implemented in
JS — that's expected, not a sign something's misconfigured.

## Dependabot

`.github/dependabot.yml` keeps three ecosystems up to date on a weekly
schedule: `uv` (`pyproject.toml` and `uv.lock` together), `github-actions`
(`.github/workflows/`) and `docker` (the images the `Dockerfile` builds on). It
runs on GitHub's own infrastructure, not in CI.

It can also be dry-run locally with the
[Dependabot CLI](https://github.com/dependabot/cli) (also Docker-based, like
`act`), which is how the `actions/checkout`/`astral-sh/setup-uv` versions in
`ci.yml` were found to be outdated:

```bash
export LOCAL_GITHUB_ACCESS_TOKEN=$(gh auth token)
dependabot update github_actions <owner>/<repo> --local .
```

`--local .` points it at the working directory instead of cloning the repo,
so it reflects uncommitted changes. It prints what PR it *would* open
without actually opening one.

## Contributing

Issues and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md)
for the workflow, [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for expected
behavior, and [SECURITY.md](SECURITY.md) to report a vulnerability privately.

## Support

The project is free and open source. If it helped you, you can support it on GitHub:
[♥ Sponsor on GitHub](https://github.com/sponsors/nielsencampos)

## License

MIT — see [LICENSE](LICENSE).

---

Built with [Claude Code](https://claude.ai/code) by [Anthropic](https://anthropic.com).
