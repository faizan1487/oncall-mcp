"""Read-only access to Prometheus, Loki and the deploy log.

The PromQL, LogQL and parsing are ported from ai-oncall-agent/agent/app/sources.py.
"""

import json
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

ERROR_THRESHOLD = 0.05


class SourceError(Exception):
    """A data source could not be reached or returned something unusable."""


def error_ratio_query(service: str) -> str:
    return (
        f'sum(rate(http_requests_total{{job="{service}",path="/items",status=~"5.."}}[1m]))'
        f' / sum(rate(http_requests_total{{job="{service}",path="/items"}}[1m]))'
    )


def request_rate_query(service: str) -> str:
    return f'sum(rate(http_requests_total{{job="{service}",path="/items"}}[1m]))'


def log_query(service: str) -> str:
    return f'{{service="{service}"}}'


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


async def _get(client: httpx.AsyncClient, source: str, url: str, params: dict[str, Any]) -> Any:
    try:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()
    except httpx.TimeoutException as exc:
        raise SourceError(f"{source} did not answer within {client.timeout.read}s") from exc
    except httpx.HTTPStatusError as exc:
        raise SourceError(f"{source} returned HTTP {exc.response.status_code}") from exc
    except httpx.HTTPError as exc:
        raise SourceError(f"{source} is unreachable ({type(exc).__name__})") from exc
    except ValueError as exc:
        raise SourceError(f"{source} returned a response that is not JSON") from exc


async def _query_range(
    client: httpx.AsyncClient, base_url: str, query: str, start: float, end: float
) -> list[tuple[float, float]]:
    body = await _get(
        client,
        "Prometheus",
        f"{base_url}/api/v1/query_range",
        {"query": query, "start": start, "end": end, "step": "15s"},
    )
    try:
        result = body["data"]["result"]
        values = result[0]["values"] if result else []
        points = [(float(ts), float(v)) for ts, v in values]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise SourceError("Prometheus returned an unexpected response shape") from exc
    return [(ts, v) for ts, v in points if v == v]


async def fetch_error_rate(
    client: httpx.AsyncClient, base_url: str, service: str, minutes: int, now: float | None = None
) -> dict[str, Any]:
    end = now or time.time()
    start = end - minutes * 60
    errors = await _query_range(client, base_url, error_ratio_query(service), start, end)
    rate = await _query_range(client, base_url, request_rate_query(service), start, end)

    breach_start = None
    for ts, v in errors:
        breach_start = (breach_start or ts) if v > ERROR_THRESHOLD else None

    return {
        "service": service,
        "window_minutes": minutes,
        "error_ratio_now": round(errors[-1][1], 4) if errors else 0.0,
        "error_ratio_peak": round(max((v for _, v in errors), default=0.0), 4),
        "threshold": ERROR_THRESHOLD,
        "above_threshold_since": iso(breach_start) if breach_start else None,
        "request_rate_now": round(rate[-1][1], 2) if rate else 0.0,
    }


def _parse_line(raw: str) -> dict[str, Any]:
    try:
        entry = json.loads(raw)
        if isinstance(entry, dict):
            return entry
    except json.JSONDecodeError:
        pass
    return {"message": raw, "level": "unknown"}


async def fetch_log_entries(
    client: httpx.AsyncClient, base_url: str, service: str, minutes: int, now: float | None = None
) -> list[dict[str, Any]]:
    end = now or time.time()
    start = end - minutes * 60
    body = await _get(
        client,
        "Loki",
        f"{base_url}/loki/api/v1/query_range",
        {
            "query": log_query(service),
            "start": int(start * 1e9),
            "end": int(end * 1e9),
            "limit": 1000,
            "direction": "backward",
        },
    )
    entries = []
    try:
        for stream in body["data"]["result"]:
            for ts_ns, raw in stream["values"]:
                entry = _parse_line(str(raw))
                entry["_ts"] = int(ts_ns)
                entries.append(entry)
    except (KeyError, TypeError, ValueError) as exc:
        raise SourceError("Loki returned an unexpected response shape") from exc
    entries.sort(key=lambda e: e["_ts"], reverse=True)
    return entries


def summarize_errors(entries: list[dict[str, Any]]) -> dict[str, Any]:
    errors = [e for e in entries if e.get("level") in ("error", "critical")]
    first = min((e["_ts"] for e in errors), default=None)
    return {
        "total_lines": len(entries),
        "error_lines": len(errors),
        "first_error_at": iso(first / 1e9) if first else None,
        "top_errors": Counter(str(e.get("message", "")) for e in errors).most_common(3),
        "errors_by_version": dict(Counter(str(e.get("version")) for e in errors)),
    }


def errors_first(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    errors = [e for e in entries if e.get("level") in ("error", "critical")]
    return errors + [e for e in entries if e.get("level") not in ("error", "critical")]


def read_deploys(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    deploys = []
    for raw in path.read_text().splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            entry = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict) and "version" in entry:
            deploys.append(entry)
    deploys.sort(key=lambda d: str(d.get("time", "")))
    return deploys


async def check_ready(client: httpx.AsyncClient, url: str) -> str:
    try:
        resp = await client.get(url)
    except httpx.TimeoutException:
        return f"down: no answer within {client.timeout.read}s"
    except httpx.HTTPError as exc:
        return f"down: {type(exc).__name__}"
    return "up" if resp.status_code == 200 else f"not ready: HTTP {resp.status_code}"
