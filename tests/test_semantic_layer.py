import os
import subprocess
from pathlib import Path

import duckdb
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
DBT_DIR = ROOT / "dbt"
WAREHOUSE = ROOT / "warehouse.duckdb"   # adjust if yours lives elsewhere
TOL = 1e-6


def mf_query(tmp_path, metrics, group_by=None):
    """Run MetricFlow and return the result as a DataFrame."""
    out = tmp_path / "result.csv"
    cmd = ["mf", "query", "--metrics", ",".join(metrics), "--csv", str(out)]
    if group_by:
        cmd += ["--group-by", ",".join(group_by)]
    env = {**os.environ, "DBT_PROFILES_DIR": str(DBT_DIR),
           "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}   # Windows: emoji-safe output
    result = subprocess.run(cmd, cwd=DBT_DIR, env=env, capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    assert result.returncode == 0, f"mf failed:\n{result.stdout[-2000:]}\n{result.stderr[-2000:]}"
    return pd.read_csv(out)


def sql(query):

    """Independent hand-written SQL, read-only."""
    
    with duckdb.connect(str(WAREHOUSE), read_only=True) as con:
        return con.sql(query).df()


def test_no_show_rate_by_lead_time(tmp_path):
    mf = mf_query(tmp_path, ["no_show_rate"], ["appointment__lead_time_bucket"])
    expected = sql("""
        select lead_time_bucket as appointment__lead_time_bucket,
               avg(is_no_show::int) as expected
        from main.fct_appointment
        group by 1
    """)
    merged = mf.merge(expected, on="appointment__lead_time_bucket")
    assert len(merged) == len(expected) == 4
    assert (merged["no_show_rate"] - merged["expected"]).abs().max() < TOL


def test_er_followup_7d_rate(tmp_path):
    mf = mf_query(tmp_path, ["er_followup_7d_rate"])
    expected = sql("""
        select avg(has_pc_followup_7d::int)
        from main.fct_encounters
        where is_er_visit and is_followup_window_complete
    """).iloc[0, 0]
    assert abs(mf["er_followup_7d_rate"][0] - expected) < TOL


def test_active_medicare_members(tmp_path):
    mf = mf_query(tmp_path, ["active_medicare_members"])
    expected = sql("""
        select count(*)
        from main.dim_patient
        where is_alive_as_of_reference and is_medicare_as_of_reference
    """).iloc[0, 0]
    assert mf["active_medicare_members"][0] == expected


def test_catalog_matches_yaml():
    """Every metric in the YAML has a definition in docs/metrics.md, and vice versa."""
    metrics_yml = DBT_DIR / "models" / "semantic" / "_metrics.yml"
    yaml_names = {m["name"] for m in yaml.safe_load(metrics_yml.read_text(encoding="utf-8"))["metrics"]}
    doc_lines = (ROOT / "docs" / "metrics.md").read_text(encoding="utf-8").splitlines()
    doc_names = {line[3:].strip() for line in doc_lines if line.startswith("## ")}
    assert yaml_names == doc_names, f"Only in YAML: {yaml_names - doc_names} | Only in docs: {doc_names - yaml_names}"