"""출처별 어댑터. 각 parse(payload, now)는 계측기 출구 응답을 Reading으로 바꾼다."""
from . import agy, azsql, claude, codex, ghcp, outlet

PARSERS = {
    "claude": claude.parse,
    "codex": codex.parse,
    "agy": agy.parse,
    "ghcp": ghcp.parse,
    "azsql": azsql.parse,
}


def parser_for(name: str):
    """응답이 공통 출구(meter-outlet/1)면 공통 어댑터로, 아니면 출처별 어댑터로 읽는다.
    계측기를 하나씩 옮기는 동안 설정의 url만 /api/outlet으로 바꾸면 된다."""
    own = PARSERS[name]

    def parse(payload: dict, now: float):
        if isinstance(payload, dict) and payload.get("schema") == outlet.SCHEMA:
            return outlet.parse(payload, now, name)
        return own(payload, now)
    return parse
