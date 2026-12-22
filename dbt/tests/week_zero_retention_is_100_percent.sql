-- Everyone has a session at signup, so week 0 must be complete.
select *
from {{ ref('mart_retention_cohorts') }}
where weeks_since_signup = 0 and active_users != cohort_size
