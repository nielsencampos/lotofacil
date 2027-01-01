# Roadmap

**English** · [Português (Brasil)](ROADMAP.pt-BR.md) · [Español (Latinoamérica)](ROADMAP.es-419.md)

Where the project goes next. The [README](README.md) describes what exists today; this
file is for what doesn't yet, and for the open questions we already know about.

## Where we are

`Caixa API -> data/raw -> transient.raw -> bronze -> silver -> gold`, all rebuilt from
`data/raw/` with `./rebuild.sh`. The modeling is closed, and the statistics report reads
it: a typed bronze layer, a silver star schema, `gold.cube_contest` (one wide row per
contest, balls as arrays, winners per tier), `gold.similar_contests` (pairs of contests
sharing 13+ of the same 15 balls), `gold.ball_frequency` (per ball, how often it came
out, as a percentage, over several windows), `gold.ball_gap` (per ball, contests since it
last came out, and how that compares with its own history) and `gold.ball_quintets`
(every possible 5-ball combination, how many contests drew all 5 together -- 5 because
that is the mathematical floor two draws always share). No more gold tables are planned;
what's left is *using* what's already there. The database is a DuckDB file committed to the
repository. Besides the report, the notebooks and a read-only MCP server read it, a Docker
image brings that server ready to use, and the docs come in English,
Brazilian Portuguese and Latin American Spanish.

## Done in version 1.1.0: the statistics report

