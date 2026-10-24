const test = require("node:test");
const assert = require("node:assert/strict");
const { load } = require("./dom");

const { window } = load(["render.js", "layouts.js", "app.js"]);
const MH = window.MH;

// vm 컨텍스트에서 만든 배열은 프로토타입이 달라 deepStrictEqual이 실패한다. 값만 옮겨 비교한다
const plain = v => JSON.parse(JSON.stringify(v));

const lim = (key, label, pct, state = "ok", extra = {}) =>
  ({ key, label, used_pct: pct, resets_at: null, observed_at: null, source_state: state, reset_passed: false, ...extra });

test("B안 한도 칩은 출처별로 묶고 출처 이름을 뺀 짧은 라벨을 쓴다", () => {
  const groups = MH.groupLimits([lim("claude:5h", "Claude 5시간", 15), lim("codex:primary", "Codex 주간", 2),
                                 lim("claude:7d", "Claude 주간", 41)]);
  assert.deepEqual(plain(groups.map(g => [g.source, g.title, g.value])),
                   [["claude", "Claude 5시간 · 주간", "15% · 41%"], ["codex", "Codex 주간", "2%"]]);
});

test("B안 한도 칩: 리셋 경과는 「리셋됨」, 끊긴 출처는 down", () => {
  const [g] = MH.groupLimits([lim("kimi:limit5h", "Kimi 5시간", 40, "down", { reset_passed: true })]);
  assert.equal(g.value, "리셋됨");
  assert.equal(g.down, true);
});

test("C안 막대: 가장 큰 출처 기준 비율, 종류별 조각, 끝 숫자는 캐시 제외", () => {
  const rows = MH.typeBars({ claude: { input: 10, output: 30, cache_read: 50, cache_write: 10, requests: 1 },
                             kimi: { input: 5, output: 5, cache_read: 40, cache_write: 0, requests: 1 } });
  assert.deepEqual(plain(rows.map(r => [r.source, r.width, r.uncached])), [["claude", 100, 40], ["kimi", 50, 10]]);
  assert.deepEqual(plain(rows[0].parts.map(p => p.share)), [10, 30, 50, 10]);
});

test("C안 막대: 값이 모두 0이면 폭 0", () => {
  const rows = MH.typeBars({ codex: { input: 0, output: 0, cache_read: 0, cache_write: 0, requests: 0 } });
  assert.equal(rows[0].width, 0);
});

test("배치 고르기: 주소 → 설정 기본값 → a", () => {
  const pick = window.MHApp.pickLayout;
  assert.equal(pick("?layout=c", "b", 0, 0), "c");
  assert.equal(pick("", "b", 0, 0), "b");
  assert.equal(pick("?layout=z", "q", 0, 0), "a");
});

test("자동 순환은 주소에 layout이 없을 때만 a→b→c로 돈다", () => {
  const pick = window.MHApp.pickLayout;
  assert.deepEqual([0, 5, 10, 15].map(t => pick("", "a", 5, t)), ["a", "b", "c", "a"]);
  assert.equal(pick("?layout=b", "a", 5, 10), "b");
});
