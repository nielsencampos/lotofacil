-- Bronze layer: one row per (contest, draw position), straight from
-- dezenasSorteadasOrdemSorteio. Typed so it joins cleanly to the ball_names
-- and ball_orders dictionaries.
select
    contest_number,
    ball_draw.key::integer + 1 as draw_order,
    (ball_draw.value ->> '$')::integer as ball_number
from {{ source('transient', 'raw') }},
    lateral json_each(payload, '$.dezenasSorteadasOrdemSorteio') as ball_draw
