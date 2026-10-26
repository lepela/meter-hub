"""config.toml → Config. 파일이 없으면 기본값을 쓴다."""
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

LAYOUTS = ("a", "b", "c")


@dataclass
class SourceConfig:
    name: str
    enabled: bool
    url: str
    sse_url: str | None
    poll_seconds: float
    idle_after: float


@dataclass
class Config:
    port: int = 4340
    layout_default: str = "a"
    rotate_seconds: int = 0
    sources: list[SourceConfig] = field(default_factory=list)
    limits: list[str] = field(default_factory=list)


def _default_sources() -> list[SourceConfig]:
    return [
        SourceConfig("claude", True, "http://127.0.0.1:4318/api/snapshot", "http://127.0.0.1:4318/stream", 30, 600),
        SourceConfig("codex", True, "http://127.0.0.1:8766/api/snapshot", "http://127.0.0.1:8766/api/events", 30, 600),
        SourceConfig("kimi", True, "http://127.0.0.1:8765/api/data", None, 60, 600),
        # docs/contracts/ghcp-outlet.md. usage_monitor_ghcp가 출구를 내기 전에는 「끊김」이다
        SourceConfig("ghcp", True, "http://127.0.0.1:8767/api/snapshot", "http://127.0.0.1:8767/api/events", 30, 600),
        SourceConfig("azsql", True, "http://127.0.0.1:4328/api/state", None, 300, 7200),
    ]


DEFAULT_LIMITS = ["claude:5h", "claude:7d", "codex:primary", "codex:secondary",
                  "kimi:limit5h", "kimi:monthTotal", "ghcp:premium", "ghcp:month", "azsql:prod"]


def load_config(path: Path | None) -> Config:
    data = {}
    if path is not None and Path(path).is_file():
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))

    server, layout = data.get("server", {}), data.get("layout", {})
    default = layout.get("default", "a")
    sources = []
    for s in _default_sources():
        over = data.get("sources", {}).get(s.name, {})
        sources.append(replace(s, **{k: over[k] for k in ("enabled", "url", "sse_url", "poll_seconds", "idle_after")
                                     if k in over}))
    return Config(
        port=int(server.get("port", 4340)),
        layout_default=default if default in LAYOUTS else "a",
        rotate_seconds=int(layout.get("rotate_seconds", 0)),
        sources=sources,
        limits=list(data.get("limits", DEFAULT_LIMITS)),
    )
