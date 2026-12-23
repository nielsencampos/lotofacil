-- Silver dimension: one row per ball number (1-25), from the ball_names
-- dictionary (bronze number -> ball_nbr, name -> ball_nm, so it's
-- unambiguous next to dim_draw_position's name).
{{ config(tags=["dim"]) }}
with ball_names as (
    select
        number,
        name
    from {{ ref('ball_names') }}
)

select
    number as dim_ball_id,
    number as ball_nbr,
    name as ball_nm
from ball_names
