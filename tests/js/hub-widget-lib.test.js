const test = require("node:test");
const assert = require("node:assert/strict");
const plain = v => JSON.parse(JSON.stringify(v));
const { load } = require("./dom");

const { window } = load(["hub-widget-lib.js"]);
const HW = window.HUBW;
const items = states => states.map((state, i) => ({ session_id: "s" + i, state }));

test("접힌 상태: 기본 5줄, 넘치면 「외 N개 · 더보기」", () => {
  const v = HW.visibleRows(items(["working", "done", "done", "done", "done", "done", "done"]), false, 5);
  assert.equal(v.rows.length, 5);
  assert.deepEqual(plain(v.toggle), { text: "외 2개 · 더보기", expand: true });
});

test("접힌 상태: 완료 아닌 세션이 기본보다 많으면 그것들은 모두 보인다", () => {
  const v = HW.visibleRows(items(["working", "waiting", "working", "decision", "working", "working", "done"]), false, 5);
  assert.equal(v.rows.length, 6);
  assert.deepEqual(plain(v.toggle), { text: "외 1개 · 더보기", expand: true });
});

test("펼친 상태: 모두 보이고 「접기」", () => {
  const v = HW.visibleRows(items(["working", "done", "done", "done", "done", "done", "done"]), true, 5);
  assert.equal(v.rows.length, 7);
  assert.deepEqual(plain(v.toggle), { text: "접기", expand: false });
});

test("기본 줄 수 안이면 버튼이 없다", () => {
  assert.equal(HW.visibleRows(items(["working", "done"]), false, 5).toggle, null);
  assert.equal(HW.visibleRows(items(["working", "done"]), true, 5).toggle, null);
});

test("최근 세션 띠(완료 개념 없음)는 기본 3줄", () => {
  const recent = [1, 2, 3, 4, 5].map(i => ({ id: "r" + i }));
  const v = HW.visibleRows(recent, false, 3, { keepActive: false });
  assert.equal(v.rows.length, 3);
  assert.deepEqual(plain(v.toggle), { text: "외 2개 · 더보기", expand: true });
});

test("최근 세션 제목: 「New session」·빈 제목이면 작업 폴더 이름을 제목으로", () => {
  assert.deepEqual(plain(HW.recentLabel({ title: "New session", folder: "usage_monitor_ghcp", client: "app", id: "x" })),
                   { title: "usage_monitor_ghcp", sub: "앱" });
  assert.deepEqual(plain(HW.recentLabel({ title: null, folder: "canvas", client: "cli", id: "x" })), { title: "canvas", sub: "CLI" });
  assert.deepEqual(plain(HW.recentLabel({ title: "덤프 조사", folder: "cert", client: null, id: "x" })), { title: "덤프 조사", sub: "cert" });
  assert.deepEqual(plain(HW.recentLabel({ title: null, folder: null, client: null, id: "0123456789" })), { title: "01234567", sub: "" });
});

test("한도 끝 칸: 소진 예상이 리셋보다 빠르면 경고", () => {
  const now = 1000;
  assert.deepEqual(plain(HW.limitTail({ resets_at: 5000, exhaust_at: 3000, reset_passed: false }, now)), { warn: true, at: 3000 });
  assert.deepEqual(plain(HW.limitTail({ resets_at: 5000, exhaust_at: 6000, reset_passed: false }, now)), { warn: false, at: 5000 });
  assert.deepEqual(plain(HW.limitTail({ resets_at: 5000, exhaust_at: null, reset_passed: false }, now)), { warn: false, at: 5000 });
  assert.deepEqual(plain(HW.limitTail({ resets_at: 500, exhaust_at: 400, reset_passed: true }, now)), { warn: false, at: null });
});
