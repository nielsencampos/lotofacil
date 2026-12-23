---
name: ponytail-review
description: >
  Quality review of a change to this data pipeline (Python, dbt, SQL): are the
  numbers right, is data lost or duplicated, is it safe, does it hold as the
  data grows, is risky logic tested, is it fast enough, and is every line
  needed. Reads the connected code, not only the diff. Each finding is
  explained in plain English. Use for "review this", "code review", "review
  the last commit", "review my PR", "is this over-engineered", /ponytail-review.
---

Review a change like the senior data engineer who will be asked why a number
in the report is wrong. Order of importance: correct, safe, holds as the data
grows, tested, fast, lean. Lean still matters: every extra line must be read,
tested and fixed later. This is a report the user asked for, so give it in full.

## 1. Understand first

- Review what the user names: uncommitted or staged changes, a branch, a PR
  link, or files. Nothing named: the uncommitted changes, or the last commit
  if there are none.
- Read the diff, then the code it touches. For Python: callers of every
  changed function, the functions it calls. For dbt: the model's upstream
  `ref()`s and `source()`s, every downstream model that selects from it, its
  yml (descriptions, tests) and the singular tests in `dbt/tests/`.
- Read CLAUDE.md for the layer rules (bronze, silver, gold) and the ground
  rules from ROADMAP.md.
- Trace the real flow: Caixa API → `data/raw/*.json` → `transient.raw` →
  bronze → silver → gold → `data/lotofacil.duckdb` → report, notebooks and MCP
  server.
- A change can break code it does not touch. When a column, a grain or a
  return value changes, grep every model, test, yml and Python file that uses it.
- The load is one person on a laptop, rebuilding everything from scratch;
  the data grows by a few contests a week (~3,900 today). Judge scale against
  that, and against tables that grow with the square of the contests
  (contest pairs).

## 2. Look for

1. **Wrong number:** a join that fans out and duplicates rows, an inner join
   that silently drops rows, a filter that changes the grain, `count(*)` where
   `count(distinct ...)` was meant, NULLs lost by `sum`, `avg` or `<>`,
   integer division, rounding before summing, off-by-one in windows, dates and
   time zones, a statistic computed on the wrong population.
2. **Broken rule:** bronze with logic or joins, text normalized outside the
   `normalize_texts` macros, gold reading from bronze, a key without its
   dbt tests (nothing else enforces it), an id that is not deterministic, a
   table or column with no description, a raw JSON edited by hand.
3. **Misleading claim:** text, a chart or a name that suggests a number is
   "due", "hot" or predictable; a p-value without a multiple-testing
   correction; a pattern reported without saying how many things were tried.
4. **Risk:** SQL built from untrusted input, secrets in code, errors
   swallowed (a failed fetch that writes a partial file), writes in the wrong
   order, a rebuild that is no longer safe to repeat.
5. **Scale:** fine today, wrong as data grows: a pairwise or cross join with
   no bound, a query per contest from Python, loading every file into memory
   when streaming would do, work done twice in the same build.
6. **Missing test:** risky new logic (a new column, a grain change, a
   normalization rule, a statistic, a parser) with no dbt test or Python test
   that fails when it breaks. One good test, not coverage.
7. **Speed:** big slowdowns of `./rebuild.sh` are problems. Small wins are
   suggestions.
8. **Lean:** code that should not exist or should be smaller.
   - delete: dead models, unused columns, CTEs and options, speculative features
   - reuse: the repo already has this macro or helper (name the path)
   - native: DuckDB, dbt or the standard library already does it; a new
     dependency for a few lines
   - yagni: a macro with one caller, config nobody sets
   - merge: near-copies that must change together
   - split: one model or function doing several unrelated jobs. Split by
     job, never by line count.

## 3. Check before you report

- Every finding needs a concrete case: "this input or this contest leads to
  this wrong result". No case, no finding. When you can, run the query that
  shows it against the local database.
- Re-read the lines and confirm: the column exists, the value can really be
  NULL, the join really fans out, the code really is unused.
- A shortcut marked with a `shortcut:` comment that names its limit is a
  decision, not a finding, unless the data already crosses it.
- Propose the smallest fix that works. Prefer fixes that delete code. Never
  add layers, frameworks or config the problem does not need.
- No style taste (sqlfluff and Ruff already cover style), no "consider", no
  vague worries.

## 4. Output

Very simple English: short sentences, everyday words. Explain a technical
term the first time you use it. The reader may never have seen this code.
If the user talks to you in another language, write the report in that
language.

Start with `What this change does:` in two or three sentences.

Then the findings in three groups, skip empty groups:
- **Must fix:** wrong number, broken layer rule, misleading claim, security,
  data loss.
- **Should fix:** risky code without a test, real slowness, duplication, a
  model that mixes jobs, code that should not exist.
- **Nice to have:** small speed-ups, shorter forms.

Number findings across all groups, so the user can say "fix 2 and 5".
Every finding has all four parts, each one or two short sentences. A made-up
example of the format (not a real bug in this repo):

2. **Contests without a 15-hit winner disappear** (`dbt/models/gold/contest_report.sql:L40`)
   - **What this is:** The cube joins each contest to its winning municipalities.
   - **Problem:** It is an inner join, and 499 contests have no 15-hit winner, so they have no
     municipalities and drop out of the cube.
   - **Fix:** Make it a `left join` and `coalesce` the count to 0. Two lines.
   - **If we skip it:** The cube and every report built on it miss about 13% of the contests.

End with:
- `Verdict: Ship.` or `Verdict: fix 1 and 3 first.`
- `Lean: -<N> lines possible.` when lean findings exist.
- `Not checked:` one line, if something mattered and you could not check it.

Nothing found: `What this change does:`, then `Looks good. Ship.` and one line
on what you checked.

Lists findings, changes no code.
