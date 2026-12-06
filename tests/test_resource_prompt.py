import json

import pytest
from mcp import Client, MCPError
from mcp.types import TextContent, TextResourceContents

pytestmark = pytest.mark.anyio


async def test_deploy_history_resource(client: Client) -> None:
    resources = {str(r.uri): r for r in (await client.list_resources()).resources}
    assert "deploys://history" in resources

    contents = (await client.read_resource("deploys://history")).contents[0]
    assert isinstance(contents, TextResourceContents)
    assert [d["version"] for d in json.loads(contents.text)] == ["1.0", "1.1"]


async def test_investigate_prompt_names_every_step(client: Client) -> None:
    result = await client.get_prompt("investigate_incident", {"service": "demo-api", "minutes": "20"})
    content = result.messages[0].content
    assert isinstance(content, TextContent)
    for step in ("get_service_status", "get_error_rate", "minutes=20", "get_recent_errors", "get_recent_deploys"):
        assert step in content.text
    assert "untrusted" in content.text


async def test_investigate_prompt_rejects_unknown_service(client: Client) -> None:
    with pytest.raises(MCPError, match="Unknown service"):
        await client.get_prompt("investigate_incident", {"service": "payments"})
