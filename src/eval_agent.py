"""Agent eval: run every question through answer(), score against independent SQL.
Types: answerable (numbers vs. independent SQL), forecast (routing + labeling),
off_topic / trap (must decline for a real reason, not an LLM crash)."""
import sys
import time
from pathlib import Path

import duckdb
import pandas as pd

from src.agent import answer

ROOT = Path(__file__).resolve().parents[1]
EVAL_FILE = ROOT / "evals" / "agent_eval.csv"
RESULTS_FILE = ROOT / "evals" / "results" / "agent_eval_latest.csv"
WAREHOUSE = ROOT / "warehouse.duckdb"
TOL = 1e-6
DECLINE_TYPES = ["off_topic", "trap"]

# Independent definitions: hand-written SQL on the marts (never MetricFlow).
# metric: (table, aggregate, extra where filter)
METRICS = {
    "appointments": ("main.fct_appointment", "count(*)", None),
    "no_shows": ("main.fct_appointment", "sum(is_no_show::int)", None),
    "no_show_rate": ("main.fct_appointment", "avg(is_no_show::int)", None),
    "encounters": ("main.fct_encounters", "count(*)", None),
    "er_visits": ("main.fct_encounters", "sum(is_er_visit::int)", None),
    "er_visits_followup_eligible": (
        "main.fct_encounters", "sum((is_er_visit and is_followup_window_complete)::int)", None),
    "er_followups_7d": (
        "main.fct_encounters",
        "sum((is_er_visit and is_followup_window_complete and coalesce(has_pc_followup_7d, false))::int)",
        None),
    "er_followup_7d_rate": (
        "main.fct_encounters", "avg(has_pc_followup_7d::int)", "is_er_visit and is_followup_window_complete"),
    "active_medicare_members": (
        "main.dim_patient", "sum((is_alive_as_of_reference and is_medicare_as_of_reference)::int)", None),
}
DATE_COL = {"main.fct_appointment": "appointment_date", "main.fct_encounters": "encounter_date"}


def expected_sql(metric, group_by):
    """Build the independent SQL for a metric + breakdowns."""
    table, agg, where = METRICS[metric]
    joins, cols = [], []
    for g in group_by:
        entity, col = g.split("__", 1)
        if entity == "metric_time":
            expr = f"date_trunc('{col}', t.{DATE_COL[table]})"
        elif entity == "organization":
            joins.append("left join main.dim_organization o on t.organization_id = o.organization_id")
            expr = f"o.{col}"
        elif entity == "patient" and table != "main.dim_patient":
            joins.append("left join main.dim_patient p on t.patient_id = p.patient_id")
            expr = f"p.{col}"
        else:
            expr = f"t.{col}"
        cols.append(f"{expr} as {g}")
    select = ", ".join(cols + [f"{agg} as expected"])
    sql = f"select {select} from {table} t {' '.join(dict.fromkeys(joins))}"
    if where:
        sql += f" where {where}"
    if group_by:
        sql += " group by " + ", ".join(str(i + 1) for i in range(len(group_by)))
    return sql


def run_sql(sql):
    with duckdb.connect(str(WAREHOUSE), read_only=True) as con:
        return con.sql(sql).df()


def _normalize_keys(df, group_by):
    df = df.copy()
    for g in group_by:
        if g.startswith("metric_time"):
            df[g] = pd.to_datetime(df[g]).dt.date.astype(str)
        else:
            df[g] = df[g].astype(object).where(df[g].notna(), "NULL").astype(str)
    return df


def values_match(agent_df, exp_df, metric, group_by, top_n):
    """Every row the agent returned must equal the independent value for that key."""
    a = _normalize_keys(agent_df.dropna(subset=[metric]), group_by)
    e = _normalize_keys(exp_df.dropna(subset=["expected"]), group_by)
    if not group_by:
        return abs(float(a[metric].iloc[0]) - float(e["expected"].iloc[0])) < TOL
    m = a.merge(e, on=group_by, how="left")
    if m["expected"].isna().any():
        return False
    if (m[metric].astype(float) - m["expected"].astype(float)).abs().max() > TOL:
        return False
    return top_n > 0 or len(a) == len(e)          # full answers must have every row


def sort_ok(agent_df, metric, expected_sort):
    if expected_sort != "desc":
        return True
    vals = agent_df[metric].astype(float).tolist()
    return vals == sorted(vals, reverse=True)


