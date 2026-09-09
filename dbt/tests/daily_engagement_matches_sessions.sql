-- The daily totals must add back up to the session table.
with daily as (
    select sum(session_count) as sessions, sum(message_count) as messages
    from {{ ref('fct_daily_engagement') }}
),

detail as (
    select count(*) as sessions, sum(message_count) as messages
    from {{ ref('fct_sessions') }}
)

select *
from daily
cross join detail
where daily.sessions != detail.sessions or daily.messages != detail.messages
