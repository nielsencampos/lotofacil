-- Silver fact: one row per (contest, draw position). Factless fact — it
-- just records which ball was drawn where, no numeric measure to carry.
-- - fact_ball_draw_id is a deterministic numeric md5 of the grain (contest +
--   position, deliberately NOT the ball: the ball is an attribute, so a
--   corrected result must not change the row's id); the grain is tested as
--   unique. See dbt/macros/numeric_md5.sql.
-- Joining to every dimension it references guarantees referential integrity
-- and build order.
{{ config(tags=["fact"]) }}
with ball_draws as (
    select
        contest_number,
        draw_order,
        ball_number
    from {{ ref('ball_draws') }}
),

dim_contest as (
    select
        dim_contest_id,
        contest_nbr
    from {{ ref('dim_contest') }}
),

dim_draw_position as (
    select
        dim_draw_position_id,
        draw_position_nbr
    from {{ ref('dim_draw_position') }}
),

dim_ball as (
    select
        dim_ball_id,
        ball_nbr
    from {{ ref('dim_ball') }}
)

select
    {{ numeric_md5(['c.dim_contest_id', 'p.dim_draw_position_id']) }} as fact_ball_draw_id,
    c.dim_contest_id,
    p.dim_draw_position_id,
    b.dim_ball_id
from ball_draws as bd
inner join dim_contest as c on bd.contest_number = c.contest_nbr
inner join dim_draw_position as p on bd.draw_order = p.draw_position_nbr
inner join dim_ball as b on bd.ball_number = b.ball_nbr