The first three ideas of the previous roadmap are now the
[statistics report](https://nielsencampos.github.io/lotofacil/)
(`uv run lotofacil report`, see the [README](README.md#statistics-report)):

1. **Do the draws look fair?** Ball frequency (with the variance of draws without
   replacement), odd and even, the sum of the balls and runs, with Holm's correction.
2. **Theory versus observed.** The hypergeometric odds of each tier against the winners
   reported, using the bets implied by `collected_amt` and the new `bet_prices` seed.
3. **Payout and expected value.** The share of the money collected paid as prizes, by
   year, and what a bet returns at the current price.

Similar contests are compared with the counts chance predicts, and a dbt test warns if two
contests ever repeat all 15 balls.

## Tried in version 1.2.0: the scheduled data update

A GitHub Actions workflow was meant to fetch new contests every day and open a pull request
that merges itself once CI passes. The Caixa API blocks GitHub's hosted runners (see the
limit below), so the workflow is off and the data is updated by hand (see the
[README](README.md#updating-the-data)). What came out of it stays: `lotofacil update` now
fails on API errors and waits for contests published in full, and `main` requires the CI
checks before a merge.

## Done in version 2.0.0: the MCP server, Spanish and the notebooks

- **An MCP server.** `lotofacil mcp` serves the gold and silver tables, read-only, to an MCP
  host (Claude Desktop, Claude Code, an IDE), so the data can be asked about in plain
  language (see the [README](README.md#mcp-server)): a database role that can only read gold
  and silver, seven fixed tools, the descriptions of every table and column in English,
  Portuguese or Spanish, and the ground rules sent along with them.
- **Latin American Spanish** as a third language for the docs, the report, the data
  dictionary and the MCP descriptions.
- **The report notebooks** (`notebooks/`, one per language, see the
  [README](README.md#notebooks)): the report rebuilt step by step, then one query for each
  silver and gold table.

## Done in version 2.1.0: free queries, prompts and a Docker image

Version 3.0.0 replaced the PostgreSQL parts of items 1 and 3 (see below).

1. **Free queries.** `query_sql` runs one `select` of the host's own over gold and silver,
   kept safe by PostgreSQL, not by checking the SQL text. The role's read-only and timeout
   defaults were not enough on their own (a session can change them), so the text goes
   into a cursor, which takes a single query, over the extended protocol, which refuses a
   second statement; the rows come from `fetch`; the timeout is set first; and the role
   lost `set_config()` and got a `temp_file_limit` only a superuser can change. The tests
   try every known bypass against the real database.
2. **Prompts.** `describe_contest`, `explain_report_section`, `sales_vs_prize` and
   `check_a_claim`, in English, Portuguese or Spanish.
3. **A Docker image.** `ghcr.io/nielsencampos/lotofacil` holds PostgreSQL with the database
   already built and the MCP server over stdio, so using the data needs only Docker (see the
   [README](README.md#docker-image)).

The tool and prompt texts never call a number "due" or "hot" (a test checks the wording),
and the only p-values the fixed tools give come from the report, already corrected. With
free SQL a model can compute anything, so there the rules become advice to the host, not
something the server enforces.

## Done in version 3.0.0: DuckDB instead of PostgreSQL

DuckDB replaced PostgreSQL completely. A prototype came first, and all 24 tables came out
identical to the PostgreSQL ones, up to contest 3861. What was decided, and why:

- **The database is one committed file.** `data/lotofacil.duckdb` has only silver and gold
  (5.8 MB). dbt builds every layer in `dbt/target/build.duckdb`, which git ignores, and
  `lotofacil publish` writes the committed file only after the tests pass. `data/raw/` stays
  the source of truth. Each data update adds 0.2 to 0.35 MB to the git history.
- **Keys are enforced by dbt tests only**: 24 primary, 10 unique and 11 foreign. Declared in
  the database, they would create indexes that take the file to 18.9 MB.
- **Nothing is incremental.** It was tried on `gold.similar_contests`: with 7 new contests it
  took 0.14 s, against 0.16 s for the full build, and a correction to an old contest left 9
  rows out of date.
- **`query_sql` runs in a process of its own**, with limits set by the operating system,
  because DuckDB's settings do not hold the time or the memory in every case. On macOS and
  Windows the memory limit is weaker.
- **No Docker to run the project.** The Docker image has only the MCP server and copies the
  file already built.

The build got faster, measured on a cloud machine with 4 cores:

| | PostgreSQL | DuckDB |
|---|---:|---:|
| `dbt run` | 46.9 s | 6.5 s |
| `gold.similar_contests` | 43.2 s | 0.16 s |

Most of the gain in `gold.similar_contests` comes from its new query, which compares contests
as 25-bit numbers: on PostgreSQL that query alone takes 1.0 s.

## Next

1. **Sales behavior.** How `collected_amt` moves with the accumulated prize, the day of
   the week, holidays and the Independence draws. This is where a real effect exists.
2. **The ball-frequency result.** The report's frequency test rejects a fair draw
   (adjusted p-value about 0.001 as of contest 3867), while odd/even, sums and runs look
   fair. Looking afterwards, the deviation sits mostly in the second half of the history.
   That split was chosen after seeing the data, so it is a lead, not a result. A follow-up
   should say up front what it tests (for example, changes of equipment or venue, via
   `location_nm` and dates) and correct for it. None of it would make a ball "due".
3. **Gaps.** Already backed by `gold.ball_gap` (current, max and average gap per
   ball) -- descriptive only, nothing left to compute here.

### Ground rules

- Draws are independent: past results say nothing about the next one, so none of this
  predicts the numbers. Report it as description and validation, never as a method.
- With 25 balls and thousands of draws some pattern will look significant by chance.
  Report p-values with a multiple-testing correction, and state how many things were
  tried.
- Machine learning fits the *money* (`collected_amt` from accumulated prize, weekday and
  holidays), not the draw. A model that "predicts" the balls should score exactly at
  chance, which is a useful sanity check in itself.

### Tooling

- `matplotlib` is a runtime dependency (the report's charts); the chi-square p-values come
  from a short exact function, so `scipy` is not needed. Add `statsmodels` to the `notebook`
  group when a notebook needs it
  (`uv add --group notebook ...`).
- Stay with pandas and SQL on DuckDB. PySpark would only add a JVM for a few thousand contests.
- [CLAUDE.md](CLAUDE.md) records these rules and the data caveats below, so every
  session with an AI assistant starts from them.

## Known data limits

- **The Caixa API cannot be reached from GitHub's hosted runners.** The Azion firewall in
  front of `caixa.gov.br` answers them with 403, even for the site's home page, with or
  without browser headers, while a machine in Brazil gets 200. Fetching has to run from
  Brazil, so data updates are manual. A self-hosted runner or a proxy in Brazil would work
  around it; a third-party mirror would not do, since `data/raw/` keeps exactly what the
  Caixa sent.

- **Locations exist only for the top tier.** The winning-municipalities list has no tier
  in the source. It exists for every contest with a 15-hit winner (3,367 of 3,867, as of
  contest 3867) and for none without, so the cube names it `tier_15_*`. That is an
  inference, not something the Caixa documents. Tiers 11 to 14 have no location data at
  all.
- **Municipality winners don't always add up.** Their sum differs from
  `tier_15_winner_qtty` in 79 contests (as of contest 3867), usually by a few units. The
  largest gap is contest 2034: the source reports 103 winners, but its municipalities
  add up to 43. Both are kept as the source sent them.
- **Some next-draw dates are wrong in the source.** `next_draw_dt` is kept as sent. Contest
  2581 (2022) gives a date in 2008, contest 845 one a week before its own draw and contest
  3715 the day of its own draw. In 13 contests (as of contest 3867) it is not the date the
  next contest was drawn on.
- **The price of a bet is not in the API.** It comes from the `bet_prices` seed, built
  from official acts and Caixa announcements. For 2009, 2014 and 2015 the source gives
  only a date, so the first contest at the new price is the first one drawn after it;
  the 2009 date has the weakest source. The number of bets is estimated as
  `collected_amt / bet_price_amt` in simple-bet equivalents.
- **Contest 3780 has half of the fixed prizes.** The prizes for 11, 12 and 13 hits are 2, 4
  and 10 times the price of a simple bet, but for this Independence draw (2026-09-15) the
  source sends R$ 3.50, R$ 7.00 and R$ 17.50 instead of R$ 7.00, R$ 14.00 and R$ 35.00. The
  reason is not confirmed, so the values are kept as sent. They lower the average return of a
  bet at the current price in the report: as of contest 3867 it is R$ 1.37, and it would be
  about R$ 1.39 with the usual prizes.
- **Money collected starts at contest 429.** Before it, `collected_amt` (and the
  special-draw and reserve columns) are 0 in the source, while the prize per tier is filled
  in, so the report's money sections start there.
- **Holidays come from BrasilAPI**, which lists everything as national, including
  Carnaval, Sexta-feira Santa, Páscoa and Corpus Christi. The seed is committed;
  `uv run lotofacil holidays` extends it (about once a year), and the
  `dim_date_years_have_holidays` test fails when a year is missing (next due in 2028).
  A holiday type
  column or a `business_day_flg` would need a decision on what counts.
- **Bronze text stays as the source sent it.** Upper-casing and accent stripping happen
  in silver, so bronze and silver text columns are deliberately different.
