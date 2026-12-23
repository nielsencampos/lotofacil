-- Every _pct column in ball_frequency is a share of that window's total ball
-- picks across the 25 balls, so each column must sum to 100 (a small
-- tolerance absorbs the per-row rounding to 4 decimals). Returns the columns
-- that don't. A null share counts as 0, since unpivot would drop it. An empty
-- ball_frequency has no column to add up, so it returns a row of its own
-- instead of passing.
with ball_frequency as (
    select coalesce(columns('.*_pct'), 0)
    from {{ ref('ball_frequency') }}
),

shares as (
    unpivot ball_frequency
    on columns(*)
    into name column_nm value share_pct
)

select
    column_nm,
    sum(share_pct) as total_pct
from shares
group by column_nm
having abs(sum(share_pct) - 100) > 0.01
union all
select
    'no rows' as column_nm,
    null as total_pct
where not exists (select 1 from ball_frequency)
