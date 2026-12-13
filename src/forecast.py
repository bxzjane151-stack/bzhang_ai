"""Forecast tool: labeled projections for metrics with enough history.
A projection is NOT a certified metric: every result shows its method,
backtest error and range. History comes from the semantic layer."""
import calendar
import re
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from src.semantic_layer import query_metric

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "warehouse.duckdb"

FORECASTABLE = {"er_visits": ("main.fct_encounters", "encounter_date"),
                "encounters": ("main.fct_encounters", "encounter_date")}
APPOINTMENT_METRICS = {"appointments", "no_shows", "no_show_rate"}
MIN_MONTHS = 24      # history needed before forecasting at all
MIN_TRAIN = 12       # seasonal naive needs a full prior year
MAX_HORIZON = 6
DEFAULT_HORIZON = 3
N_TEST = 12          # backtest over the last 12 months


# ---------- intent: is this a forecast question, and for how long? ----------

FORECAST_INTENT = [r"\bforecast", r"\bpredict", r"\bproject(ion|ed)?\b", r"\bexpect(ed)?\b",
                   r"\bnext (month|quarter|year|\d+ months?)\b", r"\bcoming (month|quarter)s?\b",
                   r"\bupcoming\b", r"\bwill (there|we)\b"]
INDIVIDUAL = [r"\bwhich (members|patients)\b", r"\bwho (will|is likely)\b", r"\blikely\b", r"\brisk\b"]
BREAKDOWN_ASK = r"\b(?:by|per|for each|broken down by)\s+([a-z]+)"
TIME_WORDS = {"month", "months", "quarter", "quarters", "week", "weeks", "year", "years"}
WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "twelve": 12}


def detect_forecast(question):
    """None if not a forecast question; else {'horizon', 'default', 'reason'}."""
    q = question.lower()
    if not any(re.search(p, q) for p in FORECAST_INTENT):
        return None
    if any(re.search(p, q) for p in INDIVIDUAL):
        return {"horizon": None, "default": False,
                "reason": "Forecasts are aggregate only; individual-level predictions are out of scope."}
    for m in re.finditer(BREAKDOWN_ASK, q):              # "by county" etc. (time words are fine)
        if m.group(1) not in TIME_WORDS:
            return {"horizon": None, "default": False,
                    "reason": f"Forecasts are totals only; a breakdown by '{m.group(1)}' isn't supported."}
    m = re.search(r"next (\d+|one|two|three|four|five|six|twelve) months?", q)
    if m:
        h = int(m.group(1)) if m.group(1).isdigit() else WORD_NUM[m.group(1)]
    elif "quarter" in q:
        h = 3
    elif re.search(r"next year|12 months", q):
        h = 12
    elif "next month" in q:
        h = 1
    else:
        return {"horizon": DEFAULT_HORIZON, "default": True, "reason": None}
    return {"horizon": h, "default": False, "reason": None}


# ---------- methods: (train series, steps) → array of forecasts ----------

def _future_months(train, steps):
    return pd.date_range(train.index[-1] + pd.offsets.MonthBegin(1), periods=steps, freq="MS")


def _days(month):
    return calendar.monthrange(month.year, month.month)[1]


def trailing_mean(train, steps):
    return np.full(steps, train.iloc[-12:].mean())


def seasonal_naive(train, steps):
    return np.array([train[m - pd.DateOffset(years=1)] for m in _future_months(train, steps)],
                    dtype=float)


def daily_rate(train, steps):
    last12 = train.iloc[-12:]
    rate = last12.sum() / sum(_days(m) for m in last12.index)
    return np.array([rate * _days(m) for m in _future_months(train, steps)])


def linear_trend(train, steps):
    y = train.iloc[-24:].to_numpy(float)
    slope, intercept = np.polyfit(np.arange(len(y)), y, 1)
    return intercept + slope * (len(y) + np.arange(steps))


# dict order = simplicity order; ties go to the simpler method
METHODS = {
    "trailing_mean_12m": trailing_mean,
    "seasonal_naive": seasonal_naive,
    "daily_rate_12m": daily_rate,
    "linear_trend_24m": linear_trend,
}
METHOD_LABELS = {
    "trailing_mean_12m": "average of the last 12 months",
    "seasonal_naive": "same month last year",
    "daily_rate_12m": "12-month average daily rate × days in month",
    "linear_trend_24m": "straight-line trend over the last 24 months",
}


# ---------- backtest + selection ----------

