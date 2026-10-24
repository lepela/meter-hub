// 허브 상태를 받아 배치에 맞게 그린다. SSE가 끊기면 5초마다 /api/state를 읽는다.
(function () {
  const $ = id => document.getElementById(id);
  let pollTimer = null;

  function last(arr, n) { return (arr || []).slice(-n); }

  function renderA(state) {
    const now = state.now, src = state.sources || {};
    MH.kpis($("kpis"), state);
    MH.legend($("legend"), ["claude", "codex"], src);
    const series = {};
    for (const k of ["claude", "codex"]) series[k] = last(state.minutes.series[k], 60);
    const states = { claude: (src.claude || {}).state, codex: (src.codex || {}).state };
    MH.stackedArea($("area"), series, ["claude", "codex"], states,
                   { xLabels: [[0, "-60분"], [30, "-30분"], [59, "지금"]] });
    const kimiState = (src.kimi || {}).state;
    MH.requestStrip($("strip"), state.kimi_requests, kimiState);
    $("kimi-tag").textContent = kimiState === "down" ? "끊김" : "";
    MH.limitList($("limits"), state.limits || [], now, src);
  }

  function render(state) {
    $("offline").hidden = true;
    renderA(state);       // B·C는 M3
  }

  function poll() {
    fetch("/api/state", { cache: "no-store" }).then(r => r.json()).then(render)
      .catch(() => { $("offline").hidden = false; });
  }

  function connect() {
    const es = new EventSource("/stream");
    es.addEventListener("state", e => {
      if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
      render(JSON.parse(e.data));
    });
    es.onerror = () => {
      $("offline").hidden = false;
      if (!pollTimer) pollTimer = setInterval(poll, 5000);
    };
  }

  connect();
})();
