import pandas as pd

from src.agent import _citation, _fmt, _validate

IDS = ["no_shows", "no_show_rate", "appointments"]
ALLOWED = {i: ["appointment__lead_time_bucket", "metric_time__month"] for i in IDS}


# --- validator: the guardrail holds whatever the LLM returns ---

def test_valid_choice_passes():
    d = _validate({"action": "answer", "metric": "no_show_rate",
                   "group_by": ["appointment__lead_time_bucket"], "reason": "x"}, IDS, ALLOWED)
    assert d["action"] == "answer" and d["source"] == "llm"


def test_metric_outside_shortlist_is_blocked():
    d = _validate({"action": "answer", "metric": "revenue", "group_by": [], "reason": "x"}, IDS, ALLOWED)
    assert d["action"] == "decline" and d["source"] == "validator"


def test_disallowed_breakdown_is_blocked():
    d = _validate({"action": "answer", "metric": "no_shows",
                   "group_by": ["organization__organization_name"], "reason": "x"}, IDS, ALLOWED)
    assert d["action"] == "decline" and d["source"] == "validator"


def test_group_by_deduped_and_capped():
    d = _validate({"action": "answer", "metric": "no_shows",
                   "group_by": ["metric_time__month", "metric_time__month",
                                "appointment__lead_time_bucket", "metric_time__month"],
                   "reason": "x"}, IDS, ALLOWED)
    assert d["group_by"] == ["metric_time__month", "appointment__lead_time_bucket"]


def test_sort_ignored_without_breakdown():
    d = _validate({"action": "answer", "metric": "no_shows", "group_by": [],
                   "sort": "desc", "top_n": 10, "reason": "x"}, IDS, ALLOWED)
    assert d["sort"] == "natural" and d["top_n"] == 0


# --- formatting: code, not the LLM, writes numbers ---

def test_rates_formatted_as_percent():
    out = _fmt("no_show_rate", pd.DataFrame({"no_show_rate": [0.2019]}))
    assert out.iloc[0, 0] == "20.2%"


def test_counts_formatted_with_commas():
    out = _fmt("appointments", pd.DataFrame({"appointments": [110527]}))
    assert out.iloc[0, 0] == "110,527"


# --- citations: definitions and caveats reach the user ---

def test_citation_includes_metric_caveats():
    assert "Simpson" in _citation("no_show_rate")


def test_citation_includes_full_domain_caveat():
    assert "illustrative only" in _citation("er_visits")


def test_citation_includes_appointments_coverage_caveat():
    assert "partial months" in _citation("no_shows")