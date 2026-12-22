with ranked as (
    select
        *,
        row_number() over (partition by session_id order by _loaded_at) as copy_number
    from {{ source('raw', 'sessions') }}
)

select
    session_id,
    user_id,
    session_start_ts::timestamp as started_at,
    session_end_ts::timestamp as ended_at,
    risk_score::numeric(5, 4) as risk_score
from ranked
where copy_number = 1
