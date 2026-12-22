-- dim_users uses inner joins, which would silently drop a user who has no session.
select users.user_id
from {{ ref('stg_users') }} as users
left join {{ ref('dim_users') }} as dim using (user_id)
where dim.user_id is null
