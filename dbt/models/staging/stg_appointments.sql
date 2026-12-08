with source as (

    select * from {{ source('raw', 'noshow_appointments') }}

),

typed as (

    select
        cast(cast(AppointmentID as double) as bigint) as appointment_id,
        cast(cast(PatientId as double) as bigint)     as patient_id,
        Gender                                        as gender,
        cast(ScheduledDay as timestamp)               as scheduled_at,
        cast(AppointmentDay as date)                  as appointment_date,
        cast(Age as integer)                          as age,
        Neighbourhood                                 as neighbourhood,
        cast(Scholarship as integer) = 1              as has_scholarship,
        cast(Hipertension as integer) = 1             as has_hypertension,
        cast(Diabetes as integer) = 1                 as has_diabetes,
        cast(SMS_received as integer) = 1             as sms_received,
        "No-show" = 'Yes'                             as is_no_show
    from source

)

select *
from typed
where age >= 0