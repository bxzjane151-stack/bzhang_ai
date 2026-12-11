"""Find the score gap the decline threshold must sit in, using BOTH eval sets.
Traps are excluded: the threshold is only meant to catch off-topic questions."""
from pathlib import Path

import pandas as pd

from src.retrieval import DECLINE_THRESHOLD, search

ROOT = Path(__file__).resolve().parents[1]

frames = []
for name in ["retrieval_eval.csv", "agent_eval.csv"]:
    df = pd.read_csv(ROOT / "evals" / name)[["question", "type"]]
    df["file"] = name
    frames.append(df)
qs = pd.concat(frames).drop_duplicates("question")
qs["top_score"] = [search(q, k=1)[0]["score"] for q in qs.question]

ans = qs[qs.type == "answerable"].nsmallest(5, "top_score")
off = qs[qs.type == "off_topic"].nlargest(5, "top_score")
pd.set_option("display.width", 200, "display.max_colwidth", 70)
print("Lowest answerable scores:\n" + ans.to_string(index=False))
print("\nHighest off-topic scores:\n" + off.to_string(index=False))

lo, hi = off.top_score.max(), ans.top_score.min()
print(f"\nGap: {hi - lo:.3f}   (off-topic max {lo} → answerable min {hi})")
print(f"Midpoint: {(lo + hi) / 2:.3f}   current threshold: {DECLINE_THRESHOLD}")