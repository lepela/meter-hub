# 계측기 공통 출구 규격 (`meter-outlet/1`)

확정 2026-12-16. 계측기 네 개가 같은 형식으로 사용량을 내고, 위젯도 같은 모양으로 그린다. meter-hub는 이 형식 하나만 읽는다.

| 출처 | 저장소 | 포트 |
|---|---|---|
| `claude` | usage-monitor | 4318 |
| `codex` | usage_monitor_codex | 8766 |
| `agy` | usage_monitor_agy | 8768 |
| `ghcp` | usage_monitor_ghcp | 8767 |

azsql-meter는 DV 이관 예정이라 대상이 아니다. 키오스크 화면(1920×480)은 다시 정할 때까지 손대지 않는다.

형식을 바꾸려면 이 문서를 먼저 고친다. 계측기마다 따로 정해 둔 출구 문서(`ghcp-outlet.md` 등)는 이 형식으로 옮긴 뒤 지운다.

## 1. 원칙

- 시각은 모두 epoch 초(실수)다. ISO 문자열을 쓰지 않는다
- %는 모두 **쓴 %**다
- 토큰 `input`은 캐시 읽기·쓰기를 뺀 입력이다. 계측기가 빼서 낸다
- 토큰 `output`은 추론(reasoning·thinking) 토큰을 포함한다. 추론만 따로 알면 `reasoning`에 함께 적는다. `reasoning`은 `output`의 일부이고 합계에 다시 더하지 않는다
- 값을 모르면 `null`이다. 0으로 채우지 않는다
- 계측기마다 다른 값은 `extra` 아래에만 둔다. meter-hub와 위젯은 `extra` 없이도 화면을 만든다

## 2. 주소

| 경로 | 내용 |
|---|---|
| `GET /api/outlet` | 아래 JSON. `Content-Type: application/json; charset=utf-8` |
| `GET /api/outlet/events` | SSE. `event: outlet`, `data:` 한 줄에 같은 JSON. 바뀔 때와 30초마다 |

기존 `/api/snapshot`·`/stream`·`/api/events`는 지금 쓰는 화면이 남아 있는 동안 그대로 둔다.

## 3. 형식

```json
{
  "schema": "meter-outlet/1",
  "source": "codex",
  "label": "Codex",
  "updated_at": 1797410049.2,
  "last_activity_at": 1797409990.0,
  "limits": [
    {
      "id": "5h",
      "label": "5시간",
      "window_minutes": 300,
      "used_pct": 76.0,
      "resets_at": 1797419468.0,
      "observed_at": 1797409938.8,
      "unlimited": false,
      "basis": "observed",
      "forecast": {"rate_pct_per_hour": 12.5, "exhaust_at": null, "verdict": "safe"}
    }
  ],
  "minutes": {
    "start_ts": 1797406500,
    "bucket_seconds": 60,
    "series": {
      "input": [], "output": [], "reasoning": [],
      "cache_read": [], "cache_write": [], "requests": []
    }
  },
  "today": {
    "since_ts": 1797346800,
    "tokens": {"input": 0, "output": 0, "reasoning": 0, "cache_read": 0, "cache_write": 0},
    "requests": 0,
    "api_usd": {"value": 0.0, "basis": "estimated", "unpriced_requests": 0}
  },
  "cycle": {
    "start_ts": 1796083200,
    "resets_at": 1798761600,
    "tokens": {"input": 0, "output": 0, "reasoning": 0, "cache_read": 0, "cache_write": 0},
    "requests": 0,
    "api_usd": {"value": 0.0, "basis": "estimated", "unpriced_requests": 0}
  },
  "prices_version": "2026-12-16",
  "extra": {}
}
```

### 최상위

| 필드 | 뜻 |
|---|---|
| `schema` | 늘 `"meter-outlet/1"` |
| `source`·`label` | 출처 이름과 화면 이름(`Claude`·`Codex`·`Antigravity`·`GHCP`) |
| `updated_at` | 계측기가 마지막으로 수집을 끝낸 시각 |
| `last_activity_at` | 마지막 사용 기록의 시각. 신선도 판정에 쓴다. 기록이 없으면 `null` |
| `prices_version` | API 환산에 쓴 단가표 판(5절). 환산하지 않으면 `null` |
| `extra` | 계측기 고유 값. 형식은 계측기가 정한다 |

첫 수집 전에는 `limits: []`, `minutes`·`today`·`cycle`은 `null`, `extra: {"error": "첫 수집 대기 중"}`이다.

### `limits[]`

| 필드 | 뜻 |
|---|---|
| `id` | 계측기 안에서 고유한 키. 화면 키는 `source:id`다 |
| `label` | 화면 이름(`5시간`·`주간`·`주간 Fable`·`프리미엄`) |
| `window_minutes` | 창 길이. 달력 월 주기는 `null`이고 `resets_at`으로 판단한다 |
| `used_pct` | 쓴 %. `unlimited`면 `null` |
| `resets_at` | 다음 리셋 시각. 모르면 `null`. 지난 값은 내지 않는다(`null`로 바꾼다) |
| `observed_at` | 이 값을 얻은 시각 |
| `basis` | `observed`(서비스가 준 값) · `config`(설정에 적은 한도로 계산) · `estimated`(계측기 추정) |
| `forecast` | 소진 예측. `rate_pct_per_hour`, `exhaust_at`(리셋 전에 닿지 않으면 `null`), `verdict`(`safe`·`tight`·`exhaust_before_reset`). 예측하지 않으면 `null` |

