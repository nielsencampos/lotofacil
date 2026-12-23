-- Bronze layer: one row per (contest, prize tier), straight from
-- listaRateioPremio, with proper types and English column names.
-- prize_tier_number is the number of hits that wins the tier (15, 14, ..., 11),
-- read from the text of descricaoFaixa ("15 acertos") instead of using the
-- source's ordinal `faixa` (1..5), which maps 1:1 to it (1 = 15 hits ... 5 =
-- 11 hits, in every row) and so is not kept.
select
    contest_number,
    regexp_extract(tier.value ->> 'descricaoFaixa', '[0-9]+')::integer as prize_tier_number,
    tier.value ->> 'descricaoFaixa' as prize_tier_description,
    (tier.value ->> 'numeroDeGanhadores')::integer as winner_count,
    (tier.value ->> 'valorPremio')::decimal(18, 2) as prize_amount
from {{ source('transient', 'raw') }},
    lateral json_each(payload, '$.listaRateioPremio') as tier
