-- Bronze reads every amount as decimal(18, 2), which would round a third decimal without a word.
-- The source has never sent one; this returns the contests where it does, before bronze changes
-- what the Caixa sent.
select contest_number
from {{ source('transient', 'raw') }}
where regexp_matches(payload::varchar, '"valor\w*": *-?[0-9]+(\.[0-9]{3}|[.0-9]*[eE])')
