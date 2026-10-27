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
