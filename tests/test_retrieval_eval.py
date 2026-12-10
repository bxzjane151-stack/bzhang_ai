from src.eval_retrieval import run_eval


def test_retrieval_contract():
    r = run_eval()
    a = r[r.type == "answerable"]
    cols = ["question", "expected", "top1", "top_score", "gap"]
    assert a["domain_ok"].all(), f"Domain missing from shortlist:\n{a[~a['domain_ok']][cols]}"
    assert a["in_shortlist"].all(), f"Metric missing from shortlist:\n{a[~a['in_shortlist']][cols]}"
    assert a["hit@1"].mean() >= 0.6, "hit@1 regressed sharply: check recent catalog edits"


def test_off_topic_declined():
    r = run_eval()
    off = r[r.type == "off_topic"]
    assert off["declined"].all(), f"Off-topic not declined:\n{off[~off['declined']][['question', 'top_score']]}"