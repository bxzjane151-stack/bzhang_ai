import pytest

from src.semantic_layer import DOMAINS, _run_mf, list_metrics, query_metric


def test_unknown_metric_rejected():
    with pytest.raises(ValueError, match="Unknown metric"):
        query_metric("revenue")


def test_cross_domain_breakdown_rejected():
    # appointments and encounters are different populations: must not mix
    with pytest.raises(ValueError, match="not allowed"):
        query_metric("no_show_rate", ["organization__organization_name"])


def test_every_metric_has_a_domain():
    assert len(list_metrics()) == 9


@pytest.mark.parametrize("domain", DOMAINS)
def test_whitelist_exists_in_metricflow(domain):
    first_metric = DOMAINS[domain]["metrics"][0]
    available = _run_mf(["list", "dimensions", "--metrics", first_metric])
    for gb in DOMAINS[domain]["group_by"]:
        name = "metric_time" if gb.startswith("metric_time") else gb
        assert name in available, f"{gb} not available for {first_metric}"


def test_query_returns_data_and_sql():
    r = query_metric("no_show_rate", ["appointment__lead_time_bucket"])
    assert len(r["data"]) == 4
    assert "select" in r["sql"].lower()