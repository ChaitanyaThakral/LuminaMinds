-- The flag comes from events and the score from sessions, so they can disagree if either breaks.
select session_id, risk_score, is_high_risk
from {{ ref('int_session_activity') }}
where is_high_risk != (risk_score >= {{ var('risk_threshold') }})
