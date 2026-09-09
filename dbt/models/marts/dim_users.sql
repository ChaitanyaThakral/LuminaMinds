with session_totals as (
    select
        user_id,
        count(*) as session_count,
        sum(message_count) as message_count,
        count(*) filter (where is_high_risk) as high_risk_session_count,
        max(started_at) as last_session_started_at
    from {{ ref('int_session_activity') }}
    group by user_id
),

second_session as (
    select user_id, started_at as second_session_started_at
    from {{ ref('fct_sessions') }}
    where session_number = 2
),

joined as (
    select
        users.user_id,
        users.signed_up_at,
        users.segment,
        users.onboarding_variant,
        onboarding.steps_completed as onboarding_steps_completed,
        onboarding.completed_onboarding,
        first_session.first_session_messages,
        first_session.first_session_has_5_plus_messages,
        totals.session_count,
        totals.message_count,
        totals.high_risk_session_count,
        totals.last_session_started_at,
        -- Null, not false, when we have not watched the user for long enough.
        -- Calling recent signups "lost" would make drop-off look worse than it is.
        case
            when users.signed_up_at::date + {{ var('return_window_days') }} <= observed.last_observed_date
                then coalesce(
                    second_session.second_session_started_at::date
                        <= users.signed_up_at::date + {{ var('return_window_days') }},
                    false
                )
        end as returned_within_window
    from {{ ref('stg_users') }} as users
    inner join {{ ref('int_onboarding_progress') }} as onboarding using (user_id)
    inner join {{ ref('int_user_first_session') }} as first_session using (user_id)
    inner join session_totals as totals using (user_id)
    left join second_session using (user_id)
    cross join {{ ref('int_observation_window') }} as observed
)

select
    *,
    -- 1 = least engaged tenth of users, 10 = most engaged tenth.
    -- user_id breaks ties so the result is the same on every run.
    ntile(10) over (order by message_count, user_id) as engagement_decile
from joined
