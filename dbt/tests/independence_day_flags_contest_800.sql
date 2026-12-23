-- Contest 800 (2012-09-06) was the first Lotofacil da Independencia draw, but
-- nothing in its own payload says so: dim_contest lists it by number (see the
-- evidence there). Fails if it is missing or loses independence_day_flg.
select 800 as contest_nbr
where not exists (
    select 1
    from {{ ref('dim_contest') }}
    where contest_nbr = 800 and independence_day_flg
)
