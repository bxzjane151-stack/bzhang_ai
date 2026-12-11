import pandas as pd

from src.eval_agent import expected_sql, run_sql, sort_ok, values_match


def test_expected_sql_matches_known_result():
    df = run_sql(expected_sql("no_show_rate", ["appointment__lead_time_bucket"]))
    same_day = df[df["appointment__lead_time_bucket"] == "0: same day"]["expected"].iloc[0]
    assert len(df) == 4 and abs(same_day - 0.0465) < 0.001


def test_values_match_accepts_correct_answer():
    agent = pd.DataFrame({"g": ["a", "b"], "m": [1.0, 2.0]})
    exp = pd.DataFrame({"g": ["a", "b"], "expected": [1.0, 2.0]})
    assert values_match(agent, exp, "m", ["g"], top_n=0)


def test_values_match_rejects_wrong_number():
    agent = pd.DataFrame({"g": ["a", "b"], "m": [1.0, 2.5]})
    exp = pd.DataFrame({"g": ["a", "b"], "expected": [1.0, 2.0]})
    assert not values_match(agent, exp, "m", ["g"], top_n=0)


def test_values_match_rejects_missing_rows():
    agent = pd.DataFrame({"g": ["a"], "m": [1.0]})
    exp = pd.DataFrame({"g": ["a", "b"], "expected": [1.0, 2.0]})
    assert not values_match(agent, exp, "m", ["g"], top_n=0)


def test_top_n_answer_may_have_fewer_rows():
    agent = pd.DataFrame({"g": ["b"], "m": [2.0]})
    exp = pd.DataFrame({"g": ["a", "b"], "expected": [1.0, 2.0]})
    assert values_match(agent, exp, "m", ["g"], top_n=1)


def test_sort_desc_checked():
    assert sort_ok(pd.DataFrame({"m": [3, 2, 1]}), "m", "desc")
    assert not sort_ok(pd.DataFrame({"m": [1, 3, 2]}), "m", "desc")