# lotofacil

Data pipeline and descriptive statistics for Lotofácil, a Brazilian lottery: Caixa API → raw
JSON → PostgreSQL → dbt (bronze, silver, gold). A study project for data engineering and
statistics. It never predicts draws.

[README.md](README.md) describes what exists; [ROADMAP.md](ROADMAP.md) has what comes next, the
ground rules and the known data limits. Read both before changing anything. If something is
unclear, or the code, the README and the ROADMAP disagree, ask instead of inventing.
[docs/SESSION_PROMPT.md](docs/SESSION_PROMPT.md) is the prompt a contributor pastes at the start
of a session with an AI assistant.

## Stack

- Python 3.12+ managed by uv (`src/lotofacil/`: API client, fetch, load, CLI via typer).
- PostgreSQL 19 in Docker (`docker-compose.yml`), the only service in a container. Python and
  dbt run on the host and connect through `localhost:5432`.
- dbt Core with dbt-postgres (`dbt/`), profiles in `dbt/profiles.yml`, settings from `.env`.
- An MCP server (`src/lotofacil/mcp_server/`, `lotofacil mcp`, needs `uv sync --extra mcp`) gives an
  MCP host read-only access to gold and silver as the `lotofacil_reader` role (`sql/schema.sql`,
  grants in `dbt/macros/grants.sql`). Its tool texts follow the ground rules below.

## Run

```bash
cp .env.example .env    # once
./update.sh             # fetch new contests from the Caixa API into data/raw/ (no Docker needed)
./rebuild.sh            # start Postgres, load data/raw/, dbt seed + run + test
docker compose down -v  # drop the database; ./rebuild.sh restores everything from data/raw/
```

`uv run lotofacil --help` lists the CLI (`init-db`, `update`, `fetch`, `load`, `holidays`,
`report`, `mcp`). `uv run lotofacil report` rebuilds the statistics report (`docs/report/`) from gold.
Data updates are manual (`./update.sh`, `./rebuild.sh`, `uv run lotofacil report`, then a PR):
the Caixa API answers GitHub's hosted runners with 403, so `.github/workflows/update-data.yml`
is manual-only and disabled. `main` requires a PR with the `lint`, `text` and `dbt` checks.

## Test

```bash
uv run pre-commit run --all-files   # codespell, ruff check, ruff format, sqlfluff (same as CI)
scripts/languagetool.sh --background && uv run python scripts/check_text.py   # pt-BR, es-419 docs, Java 17+
uv run pytest                       # the report's statistics and formatting, the MCP server
uv run pytest -m database           # the MCP server against the built database
uv run lotofacil report --check     # the committed report matches the data (needs the database)
./rebuild.sh                        # full build and all dbt tests
uv run dbt build --project-dir dbt --profiles-dir dbt --select <model>+   # one model and below
```

After changing a dbt model, run `./rebuild.sh` twice: once after `docker compose down -v` and
once over the populated database. A pure refactor (formatting, renaming a CTE) must leave every
table identical: compare row counts and hashes before and after, not only the test results.
CI (`.github/workflows/ci.yml`) runs the pre-commit hooks, pytest, LanguageTool, the full dbt
build and the report check on every PR. After a change to the data, the models or the report,
run `uv run lotofacil report` and commit `docs/report/`. The report's texts are in
`src/lotofacil/report/texts/` (one file per language, same keys); the ground rules below apply to every
sentence in them.

## Layers

- **`data/raw/*.json`** is the source of truth, one file per contest, committed. Never edit a
  raw file by hand: it is what the API sent.
- **`transient.raw`** holds each payload untouched in a `JSONB` column. Loaded by Python
  (`sql/schema.sql`), not by dbt.
- **bronze** types and renames to English, one table per JSON attribute that carries data.
  No business logic, no joins, no derived columns. Text stays exactly as the source sent it
  (accents, case, typos). Primary keys, no foreign keys. Seeds are bronze too.
