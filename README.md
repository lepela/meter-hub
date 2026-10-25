# meter-hub

이 PC에서 도는 사용량 계측기 네 곳의 출구를 읽어 한 화면에 모은다. 화면은 배경화면(Wallpaper Engine)판과 1920×480 바 모니터판(뒤로 미룸)이다. 계측기에는 GET만 보내고, 계측기 코드·DB·설정·토큰 파일은 읽지 않는다.

## 전제: 계측기 네 곳

허브는 아래 출구를 읽는다. 꺼져 있는 계측기는 화면에 「끊김」으로 나온다.

| 출처 | 출구 | 계측기 시작 명령(각 폴더에서) |
|---|---|---|
| Claude | `127.0.0.1:4318` | `pythonw -m usage_monitor run` (`../usage-monitor`) |
| Codex | `127.0.0.1:8766` | `.\.venv\Scripts\python.exe -m usage_monitor_codex serve` (`../usage_monitor_codex`) |
| Kimi | `127.0.0.1:8765` | `pythonw -m usage_monitor_kimi tray` (`../usage_monitor_kimi`). 쿼터는 Kimi Code 앱이 떠 있을 때만 갱신된다 |
| Azure SQL | `127.0.0.1:4328` | `pythonw run.pyw` (`../azsql-meter`). `az login`이 필요하다 |

2026-10-25 기준 알려진 상태:

- `azsql-meter`의 로그인 자동 실행(HKCU Run `AzSqlMeter`)이 없다. 재부팅 뒤 손으로 띄우지 않으면 Azure SQL이 「끊김」이다. 되살리려면 `../azsql-meter`에서 `python -m azsql_meter autostart on`
- `usage-monitor` 수신기가 4318에서 연결을 받지 못하는 문제가 있다(accept 실패, WinError 64). 수정은 `usage-monitor`의 별도 브랜치에 있다. 반영 전에는 Claude가 「끊김」이다

## 실행

```
python -m meter_hub serve                         # 127.0.0.1:4340, ./config.toml(없으면 기본값)
python -m meter_hub serve --fixtures tests/fixtures --port 4341   # 계측기 없이 고정 데이터로
```

- 화면: `http://127.0.0.1:4340/?layout=a|b|c`
- 배경화면판: `http://127.0.0.1:4340/wall?scale=90&pos=bc&pad=24&layout=a`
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
| 크기 | 화면 폭 대비 30~100% | 90 |
| 위치 | 9곳 | 가운데 아래 |
| 배치 | A 숫자·흐름·한도 / B 타임라인 우선 / C 도구별 분해 | A |
| 허브 주소 | | `http://127.0.0.1:4340` |

크기를 55% 아래로 줄이면 작은 글자가 읽히지 않는다(1707px 폭 화면에서 약 6px).

## 설정 (`config.toml`)

`config.example.toml`을 복사해 고친다. 주요 키:

- `limits`: 화면에 보일 한도 창과 순서(`claude:5h`, `codex:primary`, `kimi:monthTotal`, `azsql:prod` …)
- `[server] port`: 기본 4340
- `[layout] default`(`a`·`b`·`c`), `rotate_seconds`(0이면 순환 안 함. 주소에 `layout`이 있으면 순환하지 않는다)
- `[sources.<이름>]`: `enabled`·`url`·`sse_url`·`poll_seconds`·`idle_after`

## 시험

```
python -m unittest discover -s tests -v
```

화면 JS 시험(`tests/js/*.test.js`)도 함께 돈다. Node.js가 없으면 그 부분만 건너뛴다.
