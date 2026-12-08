import duckdb

con = duckdb.connect("warehouse.duckdb", read_only=True)

checks = {
    "1. Patient count": """
        SELECT COUNT(*) AS patients FROM raw.synthea_patients
    """,
    "2. Age range of living patients": """
        SELECT MIN(date_diff('year', CAST(birthdate AS DATE), current_date)) AS min_age,
               MAX(date_diff('year', CAST(birthdate AS DATE), current_date)) AS max_age
        FROM raw.synthea_patients
        WHERE deathdate IS NULL
    """,
    "3. Encounter types": """
        SELECT encounterclass, COUNT(*) AS n
        FROM raw.synthea_encounters
        GROUP BY 1 ORDER BY 2 DESC
    """,
    "4. Payer names": """
        SELECT name FROM raw.synthea_payers
    """,
}

for title, sql in checks.items():
    print(f"\n{title}")
    con.sql(sql).show()