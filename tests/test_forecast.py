import calendar

import numpy as np
import pandas as pd

from src.forecast import check_eligible, detect_forecast, run_forecast

IDX = pd.date_range("2022-01-01", periods=36, freq="MS")   # includes leap Feb 2024


# --- method selection: each series has exactly one method that is perfect ---

def test_seasonal_series_picks_seasonal_naive():
    s = pd.Series(100 + 20 * np.sin(2 * np.pi * (IDX.month - 1) / 12), index=IDX)
    assert run_forecast(s, 3)["method"] == "seasonal_naive"


def test_calendar_effect_picks_daily_rate():
    # constant 10 per day: only the daily-rate method is exact (Feb 2024 has 29 days)
    s = pd.Series([10.0 * calendar.monthrange(d.year, d.month)[1] for d in IDX], index=IDX)
    assert run_forecast(s, 3)["method"] == "daily_rate_12m"


def test_trend_picks_linear_trend():
    s = pd.Series(100 + 5.0 * np.arange(36), index=IDX)
    assert run_forecast(s, 3)["method"] == "linear_trend_24m"


def test_forecast_has_one_row_per_month_and_ordered_range():
    rng = np.random.default_rng(0)
    s = pd.Series(rng.normal(1000, 30, 36), index=IDX)
    res = run_forecast(s, 4)
    assert len(res["rows"]) == 4
    assert (res["rows"].low_80 <= res["rows"].high_80).all()


# --- eligibility ---

def test_short_history_declined():
    s = pd.Series(np.ones(20) * 100, index=IDX[:20])
    assert not run_forecast(s, 3)["ok"]


def test_appointments_not_forecastable():
    assert "6 weeks" in check_eligible("no_show_rate", 3)


def test_horizon_capped():
    assert check_eligible("er_visits", 7) is not None
    assert check_eligible("er_visits", 3) is None


# --- intent + horizon parsing (code, not the LLM) ---

def test_normal_question_is_not_a_forecast():
    assert detect_forecast("How many ER visits were there in total?") is None


def test_explicit_months():
    assert detect_forecast("Forecast ER visits for the next 3 months")["horizon"] == 3


def test_word_number_months():
    assert detect_forecast("Project encounters for the next six months")["horizon"] == 6


def test_quarter_means_three():
    assert detect_forecast("Predict ER visits for next quarter")["horizon"] == 3


def test_next_month_means_one():
    assert detect_forecast("How many encounters will there be next month?")["horizon"] == 1


def test_next_year_is_twelve_then_capped():
    assert detect_forecast("Forecast encounters for next year")["horizon"] == 12


def test_no_horizon_defaults_to_three():
    fc = detect_forecast("Forecast ER visits")
    assert fc["horizon"] == 3 and fc["default"]


def test_individual_prediction_declined():
    fc = detect_forecast("Which members are most likely to visit the ER next month?")
    assert fc["reason"] is not None


def test_breakdown_forecast_declined_with_clear_reason():
    fc = detect_forecast("Forecast ER visits by county for next quarter")
    assert "county" in fc["reason"] and "totals only" in fc["reason"]


def test_time_grain_is_not_a_breakdown():
    fc = detect_forecast("Forecast ER visits per month for next quarter")
    assert fc["reason"] is None and fc["horizon"] == 3


# --- history is returned for the chart ---

def test_history_returned_for_chart():
    s = pd.Series(np.arange(36, dtype=float) + 100, index=IDX)
    h = run_forecast(s, 3)["history"]
    assert len(h) == 36 and h["value"].iloc[-1] == 135