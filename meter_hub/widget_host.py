"""허브 위젯 창과 트레이 아이콘. 실행: pythonw widget.pyw (또는 python -m meter_hub widget)

허브 서버(4340)가 내주는 /widget 을 테두리 없는 항상-위 창 하나에 띄운다. 계측기마다 따로 띄우던 위젯을 대신한다.
- 허브가 응답할 때까지 "대기 중" 화면을 보이고 3초마다 다시 확인한다
- 창 위치·구성(mini | m | l)·투명도·보임 여부를 %LOCALAPPDATA%\\meter-hub\\widget.json 에 기억한다
- 창 높이는 페이지(hub-widget.js)가 내용에 맞춰 알려 준다. 여기서는 모니터 배율을 곱해 맞춘다
- × 버튼과 트레이 메뉴는 창을 숨기기만 한다. 끝내기는 트레이 메뉴에서
- 하단의 Claude 세션 줄을 누르면 usage-monitor에 확인함을 알리고 Claude 앱의 그 세션을 연다
- 트레이 아이콘에 확인 안 한 대기·결정·오류 개수 배지를 붙이고, 새 대기·결정 필요가 생기면 숨긴 위젯을 띄운다
  (usage-monitor 트레이가 하던 일. 계측기는 이제 백엔드만 돈다)

이 모듈은 pywebview·pystray·Pillow가 있어야 한다. 허브 서버(serve)는 이것들 없이 돈다.
창 위치·크기는 pywebview가 아니라 Win32 API로 다룬다(테두리 없는 창의 크기·배율 처리가 맞지 않는다).
"""
import ctypes
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from ctypes import wintypes
from pathlib import Path

from . import session_alerts

HOME = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "meter-hub"
STATE_PATH = HOME / "widget.json"
TITLE = "Meter Hub"
DEFAULTS = {"size": "m", "w": 320, "h": 400, "x": None, "y": None, "visible": True, "opacity": 100,
            "auto_show": True, "scale": 1.0}   # scale: 위젯 크기 배율(Ctrl+마우스 휠, 50~200%)       # auto_show: Claude 세션에 확인 안 한 대기·결정 필요가 새로 생기면 숨긴 위젯을 띄운다
SESSION_POLL_SEC = 3                 # 트레이 배지·툴팁을 맞추려고 허브 상태를 읽는 간격
OPACITY_LEVELS = (100, 85, 70, 55, 40)
MARGIN = 16
BACKGROUND = "#14191f"
WAIT_HTML = (
    f"<body style='margin:0;background:{BACKGROUND};color:#98a7b6;font:13px system-ui,\"Malgun Gothic\";"
    "display:flex;align-items:center;justify-content:center;height:100vh'>meter-hub 허브 대기 중</body>"
)

user32 = ctypes.windll.user32 if os.name == "nt" else None
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x1, 0x2, 0x4, 0x10
GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_LAYERED = -20, 0x80, 0x40000, 0x80000
LWA_ALPHA, SW_HIDE, SW_SHOWNA, WM_CLOSE = 0x2, 0, 8, 0x0010


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


def _setup_win32():
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    user32.MonitorFromPoint.restype = wintypes.HANDLE
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.MonitorFromWindow.restype = wintypes.HANDLE
    user32.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_ubyte, wintypes.DWORD]


# ── 설정 ─────────────────────────────────────────────
_STATE_LOCK = threading.Lock()


def load_state(path: Path | None = None) -> dict:
    path = path or STATE_PATH
    try:
        return {**DEFAULTS, **json.loads(path.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def save_state(state: dict, path: Path | None = None) -> None:
    """여러 스레드(트레이·페이지·창 이동)가 함께 저장한다. 잠그고 임시 파일을 한 번에 바꾼다."""
    path = path or STATE_PATH
    with _STATE_LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.stem}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(state), encoding="utf-8")
        os.replace(tmp, path)


