# meter-hub

**단일 책임:** 이 PC에서 도는 사용량 계측기들의 출구를 읽어 1920×480 바 모니터 한 화면에 모아 보여 준다.

**소유하지 않는 것**
- 각 계측기의 수집·저장·한도 조회 → 각 계측기 폴더(`../usage-monitor`, `../usage_monitor_codex`, `../usage_monitor_kimi`, `../azsql-meter`, `../GhcpMeter`)
- 계측기가 내보내지 않는 값을 만들어 내는 일 → 그 계측기 폴더에 출구 추가를 요청한다
- 도구 설정 변경(Kimi Code `POST /config`·`/sessions/{id}/runtime` 등) → 이 폴더는 읽기만 한다

## 정본 문서

- `docs/superpowers/specs/2026-10-23-meter-hub-design.md` — 설계와 마일스톤

## 불변식

- 계측기에는 `GET`만 보낸다. 계측기 코드·DB·설정 파일을 읽거나 쓰지 않는다. HTTP 출구로만 읽는다
- 토큰·자격 증명 파일(`server.token`, `~/.claude/.credentials.json` 등)을 읽지 않는다. 인증이 필요한 출구는 쓰지 않는다
- 계측기 코드를 이 저장소로 복사해 오지 않는다
- 127.0.0.1에만 연다
- 비공개다. 원격 저장소를 공개로 만들지 않는다
- 브레인스토밍 목업(`.superpowers/`)은 커밋하지 않는다
