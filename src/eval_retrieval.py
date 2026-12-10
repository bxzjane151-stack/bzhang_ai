"""Retrieval eval: domain@1 / in_shortlist (gated), hit@1 / hit@3 (info), score ranges."""
from pathlib import Path
import pandas as pd
from src.retrieval import chunk_catalog, search, shortlist

EVAL_FILE = Path(__file__).resolve().parents[1] / "evals" / "retrieval_eval.csv"
DOMAIN_OF = {c["id"]: c["domain"] for c in chunk_catalog()}


def run_eval(k=3):
    df = pd.read_csv(EVAL_FILE)
    rows = []
    for q, expected, qtype in df.itertuples(index=False):
        ids = [h["id"] for h in search(q, k=k)]
        s = shortlist(q)
        exp_dom = DOMAIN_OF.get(expected)
        rows.append({"question": q, "type": qtype, "expected": expected,
                     "top1": ids[0], "top_score": s["score"],
                     "hit@1": ids[0] == expected, "hit@3": expected in ids,
                     "domain_ok": exp_dom in s["domains"],
                     "in_shortlist": expected in [c["id"] for c in s["candidates"]],
                     "n_cand": len(s["candidates"]),
                     "gap": round(s["score"] - s["domain_scores"][exp_dom], 3) if exp_dom else None,
                    "declined": s["declined"]})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    r = run_eval()
    pd.set_option("display.width", 200, "display.max_colwidth", 55)
    print(r.to_string(index=False))
    a = r[r.type == "answerable"]
    print(f"\ndomain_ok: {a['domain_ok'].mean():.0%}   in_shortlist: {a['in_shortlist'].mean():.0%}"
          f"   (info) hit@1: {a['hit@1'].mean():.0%}   hit@3: {a['hit@3'].mean():.0%}")
    print(f"largest domain gap (answerable): {a.gap.max()}   avg candidates: {a.n_cand.mean():.1f}")
    print(f"lowest answerable top score: {a.top_score.min()}")
    for t in ["off_topic", "trap"]:
        print(f"highest {t} top score:     {r[r.type == t].top_score.max()}")
    print(f"off_topic declined: {r[r.type == 'off_topic'].declined.mean():.0%}"
          f"   trap declined (info): {r[r.type == 'trap'].declined.mean():.0%}")