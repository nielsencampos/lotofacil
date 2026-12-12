-- Warns when two contests drew the same 15 balls. That is not an error: with
-- N contests the expected number of identical pairs is
-- N * (N - 1) / 2 / C(25, 15), about 2.3 for 3,852 contests, so the first one
-- is only a matter of time. It is worth a look (and a line in the report) when
-- it happens, not a failed build.
{{ config(severity="warn") }}

select
    contest_a_nbr,
    contest_b_nbr
from {{ ref('similar_contests') }}
where shared_ball_qtty = 15
