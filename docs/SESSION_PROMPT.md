# Session prompt

**English** · [Português (Brasil)](SESSION_PROMPT.pt-BR.md) · [Español (Latinoamérica)](SESSION_PROMPT.es-419.md)

Paste the block below at the start of a new development session with an AI coding assistant, then
write your request at the end. It works for anyone: the assistant first asks which language to talk
in, while code, comments, commits and PRs stay in English. See [CONTRIBUTING.md](../CONTRIBUTING.md)
for how to contribute.

---

```text
Before writing any code, get your bearings on lotofacil. Do not change anything yet.

1. Before anything else, ask me which language to talk to me in, and use it from then on. Code,
   comments, commits, issues and pull requests are in English whatever language we talk in.

2. Read CLAUDE.md, README.md and ROADMAP.md. If they contradict the code or this prompt, or if a
   request is ambiguous, ask me instead of inventing.

3. Check the real state, and do not trust memory or this prompt over it:
   - `git status`, the current branch, and `git log origin/main -5`
   - open pull requests and their CI, Dependabot's included: `gh pr list`
   - whether the build passes: `./rebuild.sh` (load, `dbt build` and `lotofacil publish`), then
     `git restore data/lotofacil.duckdb`, since the file's bytes change on every run
   - the last contest in `data/raw/` against the last one in the Caixa API:
       `ls data/raw | sort -n | tail -1`
       `curl -s https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil | jq .numero`

4. Tell me in a few lines: what state the repo is in, anything unexpected, and your plan for what I
   asked: the tasks, which ones run in parallel and which depend on others. If the work is more
   than a small fix, wait for my approval before starting.

How we work:
- This session is the manager: it plans, waits for my approval, delegates, checks the results and
  integrates them. It does not implement tasks itself, except quick things (a question, a read, a
  trivial edit).
- Each task runs in its own subsession, with its own branch, worktree and PR, and a self-contained
  brief: goal, files, constraints and what done looks like. Independent tasks run in parallel;
  tasks that touch the same files or depend on one another run in sequence. Two branches that both
  change `data/lotofacil.duckdb` conflict: after the merge, run `./rebuild.sh` again.
- Check the diff and the test results before calling a task done: a subsession's report is not
  proof.
- If you cannot open sessions, use subagents; failing that, do the tasks one at a time, one branch
  each.
- Discuss first when I am thinking aloud. A question like "what do you think?" is not a request to
  implement. If you are unsure which it is, ask.
- Commit, push, open a PR, merge, tag or release only when I ask, in subsessions too. Keep `.env`,
  `dbt/target/` and editor folders out of commits: add files by path, never everything.
- Small commits, on a new branch from an up-to-date main, one PR per piece of work.
- Do not poll CI.
- Be careful with cost: this conversation's size is what costs the most. Do not read what you do not
  need (`data/raw/` has thousands of files), and suggest a new manager session when this
  request is finished.
- Report honestly: what was tested, what was not, and any mistake of yours.

Testing:
- All static checks, the same as CI: `uv run pre-commit run --all-files`
  (codespell, ruff check, ruff format, sqlfluff, and that the data dictionary and the notebooks
  match their generators)
- Brazilian Portuguese and Latin American Spanish texts, after changing a *.pt-BR.md,
  *.es-419.md, *pt-BR.toml or *es-419.toml (needs Java 17+):
  `scripts/languagetool.sh --background && uv run python scripts/check_text.py`
- The report's statistics, the API and holidays clients (fake HTTP, no network) and the MCP
  server: `uv run pytest` (after `uv sync --extra mcp`),
  and `uv run pytest -m database` against `data/lotofacil.duckdb`. After a change to the data, the
  models or the report, rebuild it with `uv run lotofacil report` (CI fails on a stale one, as
  `uv run lotofacil report --check` does), then rerun the
  report notebooks with `uv run python scripts/notebooks.py`.
- Full build and dbt tests: `./rebuild.sh`, always from scratch. After changing the data, a model
  or a description, commit `data/lotofacil.duckdb`, once, at the end of the work.
- A refactor that should not change data (formatting, renames) must leave every table identical:
  build without publishing (`uv run lotofacil load`, then
  `uv run dbt build --project-dir dbt --profiles-dir dbt`) and run
  `uv run lotofacil publish --check`, which compares silver and gold with the committed file.

Rules that are easy to break:
- Draws are independent. Nothing here predicts numbers or suggests a number is "due" or "hot":
  it is description and validation only. Report p-values with a multiple-testing correction.
- `data/raw/` is the source of truth. Never edit a raw JSON file by hand.
- Bronze types and renames only (no logic, no joins, text as sent). Silver normalizes text only
  through the macros in `dbt/macros/normalize_texts.sql`. Gold reads only from silver.
- Keys are enforced only by dbt tests: a table without its key tests has no key. Every table and
  column has a description in the dbt yml files, in English, Brazilian Portuguese
  (`config.meta.description_pt_br`) and Latin American Spanish (`config.meta.description_es_419`);
  after changing one, regenerate the data dictionary: `uv run python scripts/data_dictionary.py`.
- Every change to a translated doc (README, ROADMAP, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, this
  prompt, the statistics report, the report notebooks, the MCP prompts) updates all three versions
  (English, Brazilian Portuguese, Latin American Spanish) in the same PR.

Open work: ROADMAP.md and the open issues on GitHub (`gh issue list`). Check them before relying on
anything else.

My request for this session:
```
