# Metric definitions (v1)

## Global settings
- Reference date: 2026-11-30. All "as of" logic uses this fixed date, never current_date, so results are reproducible.
- Analysis window: 2024-01-01 to 2026-11-30. Older history stays in staging but is not used by metrics.
- Both are set once in dbt_project.yml (vars: reference_date, analysis_start_date).

## Date interval convention
- Coverage periods are half-open: a patient is covered on date d when
  coverage_start_date <= d < coverage_end_date
- Why: in the source data, one period ends on the same day the next
  begins. Counting the end date would put that day in two periods and
  double-count the member.
- Enforced by test: assert_no_overlapping_coverage

## ER visit
- Rule: encounter_class = 'emergency'
- Excludes: urgentcare (different level of care)

## Primary care visit
- Rule: encounter_class in ('wellness', 'ambulatory')
- Excludes: virtual (v1 decision; revisit later)
- Limitation: all providers are GENERAL PRACTICE, so specialty can't define primary care

## Medicare member (as of a date)
- Rule: patient has a coverage row where payer_name in ('Medicare', 'Dual Eligible') 
  and coverage_start_date <= date < coverage_end_date
  Coverage rows with start date >= end date are dropped at staging, since they cover zero days under the half open rule
- Dual Eligible = Medicare + Medicaid; included on purpose
- Limitation: Medicare Advantage plans are not identifiable
  (private payers like Humana have no MA flag)

## Active member (as of a date)
- Rule: Medicare member on that date AND alive on that date
  (death_date is null or death_date > date)
- Deceased patients are kept in the data: their visits before death still count toward utilization metrics

## No-show rate
- Rule: no-show appointments / all appointments, from fct_appointments
- Domain dates: 2016 only (Kaggle data); not affected by reference_date
- Excludes: N rows where appointment date is before booking date