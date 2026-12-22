-- An incremental model can silently miss late rows or number sessions wrongly.
-- Each user must have every session, numbered 1, 2, 3 with no gaps.
with expected as (
    select user_id, count(*) as sessions
    from {{ ref('stg_sessions') }}
    group by user_id
),

actual as (
    select user_id, count(*) as sessions, count(distinct session_number) as numbers,
        max(session_number) as last_number
    from {{ ref('fct_sessions') }}
    group by user_id
)

select *
from expected
left join actual using (user_id)
where actual.sessions is distinct from expected.sessions
    or actual.numbers is distinct from expected.sessions
    or actual.last_number is distinct from expected.sessions
