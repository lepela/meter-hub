# meter-hub 설계

작성 2026-10-23. 브레인스토밍 대화에서 정한 내용이다. 「사용자 결정」은 사용자가 말한 것이고, 「설계자 판단」은 사용자가 맡긴 부분을 작성자가 정한 것이다.

---

## 1. 목적

1920×480 바 모니터에 늘 띄워 두는 통합 사용량 화면이다. 지금은 계측기마다 화면이 따로 있다. 이 화면은 그 값을 한곳에 모아, 실시간 토큰 흐름과 한도를 한 번에 본다(사용자 결정).

디자인은 일반적인 토큰 사용량 대시보드에 가까운 정형 디자인이다(사용자 결정).

## 2. 목표 · 비목표 · 반목표

**목표**
- 바 모니터 한 화면에서 도구별 토큰 흐름, 오늘 사용량, 모든 한도를 함께 본다
- 배치 A·B·C 세 가지를 두고 고를 수 있다(사용자 결정)
- 계측기마다 데이터가 살아 있는지 화면에서 바로 보인다

**비목표 (첫 판에서 하지 않는 것)**
- Copilot 크레딧. 지금 읽을 수 있는 실시간 출구가 없다(§4)
- 작업 폴더별 분해. 출구에 작업 폴더 정보를 내는 계측기가 없다(§4)
- 바탕화면 위젯 판
- (2026-10-25 변경) 배경화면판은 비목표에서 뺐다. 바 모니터가 연결되지 않아 배경화면판을 먼저 만든다(사용자 결정). §10
- 화면에서 기간 바꾸기·세부로 들어가기. 바 모니터는 손대지 않고 보는 화면이다
- 여러 PC의 값 모으기

**반목표 (이렇게 되면 실패다)**
- 허브가 계측기나 도구에 쓰기 요청을 보낸다
- 허브가 토큰·자격 증명 파일을 읽는다. Kimi Code 앱 서버(`server.token` 인증)를 직접 부른다
- 계측기 코드나 규칙이 허브로 옮겨 와서 계측기 폴더의 경계가 흐려진다
- 계측기 하나가 꺼졌을 때 화면이 멈춘 값을 살아 있는 값처럼 보인다
- (2026-10-27 추가, §11) 허브가 계측기 프로세스를 끝내거나, 같은 계측기를 둘 띄우거나, 실패하는 계측기를 끝없이 다시 띄운다
- (2026-10-27 추가, §11) 허브가 로그인·MFA가 필요한 계측기를 사람 없이 띄운다

## 3. 제약

- Windows, 이 PC 한 대. 127.0.0.1에만 연다
- 비공개 폴더 `C:\work\99_코드\meter-hub`(사용자 결정). `usage-monitor`는 공개 제품이라 허브를 넣지 않는다
- 계측기 폴더는 합치지 않는다. 허브는 각 계측기의 HTTP 출구만 읽는다(사용자 결정). `usage-monitor`도 다른 계측기와 똑같이 출구로 읽는다
- 계측기 출구는 CORS 헤더를 보내지 않는다. 브라우저가 직접 읽을 수 없으므로 허브 서버가 읽어서 화면에 넘긴다
- 공통 헌장(`~/.agents/AGENTS.md`)의 구현·리뷰 분리, 브랜치 단위 작업, `Agent:` trailer를 따른다

## 4. 출처 (2026-10-23 코드 확인)

