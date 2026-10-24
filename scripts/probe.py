"""계측기 출구를 한 번씩 읽어 허브가 쓰는 키만 남긴 시험용 고정 데이터를 만든다.

화이트리스트로 거르므로 세션 경로·계정·리소스 ID 같은 값은 파일에 남지 않는다.
남긴 키 중 'error'의 문자열은 고정 문자열로 바꾼다.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "tests" / "fixtures"
TIMEOUT = 10

URLS = {
    "claude": "http://127.0.0.1:4318/api/snapshot",
    "codex": "http://127.0.0.1:8766/api/snapshot",
    "kimi": "http://127.0.0.1:8765/api/data",
    "azsql": "http://127.0.0.1:4328/api/state",
}

KEEP = {
    "claude": {"now": True, "limits": True, "burn": True, "today": True},
    "codex": {
        "error": True, "updated_at": True, "limits": True,
        "account": {"stale": True, "observed_at": True},
        "timeseries_by_period": {"1h": True, "24h": True},
    },
    "kimi": {
        "generated_at": True,
        "window5h": {"start": True, "end": True, "bin_ms": True, "bins": True, "ratio": True},
        "daily": True, "quota": True,
    },
    "azsql": {
        "polled_at": True, "ok": True, "error": True,
        "databases": {k: True for k in (
            "key", "label", "name", "ok", "error", "remaining_pct", "reset_at", "stale", "as_of")},
    },
}


def prune(value, keep):
    """keep 화이트리스트에 있는 키만 남긴다. 리스트는 원소마다 같은 keep을 적용한다."""
    if keep is True:
        return value
    if isinstance(value, list):
        return [prune(item, keep) for item in value]
    if not isinstance(value, dict):
        return value
    return {k: prune(value[k], sub) for k, sub in keep.items() if k in value}


ERROR_PLACEHOLDER = "probe: 오류 문자열 지움"


def sanitize(value):
    """'error' 키의 문자열을 고정 문자열로 바꾼다. 계측기 오류 문구에는 리소스 이름·경로가 섞일 수 있다."""
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    if not isinstance(value, dict):
        return value
    return {k: (ERROR_PLACEHOLDER if k == "error" and isinstance(v, str) else sanitize(v))
            for k, v in value.items()}


def fetch(url):
    with urllib.request.urlopen(url, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, url in URLS.items():
        try:
            payload = fetch(url)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            print(f"{name}: 건너뜀 ({exc})")
            continue
        path = OUT_DIR / f"{name}.json"
        path.write_text(json.dumps(sanitize(prune(payload, KEEP[name])), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{name}: {path.name}")
    (OUT_DIR / "_meta.json").write_text(json.dumps({"captured_at": int(time.time())}), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
