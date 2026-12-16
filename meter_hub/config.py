"""config.toml → Config. 파일이 없으면 기본값을 쓴다."""
import math
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path, PureWindowsPath

LAYOUTS = ("a", "b", "c")
NO_LAUNCH = frozenset({"azsql"})      # 로그인·MFA가 필요한 계측기. 허브가 띄우지 않는다(스펙 §11)


@dataclass
class LaunchSpec:
    """출처 하나를 띄우는 명령. 셸을 거치지 않고 command를 그대로 실행한다."""
    command: list[str]
    cwd: str
    enabled: bool = True


@dataclass
class LaunchSettings:
    enabled: bool = True
    log_dir: Path | None = None          # None이면 %LOCALAPPDATA%\meter-hub\launch
    startup_grace_seconds: float = 120.0
    down_for_seconds: float = 60.0
    start_timeout_seconds: float = 90.0
    retry_seconds: float = 300.0
    max_attempts: int = 3


@dataclass
class SourceConfig:
    name: str
    enabled: bool
    url: str
    sse_url: str | None
    poll_seconds: float
    idle_after: float
    launch: LaunchSpec | None = None


@dataclass
class Config:
    port: int = 4340
    layout_default: str = "a"
    rotate_seconds: int = 0
    sources: list[SourceConfig] = field(default_factory=list)
    limits: list[str] = field(default_factory=list)
    launch: LaunchSettings = field(default_factory=LaunchSettings)
    warnings: list[str] = field(default_factory=list)


def _default_sources() -> list[SourceConfig]:
    return [
        SourceConfig("claude", True, "http://127.0.0.1:4318/api/snapshot", "http://127.0.0.1:4318/stream", 30, 600),
        SourceConfig("codex", True, "http://127.0.0.1:8766/api/snapshot", "http://127.0.0.1:8766/api/events", 30, 600),
        SourceConfig("agy", True, "http://127.0.0.1:8768/api/snapshot", "http://127.0.0.1:8768/stream", 30, 600),
        # docs/contracts/ghcp-outlet.md. usage_monitor_ghcp가 출구를 내기 전에는 「끊김」이다
        SourceConfig("ghcp", True, "http://127.0.0.1:8767/api/snapshot", "http://127.0.0.1:8767/api/events", 30, 600),
        SourceConfig("azsql", True, "http://127.0.0.1:4328/api/state", None, 300, 7200),
    ]


DEFAULT_LIMITS = ["claude:5h", "claude:7d", "codex:primary", "codex:secondary",
                  "agy:5h", "agy:7d", "ghcp:premium", "ghcp:month", "azsql:prod"]


def _launch_spec(name: str, table: dict | None, warnings: list[str]) -> LaunchSpec | None:
    """[sources.<name>.launch]를 읽는다. 쓸 수 없는 표는 버리고 경고를 남긴다."""
    if table is None:
        return None
    if not isinstance(table, dict):
        warnings.append(f"{name}: launch는 표([sources.{name}.launch])여야 합니다. 무시합니다")
        return None
    if name in NO_LAUNCH:
        warnings.append(f"{name}: 로그인이 필요한 계측기라 launch 설정을 무시합니다")
        return None
    command, cwd = table.get("command"), table.get("cwd")
    if not (isinstance(command, list) and command and all(isinstance(c, str) for c in command)):
        warnings.append(f"{name}: launch.command는 비어 있지 않은 문자열 배열이어야 합니다. 무시합니다")
        return None
    if not PureWindowsPath(command[0]).is_absolute():
        warnings.append(f"{name}: launch.command의 첫 항목은 절대 경로여야 합니다. 무시합니다")
        return None
    if not isinstance(cwd, str) or not cwd:
        warnings.append(f"{name}: launch.cwd가 없습니다. 무시합니다")
        return None
    enabled = table.get("enabled", True)
    if not isinstance(enabled, bool):
        warnings.append(f"{name}: launch.enabled는 true 또는 false여야 합니다. 무시합니다")
        return None
    return LaunchSpec(list(command), cwd, enabled)


def _seconds(value) -> float | None:
    """0 이상의 유한한 초. 불리언·문자열·inf·nan·float로 바꿀 수 없는 큰 정수는 None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        value = float(value)
    except OverflowError:
        return None
    return value if math.isfinite(value) and value >= 0 else None


def _launch_settings(table, warnings: list[str]) -> LaunchSettings:
    """[launch]를 읽는다. 형식이 틀린 칸은 경고를 남기고, enabled는 끄고 나머지는 기본값을 쓴다."""
    d = LaunchSettings()
    if not isinstance(table, dict):
        warnings.append("launch는 표([launch])여야 합니다. 기본값을 씁니다")
        return d
    enabled = table.get("enabled", d.enabled)
    if not isinstance(enabled, bool):
        warnings.append("launch.enabled는 true 또는 false여야 합니다. 다시 띄우기를 끕니다")
        enabled = False
    log_dir = table.get("log_dir", "")
    if not isinstance(log_dir, str):
        warnings.append("launch.log_dir는 문자열이어야 합니다. 기본 위치를 씁니다")
        log_dir = ""
    numbers = {}
    for key in ("startup_grace_seconds", "down_for_seconds", "start_timeout_seconds", "retry_seconds"):
        default = getattr(d, key)
        value = _seconds(table.get(key, default))
        if value is None:
            warnings.append(f"launch.{key}는 0 이상의 유한한 숫자여야 합니다. 기본값 {default:g}를 씁니다")
            value = default
        numbers[key] = value
    attempts = table.get("max_attempts", d.max_attempts)
    if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts < 0:
        warnings.append(f"launch.max_attempts는 0 이상의 정수여야 합니다. 기본값 {d.max_attempts}를 씁니다")
        attempts = d.max_attempts
    numbers["max_attempts"] = attempts
    return LaunchSettings(enabled=enabled, log_dir=Path(log_dir) if log_dir else None, **numbers)


def load_config(path: Path | None) -> Config:
    data = {}
    if path is not None and Path(path).is_file():
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))

    server, layout = data.get("server", {}), data.get("layout", {})
    default = layout.get("default", "a")
    sources, warnings = [], []
    for s in _default_sources():
        over = data.get("sources", {}).get(s.name, {})
        sources.append(replace(s, **{k: over[k] for k in ("enabled", "url", "sse_url", "poll_seconds", "idle_after")
                                     if k in over},
                               launch=_launch_spec(s.name, over.get("launch"), warnings)))
    return Config(
        port=int(server.get("port", 4340)),
        layout_default=default if default in LAYOUTS else "a",
        rotate_seconds=int(layout.get("rotate_seconds", 0)),
        sources=sources,
        limits=list(data.get("limits", DEFAULT_LIMITS)),
        launch=_launch_settings(data.get("launch", {}), warnings),
        warnings=warnings,
    )
