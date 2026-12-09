with source as (
    select * 
    from {{ source('raw', 'providers') }}
)

select
    Id              as provider_id,
    ORGANIZATION    as organization_id,
    SPECIALITY      as specialty
from source