def keep_inside(x, y, w, h, work):
    """창이 작업 영역(왼, 위, 오른, 아래) 밖으로 나가면 안으로 당긴다. 화면보다 크면 위·왼쪽을 맞춘다."""
    left, top, right, bottom = work
    return max(left, min(x, right - w)), max(top, min(y, bottom - h))


def clamp_opacity(percent) -> int:
    return max(30, min(100, int(percent)))


APP_SESSION_RE = re.compile(r"^local_[A-Za-z0-9-]{1,64}$")     # Claude 앱의 claude:// 처리기와 같은 규칙


def session_url(app_session_id) -> str:
    """앱의 그 세션으로 이동하는 링크. 앱 세션 ID를 모르거나 형식이 다르면 앱만 띄운다."""
    if isinstance(app_session_id, str) and APP_SESSION_RE.match(app_session_id):
        return f"claude://code/continue?session={app_session_id}"
    return "claude://"


# 허브 위젯 하단 최근 세션 줄이 여는 앱 링크. Codex 앱(codex://threads/<thread-id>),
# GitHub Copilot 앱(ghapp://sessions/<세션 ID>). 그 밖의 형식은 열지 않는다
APP_LINK_RE = re.compile(r"^(codex://threads/[A-Za-z0-9-]{1,64}"
                         r"|ghapp://sessions/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$")


def pictures_dir() -> Path:
    """Windows 「사진」 폴더(알려진 폴더 FOLDERID_Pictures). OneDrive로 옮겼으면 그 위치다. 못 읽으면 ~/Pictures."""
    if os.name == "nt":
        class GUID(ctypes.Structure):
            _fields_ = [("d1", ctypes.c_ulong), ("d2", ctypes.c_ushort), ("d3", ctypes.c_ushort), ("d4", ctypes.c_ubyte * 8)]
        folder = GUID(0x33E28130, 0x4E1E, 0x4676, (ctypes.c_ubyte * 8)(0x83, 0x5A, 0x98, 0x39, 0x5C, 0x3B, 0xC3, 0xBB))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(folder), 0, None, ctypes.byref(out)) == 0:
            try:
                return Path(out.value)
            finally:
                ctypes.windll.ole32.CoTaskMemFree(out)
    return Path.home() / "Pictures"


def capture_dir() -> Path:
    return pictures_dir() / "meter-hub"


def capture_path(now: float, base: Path | None = None) -> Path:
    """캡처 파일 경로: <사진>/meter-hub/meter-hub-YYYYMMDD-HHMMSS.png"""
    return (base or capture_dir()) / time.strftime("meter-hub-%Y%m%d-%H%M%S.png", time.localtime(now))


def dib_bytes(image) -> bytes:
    """클립보드(CF_DIB)에 넣을 바이트. BMP 파일에서 앞 14바이트(파일 머리)를 뗀 것이다."""
    import io
    buf = io.BytesIO()
    image.convert("RGB").save(buf, "BMP")
    return buf.getvalue()[14:]


def copy_image_to_clipboard(image) -> bool:
    data = dib_bytes(image)
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    k32.GlobalAlloc.restype = ctypes.c_void_p
    k32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    u32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    u32.SetClipboardData.restype = ctypes.c_void_p
    handle = k32.GlobalAlloc(0x0042, len(data))                       # GMEM_MOVEABLE | GMEM_ZEROINIT
    if not handle:
        return False
    ctypes.memmove(k32.GlobalLock(handle), data, len(data))
    k32.GlobalUnlock(handle)
    if not u32.OpenClipboard(None):
        return False
    try:
        u32.EmptyClipboard()
        return bool(u32.SetClipboardData(8, handle))                    # CF_DIB
    finally:
        u32.CloseClipboard()


def is_local_base(url) -> bool:
    return isinstance(url, str) and url.startswith(("http://127.0.0.1:", "http://localhost:"))


