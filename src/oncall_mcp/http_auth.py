import hmac
import json
import logging

from starlette.types import ASGIApp, Receive, Scope, Send

log = logging.getLogger("oncall_mcp.http")


class BearerTokenMiddleware:
    """Reject every HTTP request that does not carry `Authorization: Bearer <token>`."""

    def __init__(self, app: ASGIApp, token: str) -> None:
        if not token:
            raise ValueError("MCP_AUTH_TOKEN is empty; refusing to start the HTTP transport without auth.")
        self.app = app
        self._expected = f"Bearer {token}".encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        supplied = dict(scope.get("headers") or []).get(b"authorization", b"")
        if hmac.compare_digest(supplied, self._expected):
            await self.app(scope, receive, send)
            return
        log.warning(
            "rejected %s %s: %s bearer token",
            scope.get("method"),
            scope.get("path"),
            "wrong" if supplied else "missing",
        )
        body = json.dumps({"error": "unauthorized", "detail": "missing or wrong bearer token"}).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [(b"content-type", b"application/json"), (b"www-authenticate", b"Bearer")],
            }
        )
        await send({"type": "http.response.body", "body": body})
