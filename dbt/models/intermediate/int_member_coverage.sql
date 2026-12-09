with coverage as (
    select * 
    from {{ ref('stg_payer_transitions') }}
),

payers as (
    select * 
    from {{ ref('stg_payers') }}
)

select
    c.patient_id,
    c.payer_id,
    p.payer_name,
    p.payer_name in ('Medicare', 'Dual Eligible')   as is_medicare,
    c.coverage_start_date,
    c.coverage_end_date      -- exclusive: covered while date < end
from coverage c
left join payers p
    on c.payer_id = p.payer_id