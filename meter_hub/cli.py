"""명령: serve [--config PATH] [--fixtures DIR] [--port N]"""
import argparse
import json
import sys
from pathlib import Path

from .config import Config, load_config
from .runner import FixtureRunner, SourceRunner
from .server import make_server
from .state import Hub


def build_hub(config: Config, fixtures: Path | None) -> Hub:
    """fixtures가 있으면 고정 데이터 러너와 실측 시각에 고정한 시계로 허브를 만든다."""
    enabled = [s for s in config.sources if s.enabled]
    if fixtures is not None:
        captured = json.loads((Path(fixtures) / "_meta.json").read_text(encoding="utf-8"))["captured_at"]
        clock = lambda: captured  # noqa: E731
        runners = {s.name: FixtureRunner(s.name, Path(fixtures) / f"{s.name}.json", clock=clock) for s in enabled}
        hub = Hub(config, runners, clock=clock)
        hub.notify()                         # 고정 데이터의 분 단위 값을 버퍼에 넣는다
        return hub
    hub = Hub(config, {})
    hub.runners.update({s.name: SourceRunner(s.name, s.url, s.sse_url, s.poll_seconds, s.idle_after,
                                             on_change=hub.notify) for s in enabled})
    return hub


def _serve(args) -> int:
    config = load_config(Path(args.config) if args.config else Path("config.toml"))
    if args.port:
        config.port = args.port
    hub = build_hub(config, Path(args.fixtures) if args.fixtures else None)
    server = make_server(hub, config.port)
    for runner in hub.runners.values():
        runner.start()
    mode = f"고정 데이터 {args.fixtures}" if args.fixtures else "계측기 출구"
    print(f"meter-hub: http://127.0.0.1:{config.port}/ ({mode})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for runner in hub.runners.values():
            runner.stop()
        server.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):    # 파이프 출력에서도 한글이 깨지지 않게 한다
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="meter-hub")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="허브 서버를 띄운다")
    serve.add_argument("--config", help="설정 파일 (기본: ./config.toml, 없으면 기본값)")
    serve.add_argument("--fixtures", help="계측기 대신 이 폴더의 고정 데이터를 쓴다")
    serve.add_argument("--port", type=int)
    args = parser.parse_args(argv)
    if args.command == "serve":
        return _serve(args)
    return 1
