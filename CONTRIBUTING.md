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
3. Install [uv](https://docs.astral.sh/uv/) and sync dependencies, with the `mcp` extra and the
   `notebook` group so the MCP server's tests and the notebooks run too:
   ```bash
   uv sync --extra mcp --group notebook
   ```
4. Install the pre-commit hooks, once:
   ```bash
   uv run pre-commit install
   ```
5. Build the database once, to check that everything works, then drop the new copy of the file:
   ```bash
   ./rebuild.sh
   git restore data/lotofacil.duckdb
   ```
   See the [README](README.md) for the full setup and CLI reference.

## Working with an AI assistant

If you use an AI coding assistant (Claude Code or another), paste the block in
[docs/SESSION_PROMPT.md](docs/SESSION_PROMPT.md) when you start a new piece of work. That
session becomes the manager: it asks which language you want to talk in, checks the real state of
the repo, plans, and hands each task to a subsession with its own branch and PR. Do not paste the
block into those subsessions: the manager writes their briefs. The block also lists the rules that
are easy to break. [CLAUDE.md](CLAUDE.md) holds the project rules the assistant follows. For a
review, the `ponytail-review` and `ponytail-audit` skills in `.claude/skills/` are tuned for this
pipeline.

## Making Changes

- Branch off `main` for your change; keep commits focused on one logical change each.
- The pre-commit hooks run on every commit: codespell (English spelling), Ruff (lint and
  format), sqlfluff (dbt models and tests), and two checks that the data dictionary and the
  notebooks match their generators. Run them on everything with
  `uv run pre-commit run --all-files`. CI runs the same hooks.
- Every module, class and function in `src/` and `scripts/` has a Google-style docstring, in
  English: one sentence saying what it does, then `Args:`, `Returns:`, `Raises:` or
  `Attributes:` with what the signature does not say (units, formats, special cases, files or
  database touched). A small private helper needs only the sentence. Ruff checks the public ones.
  The docstrings of CLI commands and MCP tools are shown to the user or sent to the model, so
  they are plain prose, with no sections.
- If you change a Portuguese or Spanish text (`*.pt-BR.md`, `*.es-419.md`, `*pt-BR.toml` or
  `*es-419.toml`), check it with LanguageTool (needs Java 17+):
  `scripts/languagetool.sh --background && uv run python scripts/check_text.py`.
  CI runs it too.
- If you touch the report (`src/lotofacil/report/`), the API or holidays client (tested
  against a fake HTTP layer, no network) or the MCP server, run `uv run pytest`,
  and `uv run pytest -m database` against `data/lotofacil.duckdb`. After any change
  to the data, the models or the report, rebuild it with `uv run lotofacil report` and commit
  `docs/report/`; CI fails when it is out of date (`uv run lotofacil report --check`). Then rerun the report notebooks with
  `uv run python scripts/notebooks.py` and commit `notebooks/`; to change a notebook, edit
  `scripts/notebooks.py` or `scripts/notebooks.*.toml`, never the `.ipynb`.
- If you touch a dbt model, a seed or a description, run `./rebuild.sh`, which builds and tests
  everything from scratch, and commit `data/lotofacil.duckdb`, once, at the end of the work:
  every version of the file stays in the git history. If nothing of that changed, leave the
  file out of the commit (`git restore data/lotofacil.duckdb`): its bytes change on every run.
- A change that should not alter the data, such as formatting, must leave every table
  identical. To check silver and gold, build without publishing and compare with the committed
  file: `uv run lotofacil load`, `uv run dbt build --project-dir dbt --profiles-dir dbt` and
  `uv run lotofacil publish --check`.
- Every table and column in the dbt yml files needs a `description` in English, a
  `config.meta.description_pt_br` in Brazilian Portuguese and a `config.meta.description_es_419`
  in Latin American Spanish. After changing them, run
  `uv run python scripts/data_dictionary.py` to update `docs/DATA_DICTIONARY*.md`; the
  pre-commit hook fails if you forget.
- Docs are in three languages: `README.md` (English, the main one), `README.pt-BR.md` and
  `README.es-419.md`, and the same for ROADMAP, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, the
  session prompt, the report's texts, the MCP prompts (`src/lotofacil/mcp_server/texts/*.toml`)
  and the notebooks' texts (`scripts/notebooks.*.toml`); the data dictionary and the MCP
  descriptions come from the yml descriptions above. Change all three versions in the same pull
  request.
- Optionally, validate CI locally with [`act`](https://github.com/nektos/act) (see the README's
  "Running it locally with act" section).

## Submitting a Pull Request

1. Push your branch and open a pull request against `main`.
2. Describe what changed, why, and how you tested it.
3. CI (the `lint`, `text`, `dbt` and `docker` checks) must pass before a PR is merged.

## Reporting Bugs or Suggesting Features

Use the issue templates — Bug report or Feature request — when opening an issue.
