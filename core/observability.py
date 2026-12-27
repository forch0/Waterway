"""Observability primitives — a dependency-free in-process metrics
registry and a JSON log formatter.

Deliberately not ``django-prometheus``: the exposition format is the
standard Prometheus text format, so any scraper works, and the registry
is ~80 lines we fully control. For multi-worker deployments, scrape each
worker (statsd-style aggregation is a known limitation documented in
ADR-0008).
"""

import json
import logging
import re
import threading
from collections import defaultdict

_uuid_re = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
_int_re = re.compile(r"^\d+$")


def normalize_path(path: str) -> str:
    """Bound label cardinality — IDs become placeholders so route
    labels group by endpoint, not by object."""
    parts: list[str] = []
    for seg in path.split("/"):
        if not seg:
            parts.append(seg)
        elif _uuid_re.match(seg):
            parts.append("{id}")
        elif _int_re.match(seg):
            parts.append("{n}")
        else:
            parts.append(seg)
    return "/".join(parts)


class Counter:
    def __init__(self, name: str, help_text: str):
        self.name = name
        self.help_text = help_text
        self._values: dict[tuple, float] = defaultdict(float)
        self._lock = threading.Lock()

    def labels(self, **labels):
        key = tuple(sorted(labels.items()))
        return _CounterChild(self, key)

    def _inc(self, key: tuple, amount: float) -> None:
        with self._lock:
            self._values[key] += amount

    def _render(self) -> str:
        lines = [f"# HELP {self.name} {self.help_text}", f"# TYPE {self.name} counter"]
        for key, value in sorted(self._values.items()):
            label_str = ",".join(f'{k}="{v}"' for k, v in key)
            lines.append(f"{self.name}{{{label_str}}} {value:g}")
        return "\n".join(lines)


class _CounterChild:
    def __init__(self, parent: Counter, key: tuple):
        self.parent = parent
        self.key = key

    def inc(self, amount: float = 1.0) -> None:
        self.parent._inc(self.key, amount)


BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)


class Histogram:
    def __init__(self, name: str, help_text: str, buckets=BUCKETS):
        self.name = name
        self.help_text = help_text
        self.buckets = tuple(buckets)
        self._counts: dict[tuple, list[int]] = {}
        self._sums: dict[tuple, float] = defaultdict(float)
        self._totals: dict[tuple, int] = defaultdict(int)
        self._lock = threading.Lock()

    def labels(self, **labels):
        key = tuple(sorted(labels.items()))
        return _HistogramChild(self, key)

    def _observe(self, key: tuple, value: float) -> None:
        with self._lock:
            if key not in self._counts:
                self._counts[key] = [0] * (len(self.buckets) + 1)
            for i, bound in enumerate(self.buckets):
                if value <= bound:
                    self._counts[key][i] += 1
            self._counts[key][-1] += 1  # +Inf
            self._sums[key] += value
            self._totals[key] += 1

    def _render(self) -> str:
        lines = [f"# HELP {self.name} {self.help_text}", f"# TYPE {self.name} histogram"]
        for key in sorted(self._counts):
            label_str = ",".join(f'{k}="{v}"' for k, v in key)
            prefix = f"{{{label_str}}}" if label_str else ""
            for bound, count in zip(self.buckets, self._counts[key], strict=False):
                lines.append(
                    f'{self.name}_bucket{{{label_str},le="{bound:g}"}} {count}'
                    if label_str
                    else f'{self.name}_bucket{{le="{bound:g}"}} {count}'
                )
            lines.append(
                f'{self.name}_bucket{{{label_str},le="+Inf"}} {self._counts[key][-1]}'
                if label_str
                else f'{self.name}_bucket{{le="+Inf"}} {self._counts[key][-1]}'
            )
            lines.append(f"{self.name}_sum{prefix} {self._sums[key]:g}")
            lines.append(f"{self.name}_count{prefix} {self._totals[key]}")
        return "\n".join(lines)


class _HistogramChild:
    def __init__(self, parent: Histogram, key: tuple):
        self.parent = parent
        self.key = key

    def observe(self, value: float) -> None:
        self.parent._observe(self.key, value)


REQUEST_COUNT = Counter(
    "waterway_http_requests_total", "HTTP requests by method, route and status."
)
REQUEST_DURATION = Histogram("waterway_http_request_duration_seconds", "HTTP request latency.")


def render_prometheus() -> str:
    return REQUEST_COUNT._render() + "\n" + REQUEST_DURATION._render() + "\n"


class JsonFormatter(logging.Formatter):
    """One JSON object per line — extra kwargs on the log call land
    under their own keys, so log records are queryable, not greppable."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key, value in getattr(record, "context", {}).items():
            payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)
