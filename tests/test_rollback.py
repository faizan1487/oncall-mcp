import json

import pytest
import respx
from mcp import Client

from oncall_mcp.config import Settings

from .conftest import text

pytestmark = pytest.mark.anyio


async def test_dry_run_returns_plan_and_writes_nothing(client: Client, settings: Settings) -> None:
    before = settings.deploys_file.read_bytes()
    with respx.mock:
        result = await client.call_tool("rollback", {"to_version": "1.0"})
    data = result.structured_content
    assert data is not None
    assert data["mode"] == "dry-run"
    assert data["plan"]["from_version"] == "1.1"
    assert data["plan"]["executed"] is False
    assert not settings.audit_log_file.exists()
    assert settings.deploys_file.read_bytes() == before


async def test_confirm_only_appends_audit_line(client: Client, settings: Settings) -> None:
    before = settings.deploys_file.read_bytes()
    with respx.mock:
        first = await client.call_tool("rollback", {"to_version": "1.0", "confirm": True})
        await client.call_tool("rollback", {"to_version": "1.0", "confirm": True})

    data = first.structured_content
    assert data is not None
    assert data["mode"] == "approval-recorded"
    records = [json.loads(line) for line in settings.audit_log_file.read_text().splitlines()]
    assert len(records) == 2
    assert records[0]["to_version"] == "1.0"
    assert records[0]["from_version"] == "1.1"
    assert records[0]["approved_by"].startswith("human")
    assert records[0]["executed"] is False
    assert settings.deploys_file.read_bytes() == before


@pytest.mark.parametrize(
    ("version", "reason"),
    [
        ("9.9", "not in the deploy history"),
        ("1.1", "already the current version"),
        ("1.0; rm -rf /", "1-32 characters"),
    ],
)
async def test_rejects_bad_versions_without_writing(
    client: Client, settings: Settings, version: str, reason: str
) -> None:
    result = await client.call_tool("rollback", {"to_version": version, "confirm": True})
    assert result.is_error
    assert reason in text(result)
    assert not settings.audit_log_file.exists()


async def test_tool_description_says_it_changes_nothing(client: Client) -> None:
    tools = {t.name: t for t in (await client.list_tools()).tools}
    description = tools["rollback"].description or ""
    assert "NEVER changes the running service" in description
    assert "audit log" in description
