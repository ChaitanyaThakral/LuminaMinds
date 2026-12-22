-- One row per day and segment. Each user has one segment, so DAU can be summed
-- across segments. Ratios cannot: divide the summed counts instead.
with days as (
    select generate_series(min(session_date), max(session_date), interval '1 day')::date as activity_date
    from {{ ref('fct_sessions') }}
),

segments as (
    select distinct segment from {{ ref('stg_users') }}
),

activity as (
    select
        session_date as activity_date,
        segment,
        count(distinct user_id) as daily_active_users,
        count(*) as session_count,
        sum(message_count) as message_count
    from {{ ref('fct_sessions') }}
    group by session_date, segment
)

-- Every day and segment gets a row, so a quiet day is a 0 and not a gap in the chart.
select
    days.activity_date,
    segments.segment,
    coalesce(activity.daily_active_users, 0) as daily_active_users,
    coalesce(activity.session_count, 0) as session_count,
    coalesce(activity.message_count, 0) as message_count,
    round(activity.session_count::numeric / activity.daily_active_users, 3) as sessions_per_user,
    round(activity.message_count::numeric / activity.session_count, 3) as messages_per_session
from days
cross join segments
left join activity using (activity_date, segment)
