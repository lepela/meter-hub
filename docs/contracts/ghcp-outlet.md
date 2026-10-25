# GHCP 출구 계약 (meter-hub ← usage_monitor_ghcp)

작성 2026-10-25, 같은 날 `ghcp-outlet/2`로 올렸다. meter-hub가 GitHub Copilot CLI 사용량을 읽는 출구 형식이다. 사용자 결정에 따라 형식을 먼저 정하고, meter-hub는 이 형식의 고정 데이터로 화면을 만든다. `usage_monitor_ghcp`는 이 형식에 맞춰 출구를 만든다. 형식을 바꾸려면 이 문서를 먼저 고치고 양쪽 시험을 맞춘다.

근거 자료: `../usage_monitor_ghcp/probe/REPORT.md`(2026-10-25 M0 실측).

## 주소

| 항목 | 값 |
|---|---|
| 바인딩 | `127.0.0.1`만 |
| 포트 | `8767` (4318·4328·4340·8765·8766·8770과 겹치지 않는다) |
| 스냅샷 | `GET /api/snapshot` → JSON, `Content-Type: application/json; charset=utf-8` |
| 실시간(선택) | `GET /api/events` → SSE. `event: snapshot`, `data:` 한 줄에 스냅샷과 같은 JSON. 변경 시와 30초마다 |
| 인증 | 없음. Host 검사는 해도 된다(`127.0.0.1:8767`, `localhost:8767`) |

## 응답 형식 `ghcp-outlet/2`

```json
{
  "schema": "ghcp-outlet/2",
  "updated_at": 1792900000.0,
  "observed_at": 1792899990.0,
  "quota": {
    "unlimited": true,
    "entitlement_requests": -1,
    "used_requests": 0,
    "remaining_pct": 100,
    "reset_at": "2026-11-01T00:00:00Z",
    "observed_at": 1792899990.0
  },
  "minutes": {
    "start_ts": 1792896420,
    "bucket_seconds": 60,
    "series": {
      "input": [0, 120, 0],
      "output": [0, 40, 0],
      "cache_read": [0, 0, 0],
      "cache_write": [0, 28884, 0],
      "requests": [0, 1, 0]
    }
  },
  "today": {
    "since_ts": 1792854000,
    "input": 1200,
    "output": 400,
    "cache_read": 0,
    "cache_write": 57768,
    "requests": 2,
    "premium_requests": 2.0,
    "nano_aiu": 15364850000
  },
  "month": {
    "cycle_start": "2026-10-01T00:00:00Z",
    "reset_at": "2026-11-01T00:00:00Z",
    "nano_aiu": 123450000000,
    "limit_credits": 1900,
    "used_pct": 6.5,
    "requests": 17,
    "premium_requests": 17.0,
    "projected_nano_aiu": 512300000000,
    "exhaust_at": null,
    "scope": "this-pc-cli"
  }
}
```

| 필드 | 뜻 |
|---|---|
| `schema` | 늘 `"ghcp-outlet/2"`. 형식이 바뀌면 숫자를 올린다 |
| `updated_at` | 계측기가 마지막으로 수집을 끝낸 시각(epoch 초) |
| `observed_at` | 마지막 사용 기록(`session.usage_record`)의 시각. 기록이 없으면 `null` |
| `quota` | 마지막 `quotaSnapshots.premium_interactions`. 관측이 없으면 `null`. `remaining_pct`는 **남은** %다. `unlimited`가 참이면 `remaining_pct`는 화면에 쓰지 않는다. `reset_at`은 ISO 8601. `observed_at`은 그 스냅샷이 남은 시각 |
| `minutes` | 최근 60분, 1분 구간. 배열 길이는 60. 값이 없는 칸은 0 |
| `today` | 이 PC 시간 0시(`since_ts`)부터의 합계 |
| `input` | **캐시 읽기·쓰기를 뺀 입력 토큰.** Copilot의 `inputTokens`는 캐시 쓰기를 포함한다(실측). 캐시 읽기 포함 여부는 계측기가 확인해서 뺀다 |
| `output` | `outputTokens`(추론 포함) |
| `cache_read`·`cache_write` | `cacheReadTokens`·`cacheWriteTokens` |
| `requests` | `session.usage_record` 개수(호출 수) |
| `premium_requests` | `cost`(요청 배수)의 합 |
| `nano_aiu` | `copilotUsage.totalNanoAiu`의 합. AI 크레딧 = ÷10⁹ |

