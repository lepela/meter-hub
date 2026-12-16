// 배경화면판(/wall). 1920×480 무대를 화면 폭의 scale%로 줄여 pos 자리에 둔다.
// 배치 W는 1920×1200 무대를 화면 전체에 맞춰 가운데 둔다. scale·pos·pad를 읽지 않는다(스펙 §10 W 배치).
(function () {
  const STAGE_W = 1920, STAGE_H = 480, FULL_H = 1200;
  const POSITIONS = ["tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br"];
  // 아래 여백 72 = 작업 표시줄(약 48) + 24. 24로는 상자 아래가 작업 표시줄에 가렸다(2026-10-25)
  const DEFAULTS = { scale: 90, pos: "bc", pad: 72 };

  function arg(search, name) {
    const m = new RegExp("[?&]" + name + "=([^&]*)").exec(search || "");
    if (!m) return null;
    try {
      return decodeURIComponent(m[1]);
    } catch (e) {
      return null;           // 잘못된 퍼센트 인코딩은 인자가 없는 것으로 본다
    }
  }

  function num(value, def, min, max) {
    const n = Number(value);
    if (value === null || value === "" || !Number.isFinite(n)) return def;
    return Math.min(max, Math.max(min, n));
  }

  function params(search) {
    const pos = arg(search, "pos");
    return {
      scale: num(arg(search, "scale"), DEFAULTS.scale, 30, 100),
      pos: POSITIONS.includes(pos) ? pos : DEFAULTS.pos,
      pad: num(arg(search, "pad"), DEFAULTS.pad, 0, 200),
    };
  }

  // 상자 폭 = 화면 폭 × scale%(가로 여백을 뺀 폭을 넘지 않는다), 높이 = 폭/4. 높이가 화면을 넘으면 높이에 맞춘다
  function box(viewW, viewH, scale, pos, pad) {
    let w = Math.min(viewW * scale / 100, Math.max(0, viewW - 2 * pad));
    let h = w * STAGE_H / STAGE_W;
    const maxH = viewH - 2 * pad;
    if (h > maxH) { h = Math.max(0, maxH); w = h * STAGE_W / STAGE_H; }
    const [v, hz] = pos;
    const left = hz === "l" ? pad : hz === "r" ? viewW - pad - w : (viewW - w) / 2;
    const top = v === "t" ? pad : v === "b" ? viewH - pad - h : (viewH - h) / 2;
    return { left, top, k: w / STAGE_W };
  }

  // W 배치: 1920×1200을 비율대로 화면에 맞추고 가운데 둔다. 남는 곳은 바탕이다
  function fullBox(viewW, viewH) {
    const k = Math.min(viewW / STAGE_W, viewH / FULL_H);
    return { left: (viewW - STAGE_W * k) / 2, top: (viewH - FULL_H * k) / 2, k };
  }

  function stageSize(search) {
    return { w: STAGE_W, h: arg(search, "layout") === "w" ? FULL_H : STAGE_H };
  }

  // 껍데기(file://)에 들어가 있으면 껍데기가 넘긴 인자(window.MH_PAGE.search)를 읽는다
  function pageSearch(cfg, loc) {
    return cfg && cfg.search != null ? cfg.search : loc.search;
  }

  function place() {
    const search = pageSearch(window.MH_PAGE, location);
    const size = stageSize(search);
    const p = params(search);
    const b = size.h === FULL_H ? fullBox(window.innerWidth, window.innerHeight)
                                : box(window.innerWidth, window.innerHeight, p.scale, p.pos, p.pad);
    const stage = document.getElementById("stage");
    stage.style.height = size.h + "px";
    stage.style.left = b.left + "px";
    stage.style.top = b.top + "px";
    stage.style.transform = `scale(${b.k})`;
  }

  // 껍데기가 /wall 로 이동한 뒤에는 Wallpaper Engine 설정이 이 페이지로 온다. 주소 인자로 옮긴다
  function queryFromProps(search, props) {
    const p = params(search);
    const layout = arg(search, "layout") || "a";
    const scale = props.scale ? props.scale.value : p.scale;
    const pos = props.position ? props.position.value : p.pos;
    const pad = arg(search, "pad") === null ? "" : `&pad=${p.pad}`;   // 주소에 없으면 기본 여백
    return `?scale=${scale}&pos=${pos}${pad}&layout=${props.layout ? props.layout.value : layout}`;
  }

  // 설정이 바뀌었을 때 갈 주소. 허브 주소(huburl)가 바뀌면 새 허브의 /wall로 간다. 바뀐 것이 없으면 null
  function nextUrl(origin, pathname, search, props) {
    const base = props.huburl && props.huburl.value ? String(props.huburl.value).replace(/\/+$/, "") : origin;
    const query = queryFromProps(search, props);
    if (base === origin && query === search) return null;
    return base + pathname + query;
  }

  window.MHWall = { params, box, fullBox, stageSize, queryFromProps, nextUrl, pageSearch, place };
  if (typeof location === "undefined") return;     // 시험 환경
  // 껍데기에 들어가 있으면 Wallpaper Engine 설정은 껍데기가 받는다
  if (!(window.MH_PAGE && window.MH_PAGE.embedded)) {
    window.wallpaperPropertyListener = {
      applyUserProperties(props) {
        const next = nextUrl(location.origin, location.pathname, location.search, props);
        if (next) location.replace(next);
      },
    };
  }
  window.addEventListener("resize", place);
  place();
})();
