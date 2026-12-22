-- One row per variant, segment and step.
with steps as (
    select generate_series(1, 4) as step
),

counts as (
    select
        progress.onboarding_variant,
        progress.segment,
        steps.step,
        count(*) as users_started,
        count(*) filter (where progress.steps_completed >= steps.step) as users_completed
    from {{ ref('int_onboarding_progress') }} as progress
    cross join steps
    group by progress.onboarding_variant, progress.segment, steps.step
),

with_previous as (
    select
        *,
        -- Before step 1 comes signup, so step 1 is compared with everyone who started.
        coalesce(
            lag(users_completed) over (partition by onboarding_variant, segment order by step),
            users_started
        ) as users_reaching_step
    from counts
)

select
    onboarding_variant,
    segment,
    step,
    users_started,
    users_reaching_step,
    users_completed,
    users_reaching_step - users_completed as users_dropped,
    round(users_completed::numeric / nullif(users_reaching_step, 0), 4) as step_conversion_rate,
    round(users_completed::numeric / users_started, 4) as overall_conversion_rate
from with_previous
