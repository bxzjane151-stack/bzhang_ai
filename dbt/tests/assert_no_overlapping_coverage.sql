select *
from (
    select
        patient_id,
        coverage_start_date,
        coverage_end_date,
        lead(coverage_start_date) over (
            partition by patient_id
            order by coverage_start_date, coverage_end_date
        ) as next_start_date
    from {{ ref('int_member_coverage') }}
)
where next_start_date < coverage_end_date