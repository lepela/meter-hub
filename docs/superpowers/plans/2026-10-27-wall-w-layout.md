# 배경화면 W 배치 구현 플랜

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `/wall?layout=w`에서 1920×1200 무대에 숫자·계측기 상태·3시간 흐름·오늘 막대·한도 전체를 한 화면으로 그린다.

**Architecture:** `build_state()`가 `limits_all`(켜진 출처의 창 전부)을 더 낸다. `layouts.js`에 배치 `w`를 더하고, `app.js`는 `/wall`에서만 `w`를 고를 수 있게 한다. `wall.js`는 `w`일 때 무대를 1920×1200으로 바꿔 화면에 맞춰 가운데 둔다. 껍데기(`wallpaper/meter-hub`)는 배치 선택지에 W를 더하고 기본값을 W로 바꾼다.

**Tech Stack:** Python 3.11+ 표준 라이브러리, 바닐라 JS·SVG. 시험은 `unittest`와 Node `node:test`.

**Spec:** `docs/superpowers/specs/2026-10-23-meter-hub-design.md` §10 「W 배치」, §7 M8W

**역할:** 구현 Claude Code, 리뷰 Codex.

## Global Constraints

- 무대 1920×1200. 여백 왼쪽 150px, 아래 76px, 위·오른쪽 22px. 6열 격자, 행 높이 150px · 나머지 · 300px
- 자리: 맨 위 왼쪽 4열 숫자 4개 / 맨 위 오른쪽 2열 계측기 상태 5칸 / 가운데 왼쪽 4열 3시간 차트 + Kimi 띠 / 아래 왼쪽 4열 오늘 도구×종류 막대 / 오른쪽 2열(가운데·아래) 한도 전체
- 다시 띄우기 문구: `waiting` 「꺼지면 다시 띄움」, `off` 「허브가 띄우지 않음」, `starting` 「다시 띄우는 중」, `stopped` 「다시 띄우기 멈춤」, `port_busy` 「포트 사용 중」. 연결 문구: 「연결됨」·「연결됨 · 유휴」·「끊김」
- `limits_all` 순서: Claude·Codex·Kimi·GHCP·Azure SQL, 출처 안은 계측기가 낸 순서. 값을 받은 적 없이 끊긴 출처는 자리표시 줄 하나. 16줄을 넘으면 15줄 + 「외 n개」
- `limits`(설정 목록, A·B·C용)는 바꾸지 않는다
- W는 `/wall`에서만 고를 수 있다. `/`와 자동 순환에는 넣지 않는다. W에서는 `scale`·`pos`·`pad`를 읽지 않는다
- 껍데기: 배치 선택지 「W · 배경화면 전체」, 기본값 `w`. 크기·위치 설정 이름에 「(A·B·C에서만)」
- 상태 값은 늘 `textContent`로 넣는다(기존 규칙)
- 사람이 읽는 문구·주석·커밋 메시지는 한국어 평서형. 커밋 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`과 `Agent: claude-code`
- 시험: `python -m unittest discover -s tests -v` (JS 포함)

## Review Focus

1. 옛 허브가 낸 상태(`limits_all` 없음)를 W가 받을 때: 한도 칸이 비고 예외가 나지 않아야 한다 → Task 2 「limits_all이 없으면 빈 목록」
2. 비율이 16:10이 아닌 화면(1920×1080, 세로 화면): 무대가 잘리지 않고 가운데 들어가야 한다 → Task 3 `fullBox` 시험
3. 주소가 `/?layout=w`일 때: 바 모니터 화면이 W로 바뀌지 않고 A로 그려야 한다 → Task 2 `pickLayout` 시험
4. 한 출처가 창을 많이 낼 때(17줄 이상): 패널을 넘치지 않고 「외 n개」로 줄여야 한다 → Task 2 「16줄을 넘으면」 시험
5. 설정에서 끈 출처: 계측기 상태 칸과 `limits_all`에 나오지 않아야 한다 → Task 1·2 시험

---

## 파일 구조

```
meter_hub/state.py         SOURCE_ORDER · _all_limit_rows · build_state의 limits_all          (수정)
meter_hub/web/layouts.js   배치 w(골격·채우기), MH.statusCells, MH.capRows                    (수정)
meter_hub/web/app.js       pickLayout(search, def, rotate, elapsed, extra=[])                  (수정)
meter_hub/web/wall.js      fullBox(viewW, viewH), place()가 w면 1920×1200 무대                 (수정)
meter_hub/web/styles.css   #app.layout-w 격자와 W 전용 칸                                     (수정)
wallpaper/meter-hub/       project.json 배치 선택지·기본값·설정 이름, shell.js 기본 layout     (수정)
tests/                     test_state.py · js/layouts.test.js · js/app.test.js · js/wall.test.js · js/shell.test.js · test_wallpaper_project.py
README.md                  배경화면 절에 W                                                    (수정)
```

---

### Task 1: 상태에 limits_all을 더한다

**Files:**
- Modify: `meter_hub/state.py`
- Test: `tests/test_state.py`

**Interfaces:**
- Produces: `state["limits_all"]: list[dict]`. 줄 형식은 `limits`의 줄과 같다(`key`·`label`·`used_pct`·`resets_at`·`observed_at`·`source_state`·`reset_passed`, 무제한이면 `unlimited`). 자리표시 줄은 `{"key": "<출처>:", "label": SOURCE_NAMES[출처], "used_pct": None, "resets_at": None, "observed_at": None, "source_state": "down", "reset_passed": False}`
- `SOURCE_ORDER = ("claude", "codex", "kimi", "ghcp", "azsql")`

- [ ] **Step 1: 실패하는 시험을 쓴다** (`BuildStateTest`)
  - `test_limits_all_lists_every_window_in_source_order`: codex·claude 순서로 넣은 러너에 설정 목록에 없는 창(`claude:7d:fable`, `kimi:monthCode`)을 섞음 → `[l["key"] for l in s["limits_all"]]`가 Claude 창들(낸 순서) → Codex → Kimi 순
  - `test_limits_all_ignores_config_list`: `config(["claude:5h"])`에서도 `limits_all`에 `claude:7d`가 있고, `limits`는 `["claude:5h"]` 한 줄
  - `test_limits_all_placeholder_for_down_source_without_reading`: kimi `FakeRunner(None, "down")` → `limits_all`에 `{"key": "kimi:", "label": "Kimi", "source_state": "down", ...}` 한 줄
  - `test_limits_all_skips_disabled_and_idle_without_reading`: 끈 출처와 값 없는 idle 출처는 줄이 없음

- [ ] **Step 2: 시험이 실패하는지 본다** — `python -m unittest tests.test_state -v` → `KeyError: 'limits_all'`
- [ ] **Step 3: `_all_limit_rows(limits_by_source: dict[str, list[dict]], sources: dict) -> list[dict]`를 쓰고 `build_state`가 출처별 줄 목록을 모아 넘긴다**
- [ ] **Step 4: 시험이 통과하는지 본다** — `python -m unittest discover -s tests` → OK
- [ ] **Step 5: 커밋** — `상태에 출처가 낸 한도 창 전부(limits_all)를 더한다`

### Task 2: 배치 W와 배치 고르기

**Files:**
- Modify: `meter_hub/web/layouts.js`, `meter_hub/web/app.js`, `meter_hub/web/styles.css`
- Test: `tests/js/layouts.test.js`, `tests/js/app.test.js`

**Interfaces:**
- Consumes: `state.limits_all` (Task 1), `state.sources.<출처>.launch.state`
- Produces:
  - `MH.layouts.w = { skeleton, fill(state) }`. 골격의 id: `kpis`·`status`·`clock`·`legend`·`since`·`area`·`strip`·`kimi-tag`·`types`·`bars`·`bars-foot`·`limits`
  - `MH.statusCells(sources) -> [{source, name, state, stateText, launchText}]` (출처 순서 고정, 없는 출처는 뺀다)
  - `MH.capRows(rows, max = 16) -> {rows, more}`: `rows.length > max`면 앞 `max - 1`줄과 `more = rows.length - (max - 1)`, 아니면 그대로와 `more = 0`
  - `MHApp.pickLayout(search, def, rotateSeconds, elapsedSeconds, extra = [])`: 주소의 `layout`이 `["a","b","c", ...extra]`에 있으면 그것. 순환은 a·b·c만
  - `app.js`는 `location.pathname === "/wall"`이면 `extra = ["w"]`

- [ ] **Step 1: 실패하는 시험을 쓴다**
  - `app.test.js` 「바 모니터 화면에서는 layout=w를 A로 본다」: `pickLayout("?layout=w", "a", 0, 0)` → `"a"`; `pickLayout("?layout=w", "a", 0, 0, ["w"])` → `"w"`; `pickLayout("", "a", 10, 35, ["w"])` → `"a"`·`"b"`·`"c"` 중 하나(W 아님)
  - `layouts.test.js` 「계측기 상태 칸 문구」: `statusCells({kimi: {state: "idle", launch: {state: "waiting"}}, azsql: {state: "ok", launch: {state: "off"}}, codex: {state: "down", launch: {state: "starting"}}})` → 순서 codex·kimi·azsql, 문구 `["끊김","다시 띄우는 중"]`·`["연결됨 · 유휴","꺼지면 다시 띄움"]`·`["연결됨","허브가 띄우지 않음"]`. `launch`가 없으면 `launchText`는 「허브가 띄우지 않음」
  - 「16줄을 넘으면 15줄 + 외 n개」: 18줄 → `rows.length === 15`, `more === 3`; 16줄 → 16줄, `more === 0`
  - 「W는 limits가 아니라 limits_all로 한도를 그린다」: `FakeNode` 골격에 `fill`을 돌려 한도 칸 글자에 `limits_all`에만 있는 라벨이 있고 `limits`에만 있는 라벨은 없음. 18줄이면 「외 3개」가 보임
  - 「limits_all이 없으면 빈 목록(예외 없음)」

- [ ] **Step 2: 시험이 실패하는지 본다** — `node --test tests/js/layouts.test.js tests/js/app.test.js`
- [ ] **Step 3: 구현.** W의 채우기는 2026-10-27 샘플(`.superpowers/wall-w-template.html`)과 같다. 숫자는 `MH.kpis`, 차트는 B안의 `drawFlow`·`drawKimi`, 막대는 C안 채우기를 함수(`fillBars(state)`)로 빼서 C와 W가 함께 쓴다. 한도는 `capRows` 뒤 `MH.limitList`, `more > 0`이면 목록 끝에 `.lim-more` 줄. 스타일은 샘플의 `.layout-w` 규칙을 `styles.css`로 옮긴다
- [ ] **Step 4: 시험이 통과하는지 본다** — `python -m unittest discover -s tests` → OK
- [ ] **Step 5: 커밋** — `배경화면 전용 배치 W를 더한다`

### Task 3: /wall 무대와 껍데기

**Files:**
- Modify: `meter_hub/web/wall.js`, `meter_hub/web/wall.html`, `wallpaper/meter-hub/project.json`, `wallpaper/meter-hub/shell.js`
- Test: `tests/js/wall.test.js`, `tests/js/shell.test.js`, `tests/test_wallpaper_project.py`

**Interfaces:**
- Produces: `MHWall.fullBox(viewW, viewH) -> {left, top, k}` (1920×1200을 비율 유지로 맞추고 가운데). `place()`는 주소의 `layout`이 `w`면 무대 높이를 1200으로 두고 `fullBox`, 아니면 지금처럼 480과 `box`

- [ ] **Step 1: 실패하는 시험을 쓴다**
  - `wall.test.js` 「W는 화면 전체에 1920×1200을 맞춘다」: `fullBox(1707, 1067)` → `k ≈ 1067/1200`(`0.8892`), `left ≈ (1707 - 1920k)/2`, `top = 0`; `fullBox(1920, 1080)` → `k = 0.9`, `left = 96`; `fullBox(1080, 1920)` → `k = 0.5625`, `top = (1920 - 675)/2`
  - `shell.test.js` 「껍데기 기본 배치는 W」: 처음 주소가 `layout=w`
  - `test_wallpaper_project.py` `test_layout_options_include_w_as_default`: 배치 선택지 값이 `a`·`b`·`c`·`w`, 기본값 `w`, 크기·위치 `text`에 「A·B·C에서만」
- [ ] **Step 2: 시험이 실패하는지 본다**
- [ ] **Step 3: 구현.** `wall.html`의 `#stage` 높이는 `wall.js`가 정한다
- [ ] **Step 4: 시험이 통과하는지 본다** — `python -m unittest discover -s tests` → OK
- [ ] **Step 5: 커밋** — `/wall이 W 배치를 화면 전체에 맞추고 껍데기 기본 배치를 W로 바꾼다`

