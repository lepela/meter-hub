# 꺼진 계측기 다시 띄우기 구현 플랜

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 러너가 「끊김」으로 판정한 계측기를 `config.toml`에 적힌 명령으로 허브가 다시 띄우고, 그 상태를 화면에 보인다.

**Architecture:** `config.py`가 `[launch]`·`[sources.<이름>.launch]`를 읽는다. 새 모듈 `launcher.py`의 `Supervisor`가 5초마다 러너 상태를 보고 조건을 판정해 계측기를 분리 실행한다. 실행·포트 확인·시계는 주입받아 시험에서 가짜로 바꾼다. `build_state()`가 출처마다 `launch`를 붙이고, 화면은 「끊김」 문구 뒤에 다시 띄우기 상태를 덧붙인다.

**Tech Stack:** Python 3.11+ 표준 라이브러리(`subprocess`, `socket`, `threading`, `tomllib`). 시험은 `unittest`와 Node `node:test`.

**Spec:** `docs/superpowers/specs/2026-10-23-meter-hub-design.md` §11 (마일스톤 M6·M7)

**역할:** 구현 Claude Code, 리뷰 Codex. 마일스톤마다 Codex 리뷰를 받는다.

## Global Constraints

- 계측기에 보내는 HTTP 요청은 `GET`뿐이다. 계측기 프로세스를 끝내거나 재시작하지 않는다(`CLAUDE.md`)
- 실행 명령은 설정으로만 받는다. 코드에 실행 명령 기본값을 두지 않는다. `launch` 표가 없는 출처는 띄우지 않는다
- `azsql`의 `launch` 표는 읽지 않는다. 있으면 경고 한 줄을 남긴다
- 기본값: `enabled = true`, `log_dir` = `%LOCALAPPDATA%\meter-hub\launch`, `startup_grace_seconds = 120`, `down_for_seconds = 60`, `start_timeout_seconds = 90`, `retry_seconds = 300`, `max_attempts = 3`. 판정 주기 5초
- 생성 플래그 `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP | CREATE_BREAKAWAY_FROM_JOB`. 브레이크어웨이가 거부되면(`PermissionError`·`OSError` winerror 5) 그 플래그만 빼고 한 번 더. `DETACHED_PROCESS`는 쓰지 않는다
- 표준 입력 `DEVNULL`, 표준 출력·오류는 `<log_dir>\<출처>-<YYYYMMDD-HHMMSS>.log` 한 파일. 출처마다 최근 5개만 남긴다. 계측기 폴더에 쓰지 않는다
- 포트 확인은 `127.0.0.1:<url의 포트>`에 bind했다가 바로 닫는다. 연결 요청은 보내지 않는다
- `launch.state` 값: `off`·`waiting`·`starting`·`port_busy`·`stopped`
- 화면 문구: `starting` → 「끊김 · 다시 띄우는 중」, `stopped` → 「끊김 · 다시 띄우기 멈춤」, `port_busy` → 「끊김 · 포트 사용 중」. 「끊김」이 아니면 덧붙이지 않는다
- `serve --fixtures`, `serve --no-launch`에서는 `Supervisor`를 만들지 않는다
- 사람이 읽는 문구·주석·커밋 메시지는 한국어 평서형. 커밋 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`과 `Agent: claude-code`
- 시험: `python -m unittest discover -s tests -v`

## Review Focus

1. 로그인 직후 Run 값으로 뜨는 계측기와 허브가 함께 뜬다: 시작 유예 안에서는 「끊김」이어도 띄우지 않는다 → Task 3 `test_no_launch_within_startup_grace`
2. 명령이 틀려 띄운 프로세스가 바로 끝난다: 실패 1회로 세고, `retry_seconds` 전에는 다시 띄우지 않고, 3회째에 멈춘다 → Task 3 `test_quick_exit_counts_failure_and_backs_off`, `test_stops_after_max_attempts`
3. 실행 파일이 없어 `Popen`이 `OSError`를 낸다: 판정 스레드가 죽지 않고 실패로 센다 → Task 3 `test_spawn_error_counts_failure`
4. 다른 프로세스가 포트를 잡고 있다(응답하지 않는 계측기, 8765 충돌): 띄우지 않고 `port_busy` → Task 2 `test_port_free_false_when_listening`, Task 3 `test_port_busy_does_not_launch`
5. 「다시 띄우기 멈춤」 뒤 사용자가 손으로 계측기를 띄웠다: 회복을 보고 횟수를 0으로 되돌린다 → Task 3 `test_recovery_resets_attempts`

---

## 파일 구조

```
meter_hub/
  config.py      LaunchSettings · LaunchSpec · SourceConfig.launch · Config.launch · Config.warnings   (수정)
  launcher.py    port_free · spawn · prune_logs · Supervisor                                         (새로)
  state.py       build_state(..., launch_status=None) · Hub.supervisor                               (수정)
  cli.py         serve --no-launch, Supervisor 시작·정지, 설정 경고 출력                             (수정)
  web/render.js  downNote가 launch 상태를 덧붙임                                                    (수정)
