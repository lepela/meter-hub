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
  const [g] = MH.groupLimits([lim("agy:5h", "agy 5시간", 40, "down", { reset_passed: true })]);
  assert.equal(g.value, "리셋됨");
  assert.equal(g.down, true);
});

const NOW = 1_792_742_700;
const hhmm = ts => { const d = new Date(ts * 1000);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0"); };

test("B안 한도 칩: 유휴 출처는 「관측 n분 전」을 쓴다", () => {
  const [g] = MH.groupLimits([lim("claude:5h", "Claude 5시간", 15, "idle", { observed_at: NOW - 3600 })],
                             NOW, { claude: { state: "idle" } });
  assert.equal(g.note, "관측 1시간 전");
});

test("B안 한도 칩: 값이 있던 출처가 끊기면 마지막 갱신 시각을 쓴다", () => {
  const last = NOW - 600;
  const [g] = MH.groupLimits([lim("agy:5h", "agy 5시간", 40, "down", { observed_at: NOW - 700 })],
                             NOW, { agy: { state: "down", last_success_at: last } });
  assert.equal(g.note, `끊김 · 마지막 ${hhmm(last)}`);
});

test("C안 요약 줄은 API 환산이 출처 몇 곳의 합인지 쓴다", () => {
  const [text] = MH.rateSummary({ rate_now: 1, rate_down: [],
                                  today: { tokens: 10, requests: 1, cost_usd: 1.5, cost_estimated: true,
                                           cost_by_source: { claude: { usd: 1 }, codex: { usd: 0.5 } },
                                           cost_missing: [], missing: [], stale: [] } });
  assert.ok(text.includes("≈$1.50 (2곳 합)"), text);
});

test("C안 막대: 가장 큰 출처 기준 비율, 종류별 조각, 끝 숫자는 캐시 제외", () => {
  const rows = MH.typeBars({ claude: { input: 10, output: 30, cache_read: 50, cache_write: 10, requests: 1 },
                             agy: { input: 5, output: 5, cache_read: 40, cache_write: 0, requests: 1 } });
  assert.deepEqual(plain(rows.map(r => [r.source, r.width, r.uncached])), [["claude", 100, 40], ["agy", 50, 10]]);
  assert.deepEqual(plain(rows[0].parts.map(p => p.share)), [10, 30, 50, 10]);
});

test("B안 칩: 무제한 한도는 「무제한」", () => {
  const [g] = MH.groupLimits([lim("ghcp:premium", "GHCP 프리미엄", null, "ok", { unlimited: true })], NOW, {});
  assert.deepEqual([g.title, g.value], ["GHCP 프리미엄", "무제한"]);
});

test("C안 막대 순서: Claude · Codex · agy · GHCP", () => {
  const t = { input: 1, output: 1, cache_read: 0, cache_write: 0, requests: 1 };
  const rows = MH.typeBars({ ghcp: t, agy: t, claude: t });
  assert.deepEqual(plain(rows.map(r => r.source)), ["claude", "agy", "ghcp"]);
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

test("값 없는 ?layout도 순환을 막고 a로 본다. 이름이 비슷한 다른 인자는 무시한다", () => {
  const pick = window.MHApp.pickLayout;
  assert.equal(pick("?layout", "c", 5, 5), "a");
  assert.equal(pick("?x=1&layout=c", "a", 0, 0), "c");
  assert.equal(pick("?layouts=b", "a", 0, 0), "a");
});

test("오늘 막대 끝 숫자: 입출력과 캐시 포함을 두 열로 쓴다", () => {
  const { window: w, document } = load(["render.js", "layouts.js"]);
  w.MH.layouts.w.fill({ now: NOW, started_at: NOW - 600, sources: { claude: { state: "ok" } },
    minutes: { start_ts: NOW - 10800, bin_seconds: 60, series: {} }, rate_now: 0, rate_down: [],
    today: { by_source: { claude: { input: 1_000_000, output: 800_000, cache_read: 547_400_000, cache_write: 10_000_000 } },
             tokens: 1_800_000, requests: 1, cost_usd: 1, missing: [], stale: [] },
    limits: [], limits_all: [] });
  const row = document.getElementById("bars").children[0];
  const nums = row.children.filter(c => /num/.test(c.className)).map(c => c.textContent);
  assert.deepEqual(plain(nums), ["1.8M", "559.2M"]);
});

// ── W 배치(배경화면 전용, 스펙 §10) ──

test("계측기 상태 칸: 문제가 있을 때만 문구를 쓴다", () => {
  const cells = MH.statusCells({ agy: { state: "idle", launch: { state: "waiting" } },
                                 azsql: { state: "ok", launch: { state: "off" } },
                                 codex: { state: "down", launch: { state: "starting" } },
                                 ghcp: { state: "ok" } });
  assert.deepEqual(plain(cells.map(c => [c.source, c.stateText, c.launchText])),
                   [["codex", "끊김", "다시 띄우는 중"], ["agy", "유휴", ""],
                    ["ghcp", "", ""], ["azsql", "", ""]]);
  const more = MH.statusCells({ claude: { state: "down", launch: { state: "stopped" } },
                                codex: { state: "down", launch: { state: "port_busy" } } });
  assert.deepEqual(plain(more.map(c => c.launchText)), ["다시 띄우기 멈춤", "포트 사용 중"]);
});

test("16줄을 넘으면 15줄과 「외 n개」", () => {
  const rows = n => Array.from({ length: n }, (_, i) => i);
  const over = MH.capRows(rows(18));
  assert.equal(over.rows.length, 15);
  assert.equal(over.more, 3);
  const fit = MH.capRows(rows(16));
  assert.equal(fit.rows.length, 16);
  assert.equal(fit.more, 0);
});

function wState(extra = {}) {
  return { now: NOW, started_at: NOW - 600, layout: { default: "a", rotate_seconds: 0 },
           sources: { claude: { state: "ok", launch: { state: "waiting" } }, agy: { state: "idle", launch: { state: "off" } } },
           minutes: { start_ts: NOW - 180 * 60, bin_seconds: 60, series: { claude: Array(180).fill(1) } },
           rate_now: 1, rate_down: [],
           today: { by_source: {}, tokens: 0, requests: 0, cost_usd: null, missing: [], stale: [] },
           limits: [lim("claude:5h", "설정 목록에만", 10)],
           limits_all: [lim("claude:7d", "전체 목록에만", 20)], ...extra };
}

test("W는 limits가 아니라 limits_all로 한도를 그린다", () => {
  const { window: w, document } = load(["render.js", "layouts.js"]);
  w.MH.layouts.w.fill(wState());
  const text = document.getElementById("limits").textContent;
  assert.ok(text.includes("전체 목록에만"), text);
  assert.ok(!text.includes("설정 목록에만"), text);
  assert.ok(!document.getElementById("status").textContent.includes("꺼지면 다시 띄움"));
});

test("W 숫자 카드는 다섯 개이고 다섯째가 오늘 캐시 비중이다(값은 글자로 넣는다)", () => {
  const { window: w, document } = load(["render.js", "layouts.js"]);
  w.MH.layouts.w.fill(wState({ today: { by_source: { claude: { input: 0, output: 10, cache_read: 90, cache_write: 0 } },
                                         tokens: 10, requests: 1, cost_usd: 1, missing: [], stale: [] } }));
  const kpis = document.getElementById("kpis");
  // 앞 네 장은 kpis()가 innerHTML로 만든 공용 카드, 다섯째만 노드로 붙인다(M8W 캐시 비중 리뷰 #2)
  assert.equal((kpis.innerHTML.match(/class="kpi"/g) || []).length, 4);
  assert.ok(kpis.innerHTML.indexOf("오늘 요청") > kpis.innerHTML.indexOf("API 환산"));
  assert.equal(kpis.children.length, 1);
  const card = kpis.children[0];
  assert.equal(card.className, "kpi share");
  assert.deepEqual(card.children.map(c => [c.className, c.textContent]),
                   [["title", "캐시 비중"], ["value", "90.0%"], ["sub shares", "90.0%"]]);
  assert.ok(card.children.every(c => c.innerHTML === ""), "값이 innerHTML로 들어갔다");
});

test("W 한도가 16줄을 넘으면 「외 n개」를 쓴다", () => {
  const { window: w, document } = load(["render.js", "layouts.js"]);
  const many = Array.from({ length: 18 }, (_, i) => lim(`azsql:db${i}`, `DB ${i}`, i));
  w.MH.layouts.w.fill(wState({ limits_all: many }));
  const text = document.getElementById("limits").textContent;
  assert.ok(text.includes("DB 14") && !text.includes("DB 15"), text);
  assert.ok(text.includes("외 3개"), text);
});

test("limits_all이 없는 옛 상태도 W가 그린다(한도 칸은 빈다)", () => {
  const { window: w, document } = load(["render.js", "layouts.js"]);
  const s = wState();
  delete s.limits_all;
  w.MH.layouts.w.fill(s);
  assert.equal(document.getElementById("limits").textContent, "");
});
