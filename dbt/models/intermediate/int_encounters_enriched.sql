with encounters as (
    select * 
    from {{ ref('stg_encounters') }}
    where encounter_date >= date '{{ var("analysis_start_date") }}'
      and encounter_date <= date '{{ var("reference_date") }}'
),

patients as (
    select * 
    from {{ ref('stg_patients') }}
),

coverage as (
    select * 
    from {{ ref('int_member_coverage') }}
)

select
    e.encounter_id,
    e.patient_id,
    e.organization_id,
    e.provider_id,
    e.encounter_class,
    e.encounter_date,
    e.started_at,
    e.total_claim_cost,

    -- visit type flags
    e.encounter_class = 'emergency'                     as is_er_visit,
    e.encounter_class in ('wellness', 'ambulatory')     as is_primary_care_visit,

    -- age on the visit date
    extract(year from age(e.encounter_date, p.birth_date))   as age_at_encounter,

    -- coverage on the visit date
    c.payer_name                                        as payer_name_on_date,
    coalesce(c.is_medicare, false)                      as is_medicare_on_date

from encounters e
left join patients p
    on e.patient_id = p.patient_id
left join coverage c
    on  e.patient_id = c.patient_id
    and e.encounter_date >= c.coverage_start_date
    and e.encounter_date <  c.coverage_end_date