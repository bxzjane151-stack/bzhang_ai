"""Look at monthly history before choosing forecast methods."""
from pathlib import Path
import duckdb
import pandas as pd
from src.semantic_layer import query_metric

ROOT = Path(__file__).resolve().parents[1]
pd.set_option("display.width", 200)

for metric in ["er_visits", "encounters"]:
    df = query_metric(metric, ["metric_time__month"])["data"]
    df["metric_time__month"] = pd.to_datetime(df["metric_time__month"])
    df = df.sort_values("metric_time__month")
    print(f"\n=== {metric} ===")
    print(f"months with data: {len(df)}   "
          f"from {df.metric_time__month.iloc[0]:%Y-%m} to {df.metric_time__month.iloc[-1]:%Y-%m}")
    print("\nby year (last 15 years):")
    print(df.groupby(df.metric_time__month.dt.year)[metric].sum().tail(15).to_string())
    print("\nlast 30 months:")
    print(df.tail(30).to_string(index=False))

with duckdb.connect(str(ROOT / "warehouse.duckdb"), read_only=True) as con:
    print("\nencounter date range:")
    print(con.sql("select min(encounter_date) as first, max(encounter_date) as last "
                  "from main.fct_encounters"))