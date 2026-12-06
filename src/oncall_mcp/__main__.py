import argparse
import logging
import sys

import uvicorn
from starlette.types import ASGIApp

from oncall_mcp.config import Settings, load_settings
from oncall_mcp.http_auth import BearerTokenMiddleware
from oncall_mcp.server import build_server


def build_http_app(settings: Settings) -> ASGIApp:
    app = build_server(settings).streamable_http_app(host=settings.http_host)
    return BearerTokenMiddleware(app, settings.auth_token)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="oncall-mcp", description="MCP server for the ai-oncall-agent stack.")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    args = parser.parse_args(argv)

    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = load_settings()

    if args.transport == "stdio":
        build_server(settings).run("stdio")
        return

    try:
        app = build_http_app(settings)
    except ValueError as exc:
        sys.exit(f"oncall-mcp: {exc}")
    if settings.http_host not in ("127.0.0.1", "localhost", "::1"):
        logging.warning("HTTP transport bound to %s, not localhost. Make sure that is intended.", settings.http_host)
    uvicorn.run(app, host=settings.http_host, port=settings.http_port, log_level="info")


if __name__ == "__main__":
    main()
