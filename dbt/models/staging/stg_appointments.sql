select
    cast(AppointmentID as bigint)      as appointment_id,
    cast(PatientId as bigint)          as patient_id,
    Gender                             as gender,
    cast(ScheduledDay as timestamp)    as scheduled_at,
    cast(AppointmentDay as date)       as appointment_date,
    Age                                as age,
    Neighbourhood                      as neighbourhood,
    Scholarship = 1                    as has_scholarship,
    Hipertension = 1                   as has_hypertension,
    Diabetes = 1                       as has_diabetes,
    SMS_received = 1                   as sms_received,
    "No-show" = 'Yes'                  as is_no_show
from {{ source('raw', 'noshow_appointments') }}
where Age >= 0
;