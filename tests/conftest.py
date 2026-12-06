import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from mcp import Client

from oncall_mcp.config import Settings
from oncall_mcp.server import build_server

PROM = "http://prometheus.test"
LOKI = "http://loki.test"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def deploys_file(tmp_path: Path) -> Path:
    path = tmp_path / "deploys.jsonl"
    rows = [
        {"version": "1.0", "time": "2026-12-06T10:00:00Z"},
        {"version": "1.1", "time": "2026-12-06T10:05:00Z"},
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


@pytest.fixture
def settings(tmp_path: Path, deploys_file: Path) -> Settings:
    return Settings(
        prometheus_url=PROM,
        loki_url=LOKI,
        deploys_file=deploys_file,
        allowed_services=("demo-api",),
        source_timeout_seconds=1,
        audit_log_file=tmp_path / "audit" / "rollback_audit.jsonl",
        auth_token="test-token-123",
    )


@pytest.fixture
async def client(settings: Settings) -> AsyncIterator[Client]:
    async with Client(build_server(settings)) as c:
        yield c


def prom_series(points: list[tuple[float, float]]) -> dict[str, Any]:
    return {"status": "success", "data": {"result": [{"values": [[ts, str(v)] for ts, v in points]}]}}


def loki_streams(lines: list[tuple[int, dict[str, Any] | str]]) -> dict[str, Any]:
    values = [[str(ts), raw if isinstance(raw, str) else json.dumps(raw)] for ts, raw in lines]
    return {"status": "success", "data": {"result": [{"stream": {"service": "demo-api"}, "values": values}]}}


def text(result: Any) -> str:
    return str(result.content[0].text)
