-- Contest numbers run from 1 with no gaps. A hole (a contest never fetched) would quietly
-- shift every "last N contests" window in ball_frequency and every gap in ball_gap, so this
-- returns each missing contest number.
with

dim_contest as (
    select dim_contest_id
    from {{ ref('dim_contest') }}
)

select expected.contest_nbr
from
    generate_series(
        1, (select max(dim_contest_id) from dim_contest)
    ) as expected (contest_nbr)
where expected.contest_nbr not in (select dim_contest_id from dim_contest)
