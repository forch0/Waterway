"""Observability: per-request metrics, /metrics exposition,
structured request logs."""

import json
import logging

import pytest

from core.observability import (
    REQUEST_COUNT,
    REQUEST_DURATION,
    normalize_path,
    render_prometheus,
)


def test_normalize_path_bounds_cardinality():
    assert (
        normalize_path("/api/v1/operators/9f0c4f8a-0000-4abc-9abc-1234567890ab/trips/42")
        == "/api/v1/operators/{id}/trips/{n}"
    )
    assert normalize_path("/api/v1/version") == "/api/v1/version"


@pytest.mark.django_db
def test_requests_are_measured(api):
    # propagate=False on the logger → caplog can't see it; attach directly
    captured = []

    class Collect(logging.Handler):
        def emit(self, record):
            captured.append(record)

    logger = logging.getLogger("waterway.request")
    handler = Collect()
    logger.addHandler(handler)
    try:
        before = sum(v for k, v in REQUEST_COUNT._values.items() if ("method", "GET") in k)
        api.get("/api/v1/version")
        after = sum(v for k, v in REQUEST_COUNT._values.items() if ("method", "GET") in k)
    finally:
        logger.removeHandler(handler)

    assert after == before + 1
    assert REQUEST_DURATION._totals
    ctx = captured[0].context
    assert ctx["route"] == "/api/v1/version"
    assert ctx["status"] == 200
    assert ctx["duration_ms"] >= 0
    assert ctx["request_id"]


@pytest.mark.django_db
def test_probes_are_not_instrumented(api):
    before = dict(REQUEST_COUNT._values)
    api.get("/healthz")
    api.get("/metrics")
    assert dict(REQUEST_COUNT._values) == before


@pytest.mark.django_db
def test_metrics_endpoint_exposes_prometheus_text(api):
    api.get("/api/v1/version")
    resp = api.get("/metrics")
    assert resp.status_code == 200
    assert resp["Content-Type"].startswith("text/plain")
    body = resp.content.decode()
    assert "waterway_http_requests_total" in body
    assert 'route="/api/v1/version"' in body
    assert 'le="+Inf"' in body


def test_render_prometheus_valid_lines():
    REQUEST_COUNT.labels(method="TEST", route="/x", status="200").inc()
    body = render_prometheus()
    for line in body.splitlines():
        if line.startswith("#"):
            continue
        assert " " in line, line
    payload = json.loads  # smoke: format helpers importable
    _ = payload
