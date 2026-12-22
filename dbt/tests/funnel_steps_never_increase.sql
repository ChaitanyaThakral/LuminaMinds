-- You cannot finish step 3 without finishing step 2.
select *
from {{ ref('mart_onboarding_funnel') }}
where users_completed > users_reaching_step
