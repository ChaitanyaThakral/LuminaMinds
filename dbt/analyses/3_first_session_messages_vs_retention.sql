-- Do users whose first session has 5+ messages retain better, and by how much?
-- This is a comparison, not an experiment: people chose how much to write, so it
-- does not prove that getting someone to 5 messages would make them return.
with rates as (
    select
        first_session_has_5_plus_messages,
        count(*) as users_observed,
        count(*) filter (where returned_within_window) as users_returned,
        avg(returned_within_window::int) as return_rate
    from {{ ref('dim_users') }}
    where returned_within_window is not null
    group by first_session_has_5_plus_messages
)

select
    case when first_session_has_5_plus_messages then '5+ messages' else '1-4 messages' end
        as first_session,
    users_observed,
    users_returned,
    round(100 * return_rate, 1) as pct_returned_in_14_days,
    -- Each group's rate divided by the 1-4 message group's rate (false sorts first).
    round(return_rate / first_value(return_rate) over (order by first_session_has_5_plus_messages), 2)
        as ratio_vs_1_to_4
from rates
order by first_session_has_5_plus_messages
