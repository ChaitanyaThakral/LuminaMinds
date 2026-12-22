select events.event_id
from {{ ref('stg_events') }} as events
inner join {{ ref('stg_sessions') }} as sessions using (session_id)
where events.occurred_at not between sessions.started_at and sessions.ended_at
    or events.user_id != sessions.user_id
