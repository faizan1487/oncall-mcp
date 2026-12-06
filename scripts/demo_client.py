"""Start oncall-mcp over stdio, the way Claude Desktop does, and call every tool once."""

import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]


async def main() -> None:
    server = StdioServerParameters(command="uv", args=["--directory", str(ROOT), "run", "oncall-mcp"])
    async with Client(server) as client:
        tools = [t.name for t in (await client.list_tools()).tools]
        print("tools:", ", ".join(tools))
        calls: list[tuple[str, dict[str, object]]] = [
            ("get_service_status", {}),
            ("get_error_rate", {"minutes": 15}),
            ("get_recent_errors", {"limit": 3}),
            ("get_recent_deploys", {"limit": 3}),
            ("rollback", {"to_version": "1.0"}),
        ]
        for name, args in calls:
            result = await client.call_tool(name, args)
            body = "\n".join(getattr(c, "text", "") for c in result.content)
            print(f"\n=== {name}({args}){'  [ERROR]' if result.is_error else ''}\n{body}")


if __name__ == "__main__":
    asyncio.run(main())
    sys.exit(0)