# ── Win32 창 다루기 ───────────────────────────────────
def find_hwnd():
    found, pid = [], os.getpid()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(64)
            user32.GetWindowTextW(hwnd, buf, 64)
            if buf.value == TITLE:
                found.append(hwnd)
                return False
        return True

    user32.EnumWindows(visit, 0)
    return found[0] if found else None


def window_pos(hwnd):
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top


def fit_size(hwnd, w_css, h_css):
    """창이 놓인 모니터의 배율로 크기를 정하고, 넘치면 그 모니터의 작업 영역 안으로 옮긴다."""
    scale = user32.GetDpiForWindow(hwnd) / 96
    w, h = round(w_css * scale), round(h_css * scale)
    user32.SetWindowPos(hwnd, None, 0, 0, w, h, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE)
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(info)
    monitor = user32.MonitorFromWindow(hwnd, 2)
    if not monitor or not user32.GetMonitorInfoW(wintypes.HANDLE(monitor), ctypes.byref(info)):
        return
    x, y = window_pos(hwnd)
    work = info.rcWork
    nx, ny = keep_inside(x, y, w, h, (work.left, work.top, work.right, work.bottom))
    if (nx, ny) != (x, y):
        user32.SetWindowPos(hwnd, None, nx, ny, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)


def default_position(hwnd, w_css, h_css):
    area = wintypes.RECT()
    user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)       # SPI_GETWORKAREA
    user32.SetWindowPos(hwnd, None, area.left, area.top, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
    scale = user32.GetDpiForWindow(hwnd) / 96
    return area.right - round(w_css * scale) - MARGIN, area.bottom - round(h_css * scale) - MARGIN


def hide_from_taskbar(hwnd):
    style = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    user32.ShowWindow(hwnd, SW_HIDE)
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, (style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)
    user32.ShowWindow(hwnd, SW_SHOWNA)


def apply_opacity(hwnd, percent):
    style = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED)
    user32.SetLayeredWindowAttributes(hwnd, 0, round(255 * clamp_opacity(percent) / 100), LWA_ALPHA)


