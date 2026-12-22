-- Which segment has the most high-risk sessions per active user?
-- Everyone has at least one session, so every user counts as active.
select
    segment,
    count(*) as active_users,
    sum(high_risk_session_count) as high_risk_sessions,
    round(sum(high_risk_session_count)::numeric / count(*), 3) as high_risk_sessions_per_user,
    -- Checks whether a few people drive the total or the risk is spread out.
    round(100.0 * avg((high_risk_session_count > 0)::int), 1) as pct_users_with_any
from {{ ref('dim_users') }}
group by segment
order by high_risk_sessions_per_user desc
