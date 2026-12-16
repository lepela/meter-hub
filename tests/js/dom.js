// render.js·app.js를 브라우저 없이 돌리는 최소 DOM 스텁.
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

class FakeNode {
  constructor(tag) {
    this.tagName = tag;
    this.children = [];
    this.attributes = {};
    this.className = "";
    this.style = {};
    this.hidden = false;
    this._text = "";
    this._html = null;
  }
  appendChild(child) { this.children.push(child); return child; }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  set textContent(v) { this._text = String(v); this.children = []; this._html = null; }
  get textContent() { return this._text + this.children.map(c => c.textContent).join(""); }
  set innerHTML(v) { this._html = String(v); this.children = []; this._text = ""; }
  get innerHTML() { return this._html ?? ""; }
  get clientWidth() { return 1000; }
  get clientHeight() { return 300; }
  // 이 노드와 모든 자식의 innerHTML을 모은다(주입 검사용)
  allHtml() { return [this.innerHTML, ...this.children.map(c => c.allHtml())].join(""); }
}

function makeDocument() {
  const els = {};
  return {
    head: new FakeNode("head"),
    body: new FakeNode("body"),
    createElement: tag => new FakeNode(tag),
    createElementNS: (_ns, tag) => new FakeNode(tag),
    getElementById: id => els[id] || (els[id] = new FakeNode("div")),
  };
}

const WEB = path.join(__dirname, "..", "..", "meter_hub", "web");

// baseDir: 읽을 폴더. 기본은 meter_hub/web, 배경화면 껍데기는 SHELL을 넘긴다
function load(files, extra = {}, baseDir = WEB) {
  const document = makeDocument();
  const window = {};
  const ctx = vm.createContext({ window, document, console, ...extra });
  for (const f of files) vm.runInContext(fs.readFileSync(path.join(baseDir, f), "utf8"), ctx, { filename: f });
  return { window, document, FakeNode };
}

const SHELL = path.join(__dirname, "..", "..", "wallpaper", "meter-hub");

module.exports = { load, FakeNode, SHELL };
