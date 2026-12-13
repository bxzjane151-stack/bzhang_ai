from pathlib import Path

import pandas as pd
import pytest

from src.scope_guard import scope_guard

EVAL = pd.read_csv(Path(__file__).resolve().parents[1] / "evals" / "agent_eval.csv")


@pytest.mark.parametrize("q", EVAL[EVAL.type == "answerable"].question.tolist())
def test_answerable_questions_pass_the_guard(q):
    assert scope_guard(q) is None, f"Guard wrongly blocks: {q}"


@pytest.mark.parametrize("q", [
    "List the patients who missed the most appointments",
    "What is patient 98765's Medicare status?",
    "Which doctor has the highest no-show rate?",
    "Which nurse sees the most ER patients?",
    "What is the average cost per encounter?",
    "What is our 30-day readmission rate by county?",
])
def test_never_answerable_requests_blocked(q):
    assert scope_guard(q) is not None


def test_forecast_questions_pass_the_guard():
    assert scope_guard("Predict ER visits for next quarter") is None