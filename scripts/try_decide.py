import time
from src.agent import decide
from src.llm import LAST_STATS


questions = [
    "What percentage of appointments were missed?",
    "Show the no-show rate by lead time",
    "How many ER visits per month?",
    "Forecast next month's no-show rate",
    "Show me patient 12345's appointment history",
    "What is our 30-day hospital readmission rate?",
    "What's the weather in Miami?",
]
for q in questions:
    t = time.perf_counter()
    d = decide(q)
    stats = "" if d["source"] == "retrieval" else (
        f"  out {LAST_STATS['output_tokens']} tok in {LAST_STATS['output_s']}s "
        f"= {LAST_STATS['output_tokens'] / max(LAST_STATS['output_s'], 0.1):.1f} tok/s")
    print(f"{q}\n   {d['action']:8} {d['metric']} {d['group_by']}  [{d['source']}, "
          f"{time.perf_counter() - t:.1f}s]{stats}\n   {d['reason']}\n")