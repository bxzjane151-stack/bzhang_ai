with source as (
    select * 
    from {{ source('raw', 'encounters') }}
)
select
    Id                                   as encounter_id,
    PATIENT                              as patient_id,
    ORGANIZATION                         as organization_id,
    PAYER                                as payer_id,
    lower(ENCOUNTERCLASS)                as encounter_class,
    cast(START as timestamp)             as started_at,
    cast(STOP as timestamp)              as ended_at,
    cast(START as date)                  as encounter_date,
    DESCRIPTION                          as description,
    cast(TOTAL_CLAIM_COST as double)     as total_claim_cost,
    PROVIDER                             as provider_id
from source