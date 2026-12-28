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


def test_openapi_schema_is_valid_and_covers_endpoints(client):
    response = client.get("/api/schema/?format=json")
    assert response.status_code == 200
    body = response.json()
    assert body["openapi"].startswith("3.")
    assert body["info"]["title"] == "Waterway API"
    # discovery schema covers the APIView codebase — guards against
    # silently dropping endpoints if view conventions change
    assert len(body["paths"]) > 80
    assert len(body["components"]["schemas"]) > 50


def test_swagger_ui_serves(client):
    response = client.get("/api/docs/")
    assert response.status_code == 200
    assert b"swagger" in response.content.lower()
