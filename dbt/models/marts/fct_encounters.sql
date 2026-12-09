with enc as (
    select * from {{ ref('int_encounters_enriched') }}
)

select
    e.*,

    -- can we see the full 7 days after this visit?
    e.encounter_date + 7 <= date '{{ var("reference_date") }}'   as is_followup_window_complete,

    -- ER visits only: was there primary care 1–7 days later?
    case when e.is_er_visit then
        exists (
            select 1
            from enc pc
            where pc.patient_id = e.patient_id
              and pc.is_primary_care_visit
              and pc.encounter_date >  e.encounter_date
              and pc.encounter_date <= e.encounter_date + 7
        )
    end                                                           as has_pc_followup_7d

from enc e