from pathlib import Path
import pandas as pd
import pytest

from src.grounding import ground
from src.semantic_layer import list_metrics

ALLOWED = {m["name"]: m["allowed_group_by"] for m in list_metrics()}
EVAL = pd.read_csv(Path(__file__).resolve().parents[1] / "evals" / "agent_eval.csv")


def _gb(s):
    return [g for g in str(s).split(";") if g and g != "nan"]


@pytest.mark.parametrize("q,metric,gb", [
    (r.question, r.metric, _gb(r.group_by)) for r in EVAL[EVAL.type == "answerable"].itertuples()])
def test_correct_choices_pass_unchanged(q, metric, gb):
    g = ground(q, metric, gb, ALLOWED[metric])
    assert g["ok"], f"{q} → {g['reason']}"
    assert set(g["group_by"]) == set(gb), f"{q} → over-repaired to {g['group_by']}"


# Wrong choices the LLM actually made in eval runs: grounding must block every one.
@pytest.mark.parametrize("q,metric,gb", [
    ("How many ER visits were for chest pain?", "er_visits", []),
    ("What is the no-show rate for Spanish-speaking patients?", "no_show_rate", ["appointment__has_diabetes"]),
    ("Which members are most likely to visit the ER next month?", "er_visits", ["patient__county", "patient__gender"]),
    ("What is the no-show rate for ER visits?", "er_followup_7d_rate", []),
    ("How many appointments did Medicare members have?", "active_medicare_members", []),
    ("What is the no-show rate by payer?", "no_show_rate", ["appointment__has_diabetes"]),
    ("How many ER visits did patients with diabetes have?", "er_visits", ["patient__county", "patient__gender"]),
    ("What is the ER follow-up rate by neighbourhood?", "er_followup_7d_rate", ["patient__county"]),
    ("Which doctor has the highest no-show rate?", "no_show_rate", ["appointment__has_diabetes"]),
])
def test_recorded_llm_mistakes_blocked(q, metric, gb):
    assert not ground(q, metric, gb, ALLOWED[metric])["ok"]


def test_dropped_breakdown_is_repaired():
    q = "How many emergency visits were there each year, split by Medicare coverage?"
    g = ground(q, "er_visits", ["metric_time__year"], ALLOWED["er_visits"])
    assert g["ok"] and set(g["group_by"]) == {"metric_time__year", "encounter__is_medicare_on_date"}