| 계측기 | 출구 | 인증 | 갱신 | 허브가 쓰는 값 | 없는 것 |
|---|---|---|---|---|---|
| Claude (`usage-monitor`) | `GET 127.0.0.1:4318/api/snapshot`, SSE `GET /stream`(`event: snapshot`) | 없음 | 요청 단위 | `limits`(창별 %·리셋), `burn`(최근 60분, 1분 단위, 토큰 종류별), `today`(토큰 종류별 합계·`cost_micros_est`·요청 수), `sessions`, `health`, `now` | 모델별 집계, 작업 폴더 |
| Codex (`usage_monitor_codex`) | `GET 127.0.0.1:8766/api/snapshot`, SSE `GET /api/events`(연결 8개 제한) | 없음, Host 검사 없음 | 토큰 5초, 한도 300초 | `limits[]`(`used_percent`·`resets_at`·`window_minutes`·`slot`), `timeseries_by_period.1h`(60초 단위)·`24h`(15분 단위), `updated_at` | 모델별 집계, 작업 폴더, 세션별 마지막 활동 시각. `tokens`는 저장된 전체 기간의 합계라 오늘 값이 아니다 |
| Kimi (`usage_monitor_kimi`) | `GET 127.0.0.1:8765/api/data` | 없음. Host가 `127.0.0.1:8765`·`localhost:8765`가 아니면 403 | 요청마다 DB에서 다시 계산. 쿼터 조회 60초 | `quota.windows`(`limit5h`·`limit7d`·`monthTotal`·`monthCode`, 각 `reset_at`·`series`), `window5h`(10분 단위 요청 수), `hourly`(요청 수), `daily`(토큰), `by_model`, `generated_at` | 분·시간 단위 토큰, 작업 폴더(해시만 있음) |
| GHCP (`usage_monitor_ghcp`, 2026-10-25 추가) | `GET 127.0.0.1:8767/api/snapshot`, SSE `GET /api/events` — 계약 `docs/contracts/ghcp-outlet.md`(`ghcp-outlet/2`, 1판도 읽는다) | 없음 | 계측기가 정한다 | `quota`(무제한·남은 %·리셋), `month`(월 크레딧 쓴 %·리셋, 2판), `minutes`(60분·1분, 캐시 제외 입력·출력·캐시 2종·요청), `today`, `observed_at` | 2026-10-25 기준 계측기가 아직 없다(실측 보고서만). 그때까지 허브에서는 「끊김」. 좌석이 무제한이라 2판부터 한도 줄은 `ghcp:month`(조직 월 크레딧)를 쓴다. 1판 응답이면 「무제한」 |
| Azure SQL (`azsql-meter`) | `GET 127.0.0.1:4328/api/state` | 없음 | 매시 5분 | `databases[]`의 `remaining_pct`·`reset_at`·`stale`, `polled_at` | 토큰. 단위가 vCore초이고 값은 **남은** %다 |
| Copilot (`GhcpMeter`) | 없음 | — | — | — | 코드가 없다(제안 단계). `CopilotUsage`는 CSV만 있고 마지막 갱신 2026-08-26 |

- M0 실측(2026-10-23 17:05, Azure SQL 포함 재실측 2026-10-24 22:21): Azure SQL `databases`는 `prod`·`dev`이고, 일시중지된 `dev`는 `remaining_pct`가 `null`이다. `stale`은 그 DB 조회가 실패해 이전 값을 다시 쓸 때만 붙는다(`azsql_meter/server.py:73~80`). 시간이 지나도 붙지 않는다. 값이 언제 것인지는 DB별 `as_of`(지표 시각)로 본다. 지표는 DB가 깨어 있을 때만 기록되므로 `as_of`가 수십 시간 전일 수 있다(M0 실측: `polled_at` 10-24 13:21, `as_of` 10-23 18:00). Claude `limits`는 `5h`·`7d`·`7d:fable`이고 시각은 epoch 초다. Codex `limits`는 `primary` 하나뿐이고 `window_minutes`가 10080(주간)이다. 5시간 창은 오지 않는다. Kimi 창은 `limit5h`·`monthCode`·`monthTotal`이고 `limit7d`는 없다. Kimi `reset_at`은 ISO 문자열(`Z`), `series`·`window5h`의 시각은 밀리초, `used_ratio`는 0~1이다
- Kimi `/api/data`의 `generated_at`은 응답을 만든 시각이다. 데이터가 살아 있는지는 `quota.windows.*.series`의 마지막 시각으로 본다(설계자 판단)
- `azsql-meter`는 `/api/state` 요청을 받을 때마다 `seen.state`에 시각을 적는다. 화면이 붙어 있는지 보는 진단용 값이다. 허브가 주기적으로 읽으면 이 값이 늘 최신이 된다. 영향은 진단 표시에 그친다
- 포트 8765는 `usage_monitor_kimi` 기본값이고, `GhcpMeter` README가 EduProvision 대시보드 포트로도 적어 두었다. 둘을 동시에 띄우면 충돌한다. 허브는 출처별 주소를 설정으로 받는다

## 5. 화면

목업: `docs/mockups/layout-abc.html` (숫자는 예시)

### 공통 원칙

- 1920×480 고정. 어두운 배경, 표 중심의 정형 디자인
- 도구별 색을 화면 전체에서 고정한다. Claude·Codex·Kimi·Azure SQL 각 한 색(설계자 판단: 목업의 색)
- 토큰은 Claude·Codex·Kimi가 같은 단위다. 이 셋만 같은 차트에 쌓는다. 단위가 다른 값(Azure SQL vCore초)은 한도 %로만 같은 목록에 둔다
- 한도는 모두 **쓴 %**로 통일한다. Azure SQL은 `100 - remaining_pct`로 바꿔 표시한다(설계자 판단)

