-- The prize for 11 hits is fixed at twice the price of a simple bet, and it comes from the API
-- while the price comes from the bet_prices seed. A price change missing from the seed would
-- quietly give a wrong number of bets in the report, so this returns the contests where the two
-- disagree: add the new price to dbt/seeds/bet_prices.csv. Contest 3780 is the one exception: the
-- source sends half of the usual fixed prizes for it (see the known data limits in ROADMAP.md).
select
    c.contest_nbr,
    s.bet_price_amt,
    pt.prize_amt as tier_11_prize_amt
from {{ ref('fact_contest_summary') }} as s
inner join {{ ref('dim_contest') }} as c on s.dim_contest_id = c.dim_contest_id
inner join {{ ref('fact_prize_tiers') }} as pt on s.dim_contest_id = pt.dim_contest_id
where
    pt.dim_prize_tier_id = 11
    and pt.winner_qtty > 0
    and pt.prize_amt <> 2 * s.bet_price_amt
    and c.contest_nbr <> 3780
