-- Counts only. The significance test lives in analysis/ab_test.py (Phase 4).
-- Onboarding ends with the first session, so every user already has a final outcome.
select
    onboarding_variant,
    count(*) as users,
    count(*) filter (where completed_onboarding) as conversions,
    round(count(*) filter (where completed_onboarding)::numeric / count(*), 4) as conversion_rate
from {{ ref('int_onboarding_progress') }}
group by onboarding_variant
