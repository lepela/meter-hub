const test = require("node:test");
const assert = require("node:assert/strict");
const { load, SHELL } = require("./dom");

const S = load(["shell.js"], {}, SHELL).window.MHShell;

test("wallUrl은 기본값으로 /wall 주소를 만든다", () => {
  assert.equal(S.wallUrl("http://127.0.0.1:4340/", { scale: 90, pos: "bc", layout: "a" }),
               "http://127.0.0.1:4340/wall?scale=90&pos=bc&layout=a");
});

test("wallUrl은 설정값을 그대로 옮긴다", () => {
  assert.equal(S.wallUrl("http://127.0.0.1:4340", { scale: 55, pos: "br", layout: "c" }),
               "http://127.0.0.1:4340/wall?scale=55&pos=br&layout=c");
});

test("Wallpaper Engine 설정 값은 .value로 온다", () => {
  const props = S.applyProps({ scale: 90, pos: "bc", layout: "a", base: "http://127.0.0.1:4340" },
                             { scale: { value: 70 }, position: { value: "tr" }, layout: { value: "b" },
                               huburl: { value: "http://127.0.0.1:4999/" } });
  assert.deepEqual(JSON.parse(JSON.stringify(props)),
                   { scale: 70, pos: "tr", layout: "b", base: "http://127.0.0.1:4999/" });
});

test("껍데기 기본 배치는 W(배경화면 전체)", () => {
  assert.equal(S.DEFAULTS.layout, "w");
  assert.equal(S.wallUrl(S.DEFAULTS.base, S.DEFAULTS), "http://127.0.0.1:4340/wall?scale=90&pos=bc&layout=w");
});

// 껍데기 실행 시험: fetch·타이머·location을 가짜로 넣고 허브 확인 뒤 동작을 본다.
// Wallpaper Engine 2.9.0.50부터 배경화면 페이지는 다른 주소로 이동하지 못한다(net::ERR_ABORTED).
// iframe에 넣은 /wall은 잠깐 돌다가 렌더러가 사라졌다. 그래서 허브의 화면 파일을 이 페이지에 직접 불러온다.
function boot(fetchImpl) {
  const timers = [];
  const moved = [];
  let reloads = 0;
  const extra = {
    fetch: fetchImpl,
    setTimeout: (fn, ms) => { timers.push({ fn, ms }); return timers.length; },
    clearTimeout: () => {},
    location: { replace: u => moved.push(u), set href(u) { moved.push(u); }, reload: () => { reloads++; } },
  };
  const env = load(["shell.js"], extra, SHELL);
  return { env, timers, moved, reloads: () => reloads, doc: env.document, win: env.window,
           wait: env.document.getElementById("wait") };
}
const flush = () => new Promise(r => setImmediate(r));
const srcs = doc => doc.body.children.filter(n => n.tagName === "script").map(n => n.src);

test("허브가 응답하면 허브의 화면 파일을 이 페이지에 순서대로 불러오고 이동하지 않는다", async () => {
  const b = boot(() => Promise.resolve({}));
  b.timers.shift().fn();
  await flush();
  const B = "http://127.0.0.1:4340/static/";
  assert.deepEqual(srcs(b.doc), [B + "wall.js", B + "render.js", B + "layouts.js", B + "app.js"]);
  assert.ok(b.doc.body.children.filter(n => n.tagName === "script").every(n => n.async === false));
  assert.deepEqual(b.doc.head.children.map(n => [n.tagName, n.rel, n.href]),
                   [["link", "stylesheet", B + "styles.css"]]);
  assert.deepEqual(JSON.parse(JSON.stringify(b.win.MH_PAGE)),
                   { base: "http://127.0.0.1:4340", search: "?scale=90&pos=bc&layout=w", wall: true, embedded: true });
  assert.equal(b.wait.hidden, true);
  assert.deepEqual(b.moved, []);
  assert.ok(!b.doc.body.children.some(n => n.tagName === "iframe"));
});

test("불러온 뒤 설정이 바뀌면 인자만 바꿔 다시 그리고 파일은 다시 불러오지 않는다", async () => {
  const b = boot(() => Promise.resolve({}));
  b.timers.shift().fn();
  await flush();
  const calls = [];
  b.win.MHWall = { place: () => calls.push("place") };
  b.win.MHApp = { refresh: () => calls.push("refresh") };
  b.win.wallpaperPropertyListener.applyUserProperties({ layout: { value: "a" }, scale: { value: 70 } });
  await flush();
  assert.equal(b.win.MH_PAGE.search, "?scale=70&pos=bc&layout=a");
  assert.deepEqual(calls, ["place", "refresh"]);
  assert.equal(srcs(b.doc).length, 4);
  assert.equal(b.reloads(), 0);
});

test("불러온 뒤 허브 주소가 바뀌면 껍데기를 처음부터 다시 연다", async () => {
  const b = boot(() => Promise.resolve({}));
  b.timers.shift().fn();
  await flush();
  b.win.wallpaperPropertyListener.applyUserProperties({ huburl: { value: "http://127.0.0.1:4999" } });
  await flush();
  assert.equal(b.reloads(), 1);
  assert.equal(srcs(b.doc).length, 4);
});

test("허브가 응답하지 않으면 아무것도 불러오지 않고 5초 뒤 다시 확인한다", async () => {
  const b = boot(() => Promise.reject(new TypeError("Failed to fetch")));
  b.timers.shift().fn();
  await flush();
  assert.deepEqual(srcs(b.doc), []);
  assert.equal(b.win.MH_PAGE, undefined);
  assert.match(b.wait.textContent, /meter-hub 대기 중/);
  assert.equal(b.timers.at(-1).ms, 5000);
});
