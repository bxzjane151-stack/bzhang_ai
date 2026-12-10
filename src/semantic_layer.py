"""Semantic layer client: the agent's only way to get numbers."""
import os
import subprocess
import tempfile
from pathlib import Path

from numpy import sort
import pandas as pd
from torch import sort
import yaml

ROOT = Path(__file__).resolve().parents[1]
DBT_DIR = ROOT / "dbt"
METRICS_YML = DBT_DIR / "models" / "semantic" / "_metrics.yml"

TIME = ["metric_time__month", "metric_time__year"]

# Whitelist: which metrics exist, and which breakdowns each domain allows.
DOMAINS = {
    "appointments": {
        "metrics": ["appointments", "no_shows", "no_show_rate"],
        "group_by": TIME + [f"appointment__{d}" for d in [
            "lead_time_bucket", "age_group", "gender", "sms_received", "appointment_weekday",
            "neighbourhood", "has_scholarship", "has_hypertension", "has_diabetes"]],
    },
    "encounters": {
        "metrics": ["encounters", "er_visits", "er_visits_followup_eligible",
                    "er_followups_7d", "er_followup_7d_rate"],
        "group_by": TIME + ["encounter__encounter_class", "encounter__payer_name_on_date",
                            "encounter__is_medicare_on_date", "organization__organization_name",
                            "patient__gender", "patient__county"],
    },
    "members": {
        "metrics": ["active_medicare_members"],
        "group_by": ["patient__gender", "patient__county", "patient__payer_name_as_of_reference"],
    },
}


def _run_mf(args):
    env = {**os.environ, "DBT_PROFILES_DIR": str(DBT_DIR),
           "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run(["mf", *args], cwd=DBT_DIR, env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"MetricFlow failed:\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    return r.stdout


def _domain_of(metric):
    for domain, cfg in DOMAINS.items():
        if metric in cfg["metrics"]:
            return domain
    raise ValueError(f"Unknown metric '{metric}'. Allowed: {[m['name'] for m in list_metrics()]}")


def _extract_sql(stdout):
    lines = stdout.splitlines()
    start = next((i + 1 for i, l in enumerate(lines) if "SQL" in l and "--explain" in l), 0)
    return "\n".join(lines[start:]).strip()


def list_metrics():
    """Approved metrics with label, description and allowed breakdowns."""
    defs = yaml.safe_load(METRICS_YML.read_text(encoding="utf-8"))["metrics"]
    out = []
    for m in defs:
        domain = next(d for d, cfg in DOMAINS.items() if m["name"] in cfg["metrics"])
        out.append({"name": m["name"], "label": m["label"], "description": m["description"],
                    "domain": domain, "allowed_group_by": DOMAINS[domain]["group_by"]})
    return out


def query_metric(metric, group_by=None, limit=None, sort="natural"):
    """Validate the request, run it through MetricFlow, return data + SQL
    sort: 'natural' (by breakdown), 'desc' / 'asc' (by metric value)"""
    group_by = group_by or []
    domain = _domain_of(metric)
    bad = [g for g in group_by if g not in DOMAINS[domain]["group_by"]]
    if bad:
        raise ValueError(f"Breakdown(s) {bad} not allowed for '{metric}'. "
                         f"Allowed: {DOMAINS[domain]['group_by']}")

    args = ["query", "--metrics", metric]
    if group_by:
        order = {"desc": f"-{metric}", "asc": metric}.get(sort, ",".join(group_by))
        args += ["--group-by", ",".join(group_by), "--order", order]
    if limit:
        args += ["--limit", str(limit)]

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "result.csv"
        _run_mf(args + ["--csv", str(out)])
        data = pd.read_csv(out)
    sql = _extract_sql(_run_mf(args + ["--explain"]))

    return {"metric": metric, "domain": domain, "group_by": group_by, "data": data, "sql": sql}