### 토큰의 정의 (설계자 판단)

도구마다 캐시를 세는 방식이 다르다. Claude의 `input`은 캐시를 뺀 값이고, Codex의 `input_tokens`는 `cached_input_tokens`를 포함한다. 캐시 읽기는 다른 값보다 열 배쯤 크다. 그래서 화면의 토큰을 다음과 같이 정한다.

- **차트와 숫자의 「토큰」은 캐시를 뺀 입력 + 출력이다.** 화면에 「캐시 제외」라고 적는다
- 캐시 읽기·쓰기는 C안의 분해 막대에서만 따로 보인다
- 네 종류는 출처별로 이렇게 맞춘다

| 종류 | Claude | Codex | Kimi |
|---|---|---|---|
| 입력(캐시 제외) | `input` | `input_tokens - cached_input_tokens` | `input_other` |
| 출력 | `output` | `output_tokens` (추론 포함) | `output` |
| 캐시 읽기 | `cache_read` | `cached_input_tokens` | `cache_read` |
| 캐시 쓰기 | `cache_creation` | `cache_write_input_tokens` | `cache_creation` |

### 신선도 (설계자 판단)

출처마다 세 상태 중 하나를 보인다.

| 상태 | 조건 | 표시 |
|---|---|---|
| 연결됨 | 출구가 응답하고 최근 값이 들어온다 | 그대로 |
| 연결됨 · 유휴 | 출구는 응답하지만 새 값이 없다. 도구를 쓰지 않거나(Claude 한도는 hook·statusline이 돌 때만 갱신), 앱이 꺼졌다(Kimi 쿼터는 Kimi Code 앱이 떠 있을 때만 갱신) | 값은 그대로 보이고, 한도 옆에 「관측 n분 전」을 작게 붙인다 |
| 끊김 | 출구가 응답하지 않는다 | 그 출처의 값을 흐리게 하고 「끊김 · 마지막 갱신 시각」을 붙인다 |

- 끊김 판정은 연속 실패 횟수로 한다. 유휴는 오류로 보지 않는다

### 한도 목록 (설계자 판단)

출처가 내는 한도 창은 10개를 넘을 수 있다(Claude 모델별 주간, Codex 슬롯별, Kimi 4개, Azure SQL DB별). 오른쪽 열에는 7줄이 들어간다. 표시할 창은 설정 파일의 목록으로 정한다. 기본 목록은 다음 7줄이다.

- Claude 5시간 · Claude 주간 · Codex `primary`(실측 시 주간) · Codex `secondary`(실측 시 없음) · Kimi `limit5h` · Kimi `monthTotal`(월 전체) · Azure SQL 운영 DB(`cert-study-prod`)
- 출처가 내지 않는 키는 목록에서 빠진다. M0 실측 뒤 Kimi `limit7d`를 `monthTotal`로 바꿨다(2026-10-23)

### 배치

| 배치 | 구성 |
|---|---|
| A (3열) | 왼쪽 숫자 4개(지금 분당 토큰, 오늘 합계, API 환산, 오늘 요청 수) · 가운데 분당 토큰 누적 영역 차트(최근 60분) · 오른쪽 한도 막대 목록 |
| B (타임라인 우선) | 위쪽 전체 폭에 분당 토큰 누적 영역 차트(최근 3시간) · 아래 한 줄에 숫자 칩과 한도 칩 |
| C (분해 우선) | 왼쪽 지금 분당 토큰과 작은 흐름 차트 · 가운데 오늘 토큰을 도구별 막대로, 막대 안을 토큰 종류(입력·출력·캐시 읽기·캐시 쓰기)로 나눔 · 오른쪽 한도 목록 |

