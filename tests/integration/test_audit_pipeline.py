import pytest
import requests
import time

@pytest.fixture(scope="session", autouse=True)
def wait_for_services():
    """
    Wait for the sentinel-audit service to be up (health endpoint).
    """
    url = "http://localhost:4000/health"
    for i in range(30):
        try:
            r = requests.get(url)
            if r.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    pytest.skip("sentinel-audit service not available")


def test_health_endpoint():
    """The /health endpoint should return OK"""
    r = requests.get("http://localhost:4000/health")
    assert r.status_code == 200
    assert r.text.strip() == "OK"


def test_report_contains_issues():
    """The /report endpoint should serve an HTML report with issues"""
    r = requests.get("http://localhost:4000/report")
    assert r.status_code == 200
    html = r.text
    assert "<h1>Audit Report</h1>" in html
    # Expect at least one list item for an issue
    assert "<li>" in html 