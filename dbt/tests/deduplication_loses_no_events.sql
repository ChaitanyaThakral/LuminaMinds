-- Staging should drop repeated copies only, never a distinct event.
select raw_events.event_id
from {{ source('raw', 'events') }} as raw_events
left join {{ ref('stg_events') }} as staged using (event_id)
where staged.event_id is null