`month`는 조직 월 크레딧 주기의 합계다. 주기는 매월 1일 00:00 UTC부터 다음 달 1일 00:00 UTC 전까지다. 관측이 없으면 `null`이다.

| 필드 | 뜻 |
|---|---|
| `cycle_start`·`reset_at` | 이번 주기의 시작과 다음 주기의 시작. ISO 8601 |
| `nano_aiu` | 이번 주기 `copilotUsage.totalNanoAiu`의 합. 정수. `today.nano_aiu`와 같은 단위다 |
| `limit_credits` | 계측기 설정의 월 상한(AI 크레딧). 설정이 없으면 `null` |
| `used_pct` | `nano_aiu ÷ 10⁹ ÷ limit_credits × 100`. 상한이 없으면 `null` |
| `requests`·`premium_requests` | 이번 주기 호출 수, `cost` 합 |
| `projected_nano_aiu` | 지금 속도로 주기 끝까지 쓸 때의 예상 합계. 예상할 수 없으면 `null` |
| `exhaust_at` | 지금 속도로 상한에 닿는 시각(ISO 8601). 주기 안에 닿지 않거나 상한이 없으면 `null` |
| `scope` | 늘 `"this-pc-cli"`. 이 PC의 Copilot CLI 사용분만 셌다는 표시다. 다른 PC·IDE·웹 사용분은 빠진다 |

## 판 차이

| 판 | 바뀐 것 |
|---|---|
| `ghcp-outlet/1` | 처음 판. `quota`·`minutes`·`today` |
| `ghcp-outlet/2` | 최상위에 `month`를 더했다. 나머지 필드는 1판과 같다. 이 좌석의 `quota`는 늘 무제한이라 한도 줄에 쓸 값이 없어서 더했다 |

meter-hub는 1판 응답(`month` 없음)도 읽는다.

## 하지 않는 것

- 대화 본문(`user.message.content`, `assistant.message.content`, `requestMessages`, `system.message`), `enduser.pseudo.id`, 계정 이름을 응답에 넣지 않는다
- 첫 수집 전에는 `{"schema": "ghcp-outlet/2", "error": "첫 수집 대기 중", "updated_at": null, "observed_at": null, "quota": null, "minutes": null, "today": null, "month": null}`을 돌려준다

## meter-hub가 쓰는 방식

- 출처 이름 `ghcp`, 화면 이름 「GHCP」
- 한도 키 `ghcp:month`, 라벨 「GHCP 월 크레딧」. `month`가 있으면 만든다. 쓴 % = `month.used_pct`, 리셋 = `month.reset_at`. `used_pct`가 `null`이면 %를 비운다
- 한도 키 `ghcp:premium`, 라벨 「GHCP 프리미엄」. `quota`에서 만든다. `unlimited`면 「무제한」, 아니면 쓴 % = `100 - remaining_pct`. 리셋 = `quota.reset_at`
- `quota.unlimited`가 참이고 `month`가 있으면 `ghcp:premium` 줄을 만들지 않고 `ghcp:month` 줄만 보인다. `month`가 없는 1판 응답에서는 지금처럼 `ghcp:premium` 「무제한」 줄을 보인다
- 분당 토큰 차트와 오늘 합계에는 `input + output`(캐시 제외)을 쓴다. C안 막대는 네 종류를 다 쓴다
- 신선도: `observed_at`(사용 기록 시각) 기준. 유휴 기준 600초
