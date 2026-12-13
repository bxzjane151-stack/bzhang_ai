"""Demo buttons are the first thing a reviewer clicks: each must be eval-covered and passing."""
from pathlib import Path

import pandas as pd
import pytest

from src.demo_examples import EXAMPLES

ROOT = Path(__file__).resolve().parents[1]
EVAL = pd.read_csv(ROOT / "evals" / "agent_eval.csv")
RESULTS = ROOT / "evals" / "results" / "agent_eval_latest.csv"


def test_demo_examples_are_in_the_agent_eval():
    missing = [q for q in EXAMPLES if q not in set(EVAL.question)]
    assert not missing, f"Demo examples with no eval coverage: {missing}"


def test_demo_examples_passed_the_latest_eval():
    if not RESULTS.exists():
        pytest.skip("No eval results yet: run python -m src.eval_agent")
    r = pd.read_csv(RESULTS)
    failed = r[r.question.isin(EXAMPLES) & ~r.correct.astype(bool)].question.tolist()
    assert not failed, f"Demo examples that failed the latest eval: {failed}"