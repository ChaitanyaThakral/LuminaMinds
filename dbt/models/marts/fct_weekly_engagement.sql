-- One row per calendar week (Monday start) and segment.
-- People rarely open the app twice in one day, so sessions per user only becomes
-- informative over a week. Weekly users cannot be summed from daily ones, because
-- someone active on 3 days is still 1 weekly user.
select
    date_trunc('week', session_date)::date as activity_week,
    segment,
    count(distinct user_id) as weekly_active_users,
    count(*) as session_count,
    sum(message_count) as message_count,
    round(count(*)::numeric / count(distinct user_id), 3) as sessions_per_user,
    round(sum(message_count)::numeric / count(*), 3) as messages_per_session
from {{ ref('fct_sessions') }}
group by date_trunc('week', session_date)::date, segment
