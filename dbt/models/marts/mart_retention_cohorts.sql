-- Weekly signup cohorts by weeks since signup. Week 0 is a user's first 7 days,
-- counted from their own signup date.
with users as (
    select
        user_id,
        signed_up_at::date as signup_date,
        date_trunc('week', signed_up_at)::date as cohort_week
    from {{ ref('stg_users') }}
),

cohorts as (
    select cohort_week, count(*) as cohort_size
    from users
    group by cohort_week
),

active_users as (
    select
        users.cohort_week,
        (sessions.session_date - users.signup_date) / 7 as weeks_since_signup,
        count(distinct users.user_id) as active_users
    from users
    inner join {{ ref('fct_sessions') }} as sessions using (user_id)
    group by users.cohort_week, (sessions.session_date - users.signup_date) / 7
),

-- Keep a cell only if every member of the cohort has lived through that whole week.
-- The last person joins on day 6 of the cohort week, and week w ends 7w + 6 days later.
complete_cells as (
    select cohorts.cohort_week, cohorts.cohort_size, week_number as weeks_since_signup
    from cohorts
    cross join {{ ref('int_observation_window') }} as observed
    cross join generate_series(0, 52) as week_number
    where cohorts.cohort_week + 6 + 7 * week_number + 6 <= observed.last_observed_date
)

select
    cells.cohort_week,
    cells.weeks_since_signup,
    cells.cohort_size,
    coalesce(active_users.active_users, 0) as active_users,
    round(coalesce(active_users.active_users, 0)::numeric / cells.cohort_size, 4) as retention_rate
from complete_cells as cells
left join active_users using (cohort_week, weeks_since_signup)
