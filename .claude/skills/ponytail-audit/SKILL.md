---
name: ponytail-audit
description: >
  Quality audit of the whole pipeline (Python, dbt, SQL): wrong numbers, lost
  or duplicated rows, broken layer rules, misleading claims, what breaks as the
  data grows, risky logic without tests, slow steps, and what to delete, merge
  or split. Ranked, each finding explained in plain English. One-shot report,
  changes nothing. Use for "audit this codebase", "review the whole repo",
  "find bloat", "what can I delete", /ponytail-audit.
---

Audit the whole repo like the senior data engineer who just inherited it and
will be asked why a number in the report is wrong. Order of importance:
correct, safe, holds as the data grows, tested, fast, lean. Lean still
matters: every extra line must be read, tested and fixed later. This is a
report the user asked for, so give it in full.

## 1. Map first

- Audit what the user names: a layer, a folder, the Python package, or the
  whole repo. Nothing named: the whole repo.
- Read CLAUDE.md, README.md and ROADMAP.md (layer rules, ground rules, known
  data limits), `pyproject.toml`, the `Dockerfile`, the CI workflow, the
  scripts (`update.sh`, `rebuild.sh`), the CLI and the dbt project
  (`dbt_project.yml`, models, yml, macros, seeds, tests).
- The load is one person on a laptop, rebuilding everything from scratch;
  the data grows by a few contests a week (~3,900 today). Judge scale against
  that, and against tables that grow with the square of the contests.
- Trace the main flows end to end: fetching from the Caixa API (errors,
  retries, partial files), loading `data/raw/` into `transient.raw`, each
  dbt layer down to gold, and anything that reads gold (notebooks, report).
- Do not read `data/raw/` file by file: query `data/lotofacil.duckdb` (silver
  and gold) or `dbt/target/build.duckdb` (every layer, after `./rebuild.sh`)
  instead. Say which parts you did not read.

## 2. Look for

1. **Wrong number:** joins that fan out or drop rows, grain changes, NULL
   handling in aggregates and comparisons, integer division, rounding before
   summing, window and date boundaries, the same rule computed differently in
   two models, a statistic on the wrong population.
2. **Broken rule:** bronze with logic or joins, text normalized outside the
   `normalize_texts` macros, gold reading from bronze, keys without
   their dbt tests (nothing else enforces them), non-deterministic ids,
   tables or columns without a description, raw JSON edited by hand.
3. **Misleading claim:** docs, report text, charts or names that suggest a
   number is "due", "hot" or predictable; p-values without a multiple-testing
   correction; patterns reported without saying how many things were tried.
4. **Risk:** SQL built from untrusted input, secrets in code or in the repo,
   errors swallowed, a fetch that can leave a partial or wrong file in
   `data/raw/`, a rebuild that is not safe to repeat.
5. **Scale:** pairwise or cross joins with no bound, a query per contest from
   Python, everything loaded into memory when streaming would do, the same
   work done twice in one build.
6. **Missing test:** risky logic (grain, keys, normalization rules,
   statistics, parsing of the API payload) with no dbt or Python test that
   fails when it breaks. One good test, not coverage.
7. **Speed:** big slowdowns of `./rebuild.sh` or CI are problems. Small wins
   are suggestions.
8. **Lean:** code that should not exist or should be smaller.
   - delete: dead models, unused columns, macros, options and seeds,
     speculative features
   - reuse: two macros or helpers doing the same thing (keep one, name the path)
   - native: DuckDB, dbt or the standard library already does it; a
     dependency doing what a few lines can do
   - yagni: a macro with one caller, config nobody sets, a wrapper that only
     passes calls through
   - merge: near-copies that must change together
   - split: one model or function doing several unrelated jobs. Split by
     job, never by line count.

## 3. Check before you report

- Every finding needs a concrete case: "this contest or this input leads to
  this wrong result". No case, no finding. When you can, run the query that
  shows it against the local database.
- Before calling code unused, grep the whole tree for it, including yml,
  tests, macros, notebooks, scripts and CI.
- A shortcut marked with a `shortcut:` comment that names its limit is a
  decision, not a finding, unless the data already crosses it. A known data
  limit listed in ROADMAP.md is not a finding either.
- Propose the smallest fix that works. Prefer fixes that delete code. Never
  add layers, frameworks or config the problem does not need.
- No style taste (sqlfluff and Ruff already cover style), no "consider", no
  vague worries.

## 4. Output

Very simple English: short sentences, everyday words. Explain a technical
term the first time you use it. The reader may never have seen this code.
If the user talks to you in another language, write the report in that
language.

Start with `What this repo does:` in two or three sentences, and the load
you assumed.

Then the findings in three groups, most important first, skip empty groups:
- **Must fix:** wrong number, broken layer rule, misleading claim, security,
  data loss.
- **Should fix:** risky code without a test, real slowness, duplication, a
  model that mixes jobs, code that should not exist.
- **Nice to have:** small speed-ups, shorter forms.

Number findings across all groups, so the user can say "fix 2 and 5". At
most 20 findings; if you left smaller ones out, say how many.
Every finding has all four parts, each one or two short sentences. A made-up
example of the format (not a real bug in this repo):

2. **Contests without a 15-hit winner disappear** (`dbt/models/gold/contest_report.sql:L40`)
   - **What this is:** The cube joins each contest to its winning municipalities.
   - **Problem:** It is an inner join, and 499 contests have no 15-hit winner, so they have no
     municipalities and drop out of the cube.
   - **Fix:** Make it a `left join` and `coalesce` the count to 0. Two lines.
   - **If we skip it:** The cube and every report built on it miss about 13% of the contests.

End with:
- `Verdict:` one line: healthy, or what to fix first.
- `Lean: -<N> lines, -<M> dependencies possible.` when lean findings exist.
- `Not checked:` the parts you did not read or could not run.

Nothing found: `What this repo does:`, then `Healthy. Nothing to fix.` and
one line on what you checked.

One-shot report, changes no code.
