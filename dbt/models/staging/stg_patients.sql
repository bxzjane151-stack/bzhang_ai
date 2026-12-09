with source as (
    select * 
    from {{ source('raw', 'patients') }}
)

select
    Id                          as patient_id,
    cast(BIRTHDATE as date)     as birth_date,
    cast(DEATHDATE as date)     as death_date,
    GENDER                      as gender,
    COUNTY                      as county
from source