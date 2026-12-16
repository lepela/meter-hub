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

test("100%에 좌우 위치를 골라도 가로가 화면 안에 든다(여백 포함)", () => {
  const tl = W.box(1707, 1067, 100, "tl", 72);
  const tr = W.box(1707, 1067, 100, "tr", 72);
  assert.ok(tl.left >= 72 && tl.left + 1920 * tl.k <= 1707 - 72 + 1e-9, JSON.stringify(tl));
  assert.ok(tr.left >= 72 - 1e-9, JSON.stringify(tr));
});

test("잘못된 퍼센트 인코딩은 기본값으로 본다(예외 없음)", () => {
  assert.equal(W.params("?scale=%").scale, 90);
  assert.equal(W.params("?pos=%E0%A4%A").pos, "bc");
});

test("/wall에서 허브 주소가 바뀌면 새 허브의 /wall로 간다", () => {
  assert.equal(W.nextUrl("http://127.0.0.1:4340", "/wall", "?scale=90&pos=bc&layout=a",
                         { huburl: { value: "http://127.0.0.1:4999/" } }),
               "http://127.0.0.1:4999/wall?scale=90&pos=bc&layout=a");
  assert.equal(W.nextUrl("http://127.0.0.1:4340", "/wall", "?scale=90&pos=bc&layout=a",
                         { huburl: { value: "http://127.0.0.1:4999" }, scale: { value: 70 } }),
               "http://127.0.0.1:4999/wall?scale=70&pos=bc&layout=a");
});

test("바뀐 것이 없으면 다시 불러오지 않는다(null)", () => {
  assert.equal(W.nextUrl("http://127.0.0.1:4340", "/wall", "?scale=90&pos=bc&layout=a",
                         { huburl: { value: "http://127.0.0.1:4340/" }, scale: { value: 90 } }), null);
});

test("상자가 화면 높이를 넘으면 높이에 맞춘다", () => {
  const b = W.box(400, 90, 100, "tl", 0);
  assert.deepEqual([b.left, b.top, b.k], [0, 0, 90 * 4 / 1920]);
});

test("W는 화면 전체에 1920×1200을 비율대로 맞추고 가운데 둔다", () => {
  const near = (a, b) => Math.abs(a - b) < 1e-6;
  const laptop = W.fullBox(1707, 1067);
  // 1707/1920(0.88906)이 1067/1200(0.88917)보다 작아 폭에 맞춘다. 위아래로 약 0.1px씩 남는다
  assert.ok(near(laptop.k, 1707 / 1920), String(laptop.k));
  assert.ok(laptop.left === 0 && near(laptop.top, (1067 - 1200 * laptop.k) / 2), JSON.stringify(plain(laptop)));
  const fhd = W.fullBox(1920, 1080);
  assert.ok(near(fhd.k, 0.9) && near(fhd.left, 96) && fhd.top === 0, JSON.stringify(plain(fhd)));
  const portrait = W.fullBox(1080, 1920);
  assert.ok(near(portrait.k, 0.5625) && portrait.left === 0 && near(portrait.top, (1920 - 675) / 2),
            JSON.stringify(plain(portrait)));
});

test("무대 크기: W면 1920×1200, 그 밖은 1920×480", () => {
  assert.deepEqual(plain(W.stageSize("?layout=w&scale=50")), { w: 1920, h: 1200 });
  assert.deepEqual(plain(W.stageSize("?layout=a")), { w: 1920, h: 480 });
  assert.deepEqual(plain(W.stageSize("")), { w: 1920, h: 480 });
});

test("껍데기에 들어가 있으면 MH_PAGE의 인자를 읽는다", () => {
  assert.equal(W.pageSearch({ search: "?layout=w" }, { search: "" }), "?layout=w");
  assert.equal(W.pageSearch(undefined, { search: "?layout=a" }), "?layout=a");
});
