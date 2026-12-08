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
1. Simulated data for claims, encounters, organiziations, patients, transitions, conditions, medications and payors.
2. MCR population for value base care.