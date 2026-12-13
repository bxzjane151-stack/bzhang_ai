"""Example questions shown as buttons in the demo.
Chosen for variety: a single number, a breakdown table, a top-N, a forecast and two declines.
Every example must be in evals/agent_eval.csv and pass the latest eval (tests/test_demo_examples.py)."""

EXAMPLES = [
    "What is the overall no-show rate?",
    "No-show rate by lead time bucket and SMS reminder",
    "What is the 7-day ER follow-up rate?",
    "Which counties have the most ER visits?",
    "Forecast ER visits for the next 3 months",
    "What is the no-show rate for Spanish-speaking patients?",
    "Which doctor has the highest no-show rate?",
]