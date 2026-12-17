"""로그인 시 자동 실행. HKCU Run 값 하나가 pythonw로 run.pyw를 연다."""
from pathlib import Path

try:
    import winreg
except ImportError:          # Windows가 아닌 곳에서 시험할 때
    winreg = None

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "meter-hub"
WIDGET_VALUE_NAME = "meter-hub-widget"     # 허브 위젯(widget.pyw). 허브 서버와 따로 켜고 끈다


def run_value(pythonw: Path, script: Path) -> str:
    return f'"{pythonw}" "{script}"'


def enable(pythonw: Path, script: Path, name: str = VALUE_NAME) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, run_value(pythonw, script))


def disable(name: str = VALUE_NAME) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        try:
            winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass


def current_value(name: str = VALUE_NAME) -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, name)[0]
    except FileNotFoundError:
        return None


def is_enabled(name: str = VALUE_NAME) -> bool:
    return current_value(name) is not None