### Task 4: 확인·문서·리뷰·적용

- [ ] **Step 1: 캡처.** 작업 트리 허브를 `serve --no-launch --port 4342`로 띄워 1707×1067 `/wall?layout=w` 캡처 1장. 임시 설정으로 GHCP 출구를 빈 포트로 돌린 캡처 1장(상태 칸·한도 자리표시 「끊김」). 헤드리스 Chrome은 `%TEMP%\usage-monitor-test\chrome-shot` 프로필로 `--timeout`을 준다(SSE 때문에 끝나지 않는다)
- [ ] **Step 2: README** 배경화면 절에 W(주소, 껍데기 기본값, 크기·위치를 읽지 않음)
- [ ] **Step 3: 리뷰 요청 메모 커밋 후 Codex 리뷰.** 분리 worktree `%TEMP%\usage-monitor-test\meter-hub-m8w`에서 `codex exec -s read-only`. 발견 사항은 재현 시험 먼저. 수정분은 다시 Codex
- [ ] **Step 4: main 병합**
- [ ] **Step 5: 적용(사용자 승인 뒤).** 명령을 먼저 보인다
  - 4340 허브 재시작(GHCP `tray` 설정 8f4b6a5도 이때 반영된다)
  - `python -m meter_hub install-wallpaper`로 껍데기 다시 복사
  - Wallpaper Engine에서 배치 W 고르기는 사용자가 한다