# ── 페이지가 부르는 함수 ──────────────────────────────
class Api:
    """밑줄로 시작하지 않는 속성은 pywebview가 페이지에 노출하려고 훑으므로 상태는 밑줄 이름으로 둔다."""

    def __init__(self, state, base):
        self._state, self._base, self._hwnd, self._window = state, base, None, None
        self._on_visibility = None              # 트레이 메뉴의 체크 표시를 다시 그리게 한다

    def set_size(self, size, w, h):
        self._state.update(size=size, w=int(w), h=int(h))
        if self._hwnd:
            fit_size(self._hwnd, int(w), int(h))
        save_state(self._state)

    def set_opacity(self, percent):
        self._state["opacity"] = clamp_opacity(percent)
        if self._hwnd:
            apply_opacity(self._hwnd, self._state["opacity"])
        save_state(self._state)
        return self._state["opacity"]

    def capture(self):
        """위젯 창 영역을 PNG로 저장하고 클립보드에 복사한다. 페이지는 조작 버튼을 숨긴 뒤 부른다."""
        if not self._hwnd:
            return {"ok": False, "error": "창을 찾지 못했습니다"}
        from PIL import ImageGrab
        r = wintypes.RECT()
        user32.GetWindowRect(self._hwnd, ctypes.byref(r))
        try:
            image = ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom), all_screens=True)
            path = capture_path(time.time())
            path.parent.mkdir(parents=True, exist_ok=True)
            image.save(path)
        except OSError as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "path": str(path), "name": path.name, "clipboard": copy_image_to_clipboard(image)}

    def set_scale(self, scale):
        """크기 배율을 50~200%로 맞춰 저장한다. 창 크기는 페이지가 배율을 곱해 set_size로 알린다."""
        self._state["scale"] = round(max(0.5, min(2.0, float(scale))), 2)
        save_state(self._state)
        return self._state["scale"]

    def get_state(self):
        return {"size": self._state["size"], "opacity": self._state.get("opacity", 100),
                "scale": self._state.get("scale", 1.0)}

    def open_session(self, session_id, app_session_id=None, claude_base=None):
        """Claude 세션 줄을 눌렀을 때: usage-monitor에 확인함을 알리고 Claude 앱의 그 세션을 연다.
        확인 표시는 페이지가 아니라 여기서 보낸다(허브 페이지에서 4318로 보내면 출처가 달라 막힌다).
        이 POST가 허브 쪽이 계측기에 보내는 유일한 GET 아닌 요청이다."""
        if is_local_base(claude_base) and isinstance(session_id, str) and session_id:
            url = claude_base.rstrip("/") + "/api/sessions/" + urllib.parse.quote(session_id, safe="") + "/seen"
            try:
                urllib.request.urlopen(urllib.request.Request(url, data=b"{}", method="POST",
                                                              headers={"Content-Type": "application/json"}),
                                       timeout=3).close()
            except OSError:
                pass                                # 다음 갱신에서 다시 보인다
        try:
            os.startfile(session_url(app_session_id))
        except OSError:
            pass

    def open_link(self, link):
        """Codex·GHCP 최근 세션 줄을 눌렀을 때 그 앱의 세션을 연다. 확인 표시(POST)는 없다."""
        if isinstance(link, str) and APP_LINK_RE.match(link):
            try:
                os.startfile(link)
            except OSError:
                pass

    def close(self):
        self._set_visible(False)

    def _set_visible(self, visible):
        self._state["visible"] = bool(visible)
        save_state(self._state)
        if self._hwnd:
            user32.ShowWindow(self._hwnd, SW_SHOWNA if visible else SW_HIDE)
        if self._on_visibility:
            self._on_visibility()