tests/
  test_config.py · test_launcher.py(새로) · test_state.py · test_cli.py · js/render.test.js
config.example.toml · README.md                                                                    (M7)
```

---

# M6 — 설정·판정·실행

### Task 1: 설정 읽기

**Files:**
- Modify: `meter_hub/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces:
  - `@dataclass LaunchSpec: command: list[str]; cwd: str; enabled: bool = True`
  - `@dataclass LaunchSettings: enabled: bool = True; log_dir: Path | None = None; startup_grace_seconds: float = 120; down_for_seconds: float = 60; start_timeout_seconds: float = 90; retry_seconds: float = 300; max_attempts: int = 3`
  - `SourceConfig.launch: LaunchSpec | None = None` (기본값이 있는 마지막 필드)
  - `Config.launch: LaunchSettings`, `Config.warnings: list[str]`
  - `NO_LAUNCH = frozenset({"azsql"})`

- [ ] **Step 1: 실패하는 시험을 쓴다** (`tests/test_config.py`에 `LaunchConfigTest`, TOML은 임시 파일로)
  - `test_no_launch_table_means_none`: 기본 설정에서 모든 `s.launch is None`, `cfg.launch == LaunchSettings()`
  - `test_reads_source_launch`: `[sources.codex.launch] command = ['C:\\x\\python.exe', '-m', 'm', 'serve']`, `cwd = 'C:\\x'` → `LaunchSpec(['C:\\x\\python.exe','-m','m','serve'], 'C:\\x', True)`
  - `test_reads_global_launch_settings`: `[launch] retry_seconds = 10`, `max_attempts = 1`, `log_dir = 'D:\\logs'` → 해당 값, 나머지 기본값. `log_dir = ""` → `None`
  - `test_azsql_launch_is_ignored_with_warning`: `[sources.azsql.launch]`가 있으면 `launch is None`이고 `warnings`에 `"azsql"`이 든 문장 1개
  - `test_invalid_launch_is_ignored_with_warning`: `command = []`, `command = "pythonw x"`(문자열), 첫 항목이 상대 경로(`'pythonw.exe'`), `cwd` 없음 — 각각 `launch is None`이고 경고 1개

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `python -m unittest tests.test_config -v`
Expected: `ImportError` 또는 `AttributeError: launch`

- [ ] **Step 3: `config.py`를 고친다.** `load_config`가 출처별 `over.get("launch")`를 `_launch_spec(name, table, warnings) -> LaunchSpec | None`으로 읽는다. 절대 경로 판정은 `PureWindowsPath(command[0]).is_absolute()`(시험이 다른 OS에서도 같게 돈다)

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: `python -m unittest discover -s tests -v`
Expected: 모두 PASS

- [ ] **Step 5: 커밋** — `설정에서 계측기 실행 명령([launch]·[sources.<이름>.launch])을 읽는다`

### Task 2: 포트 확인·분리 실행·로그 정리

**Files:**
- Create: `meter_hub/launcher.py`
- Test: `tests/test_launcher.py`

**Interfaces:**
- Consumes: `LaunchSpec` (Task 1)
- Produces:
  - `port_free(url: str) -> bool`
  - `spawn(spec: LaunchSpec, log_path: Path, popen=subprocess.Popen) -> subprocess.Popen`
  - `prune_logs(log_dir: Path, name: str, keep: int = 5) -> None`
  - `log_path_for(log_dir: Path, name: str, now: float) -> Path` → `<log_dir>/<name>-YYYYMMDD-HHMMSS.log` (이 PC 시각)
  - 상수 `FLAGS`, `BREAKAWAY` (`subprocess.CREATE_BREAKAWAY_FROM_JOB`, 비Windows에서는 0)

