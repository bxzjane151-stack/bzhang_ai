with patients as (
    select * from {{ ref('stg_patients') }}
),

coverage as (
    select * from {{ ref('int_member_coverage') }}
)

select
    p.patient_id,
    p.gender,
    p.county,
    p.birth_date,
    p.death_date,
    date '{{ var("reference_date") }}'  as as_of_date,
    extract(year from age(date '{{ var("reference_date") }}', p.birth_date)) as age_as_of_reference,
    p.death_date is null
        or p.death_date > date '{{ var("reference_date") }}'                   as is_alive_as_of_reference,
    c.payer_name                                                                as payer_name_as_of_reference,
    coalesce(c.is_medicare, false)                                              as is_medicare_as_of_reference
from patients p
left join coverage c
    on  p.patient_id = c.patient_id
    and date '{{ var("reference_date") }}' >= c.coverage_start_date
    and date '{{ var("reference_date") }}' <  c.coverage_end_date