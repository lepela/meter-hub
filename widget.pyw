"""허브 위젯 창과 트레이 아이콘. 로그인 시 자동 실행(Run 값 meter-hub-widget)이 이 파일을 pythonw로 연다.

허브 서버(run.pyw)와 따로 돈다. pywebview·pystray·Pillow가 있어야 한다(pip install ".[widget]").
pythonw에는 콘솔이 없으므로 출력은 로그 파일로 보낸다.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

log_dir = Path(os.environ.get("LOCALAPPDATA", str(ROOT))) / "meter-hub"
log_dir.mkdir(parents=True, exist_ok=True)
sys.stdout = sys.stderr = open(log_dir / "widget.log", "a", encoding="utf-8", buffering=1)

from meter_hub import cli  # noqa: E402

sys.exit(cli.main(["widget"]))
