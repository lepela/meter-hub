// 화면 그리기 보조. 전역 MH에 둔다. 배치 A·B·C가 함께 쓴다.
(function () {
  const SVG = "http://www.w3.org/2000/svg";
  const COLORS = { claude: "var(--claude)", codex: "var(--codex)", kimi: "var(--kimi)", azsql: "var(--azsql)" };
  const NAMES = { claude: "Claude", codex: "Codex", kimi: "Kimi", azsql: "Azure SQL" };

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

  function legend(container, names, sources) {
    container.textContent = "";
    for (const k of names) {
      const st = (sources[k] || {}).state || "down";
      const item = document.createElement("span");
      item.className = "item" + (st === "down" ? " down" : "");
      item.innerHTML = `<span class="dot c-${k}"></span>${NAMES[k]}${st === "down" ? " · 끊김" : ""}`;
      container.appendChild(item);
    }
  }

  function limitList(container, limits, now) {
    container.textContent = "";
    for (const l of limits) {
      const src = l.key.split(":")[0];
      const row = document.createElement("div");
      row.className = "lim" + (l.source_state === "down" ? " down" : "");
      const pct = l.reset_passed ? "리셋됨" : fmtPct(l.used_pct);
      const width = l.reset_passed || l.used_pct == null ? 0 : Math.min(100, Math.max(0, l.used_pct));
      row.innerHTML =
        `<span class="name"><span class="dot c-${src}"></span>${l.label}</span>` +
        `<span class="track"><span class="fill c-${src}" style="width:${width}%;display:block"></span></span>` +
        `<span class="pct">${pct}</span><span class="until">${fmtUntil(l.resets_at, now)}</span>`;
      let note = "";
      if (l.source_state === "down") note = "끊김";
      else if (l.source_state === "idle" && l.observed_at) note = `관측 ${fmtAgo(l.observed_at, now)}`;
      if (note) {
        const n = document.createElement("span");
        n.className = "note";
        n.textContent = note;
        row.appendChild(n);
      }
      container.appendChild(row);
    }
  }

  function kpis(container, state) {
    const t = state.today || {};
    const items = [
      ["지금 분당 토큰", fmtTokens(state.rate_now), "5분 평균 · 캐시 제외"],
      ["오늘 합계", fmtTokens(t.tokens), "캐시 제외"],
      ["API 환산", t.cost_usd == null ? "—" : "$" + t.cost_usd.toFixed(2), "Claude만 · 정가 추정"],
      ["오늘 요청 수", (t.requests ?? 0).toLocaleString("en-US"), "Claude · Codex · Kimi"],
    ];
    container.innerHTML = items.map(([title, value, sub]) =>
      `<div class="kpi"><span class="title">${title}</span><span class="value">${value}</span>` +
      `<span class="sub">${sub}</span></div>`).join("");
  }

  window.MH = { fmtTokens, fmtUntil, fmtAgo, fmtPct, stackedArea, requestStrip, legend, limitList, kpis };
})();
