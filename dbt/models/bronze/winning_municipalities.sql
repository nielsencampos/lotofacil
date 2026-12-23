-- Bronze layer: one row per (contest, winning municipality), straight from
-- listaMunicipioUFGanhadores, with proper types and English column names.
-- A contest with no 15-hit winner has an empty list, so it has no row here.
-- Dropped because they carry no information (the same in every row): `serie` and
-- `nomeFatansiaUL` (always an empty string) and `posicao` (always 1).
-- `winner_index` is the entry's position in the source array; it is what
-- makes a row unique, since `posicao` can't tell rows apart.
select
    contest_number,
    winner.key::integer + 1 as winner_index,
    winner.value ->> 'uf' as state,
    winner.value ->> 'municipio' as city,
    (winner.value ->> 'ganhadores')::integer as winner_count
from {{ source('transient', 'raw') }},
    lateral json_each(payload, '$.listaMunicipioUFGanhadores') as winner
