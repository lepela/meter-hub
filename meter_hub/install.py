"""Wallpaper Engine 껍데기(wallpaper/meter-hub)를 Wallpaper Engine 프로젝트 폴더로 복사한다.

Wallpaper Engine의 설정 파일(config.json)은 읽거나 쓰지 않는다. 화면에 고르는 일은 사용자가 한다.
"""
import shutil
from pathlib import Path

DEFAULT_WE_DIR = Path(r"C:\Program Files (x86)\Steam\steamapps\common\wallpaper_engine")
SHELL_DIR = Path(__file__).resolve().parents[1] / "wallpaper" / "meter-hub"


def install_wallpaper(src: Path, we_dir: Path) -> Path:
    if not Path(we_dir).is_dir():
        raise FileNotFoundError(f"Wallpaper Engine 폴더가 없습니다: {we_dir}")
    dest = Path(we_dir) / "projects" / "myprojects" / "meter-hub"
    dest.mkdir(parents=True, exist_ok=True)
    for f in Path(src).iterdir():
        if f.is_file():
            shutil.copy2(f, dest / f.name)
    return dest
