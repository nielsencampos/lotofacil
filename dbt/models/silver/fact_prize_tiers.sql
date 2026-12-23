-- Silver fact: one row per (contest, prize tier). Column order mirrors
-- bronze.prize_tiers, minus prize_tier_description — that lives in
-- dim_prize_tier instead of being repeated on every row.
-- - fact_prize_tier_id is a deterministic numeric md5 of the grain (contest +
--   prize tier); the grain is tested as unique. See
--   dbt/macros/numeric_md5.sql.
-- - Thesaurus: winner_qtty is an integer (_qtty), prize_amt a decimal (_amt).
{{ config(tags=["fact"]) }}
with prize_tiers as (
    select
        contest_number,
        prize_tier_number,
        winner_count,
        prize_amount
    from {{ ref('prize_tiers') }}
),

dim_contest as (
    select
        dim_contest_id,
        contest_nbr
    from {{ ref('dim_contest') }}
),

dim_prize_tier as (
    select
        dim_prize_tier_id,
        prize_tier_nbr
    from {{ ref('dim_prize_tier') }}
)

select
    {{ numeric_md5(['c.dim_contest_id', 'dpt.dim_prize_tier_id']) }} as fact_prize_tier_id,
    c.dim_contest_id,
    dpt.dim_prize_tier_id,
    pt.winner_count as winner_qtty,
    pt.prize_amount as prize_amt
from prize_tiers as pt
inner join dim_contest as c on pt.contest_number = c.contest_nbr
inner join dim_prize_tier as dpt on pt.prize_tier_number = dpt.prize_tier_nbr
