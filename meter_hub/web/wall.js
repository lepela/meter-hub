// 배경화면판(/wall). 1920×480 무대를 화면 폭의 scale%로 줄여 pos 자리에 둔다.
(function () {
  const STAGE_W = 1920, STAGE_H = 480;
  const POSITIONS = ["tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br"];
  // 아래 여백 72 = 작업 표시줄(약 48) + 24. 24로는 상자 아래가 작업 표시줄에 가렸다(2026-10-25)
  const DEFAULTS = { scale: 90, pos: "bc", pad: 72 };

  function arg(search, name) {
    const m = new RegExp("[?&]" + name + "=([^&]*)").exec(search || "");
    return m ? decodeURIComponent(m[1]) : null;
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

  // 상자 폭 = 화면 폭 × scale%, 높이 = 폭/4. 높이가 화면을 넘으면 높이에 맞춘다
  function box(viewW, viewH, scale, pos, pad) {
    let w = viewW * scale / 100;
    let h = w * STAGE_H / STAGE_W;
    const maxH = viewH - 2 * pad;
    if (h > maxH) { h = Math.max(0, maxH); w = h * STAGE_W / STAGE_H; }
    const [v, hz] = pos;
    const left = hz === "l" ? pad : hz === "r" ? viewW - pad - w : (viewW - w) / 2;
    const top = v === "t" ? pad : v === "b" ? viewH - pad - h : (viewH - h) / 2;
    return { left, top, k: w / STAGE_W };
  }

  function place() {
    const p = params(location.search);
    const b = box(window.innerWidth, window.innerHeight, p.scale, p.pos, p.pad);
    const stage = document.getElementById("stage");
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

  window.MHWall = { params, box, queryFromProps };
  if (typeof location === "undefined") return;     // 시험 환경
  window.wallpaperPropertyListener = {
    applyUserProperties(props) {
      const next = queryFromProps(location.search, props);
      if (next !== location.search) location.replace(location.pathname + next);
    },
  };
  window.addEventListener("resize", place);
  place();
})();
