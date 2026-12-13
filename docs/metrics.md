# Metric Catalog

Certified definitions. The agent may only answer using metrics in this file.
Reference date for all "as of" logic: `reference_date` dbt var.
Format rule: `##` headings are used ONLY for metric names (a test checks this).

---

# Domain 1: Appointments
Source: `fct_appointment` (Kaggle No-Shows, Brazil, 2016). Grain: one row per appointment.
Allowed breakdowns: appointment_date, lead_time_bucket, age_group, gender,
sms_received, appointment_weekday, neighbourhood, has_scholarship,
has_hypertension, has_diabetes.
Caveat: Data covers about 6 weeks (late April to early June 2016); April and June are
partial months. Compare monthly rates, not monthly counts. Too little history to forecast.

## appointments
- **Definition:** Number of scheduled appointments.
- **Formula:** count(appointment_id)
- **Also asked as:** appointment volume, how many visits were scheduled, number of bookings

## no_shows
- **Definition:** Appointments where the patient did not show up.
- **Formula:** count(appointment_id) where is_no_show = true
- **Also asked as:** how many patients missed appointments, number of missed appointments, no-show count

## no_show_rate
- **Definition:** Share of appointments that were no-shows.
- **Formula:** no_shows / appointments
- **Also asked as:** percent of patients who miss appointments, how often patients don't show up, missed appointment rate, no-show percentage, how often patients skip or skipped appointments, do reminders reduce no-shows
- **Caveats:**
  - Rises sharply with lead time (same day ≈ 4.6%, 8+ days ≈ 32%). Shows correlation, not cause.
  - SMS looks harmful overall but helpful within each lead-time bucket
    (Simpson's paradox). Always break SMS down by lead_time_bucket.

---

# Domain 2: Encounters
Source: `fct_encounters` (Synthea, synthetic 65+ population). Grain: one row per encounter.
Allowed breakdowns: encounter_date, encounter_class, organization, payer (as of visit),
Medicare status (as of visit), patient gender and county.
Caveat: Synthea assigns organization names loosely (e.g., an elementary school
shows ER visits). Treat organization breakdowns as illustrative only.

## encounters
- **Definition:** Number of encounters of any class.
- **Formula:** count(encounter_id)
- **Also asked as:** total visits, visit volume, number of patient visits of any type

## er_visits
- **Definition:** Emergency department encounters.
- **Formula:** count(encounter_id) where is_er_visit = true
- **Also asked as:** emergency room visits, ED visits, ER traffic, how many people go to the ER, emergency department volume

## er_visits_followup_eligible
- **Definition:** ER visits whose 7-day follow-up window ends on or before the reference date.
- **Formula:** count(encounter_id) where is_er_visit and is_followup_window_complete
- **Also asked as:** ER visits with a full 7-day window, denominator of the follow-up rate

## er_followups_7d
- **Definition:** Eligible ER visits followed by a primary care visit 1–7 days later.
- **Formula:** count(encounter_id) where is_er_visit and is_followup_window_complete and has_pc_followup_7d
- **Also asked as:** how many ER patients saw primary care afterward, number of ER visits with a follow-up

## er_followup_7d_rate
- **Definition:** Share of ER visits followed by a primary care visit within 7 days.
- **Formula:** er_followups_7d / er_visits_followup_eligible
- **Also asked as:** percent of ER patients who see a doctor within a week, post-ER follow-up rate, follow-up appointment after an ER visit, primary care after an emergency visit, care transition after ER
- **Rules:**
  - Follow-up window is days 1–7 after the ER visit. Same-day visits do not count.
  - Only ER visits whose 7-day window ends on or before the reference date are included.

---

# Domain 3: Members
Source: `dim_patient`. Grain: one row per patient, status as of reference date.

## active_medicare_members
- **Definition:** Patients alive and enrolled in Medicare on the reference date.
- **Formula:** count(patient_id) where is_alive_as_of_reference and is_medicare_as_of_reference
- **Also asked as:** how many Medicare members do we have, Medicare enrollment, Medicare membership, active members, covered population

---

# Projections (not certified)
Produced by `src/forecast.py`, never by the semantic layer. Always labeled "PROJECTION".
- Forecastable: er_visits, encounters. Totals only, 1–6 months ahead.
- Requires at least 24 complete months of history; an incomplete last month is dropped.
- Method chosen by the lowest backtest error (12 rolling forecasts); shown with an 80% range.
- Not forecastable: appointment metrics (about 6 weeks of data), rates, breakdowns, individuals.

---

# Out of scope (agent must decline)
- Combining appointments with encounters: different datasets, different patients.
- Individual patient lookups or individual-level predictions.
- Causal claims ("SMS causes fewer no-shows").
- Costs, revenue, or any metric not listed above.
- Forecasts other than the projections described above.