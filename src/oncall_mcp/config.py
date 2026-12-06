import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _path(value: str) -> Path:
    p = Path(value).expanduser()
    return p if p.is_absolute() else PROJECT_ROOT / p


@dataclass(frozen=True)
class Settings:
    prometheus_url: str = "http://localhost:9090"
    loki_url: str = "http://localhost:3100"
    deploys_file: Path = Path.home() / "ai-oncall-agent" / "data" / "deploys.jsonl"
    allowed_services: tuple[str, ...] = ("demo-api",)
    source_timeout_seconds: float = 5.0
    audit_log_file: Path = PROJECT_ROOT / "data" / "rollback_audit.jsonl"
    http_host: str = "127.0.0.1"
    http_port: int = 8765
    auth_token: str = field(default="", repr=False)


def load_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env")
    defaults = Settings()
    services = os.getenv("ALLOWED_SERVICES", ",".join(defaults.allowed_services))
    return Settings(
        prometheus_url=os.getenv("PROMETHEUS_URL", defaults.prometheus_url).rstrip("/"),
        loki_url=os.getenv("LOKI_URL", defaults.loki_url).rstrip("/"),
        deploys_file=_path(os.getenv("DEPLOYS_FILE", str(defaults.deploys_file))),
        allowed_services=tuple(s.strip() for s in services.split(",") if s.strip()),
        source_timeout_seconds=float(os.getenv("SOURCE_TIMEOUT_SECONDS", str(defaults.source_timeout_seconds))),
        audit_log_file=_path(os.getenv("AUDIT_LOG_FILE", str(defaults.audit_log_file))),
        http_host=os.getenv("MCP_HTTP_HOST", defaults.http_host),
        http_port=int(os.getenv("MCP_HTTP_PORT", str(defaults.http_port))),
        auth_token=os.getenv("MCP_AUTH_TOKEN", ""),
    )
