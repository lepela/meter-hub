const test = require("node:test");
const assert = require("node:assert/strict");
const { load } = require("./dom");

const W = load(["wall.js"]).window.MHWall;
const plain = v => JSON.parse(JSON.stringify(v));

test("기본값: 90%, 아래 가운데, 여백 72(작업 표시줄 48 + 24)", () => {
  assert.deepEqual(plain(W.params("")), { scale: 90, pos: "bc", pad: 72 });
});

test("잘못된 인자는 기본값이나 범위 끝으로", () => {
  assert.deepEqual(plain(W.params("?scale=500&pos=zz&pad=-3")), { scale: 100, pos: "bc", pad: 0 });
  assert.equal(W.params("?scale=abc").scale, 90);
  assert.equal(W.params("?scale=10").scale, 30);
});

test("노트북 화면 1707×1067, 90%, 아래 가운데", () => {
  const b = W.box(1707, 1067, 90, "bc", 24);
  assert.ok(Math.abs(b.k - 0.80016) < 1e-4, String(b.k));
  assert.ok(Math.abs(b.left - 85.35) < 0.01, String(b.left));
  assert.ok(Math.abs(b.top - (1067 - 24 - 384.075)) < 0.01, String(b.top));
});

test("오른쪽 위·왼쪽 가운데", () => {
  const tr = W.box(1000, 1000, 50, "tr", 10);
  assert.deepEqual([tr.left, tr.top], [1000 - 10 - 500, 10]);
  const ml = W.box(1000, 1000, 50, "ml", 10);
  assert.deepEqual([ml.left, ml.top], [10, (1000 - 125) / 2]);
});

test("이동한 뒤 바뀐 Wallpaper Engine 설정은 주소 인자로 옮긴다", () => {
  assert.equal(W.queryFromProps("?scale=90&pos=bc&pad=24&layout=a",
                                { scale: { value: 70 }, position: { value: "tr" } }),
               "?scale=70&pos=tr&pad=24&layout=a");
  assert.equal(W.queryFromProps("?scale=90&pos=bc&pad=24&layout=a", { layout: { value: "c" } }),
               "?scale=90&pos=bc&pad=24&layout=c");
});

test("주소에 pad가 없으면 넣지 않는다(기본 여백을 쓴다)", () => {
  assert.equal(W.queryFromProps("?scale=90&pos=bc&layout=a", { scale: { value: 70 } }),
               "?scale=70&pos=bc&layout=a");
});

test("값이 그대로면 같은 주소(다시 불러오지 않는다)", () => {
  assert.equal(W.queryFromProps("?scale=90&pos=bc&pad=24&layout=a", { scale: { value: 90 } }),
               "?scale=90&pos=bc&pad=24&layout=a");
});

test("상자가 화면 높이를 넘으면 높이에 맞춘다", () => {
  const b = W.box(400, 90, 100, "tl", 0);
  assert.deepEqual([b.left, b.top, b.k], [0, 0, 90 * 4 / 1920]);
});
