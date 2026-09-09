-- Two marts report onboarding completion. They must give the same counts.
with funnel as (
    select
        onboarding_variant,
        sum(users_started) as users,
        sum(users_completed) as conversions
    from {{ ref('mart_onboarding_funnel') }}
    where step = 4
    group by onboarding_variant
)

select *
from funnel
full join {{ ref('mart_ab_test') }} as ab using (onboarding_variant)
where funnel.users is distinct from ab.users
    or funnel.conversions is distinct from ab.conversions