- **silver** is a star schema built only from bronze: `dim_*` describe, `fact_*` measure.
  Text is normalized here, always through the macros in `dbt/macros/normalize_texts.sql`, so
  joins keep matching. Ids are the natural number when there is one, `yyyymmdd` for dates, or
  `numeric_md5()` of the natural key (hash the grain only). Primary, unique and foreign keys.
- **gold** is built only from silver, shaped for a reader, each table independent of the others,
  with no key beyond the natural one. No new gold tables are planned: use what is there.

Everything is rebuilt from scratch on every run. Nothing is incremental.

## Conventions

- Names, comments, commits, PRs and issues are in English.
- Column suffixes (README thesaurus): `_id`, `_nbr`, `_nm`, `_cd`, `_dt`, `_flg`, `_desc`, `_amt`,
  `_qtty`, `_pct` (0-100), `_avg`.
- Keys are enforced in PostgreSQL by `post_hook`s (`alter table ... add primary key/unique/foreign
  key`), dropping the old constraint first. Constraints that create an index stay unnamed, since
  dbt builds the new table next to the old one and named indexes would collide.
- Every model reads each input through its own leading import CTE that selects only the columns
  it uses, and never joins a bare `{{ ref() }}`.
- Every table and column has an English `description` in the yml files, which `persist_docs`
  writes as PostgreSQL comments, a Brazilian Portuguese one in `config.meta.description_pt_br`
  and a Latin American Spanish one in `config.meta.description_es_419`. `docs/DATA_DICTIONARY.md`
  and its pt-BR and es-419 versions are generated from them by
  `uv run python scripts/data_dictionary.py`: never edit them by hand (a pre-commit hook checks
  they are current). Every model has a tag (`bronze`, `silver`, `gold`, plus its kind).
- Composite keys are tested with the custom generic test `unique_combination_of_columns`
  (`dbt/macros/`). Business rules get singular tests in `dbt/tests/`.
- SQL style is checked by sqlfluff (lower-case keywords, explicit `as`, 100 columns). Jinja loops
  that sqlfluff cannot lay out are fenced with `-- noqa: disable=...` / `enable=...`.
- Python style is Ruff (lint and format, 100 columns). `workspace/` notebooks are not linted.
- New dependencies go through `uv add` (`--dev` or `--group notebook` when they are not runtime).

## Ground rules (from the ROADMAP)

- Draws are independent: past results say nothing about the next one. Everything here is
  description and validation, never a method or a prediction. Do not write code, text or charts
  that suggest a number is "due", "hot" or more likely.
- With 25 balls and thousands of draws, some pattern always looks significant by chance. Report
  p-values with a multiple-testing correction and say how many things were tested.
- Machine learning, if any, models the money (`collected_amt`), never the draw.
- Keep the source data as sent. Known quirks (municipality winners that do not add up, locations
  only for the 15-hit tier) are documented, not reconciled.

## Docs

User-facing docs are trilingual: the English file is the main one (`README.md`), and the Brazilian
Portuguese (`README.pt-BR.md`) and Latin American Spanish (`README.es-419.md`, BCP 47 tag `es-419`)
translations sit beside it, with language links (en · pt-BR · es-419) at the top of each. This
covers README, ROADMAP, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, docs/SESSION_PROMPT.md, the data
dictionary (generated), the statistics report (`texts/*.toml`, Pages paths `/`, `/pt-br/`,
`/es-419/`) and the MCP descriptions (`MCP_LANGUAGE`). **Every doc change updates all three
versions in the same PR.** The Portuguese must read as written by a Brazilian and the Spanish as
written by a Latin American, neutral across countries; neither machine-translated. Both pass
`scripts/check_text.py` (LanguageTool, `es` for Spanish). Fix what it flags; add to `scripts/text_check.toml` only
false positives, with the reason. This file (CLAUDE.md) is English only.

## Working rules

- One branch and one PR per piece of work, from an up-to-date `main`.
- Commit, push, open a PR, merge, tag or release only when asked.
- Small commits; add files by path. Keep `.env`, `dbt/target/` and editor folders out.
- Report what was tested and what was not.