- C는 목업에서 작업 폴더별 분해였다. 출구에 작업 폴더 정보가 없어 첫 판은 도구 × 토큰 종류 분해로 바꾼다(설계자 판단). 작업 폴더별 분해는 §8 후속으로 둔다
- 분당 토큰 차트는 Claude와 Codex만 쌓는다. Kimi 출구에는 분 단위 토큰이 없다. Kimi는 요청 수(10분 단위)를 차트 아래 보조 줄로 따로 그린다(설계자 판단)
- "API 환산"은 Claude의 `today.cost_micros_est`만 있다. 정가 기준 추정치이고 Claude 전용이라고 화면에 표시한다
- 목업의 "활성 세션"은 "오늘 요청 수"로 바꾼다. Codex `sessions`에는 마지막 활동 시각이 없고, Claude `sessions`는 5개까지만 온다(설계자 판단)
- "오늘 합계"와 "오늘 요청 수": Claude는 `today`를 쓴다. Codex는 `timeseries_by_period.24h`(15분 단위)에서 이 PC 시간 0시 이후 구간을 더한다. Kimi는 `daily`의 오늘 값을 쓴다(설계자 판단)
- B의 3시간 차트: 출구는 최근 60분(Claude)·1시간(Codex)만 준다. 허브가 받은 분 단위 값을 메모리에 180분까지 쌓아 그린다. 허브를 다시 띄우면 60분부터 다시 찬다(설계자 판단)

### 배치 고르기

- 주소의 쿼리 `?layout=a|b|c`로 고른다. 없으면 설정 파일의 기본값을 쓴다(설계자 판단)
- 자동 순환은 선택 기능이다. 설정에 간격(초)을 주면 A→B→C를 돌린다. 기본은 꺼짐(설계자 판단)
- 화면 위에는 조작 버튼을 두지 않는다

## 6. 구성 (정한 부분)

- 허브 서버 하나가 출처를 읽고, 공통 형식으로 바꾸고, 화면에 SSE로 민다. 화면은 정적 HTML·JS 한 벌이고 배치 세 개가 같은 상태 데이터를 쓴다
- 출처 읽기 방식: Claude·Codex는 SSE 구독, Kimi는 60초 폴링, Azure SQL은 5분 폴링(설계자 판단). SSE가 끊기면 폴링으로 내려가고 재연결을 시도한다
- 출처별 주소·폴링 간격·켜고 끄기는 설정 파일(`config.toml`)에 둔다. 출처 하나를 끄면 화면에서 그 줄이 사라진다
- 바 모니터에 띄우는 방식은 `usage-monitor/usage_monitor/kiosk.py`의 방식과 같다. 1920×480 디스플레이를 찾아 Chrome `--kiosk --app=<주소> --window-position=<x,y>`로 띄우고, 전용 프로필(`meter-hub-kiosk`)을 쓴다. 코드는 복사하지 않고 같은 방식으로 새로 쓴다
- 바 모니터에는 허브 키오스크 하나만 띄운다. `usage-monitor` 키오스크와 동시에 띄우지 않는다
- 허브 포트는 4340(설계자 판단. 4318·4328·8765·8766·8770과 겹치지 않는다)
- (2026-10-27 추가) 꺼진 계측기는 허브가 다시 띄운다. 실행 명령은 설정 파일로만 받는다. §11

## 7. 마일스톤

진행 규칙
- 구현 담당과 리뷰 담당은 사용자가 정한다(공통 헌장). 정해지기 전에는 M0을 시작하지 않는다
- 순서대로 간다. 앞 마일스톤의 완료 기준을 넘기 전에는 다음으로 가지 않는다
- 마일스톤이 끝나면 멈추고 보고한다. 보고에는 「방향 확인」 질문에 대한 제안을 함께 적는다
- 마일스톤마다 다른 회사 모델의 리뷰를 받는다(공통 헌장)