- [ ] **Step 1: 실패하는 시험을 쓴다**
  - `test_port_free_true_for_unused_port`: 소켓으로 빈 포트를 받아 닫은 뒤 `port_free(f"http://127.0.0.1:{p}/api")` → `True`
  - `test_port_free_false_when_listening`: `127.0.0.1:p`에 listen 중인 소켓을 두고 → `False`
  - `test_spawn_passes_flags_cwd_and_log`: 가짜 `popen`이 인자를 기록. `args == spec.command`, `cwd == spec.cwd`, `stdin is DEVNULL`, `stderr is STDOUT`, `creationflags & BREAKAWAY`, `shell` 없음 또는 `False`, `log_path`가 만들어짐(부모 폴더 생성 포함)
  - `test_spawn_retries_without_breakaway_when_refused`: 가짜 `popen`이 첫 호출에 `PermissionError` → 둘째 호출의 `creationflags & BREAKAWAY == 0`, 반환값은 둘째 호출 결과
  - `test_spawn_propagates_other_errors`: `FileNotFoundError` → 그대로 올라오고 `popen`은 한 번만 불림
  - `test_prune_logs_keeps_latest_five`: `codex-*.log` 7개와 `ghcp-*.log` 1개 → `codex` 최신 5개와 `ghcp` 1개만 남음(이름 순 = 시각 순)

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `python -m unittest tests.test_launcher -v`
Expected: `ModuleNotFoundError: meter_hub.launcher`

- [ ] **Step 3: `launcher.py`에 위 네 함수를 쓴다.** `spawn`은 로그 파일을 `"ab"`로 열어 넘기고, `popen` 호출 뒤 부모 쪽 파일 핸들을 닫는다. 브레이크어웨이 거부 판정은 `PermissionError` 또는 `getattr(exc, "winerror", None) == 5`

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: `python -m unittest discover -s tests -v`
Expected: 모두 PASS

- [ ] **Step 5: 커밋** — `계측기를 창 없이 분리 실행하고 포트 점유를 확인하는 함수를 더한다`

### Task 3: Supervisor 판정과 serve 연결

**Files:**
- Modify: `meter_hub/launcher.py`, `meter_hub/cli.py`
- Test: `tests/test_launcher.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `Config`·`LaunchSettings`·`LaunchSpec` (Task 1), `spawn`·`port_free`·`prune_logs`·`log_path_for` (Task 2), 러너의 `status().state`
- Produces:
  - `class Supervisor(config: Config, runners: dict, clock=time.time, spawn=spawn, port_free=port_free, log=print)`
  - `Supervisor.tick() -> None` — 한 번 판정
  - `Supervisor.status(name: str) -> dict` — `{"state", "attempts", "last_launch_at", "last_error"}`. 설정 없는 출처나 모르는 이름은 `{"state": "off", "attempts": 0, "last_launch_at": None, "last_error": None}`
  - `Supervisor.start()` / `stop()` — 데몬 스레드가 `TICK_SECONDS = 5`마다 `tick()`. `tick` 안의 예외는 `log`로 적고 다음 주기로 넘어간다
  - `serve --no-launch`

판정은 스펙 §11 「띄우는 조건」 1~6과 「띄운 뒤」를 그대로 따른다. 출처마다 `down_since`·`attempts`·`last_failure_at`·`launched_at`·`proc`를 들고, 순서는 다음과 같다.

```
상태가 down이 아니면: launched_at이 있었으면 log("회복"). attempts=0, last_failure_at=None, launched_at=None, down_since=None, state=waiting
down이면: down_since가 없으면 지금
  launched_at이 있으면(starting):
    proc.poll()이 None이 아니면 실패(종료 코드) / now-launched_at >= start_timeout이면 실패("응답 없음") / 아니면 starting 유지
  attempts >= max_attempts → stopped
  시작 유예·down_for·retry_seconds 미달, 또는 앞서 띄운 proc가 살아 있음 → waiting
  port_free(url)가 False → port_busy
  spawn 성공 → starting, launched_at=last_launch_at=now / OSError → 실패
