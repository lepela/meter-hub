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
// 그래서 /wall은 iframe으로 불러온다.
function boot(fetchImpl) {
  const timers = [];
  const moved = [];
  const env = load(["shell.js"], {
    fetch: fetchImpl,
    setTimeout: (fn, ms) => { timers.push({ fn, ms }); return timers.length; },
    clearTimeout: () => {},
    location: { replace: u => moved.push(u), set href(u) { moved.push(u); } },
  }, SHELL);
  const frame = env.document.getElementById("wall");
  const sets = [];
  let src;
  Object.defineProperty(frame, "src", { get: () => src, set: v => { src = v; sets.push(v); } });
  frame.hidden = true;
  return { env, timers, moved, frame, sets, wait: env.document.getElementById("wait") };
}
const flush = () => new Promise(r => setImmediate(r));

test("허브가 응답하면 /wall을 iframe에 넣고 페이지는 이동하지 않는다", async () => {
  const b = boot(() => Promise.resolve({}));
  b.timers.shift().fn();
  await flush();
  assert.equal(b.frame.src, "http://127.0.0.1:4340/wall?scale=90&pos=bc&layout=w");
  assert.equal(b.frame.hidden, false);
  assert.equal(b.wait.hidden, true);
  assert.deepEqual(b.moved, []);
});

test("설정이 바뀌면 iframe 주소를 바꾸고, 같은 값이면 다시 불러오지 않는다", async () => {
  const b = boot(() => Promise.resolve({}));
  b.timers.shift().fn();
  await flush();
  const L = b.env.window.wallpaperPropertyListener;
  L.applyUserProperties({ layout: { value: "w" } });
  await flush();
  assert.equal(b.sets.length, 1);
  L.applyUserProperties({ layout: { value: "a" } });
  await flush();
  assert.deepEqual(b.sets, ["http://127.0.0.1:4340/wall?scale=90&pos=bc&layout=w",
                            "http://127.0.0.1:4340/wall?scale=90&pos=bc&layout=a"]);
  assert.deepEqual(b.moved, []);
});

test("허브가 응답하지 않으면 iframe을 비워 두고 5초 뒤 다시 확인한다", async () => {
  const b = boot(() => Promise.reject(new TypeError("Failed to fetch")));
  b.timers.shift().fn();
  await flush();
  assert.equal(b.frame.src, undefined);
  assert.equal(b.frame.hidden, true);
  assert.match(b.wait.textContent, /meter-hub 대기 중/);
  assert.equal(b.timers.at(-1).ms, 5000);
});
