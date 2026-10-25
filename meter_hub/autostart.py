"""로그인 시 자동 실행. HKCU Run 값 하나가 pythonw로 run.pyw를 연다."""
from pathlib import Path

try:
    import winreg
except ImportError:          # Windows가 아닌 곳에서 시험할 때
    winreg = None

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "meter-hub"


def run_value(pythonw: Path, script: Path) -> str:
    return f'"{pythonw}" "{script}"'


def enable(pythonw: Path, script: Path) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, run_value(pythonw, script))


def disable() -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        try:
            winreg.DeleteValue(key, VALUE_NAME)
        except FileNotFoundError:
            pass


def current_value() -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, VALUE_NAME)[0]
    except FileNotFoundError:
        return None


def is_enabled() -> bool:
    return current_value() is not None
