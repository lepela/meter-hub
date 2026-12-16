# meter-hub

이 PC에서 도는 사용량 계측기 다섯 곳의 출구를 읽어 한 화면에 모은다. 화면은 배경화면(Wallpaper Engine)판과 1920×480 바 모니터판(뒤로 미룸)이다. 계측기에는 GET만 보내고, 계측기 코드·DB·설정·토큰 파일은 읽지 않는다. 꺼진 계측기는 설정에 적은 명령으로 다시 띄운다.

## 전제: 계측기 다섯 곳

허브는 아래 출구를 읽는다. 꺼져 있는 계측기는 화면에 「끊김」으로 나온다.

| 출처 | 출구 | 계측기 시작 명령(각 폴더에서) |
|---|---|---|
| Claude | `127.0.0.1:4318` | `pythonw -m usage_monitor run` (`../usage-monitor`) |
| Codex | `127.0.0.1:8766` | `.\.venv\Scripts\python.exe -m usage_monitor_codex serve` (`../usage_monitor_codex`) |
| GHCP | `127.0.0.1:8767` | `pythonw -m usage_monitor_ghcp tray` (`../usage_monitor_ghcp`). 로그인 자동 실행은 그 계측기의 Run 값 `usage-monitor-ghcp`가 맡는다 |
| agy | `127.0.0.1:8768` | `pythonw -m usage_monitor_agy run` (`../usage_monitor_agy`). Antigravity 한도는 `agy usage --json`으로 활동 중 5분, 유휴 30분마다 갱신된다 |
| Azure SQL | `127.0.0.1:4328` | `pythonw run.pyw` (`../azsql-meter`). `az login`이 필요하다 |

2026-10-27 기준 알려진 상태:

- 로그인 자동 실행(HKCU Run)은 Claude(`UsageMonitor`)·agy(`UsageMonitorAgy`)·Azure SQL(`AzSqlMeter`)에 있다. Codex·GHCP는 허브가 다시 띄운다(아래 절)
- (2026-12-16) Kimi를 빼고 agy로 바꿨다. Kimi 계측기의 Run 값 `usage-monitor-kimi`도 지웠다
- (2026-10-25) `usage-monitor` 수신기가 4318에서 연결을 받지 못하는 문제가 있다(accept 실패, WinError 64). 수정은 `usage-monitor`의 별도 브랜치에 있다. 반영 전에는 Claude가 「끊김」이다

## 꺼진 계측기 다시 띄우기

`config.toml`에 `[sources.<이름>.launch]`(`command`·`cwd`)가 있는 출처는, 꺼지면 허브가 그 명령으로 다시 띄운다. 예시는 `config.example.toml`에 있다. 조건과 상한은 스펙 §11이다.

- 「끊김」이 60초 이어지고, 허브가 뜬 지 120초가 지났고, 출구 포트가 비어 있을 때 띄운다. 「연결됨 · 유휴」는 띄우지 않는다
- 띄운 뒤 90초 안에 살아나지 않으면 실패 1회다. 300초 뒤 다시 시도하고, 연달아 3번 실패하면 멈춘다. 계측기가 다른 이유로 살아나면 횟수를 0으로 되돌린다
- 허브는 계측기를 띄우기만 한다. 끝내거나 재시작하지 않는다. 허브가 꺼져도 계측기는 계속 돈다
- 화면에는 끊긴 출처에 「다시 띄우는 중」·「다시 띄우기 멈춤」·「포트 사용 중」을 덧붙인다
- 실행 로그는 `%LOCALAPPDATA%\meter-hub\launch\<출처>-<시각>.log`(출처마다 최근 5개), 띄운 기록은 `hub.log`
- Azure SQL은 `az login` 자격을 쓰므로 띄우지 않는다
- 계측기를 꺼 두려면 그 출처의 `launch`에 `enabled = false`를 넣고 허브를 다시 띄운다. 트레이 메뉴로 끝내기만 하면 허브가 다시 띄운다
- 허브 전체에서 끄려면 `[launch] enabled = false` 또는 `serve --no-launch`

