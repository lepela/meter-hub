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
