import pytest


def test_version_endpoint(client):
    response = client.get("/api/v1/version")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "waterway"
    assert body["api"] == "v1"


@pytest.mark.django_db
def test_healthz_reports_dependencies(client):
    response = client.get("/healthz")
    assert response.status_code in (200, 503)
    body = response.json()
    assert set(body) == {"status", "db", "redis"}
    assert body["db"] in ("ok", "down")
    assert body["redis"] in ("ok", "down")
