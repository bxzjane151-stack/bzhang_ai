from src.retrieval import chunk_catalog, search
from src.semantic_layer import list_metrics


def test_chunks_cover_every_metric():
    ids = {c["id"] for c in chunk_catalog()}
    assert ids - {"out_of_scope"} == {m["name"] for m in list_metrics()}
    assert "out_of_scope" in ids


def test_metric_chunks_carry_domain_context():
    for c in chunk_catalog():
        if c["id"] != "out_of_scope":
            assert c["text"].startswith("Domain"), c["id"]


def test_search_returns_sorted_top_k():
    hits = search("no-show rate", k=3)
    assert len(hits) == 3
    assert [h["score"] for h in hits] == sorted([h["score"] for h in hits], reverse=True)


def test_search_text_is_short_and_specific():
    for c in chunk_catalog():
        if c["id"] != "out_of_scope":
            assert c["search_text"].startswith(f"## {c['id']}")
            assert "Definition:" in c["search_text"]
            assert "Domain" not in c["search_text"]