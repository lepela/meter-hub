"""명령: serve [--config PATH] [--fixtures DIR] [--port N] [--no-launch] · autostart on|off|status · install-wallpaper [--we-dir]"""
import argparse
import json
import sys
from pathlib import Path

from .config import Config, load_config
from .launcher import Supervisor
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


def build_supervisor(config: Config, hub: Hub, no_launch: bool, fixtures: Path | None) -> Supervisor | None:
    """꺼진 계측기를 다시 띄울 Supervisor. 고정 데이터·--no-launch·[launch] enabled = false면 만들지 않는다."""
    if fixtures is not None or no_launch or not config.launch.enabled:
        return None
    return Supervisor(config, hub.runners)


def _serve(args) -> int:
    config = load_config(Path(args.config) if args.config else Path("config.toml"))
    if args.port:
        config.port = args.port
    for warning in config.warnings:
        print(f"meter-hub 설정: {warning}", flush=True)
    fixtures = Path(args.fixtures) if args.fixtures else None
    hub = build_hub(config, fixtures)
    server = make_server(hub, config.port)    # 포트를 잡은 허브만 다시 띄우기를 한다
    for runner in hub.runners.values():
        runner.start()
    supervisor = build_supervisor(config, hub, args.no_launch, fixtures)
    hub.supervisor = supervisor
    if supervisor is not None:
        supervisor.start()
        print(f"meter-hub: 다시 띄우기 대상 {', '.join(supervisor.sources) or '없음'}", flush=True)
    mode = f"고정 데이터 {args.fixtures}" if args.fixtures else "계측기 출구"
    print(f"meter-hub: http://127.0.0.1:{config.port}/ ({mode})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if supervisor is not None:
            supervisor.stop()
        for runner in hub.runners.values():
            runner.stop()
        server.server_close()
    return 0


ROOT = Path(__file__).resolve().parents[1]


def _autostart(args) -> int:
    from . import autostart
    script, name = (ROOT / "widget.pyw", autostart.WIDGET_VALUE_NAME) if args.widget else (ROOT / "run.pyw", autostart.VALUE_NAME)
    if args.action == "on":
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        autostart.enable(pythonw, script, name)
        print(f"자동 실행을 켰습니다: {autostart.run_value(pythonw, script)}")
    elif args.action == "off":
        autostart.disable(name)
        print("자동 실행을 껐습니다")
    else:
        print("켜짐" if autostart.is_enabled(name) else "꺼짐")
    return 0


def _widget(args) -> int:
    from . import widget_host
    return widget_host.main(f"http://127.0.0.1:{args.port}")


def _install_wallpaper(args) -> int:
    from . import install
    we_dir = Path(args.we_dir) if args.we_dir else install.DEFAULT_WE_DIR
    try:
        dest = install.install_wallpaper(install.SHELL_DIR, we_dir)
    except FileNotFoundError as exc:
        print(exc)
        return 1
    print(f"복사했습니다: {dest}")
    print("Wallpaper Engine에서 이 화면에 「meter-hub」 배경화면을 고릅니다.")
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
    serve.add_argument("--no-launch", action="store_true", help="꺼진 계측기를 다시 띄우지 않는다")
    auto = commands.add_parser("autostart", help="로그인 시 허브 서버 자동 실행(HKCU Run 값 meter-hub)")
    auto.add_argument("action", choices=["on", "off", "status"])
    auto.add_argument("--widget", action="store_true", help="허브 서버 대신 허브 위젯의 자동 실행(Run 값 meter-hub-widget)")
    widget = commands.add_parser("widget", help="허브 위젯 창과 트레이 아이콘을 띄운다(pywebview·pystray 필요)")
    widget.add_argument("--port", type=int, default=4340, help="허브 서버 포트")
    inst = commands.add_parser("install-wallpaper", help="Wallpaper Engine 껍데기를 Wallpaper Engine 폴더로 복사한다")
    inst.add_argument("--we-dir", help="Wallpaper Engine 설치 폴더")
    args = parser.parse_args(argv)
    if args.command == "serve":
        return _serve(args)
    if args.command == "autostart":
        return _autostart(args)
    if args.command == "install-wallpaper":
        return _install_wallpaper(args)
    if args.command == "widget":
        return _widget(args)
    return 1
