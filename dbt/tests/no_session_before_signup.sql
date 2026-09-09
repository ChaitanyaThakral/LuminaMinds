select sessions.session_id
from {{ ref('stg_sessions') }} as sessions
inner join {{ ref('stg_users') }} as users using (user_id)
where sessions.started_at < users.signed_up_at