| # | 내용 | 완료 기준 | 방향 확인 |
|---|---|---|---|
| **M0** | 출구 실측. 네 계측기를 띄우고 실제 응답을 받아 §4 표를 확인한다. 개인 정보를 지운 응답을 시험용 고정 데이터로 남긴다 | 출처별 고정 데이터 파일 1개 이상. §4 표와 다른 점을 이 문서에 반영 | §4와 실제가 다르면 화면 구성을 바꿀지 |
| **M1** | 수집과 공통 형식. 허브 서버가 네 출처를 읽어 하나의 상태로 합치고 `GET /api/state`와 SSE `GET /stream`으로 낸다. 신선도 판정 포함 | 고정 데이터로 도는 단위 시험. 실제 계측기를 켠 상태에서 `/api/state`에 네 출처가 모두 보임. 계측기 하나를 끄면 그 출처가 「끊김」으로 바뀜 | 공통 형식에 빠진 값이 있는지 |
| **M2** | A안 화면. 1920×480 고정 페이지 | 실제 데이터로 A안이 그려짐. 계측기 하나를 끈 상태의 표시 확인. 캡처 1장 | 정형 디자인의 색·글자 크기·밀도 |
| **M3** | B·C안과 배치 고르기. `?layout=`, 설정 기본값, 자동 순환 | 세 배치가 같은 상태로 그려짐. 180분 버퍼가 차는 것 확인. 캡처 3장 | 기본 배치를 무엇으로 할지, 순환을 켤지 |
| **M4W** | 배경화면판(§10). `/wall` 페이지, Wallpaper Engine 껍데기, 서버 자동 실행, 껍데기 설치 명령, README | 재로그인 후 서버가 뜨고, 노트북 화면(Monitor0)에 허브 배경화면이 아래 가운데 90%로 보임. 서버가 꺼져 있으면 껍데기가 「대기 중」을 보이다가 서버가 뜨면 이동함 | 배경화면 크기·위치 기본값, `azsql-meter` 자동 실행을 되살릴지(사용자가 정한다) |
| **M6** | 계측기 다시 띄우기(§11) — 설정·판정·실행. `[launch]`·`[sources.<이름>.launch]` 읽기, 띄우는 조건 판정, 분리 실행과 로그, `serve --no-launch` | 판정·실행을 가짜 시계·가짜 실행기로 도는 단위 시험. 실제 PC에서 GHCP 계측기를 끄면 허브가 다시 띄우고 화면이 「연결됨」으로 돌아옴 | 기다림 시간 기본값(시작 유예 120초·끊김 지속 60초·재시도 300초·3회) |
| **M7** | 다시 띄우기 화면 표시와 적용(§11). `/api/state`의 `launch`, 끊김 표시 문구, README·`config.example.toml`, 이 PC의 `config.toml` | 화면에 「다시 띄우는 중」·「다시 띄우기 실패」가 보임(캡처). 재로그인 후 Codex·GHCP가 손대지 않아도 뜸 | 「끊김」이 아닐 때도 허브가 띄운 기록(시각·횟수)을 화면에 보일지 |
| **M5** | 바 모니터 띄우기(뒤로 미룸, 2026-10-25). 키오스크 실행 명령, 종료 명령. 자동 실행은 M4W의 것을 쓴다 | 재부팅 후 바 모니터에 허브가 뜸. 1920×480 디스플레이가 없을 때 오류 문구가 나옴 | `usage-monitor` 키오스크의 자동 실행을 끌지(사용자가 정한다) |

## 8. 후속 (첫 판 뒤)

- 작업 폴더별 분해(C안 원래 형태). 각 계측기가 출구에 작업 폴더를 내야 한다. Claude는 `usage-monitor`, Codex·Kimi는 각 저장소에 요청한다
- Kimi 분 단위 토큰. `usage_monitor_kimi`에 출구 추가를 요청한다
- 모델별 분해. Claude·Codex 출구에 모델별 집계가 없다
- Copilot 크레딧. `GhcpMeter`가 생기면 `/metrics`(예정 포트 8770)를 읽는다
- 바탕화면 위젯 판

## 9. 빌더에게 맡기는 것

- 언어와 라이브러리. 다른 계측기는 Python 3.11+이다. 차트 라이브러리를 쓴다면 오프라인에서도 뜨도록 저장소에 넣는다
- 공통 상태 형식의 세부 필드 이름
- 신선도 기준값의 정확한 숫자
- 시험 방법과 폴더 구조

## 10. 배경화면판 (2026-10-25 추가)

바 모니터가 연결되지 않아 노트북 화면의 배경화면으로 먼저 띄운다(사용자 결정). 목업: 브레인스토밍 배치 2안(모서리 상자).

### 정한 것 (사용자 결정)

- 노트북 화면(Wallpaper Engine `Monitor0`, 논리 해상도 1707×1067)에 걸린 `azsql-meter` 배경화면을 허브 배경화면으로 바꾼다
- 방식은 모서리 상자다. `azsql-meter` 배경화면처럼 Wallpaper Engine 설정에서 크기(화면 폭의 %)와 위치(9곳)를 고른다
- 기본값은 크기 90%, 위치 아래 가운데다. 55%에서는 작은 글자가 약 6px로 줄어 읽히지 않았다(목업 실측). 90%면 약 10px다

### 구성 (설계자 판단)

- 허브 서버에 `GET /wall`을 더한다. 지금의 1920×480 화면(배치 A·B·C)을 그대로 그리고, 주소 인자에 따라 상자 크기로 줄여 지정한 위치에 둔다. 나머지 영역은 어두운 바탕이다. 화면 위 조작은 없다
  - 인자: `scale`(30~100, 기본 90), `pos`(`tl`·`tc`·`tr`·`ml`·`mc`·`mr`·`bl`·`bc`·`br`, 기본 `bc`), `pad`(가장자리 여백 px, 기본 72 = 작업 표시줄 약 48 + 24. 24에서는 상자 아래가 작업 표시줄에 가렸다, 2026-10-25 사용자 지적), `layout`(`a`·`b`·`c`, 없으면 설정 기본값)
  - 상자 폭은 화면 폭 × `scale`%이고, 높이는 폭의 1/4이다. 상자가 화면 높이를 넘으면 높이에 맞춰 줄인다
