with ranked as (
    select
        *,
        row_number() over (partition by user_id order by _loaded_at) as copy_number
    from {{ source('raw', 'users') }}
)

select
    user_id,
    signup_ts::timestamp as signed_up_at,
    segment,
    onboarding_variant
from ranked
where copy_number = 1
