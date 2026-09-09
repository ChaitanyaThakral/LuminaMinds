with ranked as (
    select
        *,
        row_number() over (partition by user_id order by started_at, session_id) as session_number
    from {{ ref('int_session_activity') }}
)

select
    user_id,
    session_id as first_session_id,
    started_at as first_session_started_at,
    message_count as first_session_messages,
    message_count >= 5 as first_session_has_5_plus_messages
from ranked
where session_number = 1
