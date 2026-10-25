"""창 없이 허브 서버를 띄우는 실행 파일. 로그인 시 자동 실행(Run 레지스트리)이 이 파일을 pythonw로 연다.

Run 값에는 작업 폴더를 줄 수 없어 `-m meter_hub`를 쓰지 못한다. 이 파일이 자기 폴더를 경로에 넣고,
설정은 이 폴더의 config.toml(없으면 기본값)을 쓴다. pythonw에는 콘솔이 없으므로 출력은 로그 파일로 보낸다.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

log_dir = Path(os.environ.get("LOCALAPPDATA", str(ROOT))) / "meter-hub"
log_dir.mkdir(parents=True, exist_ok=True)
sys.stdout = sys.stderr = open(log_dir / "hub.log", "a", encoding="utf-8", buffering=1)

from meter_hub import cli  # noqa: E402

sys.exit(cli.main(["serve", "--config", str(ROOT / "config.toml")]))
