-- Sessions add up across days, so both engagement marts must agree on each week's total.
with daily as (
    select date_trunc('week', activity_date)::date as activity_week, segment, sum(session_count) as sessions
    from {{ ref('fct_daily_engagement') }}
    group by date_trunc('week', activity_date)::date, segment
)

select *
from daily
full join {{ ref('fct_weekly_engagement') }} as weekly using (activity_week, segment)
where coalesce(daily.sessions, 0) != coalesce(weekly.session_count, 0)
