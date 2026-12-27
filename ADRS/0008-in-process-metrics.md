# ADR-0008: In-process metrics registry over vendor SDKs

**Status:** Accepted
**Date:** 2026-12

## Context

The platform needed request metrics (rate, latency histograms) and
structured logs before any production deployment. Options ranged from
vendor SDKs to the Django-native ecosystem.

## Decision

`core/observability.py` — a ~160-line registry (counters + histograms)
exposing `/metrics` in the Prometheus text format, plus
`RequestObservabilityMiddleware` emitting one JSON log line per request
with route-normalized labels (UUID/int path segments collapse to
`{id}`/`{n}` so label cardinality is bounded).

## Alternatives considered

- **django-prometheus.** Rejected — pulls in a heavyweight dependency
  and a lot of magic; the features we need (counter + histogram +
  text exposition) are small enough to own, and owning them keeps the
  metric surface intentional rather than generated.
- **Vendor APM (Datadog/NewRelic/Sentry-performance).** Rejected as the
  *primary* mechanism — commercial lock-in for a self-hosted product;
  the Prometheus format is the vendor-neutral contract. An agent can
  still scrape `/metrics` into any APM later.
- **StatsD push.** Rejected — requires running an aggregator;
  pull-model `/metrics` works with nothing extra.

## Consequences — stated honestly

- **In-process = per-process.** Multi-worker gunicorn means each worker
  has its own counts; `/metrics` scraped round-robin gives one worker's
  view. Accepted for now: options are scrape-per-worker (needs separate
  ports/discovery) or a shared Redis counter (adds a dependency to the
  hot path). This is the known limitation, not an oversight.
- No alert rules ship yet — metrics exist, alerting on them is a
  deployment concern (scrape + alertmanager or equivalent).
- `/healthz` and `/metrics` itself are excluded from instrumentation.
