-- Each contest draws 15 distinct balls, and balls_sorted must be exactly
-- balls_draw_order in ascending order. Returns the contests that break it.
select contest_nbr
from {{ ref('cube_contest') }}
where
    len(balls_draw_order) <> 15
    or len(balls_sorted) <> 15
    or (select count(distinct ball) from unnest(balls_draw_order) as t (ball)) <> 15
    or balls_sorted
    <> (select array_agg(ball order by ball) from unnest(balls_draw_order) as t (ball))
