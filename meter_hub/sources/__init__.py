"""출처별 어댑터. 각 parse(payload, now)는 계측기 출구 응답을 Reading으로 바꾼다."""
from . import azsql, claude, codex, ghcp, kimi

PARSERS = {
    "claude": claude.parse,
    "codex": codex.parse,
    "kimi": kimi.parse,
    "ghcp": ghcp.parse,
    "azsql": azsql.parse,
}
