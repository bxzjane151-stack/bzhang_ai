with all_dates as (
    select cast(scheduled_at as date) as d 
    from {{ ref('fct_appointment') }}
    union all
    select appointment_date 
    from {{ ref('fct_appointment') }}
    union all
    select encounter_date 
    from {{ ref('fct_encounters') }}
),

bounds as (
    select
        date_trunc('year', min(d))                                   as start_date,
        -- cover the reference date + 7-day follow-up window, then round up to year end
        date_trunc('year', greatest(max(d), date '{{ var("reference_date") }}' + 7))
            + interval 1 year - interval 1 day                       as end_date
    from all_dates
)

select cast(unnest(generate_series(start_date, end_date, interval 1 day)) as date) as date_day
from bounds