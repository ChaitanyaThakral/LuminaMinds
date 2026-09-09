-- The last day we have data for. Someone who signed up yesterday has not had
-- 14 days to come back, so retention must know where the data stops.
select max(started_at)::date as last_observed_date
from {{ ref('stg_sessions') }}
