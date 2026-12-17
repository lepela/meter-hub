const test = require("node:test");
const assert = require("node:assert/strict");
const plain = v => JSON.parse(JSON.stringify(v));
const { load, FakeNode } = require("./dom");

const { window } = load(["render.js"]);
const MH = window.MH;
const NOW = 1_792_742_700;

function hhmm(ts) {
  const d = new Date(ts * 1000);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}

test("한도 라벨은 HTML로 해석하지 않는다", () => {
  const box = new FakeNode("div");
  const label = '<img src=x onerror="window.injected=1">';
  MH.limitList(box, [{ key: "azsql:prod", label, used_pct: 10, resets_at: NOW + 60, observed_at: NOW,
                      source_state: "ok", reset_passed: false }], NOW, {});
  assert.ok(!box.allHtml().includes("<img"), "라벨이 innerHTML로 들어갔다");
  assert.ok(box.textContent.includes(label), "라벨이 글자로 보이지 않는다");
});

test("범례는 상태에 있는 출처만 그린다(설정에서 끈 출처는 뺀다)", () => {
  const box = new FakeNode("div");
  MH.legend(box, ["claude", "codex"], { claude: { state: "ok" } });
  assert.equal(box.children.length, 1);
  assert.ok(!box.textContent.includes("Codex"));
});

test("값이 있던 출처가 끊기면 한도 줄에 마지막 갱신 시각을 쓴다", () => {
  const box = new FakeNode("div");
  const last = NOW - 3600;
  MH.limitList(box, [{ key: "agy:5h", label: "agy 5시간", used_pct: 40, resets_at: NOW + 600,
                      observed_at: NOW - 3700, source_state: "down", reset_passed: false }],
               NOW, { agy: { state: "down", last_success_at: last } });
  assert.ok(box.textContent.includes(`끊김 · 마지막 ${hhmm(last)}`), box.textContent);
});

test("숫자 카드는 빠진 출처와 끊기기 전 값이 섞인 출처를 적는다", () => {
  const box = new FakeNode("div");
  MH.kpis(box, { rate_now: 10, rate_down: ["claude"],
                 today: { tokens: 5, requests: 2, cost_usd: 1.5, missing: ["agy"], stale: ["codex"] } });
  const html = box.innerHTML;
  assert.ok(html.includes("끊김: Claude"), "분당 토큰 카드");
  assert.ok(html.includes("빠짐: agy"), "오늘 합계 카드");
  assert.ok(html.includes("끊기기 전 값 포함: Codex"), "오늘 합계 카드");
});

test("API 환산 카드는 출처 합계이고, 비용이 없는 출처를 적는다", () => {
  const box = new FakeNode("div");
  MH.kpis(box, { rate_now: 0, rate_down: [], today: { tokens: 0, requests: 0, cost_usd: 12.5, cost_estimated: true,
    cost_by_source: { claude: { usd: 10 }, codex: { usd: 2.5 } }, cost_missing: ["agy"], missing: [], stale: [] } });
  assert.ok(box.innerHTML.includes("$12.50") && !box.innerHTML.includes("≈"), "≈ 표시는 쓰지 않는다");
  assert.ok(box.innerHTML.includes("비용 없음: agy"));
});

test("분당 토큰이 0이어도 캐시 포함 값을 쓴다", () => {
  const [rate] = MH.kpiItems({ rate_now: 0, rate_now_all: 0, rate_down: [], today: { missing: [], stale: [] } });
  assert.equal(rate[2], "캐시 포함 0");
});

test("API 환산 카드: 문제가 없으면 금액만 쓴다", () => {
  const box = new FakeNode("div");
  MH.kpis(box, { rate_now: 0, rate_down: [], today: { tokens: 0, requests: 0, cost_usd: 3, cost_estimated: false,
    cost_by_source: { claude: { usd: 3 } }, cost_missing: [], missing: [], stale: [] } });
  assert.ok(box.innerHTML.includes("$3.00") && !box.innerHTML.includes("곳 합"));
});

test("모든 출처가 정상이면 경고 문구가 없다", () => {
  const box = new FakeNode("div");
  MH.kpis(box, { rate_now: 1, rate_down: [], today: { tokens: 1, requests: 1, cost_usd: 0.1,
                                                      missing: [], stale: [] } });
  assert.ok(!box.innerHTML.includes("warn"));
});

test("무제한 한도는 % 대신 「무제한」을 쓴다", () => {
  const box = new FakeNode("div");
  MH.limitList(box, [{ key: "ghcp:premium", label: "GHCP 프리미엄", used_pct: null, resets_at: NOW + 86400,
                      observed_at: NOW, source_state: "ok", reset_passed: false, unlimited: true }], NOW, {});
  assert.ok(box.textContent.includes("무제한"), box.textContent);
});

test("범례에 GHCP를 그린다", () => {
  const box = new FakeNode("div");
  MH.legend(box, ["claude", "codex", "ghcp"], { claude: { state: "ok" }, ghcp: { state: "ok" } });
  assert.ok(box.textContent.includes("GHCP"));
  assert.equal(box.children.length, 2);
});