### `minutes`

최근 60분, 1분 구간. 모든 배열 길이는 60이고 값이 없는 칸은 0이다. `reasoning`을 모르면 그 배열만 `null`이다.

### `today`·`cycle`

| 필드 | 뜻 |
|---|---|
| `today.since_ts` | 이 PC 시간 0시 |
| `cycle.start_ts`·`cycle.resets_at` | 청구 주기. 기본은 UTC 달력 월(매월 1일 00:00 UTC). 계측기가 주기를 모르면 `cycle`은 `null` |
| `tokens` | 1절 원칙의 다섯 값. 모르는 값은 `null` |
| `requests` | 모델 호출 수 |
| `api_usd` | API 정가로 환산한 비용(USD). 4절 |

`today`와 `cycle`은 기준이 다르다(이 PC 0시와 UTC 월). 둘 다 낸다.

## 4. API 환산 비용

| `basis` | 뜻 | 출처 |
|---|---|---|
| `reported` | 도구가 기록한 비용을 그대로 더했다 | claude(Claude Code OTel `cost_usd`) |
| `estimated` | 토큰 수에 5절 단가를 곱했다 | codex · agy · ghcp |

- 계산: `input × 입력 단가 + cache_read × 캐시 읽기 단가 + cache_write × 캐시 쓰기 단가 + output × 출력 단가`. `reasoning`은 `output`에 들어 있으므로 따로 곱하지 않는다
- 단가는 호출 시각에 맞는 값을 쓴다(5절 `since`)
- 단가표에 없는 모델의 호출은 비용에 넣지 않고 `unpriced_requests`로 센다
- 구독 청구액이 아니다. 같은 사용량을 API로 썼을 때의 가늠치다
- 계측기 고유 비용 단위(ghcp의 AI 크레딧 `nano_aiu` 등)는 `extra`에 둔다

## 5. 단가표

정본은 `docs/contracts/model-prices.toml`이다. 계측기는 이 파일을 자기 패키지에 복사해 쓰고, 판(`version`)을 출구의 `prices_version`에 적는다. meter-hub는 판이 정본과 다르면 상태 표에 표시한다.

- 단위는 USD / 1M 토큰
- 모델 이름은 가장 길게 맞는 접두사로 찾는다. 앞에 붙은 경로(`ISV Foundry/` 등)는 떼고 찾는다. 가장 길게 맞은 항목이 `unpriced = true`면 단가 없는 호출로 센다
- 길이 구간 요금(긴 프롬프트 할증)은 넣지 않는다. 기본 구간 단가만 쓴다

## 6. 위젯

기준은 usage-monitor 위젯(`usage_monitor/web/widget.*`)이다. 네 계측기가 같은 모양으로 그린다.

| 항목 | 규칙 |
|---|---|
| 방식 | HTML·CSS를 WebView 창에 띄운다. GDI로 직접 그리는 위젯(ghcp)은 옮긴다 |
| 데이터 | 자기 계측기의 `/api/outlet`과 `/api/outlet/events`만 읽는다 |
| 크기 | 폭 320px. 높이 한 줄 38 · 소형 220 · 중형 350 · 대형 520. DPI 배율 적용 |
| 색 | usage-monitor `widget.css`의 `--surface`·`--text-*`·`--grid`·`--track`·`--good`·`--warning`·`--critical`. 경고 70%, 위험 90% |
| 글꼴 | `system-ui, "Segoe UI", "Malgun Gothic", sans-serif`, 본문 13px, 한도 % 28px |
| 순서 | 머리줄(출처 이름·신선도 점·조작 버튼) → 한도 줄(`limits[]` 순서대로, 라벨·리셋·% · 막대·예측) → 최근 60분 막대 → 오늘(토큰·호출·API 환산 비용) |
| 조작 | 대시보드 열기 · 투명도(100·85·70·55·40) · 한 줄 보기 · 크기 · 닫기 |
| 비용 표시 | `$12.34`. `basis`가 `estimated`면 앞에 `≈`. `unpriced_requests`가 있으면 `단가 없는 호출 N건`을 작게 붙인다 |

위젯 파일(`widget.html`·`widget.css`·`widget.js`)은 usage-monitor 것을 기준으로 계측기마다 복사한다. 복사본에는 바꾼 곳만 주석으로 남긴다.

## 7. 계측기별 값 대응

| 공통 | claude | codex | agy | ghcp |
|---|---|---|---|---|
| `tokens.input` | `input` | `input_tokens − cached_input_tokens − cache_write_input_tokens` | `input` | `input` |
| `tokens.output` | `output` | `output_tokens`(추론 포함) | `output` | `output` |
| `tokens.reasoning` | `null` | `reasoning_output_tokens` | `null` | `null` |
| `tokens.cache_read` | `cache_read` | `cached_input_tokens` | `cache_read` | `cache_read` |
| `tokens.cache_write` | `cache_creation` | `cache_write_input_tokens` | `cache_creation` | `cache_write` |
| `limits[].used_pct` | `pct` | `used_percent` | `pct` | `100 − remaining_pct` |
| `api_usd.basis` | `reported` | `estimated` | `estimated` | `estimated` |
| `extra` | `burn` 예측·세션 목록 | 계정 상태 | — | `nano_aiu`·`premium_requests` |
