with source as (
    select * 
    from {{ source('raw', 'payer_transitions') }}
)

select
    PATIENT                          as patient_id,
    PAYER                            as payer_id,
    cast(START_DATE as date)         as coverage_start_date,
    cast(END_DATE as date)           as coverage_end_date
from source
where cast(START_DATE as date) < cast(END_DATE as date)