실패: attempts+=1, last_failure_at=now, launched_at=None, last_error 기록, attempts>=max면 stopped 아니면 waiting
```

- [ ] **Step 1: 실패하는 시험을 쓴다** (`FakeClock`, `FakeRunner(state)`, `FakeProc(returncode=None)`, 호출을 기록하는 가짜 `spawn`, 가짜 `port_free`. 설정은 `LaunchSettings(startup_grace_seconds=120, down_for_seconds=60, start_timeout_seconds=90, retry_seconds=300, max_attempts=3)`, `codex`에만 `LaunchSpec`)
  - `test_no_launch_within_startup_grace`: 허브 시작 t0, 계속 down. t0+119까지 `spawn` 0회, t0+120 이후 첫 tick에서 1회(down이 60초 이어진 상태)
  - `test_no_launch_until_down_for_elapsed`: 유예가 지난 뒤 down이 시작. down 59초까지 0회, 60초에 1회
  - `test_idle_is_not_launched`: `idle`이 계속돼도 0회, `status("codex")["state"] == "waiting"`
  - `test_source_without_launch_is_off`: `claude`는 down이어도 `spawn` 0회, `status("claude")["state"] == "off"`
  - `test_global_disabled_launches_nothing`: `LaunchSettings(enabled=False)` → 0회, 상태 `off`
  - `test_port_busy_does_not_launch`: `port_free`가 `False` → 0회, 상태 `port_busy`
  - `test_starting_then_recovery_resets`: 띄운 뒤 상태 `starting`, `attempts == 0`; 러너가 `ok`가 되면 `waiting`, `attempts == 0`
  - `test_quick_exit_counts_failure_and_backs_off`: 띄운 proc의 `returncode = 1` → 다음 tick에서 `attempts == 1`, `last_error`에 `1`이 들어감, 상태 `waiting`; 299초 뒤까지 `spawn` 추가 0회, 300초에 1회
  - `test_timeout_counts_failure_and_live_process_blocks_relaunch`: proc가 살아 있는 채 90초 → `attempts == 1`; 그 뒤 재시도 시간이 지나도 proc가 살아 있으면 `spawn` 추가 0회
  - `test_stops_after_max_attempts`: 세 번 연달아 바로 끝남 → 상태 `stopped`, 그 뒤 몇 시간이 지나도 `spawn`은 3회
  - `test_recovery_resets_attempts`: `stopped` 상태에서 러너가 `ok` → `attempts == 0`, 다시 down이 되면 조건을 채운 뒤 다시 띄움
  - `test_spawn_error_counts_failure`: 가짜 `spawn`이 `FileNotFoundError` → `attempts == 1`, 상태 `waiting`, `last_error`에 예외 문구
  - `test_tick_error_does_not_kill_loop`: `runners`의 `status()`가 예외를 내도 `start()`한 스레드가 살아 있고 `log`가 호출됨(`TICK_SECONDS`를 시험에서 0.01로 바꿈)
  - `tests/test_cli.py`: `test_no_launch_flag_is_parsed`는 `build_supervisor(config, hub, no_launch=True)`가 `None`, `False`면 `Supervisor`, `fixtures` 모드에서는 `None`

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `python -m unittest tests.test_launcher tests.test_cli -v`
Expected: `ImportError: Supervisor` / `build_supervisor`

- [ ] **Step 3: `Supervisor`를 쓰고 `cli.py`에 `build_supervisor(config: Config, hub: Hub, no_launch: bool, fixtures: Path | None) -> Supervisor | None`을 더한다.** `_serve`는 `make_server` 뒤(포트를 잡은 허브만 띄우기를 한다)에 만들고 `hub.supervisor`에 붙여 `start()`, `finally`에서 `stop()`. `config.warnings`는 시작할 때 한 줄씩 출력한다. `spawn` 전에 `prune_logs`, 로그 한 줄: `launch <출처>: pid=<pid> <명령>`

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: `python -m unittest discover -s tests -v`
Expected: 모두 PASS

- [ ] **Step 5: 커밋** — `끊긴 계측기를 조건에 따라 다시 띄우는 Supervisor를 serve에 붙인다`

- [ ] **Step 6: 실측.** 개발 허브를 4341에 띄우지 않는다(4340 허브가 이미 돈다). 대신 임시 `config.toml`(GHCP만 `launch`, `startup_grace_seconds = 10`, `down_for_seconds = 10`, 포트 4342)로 작업 트리에서 `python -m meter_hub serve --config <임시> --port 4342`를 띄우고, GHCP 계측기를 끝낸 뒤 1~2분 안에 PID가 바뀌고 `/api/state`의 `sources.ghcp.state`가 `ok`로 돌아오는지 본다. GHCP 계측기를 끝내는 명령은 사용자 승인 뒤 실행한다

- [ ] **Step 7: M6 리뷰.** 분리 worktree(`%TEMP%\usage-monitor-test\meter-hub-m6`)에서 `codex exec -s read-only -C <worktree> -o reviews/<브랜치>/codex.md "<prompt>"`. 리뷰 요청 메모는 마지막 커밋 본문에 쓴다. 발견 사항은 재현 시험 먼저 쓰고 고친다

---

# M7 — 화면 표시와 적용

### Task 4: 상태에 launch를 싣고 화면 문구를 덧붙인다

**Files:**
- Modify: `meter_hub/state.py`, `meter_hub/web/render.js`
- Test: `tests/test_state.py`, `tests/js/render.test.js`

**Interfaces:**
- Consumes: `Supervisor.status(name) -> dict` (Task 3)
- Produces: `build_state(runners, buffers, config, now, started_at, launch_status=None)`; `sources.<출처>.launch` 딕셔너리. `launch_status`가 없으면 `{"state": "off", "attempts": 0, "last_launch_at": None, "last_error": None}`. `Hub.supervisor = None` 속성, `Hub.state()`가 `self.supervisor.status`를 넘긴다

- [ ] **Step 1: 실패하는 시험을 쓴다**
  - `test_state.py` `test_sources_carry_launch_status`: `launch_status=lambda n: {"state": "starting", ...}` → `state["sources"]["claude"]["launch"]["state"] == "starting"`; 넘기지 않으면 `"off"`
  - `render.test.js` 「끊긴 출처를 다시 띄우는 중이면 한도 줄에 그 문구를 쓴다」: `sources.claude = {state: "down", last_success_at: NOW-600, launch: {state: "starting"}}` → 줄에 「끊김 · 다시 띄우는 중」
  - 「다시 띄우기 멈춤」·「포트 사용 중」 각각 한 줄씩
  - 「launch가 waiting이거나 off면 기존 문구(끊김 · 마지막 HH:MM)를 쓴다」
  - 「연결된 출처에는 launch 문구를 붙이지 않는다」: `state: "ok", launch: {state: "starting"}` → 문구에 「다시 띄우는」 없음

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `python -m unittest tests.test_state tests.test_web_js -v`
Expected: `KeyError: 'launch'`, JS 단언 실패

- [ ] **Step 3: 구현.** `render.js`에 `LAUNCH_NOTES = {starting: "다시 띄우는 중", stopped: "다시 띄우기 멈춤", port_busy: "포트 사용 중"}`을 두고 `downNote`가 그 문구가 있으면 `끊김 · <문구>`, 없으면 기존 문구를 낸다

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: `python -m unittest discover -s tests -v`
Expected: 모두 PASS

- [ ] **Step 5: 커밋** — `상태에 다시 띄우기 상태를 싣고 끊김 문구에 덧붙인다`

### Task 5: 문서와 설정 예시

**Files:**
- Modify: `config.example.toml`, `README.md`

- [ ] **Step 1:** `config.example.toml`에 `[launch]` 기본값 블록과 스펙 §11 「이 PC의 설정」 표의 넷(claude·codex·kimi·ghcp) `launch` 예시를 주석 처리 없이 넣는다. `azsql`은 「띄우지 않는다」 주석만
- [ ] **Step 2:** `README.md` 「전제: 계측기 네 곳」 뒤에 「꺼진 계측기 다시 띄우기」 절: 조건 요약, 로그 위치, 꺼 두는 법(`launch.enabled = false`), `--no-launch`. 「2026-10-25 기준 알려진 상태」의 지난 내용(AzSqlMeter Run 값 없음)은 2026-10-27 실측(있음)으로 고친다
- [ ] **Step 3:** `python -m unittest discover -s tests -v` 통과(설정 예시를 읽는 시험이 있으면 그것도)
- [ ] **Step 4: 커밋** — `README와 설정 예시에 계측기 다시 띄우기를 적는다`

### Task 6: 적용과 M7 리뷰

- [ ] **Step 1: M7 리뷰.** Task 3 Step 7과 같은 방식. 발견 사항은 재현 시험 먼저
- [ ] **Step 2: main 병합.** 리뷰 처리 후 `main`에 병합
- [ ] **Step 3: 적용(사용자 승인 뒤).** 명령을 먼저 보이고 승인받는다
  - 원본 저장소 `C:\work\99_코드\meter-hub\config.toml`에 `[sources.<이름>.launch]` 넷을 더한다(git 무시 대상)
  - 4340 허브를 끝내고 `run.pyw`로 다시 띄운다
- [ ] **Step 4: 확인.** GHCP 계측기를 끝내고(승인 뒤) 3분 안에 화면이 「끊김 · 다시 띄우는 중」을 거쳐 「연결됨」으로 돌아오는 것을 캡처한다. `%LOCALAPPDATA%\meter-hub\launch`에 로그가 생긴 것을 본다. 재로그인 확인은 사용자가 할 때 결과를 받는다