test("한 번도 받지 못하고 끊긴 출처는 「끊김」만 쓴다", () => {
  const box = new FakeNode("div");
  MH.limitList(box, [{ key: "agy:5h", label: "agy · 5h", used_pct: null, resets_at: null,
                      observed_at: null, source_state: "down", reset_passed: false }],
               NOW, { agy: { state: "down", last_success_at: null } });
  assert.ok(box.textContent.includes("끊김"));
  assert.ok(!box.textContent.includes("마지막"));
});

function downRow(launch, state = "down") {
  const box = new FakeNode("div");
  MH.limitList(box, [{ key: "codex:primary", label: "Codex 주간", used_pct: 40, resets_at: NOW + 600,
                      observed_at: NOW - 3700, source_state: state, reset_passed: false }],
               NOW, { codex: { state, last_success_at: NOW - 3600, launch } });
  return box.textContent;
}

test("끊긴 출처를 다시 띄우는 중이면 한도 줄에 그 문구를 쓴다", () => {
  assert.ok(downRow({ state: "starting" }).includes("끊김 · 다시 띄우는 중"));
});

test("다시 띄우기를 멈췄거나 포트를 다른 프로그램이 쓰면 그 문구를 쓴다", () => {
  assert.ok(downRow({ state: "stopped" }).includes("끊김 · 다시 띄우기 멈춤"));
  assert.ok(downRow({ state: "port_busy" }).includes("끊김 · 포트 사용 중"));
});

test("launch가 waiting·off이거나 없으면 마지막 갱신 시각을 쓴다", () => {
  for (const launch of [{ state: "waiting" }, { state: "off" }, undefined]) {
    assert.ok(downRow(launch).includes(`끊김 · 마지막 ${hhmm(NOW - 3600)}`), JSON.stringify(launch));
  }
});

test("연결된 출처에는 다시 띄우기 문구를 붙이지 않는다", () => {
  assert.ok(!downRow({ state: "starting" }, "ok").includes("다시 띄우는"));
});

test("숫자 카드에는 설명 문구가 없고, 짝이 되는 캐시 포함 값만 붙는다", () => {
  const items = MH.kpiItems({ rate_now: 6600, rate_now_all: 120000, rate_down: [],
    today: { by_source: { claude: { input: 1, output: 1, cache_read: 98, cache_write: 0 } }, tokens: 2, requests: 1034,
             cost_usd: 129.57, cost_estimated: true, cost_by_source: { claude: { usd: 129.57 } }, cost_missing: [],
             missing: [], stale: [] } });
  assert.deepEqual(plain(items.map(i => [i[0], i[1], i[2], i[3]])), [
    ["분당 토큰", "6.6k", "캐시 포함 120.0k", false],
    ["오늘 토큰", "2", "캐시 포함 100", false],
    ["API 환산", "$129.57", "", false],
    ["오늘 요청", "1,034", "", false]]);
});

test("오늘 토큰 카드: 큰 숫자는 캐시 제외, 아래에 캐시 포함 합계", () => {
  const by_source = { claude: { input: 1_000_000, output: 800_000, cache_read: 547_400_000, cache_write: 10_000_000 },
                      codex: { input: 2_000_000, output: 900_000, cache_read: 24_100_000, cache_write: 0 } };
  const items = MH.kpiItems({ rate_now: 0, rate_down: [],
    today: { by_source, tokens: 4_700_000, requests: 1, cost_usd: 1, missing: [], stale: [] } });
  const [title, value, sub, warn] = items[1];
  assert.equal(title, "오늘 토큰");
  assert.equal(value, "4.7M");
  assert.equal(sub, "캐시 포함 586.2M");
  assert.equal(warn, false);
});

test("오늘 합계 카드: 빠진 출처가 있으면 경고 문구가 먼저", () => {
  const items = MH.kpiItems({ rate_now: 0, rate_down: [],
    today: { by_source: {}, tokens: 0, requests: 0, cost_usd: null, missing: ["agy"], stale: [] } });
  assert.deepEqual([items[1][2], items[1][3]], ["빠짐: agy", true]);
});

test("오늘 캐시 비중: 도구를 합친 값과 도구별 값(값 있는 도구만, 출처 순서)", () => {
  const by_source = { codex: { input: 3_040_000, output: 370_000, cache_read: 28_500_000, cache_write: 0 },
                      claude: { input: 350_000, output: 1_600_000, cache_read: 629_900_000, cache_write: 10_500_000 },
                      agy: { input: 0, output: 0, cache_read: 0, cache_write: 0 } };
  const [title, value, sub, warn, parts] = MH.cacheShareItem({ by_source, missing: [], stale: [] });
  assert.equal(title, "캐시 비중");
  assert.equal(value, "99.2%");
  assert.equal(sub, "");
  assert.equal(warn, false);
  assert.deepEqual(plain(parts), [{ source: "claude", pct: "99.7%" }, { source: "codex", pct: "89.3%" }]);
});

test("오늘 캐시 비중: 값이 없으면 「—」, 빠진 출처가 있으면 경고가 먼저", () => {
  assert.deepEqual([...MH.cacheShareItem({ by_source: {}, missing: [], stale: [] })].slice(1, 4), ["—", "", false]);
  assert.deepEqual([...MH.cacheShareItem({ by_source: {}, missing: ["ghcp"], stale: [] })].slice(2, 4), ["빠짐: GHCP", true]);
});
