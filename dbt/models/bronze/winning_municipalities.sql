-- Bronze layer: one row per (contest, winning municipality), straight from
-- listaMunicipioUFGanhadores, with proper types and English column names.
-- A contest with no 15-hit winner has an empty list, so it has no row here.
-- Dropped because they carry no information (the same in every row): `serie` and
-- `nomeFatansiaUL` (always an empty string) and `posicao` (always 1).
-- `winner_index` is the entry's position in the source array; it is what
-- makes a row unique, since `posicao` can't tell rows apart.
{{ config(post_hook=[
    "alter table {{ this }} drop constraint if exists {{ this.identifier }}_pkey",
    "alter table {{ this }} add primary key (contest_number, winner_index)"
]) }}
select
    contest_number,
    winner.ordinality::integer as winner_index,
    winner.value ->> 'uf' as state,
    winner.value ->> 'municipio' as city,
    (winner.value ->> 'ganhadores')::integer as winner_count
from {{ source('transient', 'raw') }},
    lateral jsonb_array_elements(payload -> 'listaMunicipioUFGanhadores')
    with ordinality as winner (value, ordinality)
