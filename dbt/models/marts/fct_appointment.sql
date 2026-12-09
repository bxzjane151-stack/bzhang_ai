with appts as (
    select
        *,
        date_diff('day', cast(scheduled_at as date), appointment_date) as lead_time_days
    from {{ ref('stg_appointments') }}
)

select
    *,
    dayname(appointment_date)                        as appointment_weekday,
    case
        when lead_time_days = 0  then '0: same day'
        when lead_time_days <= 7 then '1: 1-7 days'
        when lead_time_days <= 30 then '2: 8-30 days'
        else                          '3: 31+ days'
    end                                              as lead_time_bucket,
    case
        when age < 18 then '0-17'
        when age < 40 then '18-39'
        when age < 65 then '40-64'
        else               '65+'
    end                                              as age_group
from appts
where lead_time_days >= 0