## 실행

```
python -m meter_hub serve                         # 127.0.0.1:4340, ./config.toml(없으면 기본값)
python -m meter_hub serve --fixtures tests/fixtures --port 4341   # 계측기 없이 고정 데이터로
python -m meter_hub serve --no-launch --port 4341               # 꺼진 계측기를 띄우지 않는 개발용 허브
```

- 화면: `http://127.0.0.1:4340/?layout=a|b|c`
- 배경화면판: `http://127.0.0.1:4340/wall?layout=w`(화면 전체), 또는 `/wall?scale=90&pos=bc&pad=24&layout=a`(A·B·C 상자)
- 상태 JSON: `/api/state`, SSE: `/stream`

## 배경화면

1. 서버 자동 실행을 켠다. HKCU Run 값 `meter-hub`가 로그인 때 `pythonw run.pyw`로 서버를 띄운다. 로그는 `%LocalAppData%\meter-hub\hub.log`

   ```
   python -m meter_hub autostart on        # off, status
   ```

2. 껍데기를 Wallpaper Engine 프로젝트 폴더로 복사한다(`projects\myprojects\meter-hub\`)

   ```
   python -m meter_hub install-wallpaper   # --we-dir <Wallpaper Engine 폴더>
   ```

3. Wallpaper Engine에서 해당 모니터를 고르고 「meter-hub」 배경화면을 고른다. 허브는 Wallpaper Engine 설정 파일을 바꾸지 않는다

껍데기는 허브가 응답할 때까지 「meter-hub 대기 중」을 보이며 5초마다 확인하고, 응답하면 `/wall`로 이동한다.

Wallpaper Engine 설정 항목:

| 항목 | 값 | 기본 |
|---|---|---|
| 크기 | 화면 폭 대비 30~100%. A·B·C에서만 | 90 |
| 위치 | 9곳. A·B·C에서만 | 가운데 아래 |
| 배치 | A 숫자·흐름·한도 / B 타임라인 우선 / C 도구별 분해 / W 배경화면 전체 | W |
| 허브 주소 | | `http://127.0.0.1:4340` |

크기를 55% 아래로 줄이면 작은 글자가 읽히지 않는다(1707px 폭 화면에서 약 6px).

W는 배경화면 전용 배치다(스펙 §10). 1920×1200 무대를 화면에 맞춰 가운데 두고, 크기·위치 설정은 읽지 않는다. 왼쪽 150px은 바탕화면 아이콘, 아래 76px은 작업 표시줄 자리로 비운다. 숫자 4개, 계측기 상태(연결·다시 띄우기), 분당 토큰 3시간, 오늘 도구×종류 막대, 한도 전체(설정의 `limits`와 상관없이 출처가 내는 창 전부, 16줄 넘으면 「외 n개」)를 한 화면에 보인다. 이미 설치한 배경화면을 W로 바꾸려면 `install-wallpaper`로 껍데기를 다시 복사하고 Wallpaper Engine에서 배치를 W로 고른다.

## 설정 (`config.toml`)

`config.example.toml`을 복사해 고친다. 주요 키:

- `limits`: 화면에 보일 한도 창과 순서(`claude:5h`, `codex:primary`, `agy:7d`, `azsql:prod` …)
- `[server] port`: 기본 4340
- `[layout] default`(`a`·`b`·`c`), `rotate_seconds`(0이면 순환 안 함. 주소에 `layout`이 있으면 순환하지 않는다)
- `[sources.<이름>]`: `enabled`·`url`·`sse_url`·`poll_seconds`·`idle_after`

## 시험

```
python -m unittest discover -s tests -v
```

화면 JS 시험(`tests/js/*.test.js`)도 함께 돈다. Node.js가 없으면 그 부분만 건너뛴다.
