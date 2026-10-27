// 배치 A·B·C. 각 배치는 골격(정적 HTML, 데이터 없음)과 채우기(fill)로 이뤄진다.
// 상태 값은 MH.node·render.js 함수로 textContent에 넣는다.
(function () {
  const MH = window.MH;
  const TYPES = ["input", "output", "cache_read", "cache_write"];
  const TYPE_NAMES = { input: "입력", output: "출력", cache_read: "캐시 읽기", cache_write: "캐시 쓰기" };
  const TYPE_ALPHA = { input: 1, output: 0.75, cache_read: 0.55, cache_write: 0.35 };
  const ORDER = ["claude", "codex", "kimi", "ghcp"];
  const $ = id => document.getElementById(id);
  const last = (arr, n) => (arr || []).slice(-n);

  function shortLabel(label, src) {
    const name = MH.NAMES[src];
    return name && label.startsWith(name + " ") ? label.slice(name.length + 1) : label;
  }

  // B안 한도 칩: 같은 출처의 한도를 한 칩에 묶는다. 신선도 문구는 A안 목록과 같은 규칙(MH.limitNote)
  function groupLimits(limits, now, sources = {}) {
    const groups = [], bySource = {};
    for (const l of limits) {
      const src = l.key.split(":")[0];
      let g = bySource[src];
      if (!g) { g = bySource[src] = { source: src, labels: [], values: [], down: false, note: "" }; groups.push(g); }
      g.labels.push(shortLabel(l.label, src));
      g.values.push(MH.limitValue(l));
      if (l.source_state === "down") g.down = true;
      if (!g.note) g.note = MH.limitNote(l, now, sources);
    }
    return groups.map(g => ({ source: g.source, title: `${MH.NAMES[g.source] || g.source} ${g.labels.join(" · ")}`,
                              value: g.values.join(" · "), down: g.down, note: g.note }));
  }

  // C안 큰 숫자 아래 요약 줄: [문구, 경고 여부]. API 환산이 Claude 전용 추정임을 적는다(스펙 §5)
  function rateSummary(state) {
    const items = MH.kpiItems(state);
    const t = state.today || {};
    const cost = t.cost_usd == null ? "—" : "$" + t.cost_usd.toFixed(2);
    const warns = items.slice(0, 3).filter(i => i[3]).map(i => i[2]);
    const text = `오늘 ${MH.fmtTokens(t.tokens)} · API 환산 ${cost} (Claude만 · 정가 추정)` +
                 (warns.length ? ` · ${warns.join(" · ")}` : "");
    return [text, warns.length > 0];
  }

  // C안 막대: 출처마다 네 종류 합(캐시 포함)을 가장 큰 출처 기준 비율로, 막대 안은 종류별 조각
  function typeBars(bySource) {
    const rows = Object.keys(bySource || {})
      .sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b))
      .map(source => {
        const t = bySource[source];
        const total = TYPES.reduce((a, k) => a + (t[k] || 0), 0);
        return { source, total, uncached: (t.input || 0) + (t.output || 0),
                 parts: TYPES.map(k => ({ type: k, share: total ? ((t[k] || 0) / total) * 100 : 0 })) };
      });
    const max = Math.max(0, ...rows.map(r => r.total));
    rows.forEach(r => { r.width = max ? (r.total / max) * 100 : 0; });
    return rows;
  }

  function stackedOf(state) {
    return ["claude", "codex", "ghcp"].filter(k => (state.sources || {})[k]);
  }

  function drawFlow(state, minutes, xLabels) {
    const src = state.sources || {}, stacked = stackedOf(state);
    const series = {}, states = {};
    for (const k of stacked) { series[k] = last(state.minutes.series[k], minutes); states[k] = src[k].state; }
    MH.stackedArea($("area"), series, stacked, states, { xLabels });
    return stacked;
  }

  function drawKimi(state) {
    const kimiState = ((state.sources || {}).kimi || {}).state;
    MH.requestStrip($("strip"), state.kimi_requests, kimiState);
    $("kimi-tag").textContent = kimiState === "down" ? "끊김" : "";
  }

  // 오늘 토큰 도구×종류 막대. C안과 W가 함께 쓴다. 끝 숫자는 캐시 포함 전체와 캐시 제외(스펙 §5)
  function fillBars(state) {
    const t = state.today || {};
    const types = $("types");
    types.textContent = "";
    for (const k of TYPES) {
      const item = MH.node("span", "item", null, types);
      const sw = MH.node("span", "swatch", null, item);
      sw.style.opacity = TYPE_ALPHA[k];
      MH.node("span", null, TYPE_NAMES[k], item);
    }
    const box = $("bars");
    box.textContent = "";
    const down = state.sources || {};
    for (const r of typeBars(t.by_source)) {
      const row = MH.node("div", "bar-row" + ((down[r.source] || {}).state === "down" ? " down" : ""), null, box);
      const name = MH.node("span", "name", null, row);
      MH.node("span", `dot c-${r.source}`, null, name);
      MH.node("span", null, MH.NAMES[r.source] || r.source, name);
      const lane = MH.node("span", "lane", null, row);
      const bar = MH.node("span", "bar", null, lane);
      bar.style.width = r.width + "%";
      for (const p of r.parts) {
        const seg = MH.node("span", `seg c-${r.source}`, null, bar);
        seg.style.width = p.share + "%";
        seg.style.opacity = TYPE_ALPHA[p.type];
      }
      MH.node("span", "num", `${MH.fmtTokens(r.total)} 전체 · ${MH.fmtTokens(r.uncached)} 캐시 제외`, row);
    }
    const foot = $("bars-foot");
    const missing = (t.missing || []).filter(k => MH.NAMES[k]).map(k => MH.NAMES[k]);
    foot.textContent = missing.length ? `빠짐: ${missing.join(", ")}` : "";
  }

  const FLOW = `
    <svg class="area" id="area"></svg>
    <div class="strip-head"><span class="title">Kimi 요청 수 · 10분 · 최근 5시간</span><span class="tag" id="kimi-tag"></span></div>
    <svg class="strip" id="strip"></svg>`;
  const LIMITS = `
    <section class="panel limits">
      <header class="panel-head"><span class="title">한도</span><span class="title">리셋까지</span></header>
      <div id="limits"></div>
    </section>`;

  const a = {
    skeleton: `
      <section class="kpis" id="kpis"></section>
      <section class="panel flow">
        <header class="panel-head"><span class="title">분당 토큰 · 최근 60분 · 캐시 제외</span><span class="legend" id="legend"></span></header>
        ${FLOW}
      </section>
      ${LIMITS}`,
    fill(state) {
      MH.kpis($("kpis"), state);
      MH.legend($("legend"), stackedOf(state), state.sources || {});
      drawFlow(state, 60, [[0, "-60분"], [30, "-30분"], [59, "지금"]]);
      drawKimi(state);
      MH.limitList($("limits"), state.limits || [], state.now, state.sources || {});
    },
  };

  const b = {
    skeleton: `
      <section class="panel flow">
        <header class="panel-head">
          <span class="title">분당 토큰 · 최근 3시간 · 캐시 제외 <span class="since" id="since"></span></span>
          <span class="legend" id="legend"></span>
        </header>
        ${FLOW}
      </section>
      <section class="chips" id="chips"></section>`,
    fill(state) {
      MH.legend($("legend"), stackedOf(state), state.sources || {});
      const n = (state.minutes.series.claude || state.minutes.series.codex || []).length || 180;
      drawFlow(state, n, [[0, "-3시간"], [60, "-2시간"], [120, "-1시간"], [n - 1, "지금"]]);
      drawKimi(state);
      const since = $("since");
      since.textContent = state.started_at > state.minutes.start_ts ? `· 허브 시작 ${MH.fmtClock(state.started_at)} 이후` : "";
      const box = $("chips");
      box.textContent = "";
      for (const [title, value, sub, warn] of MH.kpiItems(state)) {
        const chip = MH.node("div", "chip", null, box);
        MH.node("span", "title", title, chip);
        MH.node("span", "value", value, chip);
        MH.node("span", "sub" + (warn ? " warn" : ""), sub, chip);
      }
      for (const g of groupLimits(state.limits || [], state.now, state.sources || {})) {
        const chip = MH.node("div", "chip limit" + (g.down ? " down" : ""), null, box);
        const head = MH.node("span", "title", null, chip);
        MH.node("span", `dot c-${g.source}`, null, head);
        MH.node("span", null, g.title, head);
        MH.node("span", "value", g.value, chip);
        MH.node("span", "sub" + (g.down ? " warn" : ""), g.note, chip);
      }
    },
  };

  const c = {
    skeleton: `
      <section class="panel rate">
        <span class="title">지금 분당 토큰 · 5분 평균 · 캐시 제외</span>
        <span class="big" id="rate-big"></span>
        <span class="sub" id="rate-sub"></span>
        <svg class="area" id="area"></svg>
      </section>
      <section class="panel bars">
        <header class="panel-head"><span class="title">오늘 토큰 · 도구별 · 종류별 · 캐시 포함</span><span class="types" id="types"></span></header>
        <div id="bars"></div>
        <div class="bars-foot" id="bars-foot"></div>
      </section>
      ${LIMITS}`,
    fill(state) {
      $("rate-big").textContent = MH.kpiItems(state)[0][1];
      const [summary, warn] = rateSummary(state);
      const sub = $("rate-sub");
      sub.textContent = summary;
      sub.className = "sub" + (warn ? " warn" : "");
      drawFlow(state, 60, []);
      fillBars(state);
      MH.limitList($("limits"), state.limits || [], state.now, state.sources || {});
    },
  };

  // ── W 배치(배경화면 전용, 스펙 §10). 1920×1200 무대 ──
  const STATUS_ORDER = ["claude", "codex", "kimi", "ghcp", "azsql"];
  const STATE_TEXT = { ok: "연결됨", idle: "연결됨 · 유휴", down: "끊김" };
  const LAUNCH_TEXT = { waiting: "꺼지면 다시 띄움", off: "허브가 띄우지 않음", starting: "다시 띄우는 중",
                        stopped: "다시 띄우기 멈춤", port_busy: "포트 사용 중" };
  const W_LIMIT_ROWS = 16;

  // 계측기 상태 칸. 상태(sources)에 없는 출처는 설정에서 끈 것이다. 칸을 두지 않는다
  function statusCells(sources) {
    return STATUS_ORDER.filter(k => sources && sources[k]).map(k => {
      const s = sources[k];
      return { source: k, name: MH.NAMES[k] || k, state: s.state, stateText: STATE_TEXT[s.state] || "",
               launchText: LAUNCH_TEXT[(s.launch || {}).state] || LAUNCH_TEXT.off };
    });
  }

  // 패널에 max줄까지. 넘으면 max-1줄과 남은 개수(「외 n개」 줄 자리)
  function capRows(rows, max = W_LIMIT_ROWS) {
    if (rows.length <= max) return { rows, more: 0 };
    return { rows: rows.slice(0, max - 1), more: rows.length - (max - 1) };
  }

  const w = {
    skeleton: `
      <section class="kpis" id="kpis"></section>
      <section class="panel status">
        <header class="panel-head"><span class="title">계측기</span><span class="title" id="clock"></span></header>
        <div id="status"></div>
      </section>
      <section class="panel flow">
        <header class="panel-head">
          <span class="title">분당 토큰 · 최근 3시간 · 캐시 제외 <span class="since" id="since"></span></span>
          <span class="legend" id="legend"></span>
        </header>
        ${FLOW}
      </section>
      <section class="panel limits">
        <header class="panel-head"><span class="title">한도</span><span class="title">리셋까지</span></header>
        <div id="limits"></div>
      </section>
      <section class="panel bars">
        <header class="panel-head"><span class="title">오늘 토큰 · 도구별 · 종류별 · 캐시 포함</span><span class="types" id="types"></span></header>
        <div id="bars"></div>
        <div class="bars-foot" id="bars-foot"></div>
      </section>`,
    fill(state) {
      const src = state.sources || {};
      MH.kpis($("kpis"), state);
      // 다섯째 카드(오늘 캐시 비중)는 W에만 있다. 값은 글자로 넣는다
      const [title, value, sub, warn] = MH.cacheShareItem(state.today || {});
      const card = MH.node("div", "kpi share", null, $("kpis"));
      MH.node("span", "title", title, card);
      MH.node("span", "value", value, card);
      MH.node("span", "sub" + (warn ? " warn" : ""), sub, card);
      $("clock").textContent = MH.fmtClock(state.now);
      const status = $("status");
      status.textContent = "";
      for (const c of statusCells(src)) {
        const cell = MH.node("div", "st", null, status);
        const name = MH.node("span", "name", null, cell);
        MH.node("span", `dot c-${c.source}`, null, name);
        MH.node("span", null, c.name, name);
        MH.node("span", "state " + (c.state === "ok" ? "ok" : c.state === "down" ? "warn" : ""), c.stateText, cell);
        MH.node("span", "launch", c.launchText, cell);
      }
      MH.legend($("legend"), stackedOf(state), src);
      const n = (state.minutes.series.claude || state.minutes.series.codex || []).length || 180;
      drawFlow(state, n, [[0, "-3시간"], [60, "-2시간"], [120, "-1시간"], [n - 1, "지금"]]);
      drawKimi(state);
      $("since").textContent = state.started_at > state.minutes.start_ts ? `· 허브 시작 ${MH.fmtClock(state.started_at)} 이후` : "";
      fillBars(state);
      const capped = capRows(state.limits_all || []);
      const box = $("limits");
      MH.limitList(box, capped.rows, state.now, src);
      if (capped.more) MH.node("div", "lim-more", `외 ${capped.more}개`, box);
    },
  };

  MH.groupLimits = groupLimits;
  MH.rateSummary = rateSummary;
  MH.typeBars = typeBars;
  MH.statusCells = statusCells;
  MH.capRows = capRows;
  MH.layouts = { a, b, c, w };
})();