- Wallpaper Engine 껍데기는 `wallpaper/meter-hub/`(`index.html` + `project.json`)에 둔다. `azsql-meter` 껍데기와 같은 방식이다
  - 허브(`http://127.0.0.1:4340/api/state`)가 응답할 때까지 5초마다 확인하며 「meter-hub 대기 중」을 보이고, 응답하면 `/wall?...`로 이동한다
  - iframe으로 불러오지 않는다(`usage-monitor`에서 Wallpaper Engine 렌더러가 죽은 적이 있다)
  - 설정 항목: 크기(슬라이더 30~100, 기본 90), 위치(9곳, 기본 아래 가운데), 배치(A·B·C, 기본 A), 허브 주소(기본 `http://127.0.0.1:4340`)
- 서버 자동 실행: `python -m meter_hub autostart on|off|status`. HKCU Run 값 `meter-hub`가 로그인할 때 `pythonw -m meter_hub serve`를 띄운다. 바 모니터 키오스크(M5)는 나중에 같은 Run 값을 `run`으로 바꿔 쓴다
- 껍데기 설치: `python -m meter_hub install-wallpaper`가 `wallpaper/meter-hub/`를 Wallpaper Engine의 `projects\myprojects\meter-hub\`로 복사한다. 기본 경로는 `C:\Program Files (x86)\Steam\steamapps\common\wallpaper_engine`이고 인자로 바꿀 수 있다
- Monitor0에 허브 배경화면을 고르는 일은 사용자가 Wallpaper Engine 화면에서 한다. 허브는 Wallpaper Engine 설정 파일(`config.json`)을 읽거나 쓰지 않는다

### 전제 조건 (허브가 바꾸지 않는다)

- **`azsql-meter`가 떠 있어야 Azure SQL 한도가 보인다.** 허브는 그 출구를 읽을 뿐이다. 2026-10-24 확인 시 `azsql-meter`의 로그인 자동 실행(HKCU Run `AzSqlMeter`)이 없어졌다. 되살릴지는 사용자가 정한다(`python -m azsql_meter autostart on`)
- **`usage-monitor` 수신기가 4318에서 연결을 받아야 Claude 값이 보인다.** 2026-10-24 22:55부터 accept 실패(WinError 64)로 멈춰 있다. 수정은 별도 세션의 브랜치 `claude/bold-fermi-6ce45a`에 있고 리뷰 전이다. 반영 전에는 배경화면에서 Claude가 「끊김」으로 나온다
- **`C:\work`의 Google Drive 동기화를 해제했다(2026-10-25 사용자).** 동기화 중에는 새 파일마다 `\work\.tmp.driveupload\`로 하드링크가 하나 더 생겨, 링크 수를 검사하는 도구(브레인스토밍 목업 서버)가 파일을 거부했다. 허브 서버는 링크 수를 검사하지 않는다. `C:\work\.tmp.driveupload`에 남은 파일(2026-10-25 기준 12,029개)은 `C:\work\CLAUDE.md` §7에 따라 `_to_delete/`로 격리할 대상이다. 이 저장소의 일이 아니다

## 11. 꺼진 계측기 다시 띄우기 (2026-10-27 추가)

계측기가 자주 꺼져 화면이 「끊김」으로 남는다. 2026-10-26~27에 확인한 원인은 셋이다. 트레이 메뉴의 종료, Codex 서버를 띄운 세션이 끝나며 서버도 사라진 것, 자동 실행이 없는 계측기(Codex·GHCP)가 재부팅 뒤 뜨지 않은 것이다. 허브가 꺼진 계측기를 대신 띄운다(사용자 결정, 안 A).

Kimi 한도는 Kimi Code 로컬 서버가 떠 있어야 수집된다. 이 조건은 계측기 밖에 있어 이 절에서 다루지 않는다. 계측기가 떠 있으면 출구는 응답하므로 「연결됨 · 유휴」로 보인다.

### 정한 것 (사용자 결정)

- 허브가 꺼진 계측기를 띄운다. 계측기 저장소의 코드는 고치지 않고, 실행 명령만 설정으로 받는다
- 로그인·MFA가 필요한 계측기는 사람 없이 띄우지 않는다(`C:\work\CLAUDE.md` §7)

### 설정 (설계자 판단)

실행 명령은 PC마다 다르므로 코드에 기본값을 두지 않는다. `launch` 표가 없는 출처는 띄우지 않는다.

```toml
[launch]                       # 모든 출처에 같이 적용. 값을 생략하면 아래 기본값
enabled = true                 # false면 아무것도 띄우지 않는다
log_dir = ""                   # 비우면 %LOCALAPPDATA%\meter-hub\launch
startup_grace_seconds = 120    # 허브가 뜬 뒤 이 시간 동안은 띄우지 않는다
down_for_seconds = 60          # 「끊김」이 이 시간 이어져야 띄운다
start_timeout_seconds = 90     # 띄운 뒤 이 시간 안에 「끊김」을 벗어나지 못하면 실패 1회
retry_seconds = 300            # 실패한 뒤 다음 시도까지
max_attempts = 3               # 연달아 이만큼 실패하면 멈춘다

