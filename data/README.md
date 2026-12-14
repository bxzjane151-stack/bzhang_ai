# Data: sources, placement and reproduction

Raw data is **not** committed (see `.gitignore`). Follow these steps to rebuild `warehouse.duckdb`.

## 1. Medical Appointment No-Shows (Kaggle)
Link: https://www.kaggle.com/datasets/joniarroba/noshowappointments

**Put the file here:** `data/raw/noshow/KaggleV2-May-2016.csv`

*Summary:*
- 110,527 rows and 14 variables: patient id, appointment id, gender, scheduled day, appointment day, age, neighbourhood, scholarship, etc.
- Good for analyzing real patient behavior and clear actions.
- Limits: one flat table from several medical centers in Vitória, Brazil, covering about 6 weeks (late April to early June 2016). No encounter data.

## 2. Synthea (synthetic patient records)
Software: https://github.com/synthetichealth/synthea. Download `synthea-with-dependencies.jar` from the Releases page (needs Java; see its README for the version).

**Command form used for this project** (65+ Florida population, CSV export):
```
java -jar synthea-with-dependencies.jar -a 65-89 -p <population> Florida --exporter.csv.export true
```
This run produced 8,064 patient records (see the preview below). The exact `-p` value and random seed
were not recorded, so regenerating will give slightly different counts and metric values.
Add `-s <seed>` to make a future run exactly reproducible.

**Put the CSVs here:** `data/raw/synthea/*.csv` (patients, encounters, organizations, payers, payer_transitions, providers, …)

*Summary:*
- Simulated claims, encounters, organizations, patients, payer transitions, conditions, medications and payers.
- A Medicare-age population for value-based care analysis.
- Analysis window used by the metrics: 2024-01-01 to 2026-11-30 (`dbt/dbt_project.yml` vars).

*Data preview (this project's run):*

**Patient count**

| patients |
|---:|
| 8,064 |

**Age range of living patients**

| min_age | max_age |
|---:|---:|
| 65 | 89 |

**Encounter types**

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

**Payer names**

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

## 3. Load into DuckDB
From the repo root:
```
python data/load_raw.py
```
This creates `warehouse.duckdb` with a `raw` schema (all columns as text) and prints row counts.