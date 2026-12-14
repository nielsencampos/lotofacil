# Contributing

**English** · [Português (Brasil)](CONTRIBUTING.pt-BR.md) · [Español (Latinoamérica)](CONTRIBUTING.es-419.md)

Thanks for your interest in contributing to this project!

## Getting Started

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/<your-username>/lotofacil.git
   cd lotofacil
   ```
3. Install [uv](https://docs.astral.sh/uv/) and sync dependencies:
   ```bash
   uv sync
   ```
4. Install the pre-commit hooks, once:
   ```bash
   uv run pre-commit install
   ```
5. Copy the environment file and bring the project up:
   ```bash
   cp .env.example .env
   ./rebuild.sh
   ```
   See the [README](README.md) for the full setup and CLI reference.

## Working with an AI assistant

If you use an AI coding assistant (Claude Code or another), paste the block in
[docs/SESSION_PROMPT.md](docs/SESSION_PROMPT.md) at the start of each session. It asks which
language you want to talk in, checks the real state of the repo, and lists the rules that are
easy to break. [CLAUDE.md](CLAUDE.md) holds the project rules the assistant follows. For a
review, the `ponytail-review` and `ponytail-audit` skills in `.claude/skills/` are tuned for
this pipeline.

## Making Changes

- Branch off `main` for your change; keep commits focused on one logical change each.
- The pre-commit hooks run on every commit: codespell (English spelling), Ruff (lint and
  format) and sqlfluff (dbt models and tests). Run them on everything with
  `uv run pre-commit run --all-files`. CI runs the same hooks.
- If you change a `*.pt-BR.md` or `*.es-419.md` file, check it with LanguageTool (needs Java 17+):
  `scripts/languagetool.sh --background && uv run python scripts/check_text.py`.
  CI runs it too.
- If you touch the report (`src/lotofacil/report/`), run `uv run pytest`. After any change
  to the data, the models or the report, rebuild it with `uv run lotofacil report` and commit
  `docs/report/`; CI fails when it is out of date. Then rerun the report notebooks with
  `uv run python scripts/notebooks.py` and commit `notebooks/`; to change a notebook, edit
  `scripts/notebooks.py` or `scripts/notebooks.*.toml`, never the `.ipynb`.
- If you touch a dbt model, run `./rebuild.sh` twice (once after `docker compose down -v`,
  once over an already-populated database) so both the build and the `dbt test` suite pass
  in both scenarios. A change that should not alter the data, such as formatting, must leave
  every table identical.
- Every table and column in the dbt yml files needs a `description` in English, a
  `config.meta.description_pt_br` in Brazilian Portuguese and a `config.meta.description_es_419`
  in Latin American Spanish. After changing them, run
  `uv run python scripts/data_dictionary.py` to update `docs/DATA_DICTIONARY*.md`; the
  pre-commit hook fails if you forget.
- Docs are in three languages: `README.md` (English, the main one), `README.pt-BR.md` and
  `README.es-419.md`, and the same for ROADMAP, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, the
  session prompt and the report's texts. Change all three versions in the same pull request.
- Optionally, validate CI locally with [`act`](https://github.com/nektos/act) (see the README's
  "Running it locally with act" section). Stop the `db` container first
  (`docker compose stop db`) so `act`'s own Postgres service can bind port 5432, and bring it
  back after (`docker compose up -d db`).

## Submitting a Pull Request

1. Push your branch and open a pull request against `main`.
2. Describe what changed, why, and how you tested it.
3. CI (pre-commit hooks, the LanguageTool check and dbt build/test) must pass before a PR is
   merged.

## Reporting Bugs or Suggesting Features

Use the issue templates — Bug report or Feature request — when opening an issue.
