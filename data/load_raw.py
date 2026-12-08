import duckdb
from pathlib import Path

con = duckdb.connect("warehouse.duckdb")
con.execute("CREATE SCHEMA IF NOT EXISTS raw")

# No-show: one file -> one table
con.execute("""
    CREATE OR REPLACE TABLE raw.noshow_appointments AS
    SELECT * FROM read_csv_auto('data/raw/noshow/KaggleV2-May-2016.csv', all_varchar=true)
""")

# Synthea: one table per CSV
for f in Path("data/raw/synthea").glob("*.csv"):
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.synthea_{f.stem} AS
        SELECT * FROM read_csv_auto('{f.as_posix()}', all_varchar=true)
    """)

# Row-count check
tables = con.execute(
    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'raw'"
).fetchall()
for (t,) in tables:
    n = con.execute(f"SELECT COUNT(*) FROM raw.{t}").fetchone()[0]
    print(f"{t}: {n:,} rows")