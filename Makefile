.PHONY: install test lint inspector http stdio demo

install:
	uv sync

test:
	uv run pytest -q

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy

inspector:
	npx -y @modelcontextprotocol/inspector uv --directory $(CURDIR) run oncall-mcp

http:
	uv run oncall-mcp --transport http

stdio:
	uv run oncall-mcp

demo:
	uv run python scripts/demo_client.py