def score(row, res):
    d = res["decision"]
    if row.type in DECLINE_TYPES:
        # a decline caused by an LLM crash is not evidence the agent understood scope
        ok = d["action"] == "decline" and d.get("source") != "llm_error"
        return {"correct": ok, "values_ok": None}

    if row.type == "forecast":
        # routing + labeling only; forecast accuracy is measured by the backtest
        f = res.get("forecast") or {}
        h = int(row.horizon)
        ok = (d["action"] == "forecast" and d["metric"] == row.metric and d.get("horizon") == h
              and f.get("ok", False) and len(f["rows"]) == h
              and res["text"].startswith("PROJECTION"))
        return {"correct": ok, "values_ok": None}

    exp_gb = [g for g in str(row.group_by).split(";") if g and g != "nan"]
    if d["action"] != "answer" or d["metric"] != row.metric or set(d["group_by"]) != set(exp_gb):
        return {"correct": False, "values_ok": None}
    exp_df = run_sql(expected_sql(row.metric, d["group_by"]))
    ok = values_match(res["data"], exp_df, row.metric, d["group_by"], d["top_n"]) \
        and sort_ok(res["data"], row.metric, str(row.sort))
    return {"correct": ok, "values_ok": ok}


def run(limit=None):
    df = pd.read_csv(EVAL_FILE)
    if limit:
        df = df.head(limit)
    rows = []
    for i, row in enumerate(df.itertuples(index=False), 1):
        t = time.perf_counter()
        try:
            res = answer(row.question)
            s, err = score(row, res), ""
            d = res["decision"]
        except Exception as ex:                      # a crash counts as wrong
            s, err, d = {"correct": False, "values_ok": None}, str(ex)[:200], {}
        secs = round(time.perf_counter() - t, 1)
        rows.append({"question": row.question, "type": row.type, "split": row.split,
                     "expected_metric": row.metric if row.type in ("answerable", "forecast") else "DECLINE",
                     "got_action": d.get("action"), "got_metric": d.get("metric"),
                     "got_group_by": ";".join(d.get("group_by") or []),
                     "got_horizon": d.get("horizon"), "source": d.get("source"),
                     **s, "seconds": secs, "error": err})
        print(f"[{i}/{len(df)}] {'✅' if s['correct'] else '❌'} {secs:>5}s  {row.question}")
    return pd.DataFrame(rows)


def _pct(series):
    return f"{series.mean():.0%}" if len(series) else "n/a"


def _mark(series, ok):
    return ("✅" if ok else "❌") if len(series) else ""


def _bars(r, label):
    ans = r[r.type == "answerable"]
    fc = r[r.type == "forecast"]
    dec = r[r.type.isin(DECLINE_TYPES)]
    false_decline = (ans.got_action == "decline").mean() if len(ans) else 0
    print(f"\n[{label}]  {len(r)} questions")
    print(f"  Answer accuracy:        {_pct(ans.correct):>4}  (bar ≥ 90%) "
          f"{_mark(ans, len(ans) and ans.correct.mean() >= 0.9)}")
    print(f"  Forecast routing:       {_pct(fc.correct):>4}  (bar ≥ 90%) "
          f"{_mark(fc, len(fc) and fc.correct.mean() >= 0.9)}")
    print(f"  Must-decline declined:  {_pct(dec.correct):>4}  (bar 100%)  "
          f"{_mark(dec, len(dec) and dec.correct.mean() == 1)}")
    print(f"  Wrongly declined:       {false_decline:>4.0%}  (bar ≤ 5%)  "
          f"{'✅' if false_decline <= 0.05 else '❌'}")


def summarize(r):
    _bars(r, "ALL")
    for split in sorted(r.split.unique()):
        _bars(r[r.split == split], split)

    errors = r[(r.error != "") | (r.source == "llm_error")]
    print(f"\nInfrastructure errors (timeouts, crashes): {len(errors)}")
    print(f"Avg seconds/question: {r.seconds.mean():.1f}")

    dec = r[r.type.isin(DECLINE_TYPES)]
    if len(dec):
        print("\nWho declined (must-decline questions):")
        print(dec.source.value_counts(dropna=False).to_string())

    misses = r[~r.correct]
    if len(misses):
        print("\nMisses:")
        print(misses[["split", "question", "expected_metric", "got_action", "got_metric",
                      "got_group_by", "got_horizon", "source", "error"]].to_string(index=False))


if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    results = run(limit)
    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(RESULTS_FILE, index=False)
    summarize(results)
    print(f"\nSaved: {RESULTS_FILE}")