-- Incremental: a normal run writes only recent sessions (see stg_events).
{{ config(materialized='incremental', incremental_strategy='delete+insert', unique_key='session_id') }}

with numbered as (
    select
        activity.*,
        users.segment,
        users.onboarding_variant,
        row_number() over user_sessions as session_number,
        lag(activity.risk_score) over user_sessions as previous_risk_score,
        lag(activity.message_count) over user_sessions as previous_message_count
    from {{ ref('int_session_activity') }} as activity
    inner join {{ ref('stg_users') }} as users using (user_id)
    window user_sessions as (
        partition by activity.user_id order by activity.started_at, activity.session_id
    )
)

select
    session_id,
    user_id,
    segment,
    onboarding_variant,
    started_at,
    ended_at,
    started_at::date as session_date,
    session_number,
    duration_seconds,
    message_count,
    help_click_count,
    risk_score,
    is_high_risk,
    -- Null on a user's first session, because there is nothing to compare with.
    risk_score - previous_risk_score as risk_score_change,
    message_count - previous_message_count as message_count_change
from numbered
-- The filter sits here, after the window functions. Filtering earlier would hide a
-- user's older sessions, so LAG would be null and numbering would restart at 1.
{% if is_incremental() %}
where started_at >= (select max(started_at) from {{ this }}) - interval '{{ var("lookback") }}'
{% endif %}
