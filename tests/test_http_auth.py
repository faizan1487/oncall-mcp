from collections.abc import Iterator

import pytest
from starlette.testclient import TestClient

from oncall_mcp.__main__ import build_http_app
from oncall_mcp.config import Settings

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "pytest", "version": "0"},
    },
}
HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


@pytest.fixture
def http(settings: Settings) -> Iterator[TestClient]:
    with TestClient(build_http_app(settings), base_url="http://127.0.0.1:8765") as c:
        yield c


def test_correct_token_reaches_the_mcp_server(http: TestClient) -> None:
    resp = http.post("/mcp", json=INITIALIZE, headers={**HEADERS, "Authorization": "Bearer test-token-123"})
    assert resp.status_code == 200
    assert "oncall-mcp" in resp.text


def test_missing_token_is_rejected(http: TestClient) -> None:
    resp = http.post("/mcp", json=INITIALIZE, headers=HEADERS)
    assert resp.status_code == 401
    assert "oncall-mcp" not in resp.text


@pytest.mark.parametrize("value", ["Bearer wrong", "Bearer test-token-1234", "test-token-123", "Basic test-token-123"])
def test_wrong_token_is_rejected(http: TestClient, value: str) -> None:
    resp = http.post("/mcp", json=INITIALIZE, headers={**HEADERS, "Authorization": value})
    assert resp.status_code == 401
    assert "test-token-123" not in resp.text


def test_refuses_to_build_without_a_token(settings: Settings) -> None:
    no_token = Settings(**{**settings.__dict__, "auth_token": ""})
    with pytest.raises(ValueError, match="MCP_AUTH_TOKEN is empty"):
        build_http_app(no_token)


def test_settings_repr_hides_the_token(settings: Settings) -> None:
    assert "test-token-123" in settings.auth_token
    assert "test-token-123" not in repr(settings)
