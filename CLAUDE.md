# meter-hub

**단일 책임:** 이 PC에서 도는 사용량 계측기들의 출구를 읽어 1920×480 바 모니터 한 화면에 모아 보여 준다. 꺼진 계측기는 설정에 적힌 명령으로 다시 띄운다(2026-10-27 추가).
바탕화면 위젯도 허브 위젯(`widget.pyw`) 하나로 모은다. 계측기마다 따로 띄우던 위젯은 쓰지 않는다(2026-12-17 사용자 결정).
계측기는 백엔드만 돈다: Claude `receiver`, agy `receiver`, GHCP `serve`, Codex `serve`(위젯 EXE는 자동 실행에서 뺐다). 트레이 아이콘은 허브 위젯 하나다. usage-monitor 트레이가 하던 세션 배지·툴팁과 「대기·결정 필요가 생기면 위젯 띄우기」는 허브 위젯(`session_alerts.py`)이 맡는다. `config.toml`의 다시 띄우기 명령과 HKCU Run 값을 같은 구성으로 맞춘다(2026-12-17).

**소유하지 않는 것**
- 각 계측기의 수집·저장·한도 조회 → 각 계측기 폴더(`../usage-monitor`, `../usage_monitor_codex`, `../usage_monitor_agy`, `../azsql-meter`, `../GhcpMeter`)
- 계측기가 내보내지 않는 값을 만들어 내는 일 → 그 계측기 폴더에 출구 추가를 요청한다
- 도구 설정 변경 → 이 폴더는 읽기만 한다
- 계측기의 로그인 자동 실행 등록(HKCU Run 값 `UsageMonitor`·`UsageMonitorAgy`·`AzSqlMeter`) → 각 계측기 폴더

## 정본 문서

- `docs/superpowers/specs/2026-10-23-meter-hub-design.md` — 설계와 마일스톤

## 불변식

- 계측기에 보내는 HTTP 요청은 `GET`뿐이다. 예외는 하나다: 허브 위젯(`widget_host.py`)에서 Claude 세션 줄을 누르면 usage-monitor의 `POST /api/sessions/{id}/seen`을 보낸다(2026-12-17). 계측기 코드·DB·설정 파일을 읽거나 쓰지 않는다. 값은 HTTP 출구로만 읽는다
- 꺼진 계측기를 띄울 수 있다. 실행 명령은 `config.toml`의 `[sources.<이름>.launch]`로만 받는다. 계측기 프로세스를 끝내거나 재시작하지 않는다. 계측기 폴더에 파일을 쓰지 않는다(실행 로그는 `%LOCALAPPDATA%\meter-hub\launch`). 조건과 상한은 스펙 §11
- 로그인·MFA가 필요한 계측기(`azsql`)는 띄우지 않는다(`C:\work\CLAUDE.md` §7)
- 토큰·자격 증명 파일(`server.token`, `~/.claude/.credentials.json` 등)을 읽지 않는다. 인증이 필요한 출구는 쓰지 않는다
- 계측기 코드를 이 저장소로 복사해 오지 않는다. 띄울 때도 실행 명령만 설정으로 받는다
- 127.0.0.1에만 연다
- 비공개다. 원격 저장소를 공개로 만들지 않는다
- 허브 서버(`run.pyw`, `serve`)는 표준 라이브러리만 쓴다. 허브 위젯(`widget.pyw`, `meter_hub/widget_host.py`)만 pywebview·pystray·Pillow를 쓴다(`pip install ".[widget]"`)
- 1920×480 화면(`index.html`·`layouts.js`·`render.js`)과 배경화면은 키오스크형이라 사용자가 다시 정할 때까지 손대지 않는다(2026-12-16). 허브 위젯은 `hub-widget.*`에만 둔다
- 계측기 출구 형식의 정본은 `docs/contracts/meter-outlet.md`, 단가표는 `docs/contracts/model-prices.toml`이다
- 출처 아이콘(`web/icon-claude.svg`·`icon-codex.svg`·`icon-agy.svg`·`icon-ghcp.svg`)은 LobeHub Icons(`@lobehub/icons-static-svg` 1.107.0, MIT)의 `claude-color`·`codex-color`·`antigravity-color`·`githubcopilot`이다. `icon-ghcp.svg`는 채움색을 `currentColor`에서 `#e8eef4`로, `icon-codex.svg`는 흰 바탕 사각형을 지웠다. 상표는 각 회사의 것이다(2026-12-17)
- 브레인스토밍 목업(`.superpowers/`)은 커밋하지 않는다
