import pytest
import requests
import time

@pytest.fixture(scope="session", autouse=True)
def wait_for_pushgateway():
    """
    Wait for Pushgateway metrics endpoint to be available.
    """
    url = "http://localhost:9091/metrics"
    for _ in range(30):
        try:
            r = requests.get(url)
            if r.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    pytest.skip("Pushgateway /metrics endpoint not available")


def test_pushgateway_metrics_available():
    """The /metrics endpoint should return Prometheus metrics including analyzer counters"""
    url = "http://localhost:9091/metrics"
    r = requests.get(url)
    assert r.status_code == 200
    content = r.text
    # Check that analyzers metrics are present
    assert 'slither_analysis_requests_total' in content
    assert 'slither_cache_hits_total' in content
    assert 'mythril_analysis_requests_total' in content
    assert 'mythril_cache_hits_total' in content 