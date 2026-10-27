// 화면 그리기 보조. 전역 MH에 둔다. 배치 A·B·C가 함께 쓴다.
(function () {
  const SVG = "http://www.w3.org/2000/svg";
  const COLORS = { claude: "var(--claude)", codex: "var(--codex)", kimi: "var(--kimi)", ghcp: "var(--ghcp)",
                   azsql: "var(--azsql)" };
  const NAMES = { claude: "Claude", codex: "Codex", kimi: "Kimi", ghcp: "GHCP", azsql: "Azure SQL" };

  function fmtTokens(n) {
    if (n == null) return "—";
    if (n < 1000) return String(Math.round(n));
    if (n < 1e6) return (n / 1e3).toFixed(1) + "k";
    if (n < 1e9) return (n / 1e6).toFixed(1) + "M";
    return (n / 1e9).toFixed(2) + "B";
  }

  function fmtUntil(ts, now) {
    if (ts == null) return "—";
    const s = Math.floor(ts - now);
    if (s <= 0) return "—";
    const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
    if (d > 0) return `${d}d ${h}h`;
    if (h > 0) return `${h}h ${m}m`;
    return `${m}m`;
  }

  function fmtAgo(ts, now) {
    if (ts == null) return "";
    const m = Math.max(0, Math.floor((now - ts) / 60));
    if (m < 60) return `${m}분 전`;
    if (m < 48 * 60) return `${Math.floor(m / 60)}시간 전`;
    return `${Math.floor(m / 1440)}일 전`;
  }

  function fmtPct(p) {
    if (p == null) return "—";
    return (p >= 10 || Number.isInteger(p) ? Math.round(p) : p.toFixed(1)) + "%";
  }

  function el(tag, attrs, parent) {
    const node = document.createElementNS(SVG, tag);
    for (const k in attrs) node.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(node);
    return node;
  }

  function niceMax(v) {
    if (v <= 0) return 1000;
    const p = Math.pow(10, Math.floor(Math.log10(v)));
    for (const k of [1, 2, 2.5, 5, 10]) if (v <= k * p) return k * p;
    return 10 * p;
  }

  // series: {name: number[]}, order: 아래에서 위로 쌓는 순서, states: {name: "ok"|"idle"|"down"}
  function stackedArea(svg, series, order, states, opts = {}) {
    const w = svg.clientWidth, h = svg.clientHeight;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.textContent = "";
    const left = 48, bottom = 18, top = 6;
    const pw = w - left, ph = h - bottom - top;
    const n = Math.max(...order.map(k => (series[k] || []).length), 2);
    const sums = Array.from({ length: n }, (_, i) => order.reduce((a, k) => a + ((series[k] || [])[i] || 0), 0));
    const max = niceMax(Math.max(...sums));
    for (const f of [0, 0.5, 1]) {
      const y = top + ph - f * ph;
      el("line", { x1: left, x2: w, y1: y, y2: y, class: "grid" }, svg);
      el("text", { x: left - 8, y: y + 4, "text-anchor": "end" }, svg).textContent = fmtTokens(max * f);
    }
    const x = i => left + (i / (n - 1)) * pw;
    const y = v => top + ph - (v / max) * ph;
    let base = new Array(n).fill(0);
    for (const k of order) {
      const vals = series[k] || [];
      const topLine = base.map((b, i) => b + (vals[i] || 0));
      let d = `M${x(0)},${y(topLine[0])}`;
      for (let i = 1; i < n; i++) d += `L${x(i)},${y(topLine[i])}`;
      for (let i = n - 1; i >= 0; i--) d += `L${x(i)},${y(base[i])}`;
      el("path", { d: d + "Z", fill: COLORS[k], "fill-opacity": states[k] === "down" ? 0.25 : 0.85 }, svg);
      base = topLine;
    }
    const labels = opts.xLabels || [];
    labels.forEach(([i, text]) => {
      el("text", { x: x(i), y: h - 3, "text-anchor": i === 0 ? "start" : i === n - 1 ? "end" : "middle" }, svg)
        .textContent = text;
    });
  }

  function requestStrip(svg, bins, state) {
    const w = svg.clientWidth, h = svg.clientHeight;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.textContent = "";
    const left = 48;
    if (!bins || !bins.values.some(v => v > 0)) {
      el("text", { x: left, y: h / 2 + 4 }, svg).textContent = bins ? "최근 5시간 요청 없음" : "값 없음";
      return;
    }
    const vals = bins.values, n = vals.length;
    const max = Math.max(...vals, 1), bw = (w - left) / n;
    el("text", { x: left - 8, y: 12, "text-anchor": "end" }, svg).textContent = String(max);
    vals.forEach((v, i) => {
      const bh = (v / max) * (h - 4);
      el("rect", { x: left + i * bw + 1, y: h - bh, width: Math.max(bw - 2, 1), height: bh,
                   fill: COLORS.kimi, "fill-opacity": state === "down" ? 0.25 : 0.85, rx: 2 }, svg);
    });
  }

  // 상태 값은 늘 textContent로 넣는다. innerHTML에 넣지 않는다
  function node(tag, className, text, parent) {
    const n = document.createElement(tag);
    if (className) n.className = className;
    if (text != null) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }

  function fmtClock(ts) {
    const d = new Date(ts * 1000);
    return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
  }

  // 상태(sources)에 없는 출처는 설정에서 끈 것이다. 그리지 않는다
  function legend(container, names, sources) {
    container.textContent = "";
    for (const k of names) {
      if (!sources[k]) continue;
      const down = sources[k].state === "down";
      const item = node("span", "item" + (down ? " down" : ""), null, container);
      node("span", `dot c-${k}`, null, item);
      node("span", null, NAMES[k] + (down ? " · 끊김" : ""), item);
    }
  }

  // 허브가 끊긴 계측기를 다시 띄우는 상태(스펙 §11). waiting·off는 덧붙이지 않는다
  const LAUNCH_NOTES = { starting: "다시 띄우는 중", stopped: "다시 띄우기 멈춤", port_busy: "포트 사용 중" };

  function downNote(src, sources) {
    const s = sources[src] || {};
    const launch = LAUNCH_NOTES[(s.launch || {}).state];
    if (launch) return `끊김 · ${launch}`;
    return s.last_success_at ? `끊김 · 마지막 ${fmtClock(s.last_success_at)}` : "끊김";
  }

  // 한도 한 줄의 값 칸: 무제한 → 「무제한」, 리셋 경과 → 「리셋됨」, 그 밖 → 쓴 %
  function limitValue(l) {
    if (l.unlimited) return "무제한";
    if (l.reset_passed) return "리셋됨";
    return fmtPct(l.used_pct);
  }

  // 한도 한 줄의 신선도 문구. A안 목록과 B안 칩이 함께 쓴다
  function limitNote(l, now, sources = {}) {
    const src = l.key.split(":")[0];
    if (l.source_state === "down") return downNote(src, sources);
    if (l.source_state === "idle" && l.observed_at) return `관측 ${fmtAgo(l.observed_at, now)}`;
    return "";
  }

  function limitList(container, limits, now, sources = {}) {
    container.textContent = "";
    for (const l of limits) {
      const src = l.key.split(":")[0];
      const row = node("div", "lim" + (l.source_state === "down" ? " down" : ""), null, container);
      const name = node("span", "name", null, row);
      node("span", `dot c-${src}`, null, name);
      node("span", null, l.label, name);
      const track = node("span", "track", null, row);
      const fill = node("span", `fill c-${src}`, null, track);
      const width = l.reset_passed || l.used_pct == null ? 0 : Math.min(100, Math.max(0, l.used_pct));
      fill.style.width = width + "%";
      fill.style.display = "block";
      node("span", "pct", limitValue(l), row);
      node("span", "until", fmtUntil(l.resets_at, now), row);
      const note = limitNote(l, now, sources);
      if (note) node("span", "note", note, row);
    }
  }

  // 출처 키를 표시 이름으로. 모르는 키는 버린다(innerHTML에 서버 문자열이 들어가지 않게)
  const names = keys => (keys || []).filter(k => NAMES[k]).map(k => NAMES[k]).join(", ");

  // 일부 출처가 빠졌거나 끊기기 전 값이 섞였으면 경고 문구, 아니면 기본 문구
  function partialNote(t, base) {
    const notes = [];
    if ((t.missing || []).length) notes.push(`빠짐: ${names(t.missing)}`);
    if ((t.stale || []).length) notes.push(`끊기기 전 값 포함: ${names(t.stale)}`);
    return notes.length ? [notes.join(" · "), true] : [base, false];
  }

  // 오늘 캐시 포함 합계(입력 + 출력 + 캐시 읽기 + 캐시 쓰기). 큰 숫자는 캐시 제외이고 이 값은 보조 문구에만 쓴다(스펙 §5)
  function todayWithCache(t) {
    return Object.values(t.by_source || {}).reduce((sum, v) =>
      sum + ["input", "output", "cache_read", "cache_write"].reduce((a, k) => a + (v[k] || 0), 0), 0);
  }

  // W 다섯째 숫자 카드: 오늘 캐시 비중 = (캐시 읽기 + 캐시 쓰기) ÷ 캐시 포함 합계(스펙 §5). [제목, 값, 보조 문구, 경고 여부]
  function cacheShareItem(t) {
    const pct = (cache, total) => (cache / total * 100).toFixed(1) + "%";
    let cache = 0, total = 0;
    const parts = [];
    for (const k of ["claude", "codex", "kimi", "ghcp"]) {
      const v = (t.by_source || {})[k];
      if (!v) continue;
      const c = (v.cache_read || 0) + (v.cache_write || 0), all = c + (v.input || 0) + (v.output || 0);
      if (!all) continue;
      cache += c; total += all;
      parts.push(`${NAMES[k]} ${pct(c, all)}`);
    }
    return ["오늘 캐시 비중", total ? pct(cache, total) : "—", ...partialNote(t, parts.join(" · ") || "값 없음")];
  }

  // 숫자 4개: [제목, 값, 보조 문구, 경고 여부]. A안 카드와 B안 칩이 함께 쓴다
  function kpiItems(state) {
    const t = state.today || {};
    const rateDown = state.rate_down || [];
    const claudeMissing = (t.missing || []).includes("claude"), claudeStale = (t.stale || []).includes("claude");
    return [
      ["지금 분당 토큰", fmtTokens(state.rate_now),
       ...(rateDown.length ? [`끊김: ${names(rateDown)}`, true] : ["5분 평균 · 캐시 제외", false])],
      ["오늘 합계", fmtTokens(t.tokens), ...partialNote(t, `캐시 제외 · 포함 ${fmtTokens(todayWithCache(t))}`)],
      ["API 환산", t.cost_usd == null ? "—" : "$" + t.cost_usd.toFixed(2),
       ...(claudeMissing ? ["Claude 값 없음", true] : claudeStale ? ["끊기기 전 값", true] : ["Claude만 · 정가 추정", false])],
      ["오늘 요청 수", (t.requests ?? 0).toLocaleString("en-US"), ...partialNote(t, "도구 4곳 합계")],
    ];
  }

  function kpis(container, state) {
    container.innerHTML = kpiItems(state).map(([title, value, sub, warn]) =>
      `<div class="kpi"><span class="title">${title}</span><span class="value">${value}</span>` +
      `<span class="sub${warn ? " warn" : ""}">${sub}</span></div>`).join("");
  }

  window.MH = { NAMES, COLORS, node, fmtTokens, fmtUntil, fmtAgo, fmtPct, fmtClock, stackedArea, requestStrip,
                legend, limitValue, limitNote, limitList, kpiItems, kpis, cacheShareItem };
})();
