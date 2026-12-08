# Dataset links, download date, source

1. Medical Appointment No-Shows (Kaggle)
Link: https://www.kaggle.com/datasets/joniarroba/noshowappointments

*Summary:*  
- 110,527 rows and 14 variables. Include patientid, appointmentid, gender, scheduledday, appointmentday, age neighbourhood, scholarship etc.
- The data is good for analyzing real patient behavior and clear actions
- Limits:
One flat table from several medical centers in Vitoria, Brazil for 3 months. There's no encounter data.


2. Synthea (synthetic patient records)
Ready-made data: https://synthea.mitre.org/downloads
The sample data sets (<100MB) contain 100 or 1,000 patient records. Pick the CSV version. These samples cover all ages, not a Medicare population. They're fine for a quick start.

* Generate your own 65+ population (recommended for the ChenMed story):
Software: https://github.com/synthetichealth/synthea. Download synthea-with-dependencies.jar from the Releases page. You'll need Java installed; the README says which version.

*Summary:*  
- Simulated data for claims, encounters, organiziations, patients, transitions, conditions, medications and payors.  
- MCR population for value base care.  
- Data Preview:  

1. Patient count
┌──────────┐
│ patients │
│  int64   │
├──────────┤
│     8064 │
└──────────┘


2. Age range of living patients
┌─────────┬─────────┐
│ min_age │ max_age │
│  int64  │  int64  │
├─────────┼─────────┤
│      65 │      89 │
└─────────┴─────────┘


3. Encounter types
┌────────────────┬────────┐
│ ENCOUNTERCLASS │   n    │
│    varchar     │ int64  │
├────────────────┼────────┤
│ ambulatory     │ 201269 │
│ wellness       │  81595 │
│ outpatient     │  35050 │
│ urgentcare     │  28358 │
│ emergency      │  17544 │
│ inpatient      │  14782 │
│ home           │   4104 │
│ hospice        │   2957 │
│ virtual        │   1755 │
│ snf            │    814 │
└────────────────┴────────┘
  10 rows       2 columns


4. Payer names
┌────────────────────────┐
│          NAME          │
│        varchar         │
├────────────────────────┤
│ Medicare               │
│ Medicaid               │
│ Dual Eligible          │
│ Humana                 │
│ Blue Cross Blue Shield │
│ UnitedHealthcare       │
│ Aetna                  │
│ Cigna Health           │
│ Anthem                 │
│ NO_INSURANCE           │
└────────────────────────┘
         10 rows        