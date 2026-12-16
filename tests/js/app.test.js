const test = require("node:test");
const assert = require("node:assert/strict");
const { load } = require("./dom");

const { window } = load(["render.js", "app.js"]);

// 응답 시점을 시험이 정하는 fetchState
function deferred() {
  let resolve, reject;
  const promise = new Promise((a, b) => { resolve = a; reject = b; });
  return { promise, resolve, reject };
}

function harness() {
  const rendered = [], offline = [], intervals = [], pending = [];
  let es = null;
  class FakeEventSource {
    constructor(url) { this.url = url; this.listeners = {}; es = this; }
    addEventListener(name, fn) { this.listeners[name] = fn; }
  }
  const app = window.MHApp.create({
    render: s => rendered.push(s.now),
    setOffline: v => offline.push(v),
    EventSource: FakeEventSource,
    fetchState: () => { const d = deferred(); pending.push(d); return d.promise; },
    setInterval: fn => { intervals.push(fn); return intervals.length; },
    clearInterval: () => {},
  });
  app.start();
  return { app, rendered, offline, intervals, pending, es: () => es };
}

const tick = () => new Promise(r => setImmediate(r));

test("SSE가 복구된 뒤 늦게 끝난 폴링 응답은 그리지 않는다", async () => {
  const h = harness();
  h.es().onerror();
  h.intervals[0]();                                   // 폴링 시작, 응답 대기
  h.es().listeners.state({ data: JSON.stringify({ now: 200 }) });
  h.pending[0].resolve({ now: 100 });
  await tick();
  assert.deepEqual(h.rendered, [200]);
});

test("SSE가 복구된 뒤 늦게 실패한 폴링은 끊김 표시를 다시 띄우지 않는다", async () => {
  const h = harness();
  h.es().onerror();
  h.intervals[0]();
  h.es().listeners.state({ data: JSON.stringify({ now: 200 }) });
  h.pending[0].reject(new Error("down"));
  await tick();
  assert.equal(h.offline.at(-1), false);
});

test("응답이 5초보다 늦어도 폴링 응답을 그린다(진행 중이면 새 폴링을 시작하지 않는다)", async () => {
  const h = harness();
  h.es().onerror();
  h.intervals[0]();                                   // 첫 폴링
  h.intervals[0]();                                   // 5초 뒤 타이머. 첫 응답이 아직 없다
  assert.equal(h.pending.length, 1);
  h.pending[0].resolve({ now: 150 });
  await tick();
  assert.deepEqual(h.rendered, [150]);
  h.intervals[0]();                                   // 응답 뒤에는 다시 폴링한다
  assert.equal(h.pending.length, 2);
});

test("SSE가 끊긴 동안의 폴링 응답은 그린다", async () => {
  const h = harness();
  h.es().onerror();
  h.intervals[0]();
  h.pending[0].resolve({ now: 150 });
  await tick();
  assert.deepEqual(h.rendered, [150]);
  assert.equal(h.offline.at(-1), false);
});

test("바 모니터 화면에서는 layout=w를 A로 보고, /wall에서만 W를 고른다", () => {
  const pick = window.MHApp.pickLayout;
  assert.equal(pick("?layout=w", "a", 0, 0), "a");
  assert.equal(pick("?layout=w", "a", 0, 0, ["w"]), "w");
  for (const elapsed of [0, 10, 20, 35]) assert.notEqual(pick("", "a", 10, elapsed, ["w"]), "w");
  assert.equal(pick("", "w", 0, 0), "a");
});

test("껍데기가 넘긴 MH_PAGE가 없으면 이 페이지의 주소를 쓴다", () => {
  const P = window.MHApp.pageInfo;
  assert.deepEqual(JSON.parse(JSON.stringify(P(undefined, { pathname: "/wall", search: "?layout=w" }))),
                   { base: "", search: "?layout=w", wall: true });
  assert.deepEqual(JSON.parse(JSON.stringify(P(undefined, { pathname: "/", search: "" }))),
                   { base: "", search: "", wall: false });
});

test("껍데기가 넘긴 MH_PAGE가 있으면 그 허브 주소와 인자를 쓴다", () => {
  const P = window.MHApp.pageInfo;
  assert.deepEqual(JSON.parse(JSON.stringify(P({ base: "http://127.0.0.1:4340/", search: "?layout=w", wall: true },
                                               { pathname: "/C:/x/index.html", search: "" }))),
                   { base: "http://127.0.0.1:4340", search: "?layout=w", wall: true });
});

test("SSE 주소는 streamUrl을 따른다(없으면 /stream)", () => {
  let url = null;
  class ES { constructor(u) { url = u; } addEventListener() {} }
  const deps = { render() {}, setOffline() {}, EventSource: ES, fetchState: () => Promise.resolve({}),
                 setInterval() {}, clearInterval() {} };
  window.MHApp.create(deps).start();
  assert.equal(url, "/stream");
  window.MHApp.create({ ...deps, streamUrl: "http://127.0.0.1:4340/stream" }).start();
  assert.equal(url, "http://127.0.0.1:4340/stream");
});
