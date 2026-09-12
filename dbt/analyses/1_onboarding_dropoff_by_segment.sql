-- Where in onboarding do users drop off, by segment?
-- Both variants are combined here. The A/B test compares them separately.
with by_segment as (
    select
        segment,
        step,
        sum(users_reaching_step) as users_reaching_step,
        sum(users_dropped) as users_dropped
    from {{ ref('mart_onboarding_funnel') }}
    group by segment, step
)

select
    segment,
    step,
    users_reaching_step,
    users_dropped,
    round(100.0 * users_dropped / users_reaching_step, 1) as pct_dropped_at_step,
    -- 1 marks the step where the segment loses the largest share of people.
    rank() over (
        partition by segment order by users_dropped::numeric / users_reaching_step desc
    ) as worst_step_rank
from by_segment
order by segment, step
