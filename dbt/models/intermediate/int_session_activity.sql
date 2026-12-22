-- Turn the event stream into one row of counts per session.
with event_counts as (
    select
        session_id,
        count(*) filter (where event_type = 'message_sent') as message_count,
        count(*) filter (where event_type = 'help_resource_clicked') as help_click_count,
        bool_or(event_type = 'risk_flag_raised') as is_high_risk
    from {{ ref('stg_events') }}
    group by session_id
)

select
    sessions.session_id,
    sessions.user_id,
    sessions.started_at,
    sessions.ended_at,
    extract(epoch from sessions.ended_at - sessions.started_at)::int as duration_seconds,
    sessions.risk_score,
    -- Left join: a session whose events went missing should show up as zeros, not vanish.
    coalesce(event_counts.message_count, 0) as message_count,
    coalesce(event_counts.help_click_count, 0) as help_click_count,
    coalesce(event_counts.is_high_risk, false) as is_high_risk
from {{ ref('stg_sessions') }} as sessions
left join event_counts using (session_id)