def _run(window, api, state, stop):
    """창이 뜬 뒤: 위치·크기·투명도 맞춤 → 허브 대기 → 위젯 페이지 로드."""
    hwnd = None
    for _ in range(100):
        hwnd = find_hwnd()
        if hwnd:
            break
        time.sleep(0.05)
    if hwnd:
        api._hwnd = hwnd
        hide_from_taskbar(hwnd)
        x, y = state["x"], state["y"]
        saved_ok = x is not None and y is not None and user32.MonitorFromPoint(wintypes.POINT(x, y), 0)
        if not saved_ok:
            x, y = default_position(hwnd, state["w"], state["h"])
        user32.SetWindowPos(hwnd, None, x, y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
        fit_size(hwnd, state["w"], state["h"])
        apply_opacity(hwnd, state.get("opacity", 100))
        if not state.get("visible", True):
            user32.ShowWindow(hwnd, SW_HIDE)
    while not stop.is_set():
        try:
            urllib.request.urlopen(api._base + "/api/state", timeout=3).close()
            break
        except OSError:
            stop.wait(3)
    if not stop.is_set():
        window.load_url(f"{api._base}/widget?size={state['size']}")


def _tray_image(badge_text=""):
    """출처 네 색을 사분면으로 나눈 원. badge_text가 있으면 오른쪽 아래에 주황 배지와 개수를 그린다."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, color in enumerate(("#d97757", "#19a974", "#5b7cfa", "#a77bf3")):
        d.pieslice((4, 4, 60, 60), -90 + i * 90, i * 90, fill=color)
    d.ellipse((22, 22, 42, 42), fill="#14191f")
    if badge_text:
        d.ellipse((28, 28, 64, 64), fill="#f08c1a", outline="#14191f", width=3)
        try:
            font = ImageFont.truetype("segoeuib.ttf", 22 if len(badge_text) == 1 else 17)
        except OSError:
            font = ImageFont.load_default()
        d.text((46, 46), badge_text, fill="#14191f", font=font, anchor="mm")
    return img


def _watch_sessions(api, state, icon, stop):
    """허브 상태를 주기적으로 읽어 트레이 배지·툴팁을 맞추고, 새 대기·결정 필요가 생기면 숨긴 위젯을 띄운다."""
    tracker, last_badge = session_alerts.WakeTracker(), None
    while not stop.is_set():
        try:
            with urllib.request.urlopen(api._base + "/api/state", timeout=5) as resp:
                live = ((json.load(resp).get("sources") or {}).get("claude") or {}).get("live") or {}
        except (OSError, ValueError):
            live = None
        if live is not None:
            text = session_alerts.badge(live)
            if text != last_badge:
                icon.icon = _tray_image(text)
                last_badge = text
            icon.title = session_alerts.tooltip(live)
            if tracker.update(live.get("items")) and state.get("auto_show", True) and not state.get("visible", True):
                api._set_visible(True)
        stop.wait(SESSION_POLL_SEC)


def _tray(api, state, quit_app, stop):
    import pystray

    def toggle(_icon=None, _item=None):
        api._set_visible(not state.get("visible", True))

    def toggle_auto_show(_icon=None, _item=None):
        state["auto_show"] = not state.get("auto_show", True)
        save_state(state)

    def opacity_item(level):
        return pystray.MenuItem(f"{level}%", lambda *_: (api.set_opacity(level), _sync_opacity(api, level)),
                                checked=lambda _: state.get("opacity", 100) == level, radio=True)

    menu = pystray.Menu(
        pystray.MenuItem("위젯 보이기 / 숨기기", toggle, default=True, checked=lambda _: state.get("visible", True)),
        pystray.MenuItem("투명도", pystray.Menu(*(opacity_item(l) for l in OPACITY_LEVELS))),
        pystray.MenuItem("대기·결정 필요가 생기면 위젯 띄우기", toggle_auto_show,
                         checked=lambda _: state.get("auto_show", True)),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("끝내기", lambda icon, _: (icon.stop(), quit_app())),
    )
    icon = pystray.Icon("meter-hub", _tray_image(), "Meter Hub", menu)
    api._on_visibility = icon.update_menu
    threading.Thread(target=_watch_sessions, args=(api, state, icon, stop), daemon=True).start()
    icon.run()


def _sync_opacity(api, level):
    if api._window is not None:
        try:
            api._window.evaluate_js(f"window.syncOpacity && window.syncOpacity({int(level)})")
        except Exception:                        # 페이지가 아직 대기 화면이다
            pass


def main(base: str = "http://127.0.0.1:4340") -> int:
    import webview

    _setup_win32()
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "meter-hub-widget")
    if ctypes.windll.kernel32.GetLastError() == 183:                   # ERROR_ALREADY_EXISTS
        return 0
    state = load_state()
    api = Api(state, base.rstrip("/"))
    stop = threading.Event()
    window = webview.create_window(
        TITLE, html=WAIT_HTML, js_api=api, width=state["w"], height=state["h"],
        frameless=True, easy_drag=True, on_top=True, resizable=False, background_color=BACKGROUND,
        min_size=(120, 24))
    api._window = window
    timer = [None]

    def remember():
        if api._hwnd:
            fit_size(api._hwnd, state["w"], state["h"])
            state["x"], state["y"] = window_pos(api._hwnd)
            save_state(state)

    def on_moved(*_):
        if timer[0]:
            timer[0].cancel()
        timer[0] = threading.Timer(0.5, remember)
        timer[0].start()

    def quit_app():
        stop.set()
        if api._hwnd:
            user32.PostMessageW(api._hwnd, WM_CLOSE, 0, 0)
        else:
            window.destroy()

    window.events.moved += on_moved
    threading.Thread(target=_tray, args=(api, state, quit_app, stop), daemon=True).start()
    webview.start(_run, (window, api, state, stop))
    del mutex
    return 0
