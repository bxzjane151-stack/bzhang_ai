"""Retrieval over the metric catalog (docs/metrics.md)."""
from functools import lru_cache
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "docs" / "metrics.md"
MODEL_NAME = "all-MiniLM-L6-v2"

SEARCH_FIELDS = ("## ", "- **Definition:**", "- **Also asked as:**")

# Calibrated on BOTH eval sets (scripts/calibrate_threshold.py):
# highest off-topic 0.258, lowest answerable 0.337 → midpoint ≈ 0.30.
# Thin margin is accepted: an off-topic leak still gets declined by grounding
# (one extra LLM call), while a wrong decline is a real user-facing failure.
DECLINE_THRESHOLD = 0.30
DOMAIN_MARGIN = 0.05       # 2x the largest observed domain gap (0.025)


def chunk_catalog(path=CATALOG):
    """One chunk per metric (## heading) + one for out-of-scope rules.
    'text' = full chunk with domain context (for citing);
    'search_text' = name + definition + 'Also asked as' (for embedding)."""
    chunks, current = [], None
    domain, intro = None, []

    def flush():
        if current:
            body = "\n".join(current.pop("lines")).strip()
            context = "\n".join(intro).strip() if current["domain"] else ""
            current["text"] = f"{current['domain'] or ''}\n{context}\n\n{body}".strip()
            current["search_text"] = "\n".join(
                l for l in body.splitlines() if l.startswith(SEARCH_FIELDS))
            chunks.append(current)

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() == "---":
            continue
        if line.startswith("# "):                       # domain or section title
            flush()
            current = None
            title = line[2:].strip()
            if title.startswith("Domain"):
                domain, intro = title, []
            elif title.lower().startswith("out of scope"):
                domain = None
                current = {"id": "out_of_scope", "domain": None, "lines": [line]}
            else:
                domain = None
        elif line.startswith("## "):                    # a metric
            flush()
            current = {"id": line[3:].strip(), "domain": domain, "lines": [line]}
        elif current is not None:
            current["lines"].append(line)
        elif domain:
            intro.append(line)                          # domain intro text
    flush()
    return chunks


@lru_cache(maxsize=1)
def _model():
    return SentenceTransformer(MODEL_NAME)


@lru_cache(maxsize=1)
def _index():
    """Embed every metric chunk once per session. Rules are not retrieved."""
    chunks = [c for c in chunk_catalog() if c["id"] != "out_of_scope"]
    vectors = _model().encode([c["search_text"] for c in chunks], normalize_embeddings=True)
    return chunks, vectors


def search(question, k=3):
    """Return the top-k catalog chunks for a question, best first."""
    chunks, vectors = _index()
    q = _model().encode([question], normalize_embeddings=True)[0]
    scores = vectors @ q                         # cosine similarity
    top = np.argsort(scores)[::-1][:k]
    return [{"id": chunks[i]["id"], "domain": chunks[i]["domain"],
             "score": round(float(scores[i]), 3), "text": chunks[i]["text"]} for i in top]


def scope_rules():
    """Out-of-scope rules: always given to the agent in full, never retrieved."""
    return next(c["text"] for c in chunk_catalog() if c["id"] == "out_of_scope")


def shortlist(question):
    """Retrieval contract:
    - top score below DECLINE_THRESHOLD → declined (no candidates)
    - otherwise ALL metrics from every domain within DOMAIN_MARGIN of the top score."""
    chunks, _ = _index()
    hits = search(question, k=len(chunks))
    domain_scores = {}
    for h in hits:
        domain_scores.setdefault(h["domain"], h["score"])
    top = hits[0]["score"]

    if top < DECLINE_THRESHOLD:
        return {"declined": True, "domains": [], "domain_scores": domain_scores,
                "score": top, "best_guess": None, "candidates": []}

    domains = [d for d, s in domain_scores.items() if s >= top - DOMAIN_MARGIN]
    candidates = [{"id": c["id"], "domain": c["domain"], "text": c["text"],
                   "search_text": c["search_text"]}
                  for c in chunks if c["domain"] in domains]
    return {"declined": False, "domains": domains, "domain_scores": domain_scores,
            "score": top, "best_guess": hits[0]["id"], "candidates": candidates}