[sources.codex.launch]
command = ['C:\work\99_코드\usage_monitor_codex\.venv\Scripts\python.exe', '-m', 'usage_monitor_codex', 'serve']
cwd = 'C:\work\99_코드\usage_monitor_codex'
```

- `command`는 문자열 배열이다. 셸을 거치지 않고 그대로 실행한다. 첫 항목은 절대 경로다
- `cwd`는 필수다. 상대 경로를 쓰는 계측기(`usage_monitor_ghcp`는 2026-10-27까지 설치되지 않아 폴더 안에서만 import됐다. 지금은 pip `--user`로 설치돼 있다)가 있다
- 출처별 `enabled = false`로 그 출처만 끌 수 있다
- `azsql`의 `launch` 표는 읽지 않는다. 설정에 있으면 허브 로그에 무시했다고 적는다. `azsql-meter`는 `az login`으로 받은 자격을 쓴다(사용자 결정의 둘째 항목). 자동 실행은 그 계측기의 Run 값 `AzSqlMeter`가 맡는다

### 띄우는 조건 (설계자 판단)

아래를 모두 만족할 때 띄운다. 허브는 5초마다 판정한다.

1. `[launch] enabled`와 출처의 `launch`가 켜져 있다
2. 러너 상태가 「끊김」(연속 실패 3회, §5 신선도)이고, `down_for_seconds` 이상 이어졌다. 「연결됨 · 유휴」는 띄우지 않는다. 출구가 응답하기 때문이다
3. 허브가 뜬 지 `startup_grace_seconds`가 지났다. 로그인 직후에는 Run 값으로 뜨는 계측기(Claude·Kimi·Azure SQL)와 허브가 함께 뜬다. 계측기가 포트를 열기 전에 허브가 하나를 더 띄우지 않게 한다
4. 출구 주소(`url`)의 포트가 비어 있다. 허브가 그 포트에 `127.0.0.1`과 `0.0.0.0`으로 한 번씩 bind해 보고 바로 닫는다. listen은 하지 않는다. Windows에서는 한쪽 주소에서 듣는 프로그램이 있어도 다른 쪽 bind가 성공한다(2026-10-27 실측). bind가 실패하면 다른 프로세스가 포트를 잡고 있는 것이다. 계측기가 떠 있지만 응답하지 않거나(2026-10-24 `usage-monitor` WinError 64), 다른 프로그램이 그 포트를 쓴다(§4의 8765 충돌). 어느 쪽이든 띄우지 않고 「포트 사용 중」으로 둔다
5. 허브가 앞서 띄운 그 출처의 프로세스가 살아 있지 않다
6. 연속 실패가 `max_attempts`보다 적고, 마지막 실패 뒤 `retry_seconds`가 지났다

### 띄운 뒤 (설계자 판단)

- 출처가 「끊김」을 벗어나면(연결됨·유휴) 성공이다. 연속 실패 횟수를 0으로 되돌린다
- `start_timeout_seconds` 안에 벗어나지 못하거나, 그 전에 프로세스가 끝나면 실패 1회다. 끝난 경우 종료 코드를 기록한다
- 연속 실패가 `max_attempts`에 이르면 그 출처는 더 띄우지 않는다(「다시 띄우기 멈춤」). 출처가 다른 이유로 살아나거나 허브를 다시 띄우면 풀린다
- 사용자가 트레이 메뉴로 계측기를 끝내도 허브는 다시 띄운다. 그 계측기를 꺼 두려면 그 출처의 `launch.enabled = false`로 바꾸고 허브를 다시 띄운다

### 실행 방식 (설계자 판단)

- 허브는 계측기를 띄우기만 한다. 끝내거나 재시작하지 않는다. 허브가 꺼져도 계측기는 계속 돈다
- Windows 생성 플래그는 `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP | CREATE_BREAKAWAY_FROM_JOB`이다
  - `CREATE_NO_WINDOW`: `python.exe` 같은 콘솔 프로그램으로 띄우면 콘솔 창이 보이지 않는다. 숨겨진 콘솔이 하나 붙으므로 계측기가 다시 띄우는 콘솔 프로그램(`codex` 등)도 창이 뜨지 않는다. `DETACHED_PROCESS`는 쓰지 않는다. 콘솔이 없는 프로세스가 콘솔 프로그램을 띄우면 새 창이 뜬다
  - `pythonw.exe`는 GUI 프로그램이라 이 플래그가 적용되지 않는다(M6 리뷰 #2). 그 계측기가 띄우는 콘솔 프로그램의 창은 계측기가 Run 값으로 뜰 때와 같다. 허브가 바꾸지 않는다
  - `CREATE_BREAKAWAY_FROM_JOB`: 허브가 작업 개체(job) 안에서 돌 때 허브와 함께 계측기가 끝나지 않게 한다. 작업 개체가 이탈을 허락하지 않아 실패하면 이 플래그를 빼고 한 번 더 띄운다
- 표준 입력은 비우고, 표준 출력과 오류는 한 파일로 보낸다. 파일은 `<log_dir>\<출처>-<YYYYMMDD-HHMMSS>.log`이고 출처마다 최근 5개만 남긴다. 계측기 폴더에는 쓰지 않는다
- 허브 로그(`hub.log`)에는 띄운 시각·명령·PID·결과를 한 줄씩 적는다
- 중복 실행을 막는 것은 조건 3~5다. 허브가 둘 뜨면 둘째는 4340을 열지 못하고 끝나므로, 다시 띄우기는 한 허브에서만 돈다. 그 밖에 Claude·Kimi 트레이는 스스로 하나만 뜬다
- `serve --fixtures`와 `serve --no-launch`에서는 띄우지 않는다. 개발용 둘째 허브(`--port 4341`)가 계측기를 띄우지 않게 한다

### 화면 (설계자 판단)

- `/api/state`의 `sources.<출처>`에 `launch`를 더한다. `state`는 `off`(설정 없음)·`waiting`(조건 대기)·`starting`(띄우고 응답 대기)·`port_busy`·`stopped`(다시 띄우기 멈춤)이고, `attempts`·`last_launch_at`·`last_error`를 함께 낸다
- 화면에는 「끊김」일 때만 덧붙인다. `starting`은 「끊김 · 다시 띄우는 중」, `stopped`는 「끊김 · 다시 띄우기 멈춤」, `port_busy`는 「끊김 · 포트 사용 중」이다. 연결되면 아무것도 덧붙이지 않는다

### 이 PC의 설정 (2026-10-27 실측)

| 출처 | `command` | `cwd` | 지금의 자동 실행 |
|---|---|---|---|
| claude | `…\Python312\pythonw.exe -m usage_monitor run` | `C:\work\99_코드\usage-monitor` | Run `UsageMonitor` |
| codex | `…\usage_monitor_codex\.venv\Scripts\python.exe -m usage_monitor_codex serve` | `C:\work\99_코드\usage_monitor_codex` | 없음 |
| kimi | `…\Python312\pythonw.exe -m usage_monitor_kimi tray` | `C:\work\99_코드\usage_monitor_kimi` | Run `usage-monitor-kimi` |
| ghcp | `…\Python312\pythonw.exe -m usage_monitor_ghcp tray` | `C:\work\99_코드\usage_monitor_ghcp` | Run `usage-monitor-ghcp` |
| azsql | (띄우지 않음) | — | Run `AzSqlMeter` |

- 넷 모두 `launch`를 둔다. Claude·Kimi는 Run 값으로 로그인 때 뜨지만 트레이 메뉴로 끝나면 다시 뜨지 않는다. 로그인 때 겹치는 것은 조건 3(시작 유예)과 각 트레이의 단일 실행이 막는다
- Codex는 지금 Codex 런타임의 `python.exe`로 떠 있다. README의 명령은 `.venv`의 `python.exe`다. 허브는 README 명령을 쓴다