def backtest(series, method, horizon, n_test=N_TEST):
    """Percentage errors of horizon-step-ahead forecasts over the last n_test months.
    Each forecast only sees data that existed `horizon` months before its target."""
    errors = []
    for i in range(len(series) - n_test, len(series)):
        train = series.iloc[: i - horizon + 1]
        if len(train) < MIN_TRAIN:
            continue
        pred = method(train, horizon)[-1]
        errors.append((pred - series.iloc[i]) / series.iloc[i])
    return np.array(errors)


def run_forecast(series, horizon):
    """Pick the method with the lowest backtest MAPE and forecast with it."""
    if len(series) < MIN_MONTHS:
        return {"ok": False,
                "reason": f"Only {len(series)} complete months of history; need {MIN_MONTHS}."}
    errs = {name: backtest(series, fn, horizon) for name, fn in METHODS.items()}
    mape = {name: float(np.mean(np.abs(e))) for name, e in errs.items()}
    best = min(METHODS, key=lambda n: mape[n])

    point = METHODS[best](series, horizon)
    q10, q90 = np.quantile(errs[best], [0.1, 0.9])
    # error e = (pred - actual) / actual  →  actual = pred / (1 + e)
    rows = pd.DataFrame({
        "month": _future_months(series, horizon).strftime("%Y-%m"),
        "forecast": point.round(0).astype(int),
        "low_80": (point / (1 + q90)).round(0).astype(int),
        "high_80": (point / (1 + q10)).round(0).astype(int),
    })
    table = (pd.DataFrame({"method": list(mape), "mape": list(mape.values())})
             .sort_values("mape").reset_index(drop=True))
    history_df = pd.DataFrame({"month": series.index, "value": series.to_numpy()})
    return {"ok": True, "method": best, "rows": rows, "backtest": table,
            "history": history_df, "history_months": len(series),
            "history_range": f"{series.index[0]:%Y-%m} to {series.index[-1]:%Y-%m}"}


# ---------- eligibility + history ----------

def check_eligible(metric, horizon):
    """Return a decline reason, or None."""
    if metric in APPOINTMENT_METRICS:
        return "Appointment data covers only about 6 weeks; too little history to forecast."
    if metric not in FORECASTABLE:
        return f"'{metric}' is not approved for forecasting (counts with long history only)."
    if not 1 <= horizon <= MAX_HORIZON:
        return f"Forecasts are limited to 1–{MAX_HORIZON} months ahead."
    return None


def history(metric):
    """Certified monthly values from the semantic layer, complete months only."""
    table, col = FORECASTABLE[metric]
    df = query_metric(metric, ["metric_time__month"])["data"]
    s = pd.Series(df[metric].to_numpy(float),
                  index=pd.to_datetime(df["metric_time__month"])).sort_index()
    with duckdb.connect(str(WAREHOUSE), read_only=True) as con:
        last_date = pd.Timestamp(con.sql(f"select max({col}) from {table}").fetchone()[0])
    if last_date.day < _days(last_date):                 # last month incomplete → drop it
        s = s[s.index < last_date.replace(day=1)]
    return s.asfreq("MS", fill_value=0)                  # a month with no rows is a real 0


def forecast(metric, horizon):
    reason = check_eligible(metric, horizon)
    if reason:
        return {"ok": False, "metric": metric, "reason": reason}
    return {"metric": metric, "horizon": horizon} | run_forecast(history(metric), horizon)


def format_forecast(res, label, default_horizon=False):
    if not res["ok"]:
        return f"I can't forecast that. {res['reason']}"
    bt = " | ".join(f"{r.method} {r.mape:.1%}" for r in res["backtest"].itertuples())
    note = f"No time span given, so showing {res['horizon']} months.\n" if default_horizon else ""
    return (f"PROJECTION — not a certified metric.\n{note}"
            f"{label}, next {res['horizon']} month(s). "
            f"Method: {METHOD_LABELS[res['method']]} (lowest backtest error).\n\n"
            f"{res['rows'].to_string(index=False)}\n\n"
            f"Backtest MAPE ({N_TEST} months, {res['horizon']}-month-ahead): {bt}\n"
            f"History: {res['history_months']} complete months ({res['history_range']}), "
            f"from the semantic layer.\n"
            f"Caveat: synthetic Synthea data; the 80% range comes from only {N_TEST} "
            f"backtest errors and is approximate.")


if __name__ == "__main__":
    metric = sys.argv[1] if len(sys.argv) > 1 else "er_visits"
    horizon = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_HORIZON
    print(format_forecast(forecast(metric, horizon), metric))