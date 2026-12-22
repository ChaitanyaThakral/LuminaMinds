-- Start from users, not events, so people who finished no steps are still counted.
select
    users.user_id,
    users.segment,
    users.onboarding_variant,
    -- Steps can only be done in order, so the highest step is also the number finished.
    coalesce(max(events.onboarding_step), 0) as steps_completed,
    coalesce(max(events.onboarding_step), 0) = 4 as completed_onboarding
from {{ ref('stg_users') }} as users
left join {{ ref('stg_events') }} as events
    on events.user_id = users.user_id
    and events.event_type = 'onboarding_step_completed'
group by users.user_id, users.segment, users.onboarding_variant
