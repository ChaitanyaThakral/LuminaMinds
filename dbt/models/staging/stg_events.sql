-- Incremental: a normal run reads only recent events and replaces matching event_ids.
-- A full refresh rebuilds everything (make dbt-full).
{{ config(materialized='incremental', incremental_strategy='delete+insert', unique_key='event_id') }}

-- The tracker sometimes delivers an event twice with the same event_id. Keep one copy.
with ranked as (
    select
        *,
        row_number() over (partition by event_id order by _loaded_at) as copy_number
    from {{ source('raw', 'events') }}
    {% if is_incremental() %}
    where event_ts::timestamp
        >= (select max(occurred_at) from {{ this }}) - interval '{{ var("lookback") }}'
    {% endif %}
)

select
    event_id,
    user_id,
    session_id,
    event_type,
    event_ts::timestamp as occurred_at,
    -- Only onboarding events have a step, so this is null for every other type.
    (properties::jsonb ->> 'step')::int as onboarding_step
from ranked
where copy_number = 1
