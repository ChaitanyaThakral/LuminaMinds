-- What % of users never come back after session 1?
-- Only users we watched for at least 14 days count, so recent signups are left out.
-- "no return in 14 days" is the headline. "never returned" uses all the data we have,
-- which gives early signups more time to come back than late ones.
select
    coalesce(segment, 'ALL USERS') as segment,
    count(*) as users_observed,
    round(100.0 * avg((not returned_within_window)::int), 1) as pct_no_return_in_14_days,
    round(100.0 * avg((session_count = 1)::int), 1) as pct_never_returned
from {{ ref('dim_users') }}
where returned_within_window is not null
group by grouping sets ((), (segment))
order by grouping(segment) desc, segment
