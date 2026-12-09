with source as (
    select * 
    from {{ source('raw', 'payers') }}
)

select
    Id          as payer_id,
    NAME        as payer_name,
    OWNERSHIP   as ownership
from source