# Dataset links, download date, source

1. Medical Appointment No-Shows (Kaggle)
Link: https://www.kaggle.com/datasets/joniarroba/noshowappointments

*Summary:*  
- 110,527 rows and 14 variables. Include patientid, appointmentid, gender, scheduledday, appointmentday, age neighbourhood, scholarship etc.
- The data is good for analyzing real patient behavior and clear actions
- Limits:
One flat table from several medical centers in Vitoria, Brazil for 3 months(201604-201606). There's no encounter data.


2. Synthea (synthetic patient records)
Ready-made data: https://synthea.mitre.org/downloads
The sample data sets (<100MB) contain 100 or 1,000 patient records. Pick the CSV version. These samples cover all ages, not a Medicare population. They're fine for a quick start.

* Generate your own 65+ population (recommended for the ChenMed story):
Software: https://github.com/synthetichealth/synthea. Download synthea-with-dependencies.jar from the Releases page. You'll need Java installed; the README says which version.

*Summary:*  
- Simulated data for claims, encounters, organiziations, patients, transitions, conditions, medications and payors.  
- MCR population for value base care.  
- Data Preview:  
### 1. Patient count

| patients |
|---:|
| 8,064 |

### 2. Age range of living patients

| min_age | max_age |
|---:|---:|
| 65 | 89 |

### 3. Encounter types

| ENCOUNTERCLASS | n |
|---|---:|
| ambulatory | 201,269 |
| wellness | 81,595 |
| outpatient | 35,050 |
| urgentcare | 28,358 |
| emergency | 17,544 |
| inpatient | 14,782 |
| home | 4,104 |
| hospice | 2,957 |
| virtual | 1,755 |
| snf | 814 |

### 4. Payer names

| NAME |
|---|
| Medicare |
| Medicaid |
| Dual Eligible |
| Humana |
| Blue Cross Blue Shield |
| UnitedHealthcare |
| Aetna |
| Cigna Health |
| Anthem |
| NO_INSURANCE |  
