// 허브 상태를 받아 배치에 맞게 그린다. SSE가 끊기면 5초마다 /api/state를 읽는다.
(function () {
  // 연결 로직. 브라우저 객체를 deps로 받아 시험할 수 있게 한다
  function create(deps) {
    let timer = null;
    // 세대 번호. SSE 상태가 오거나 새 폴링을 시작할 때 올린다.
    // 응답이 도착했을 때 세대가 바뀌었으면 늦은 응답이므로 버린다(clearInterval은 진행 중인 요청을 멈추지 않는다)
    let generation = 0;

    function poll() {
      const mine = ++generation;
      deps.fetchState()
        .then(s => { if (mine === generation) { deps.setOffline(false); deps.render(s); } })
        .catch(() => { if (mine === generation) deps.setOffline(true); });
    }

    function onState(state) {
      generation++;
      if (timer) { deps.clearInterval(timer); timer = null; }
      deps.setOffline(false);
      deps.render(state);
    }

    function onError() {
      deps.setOffline(true);
      if (!timer) timer = deps.setInterval(poll, 5000);
    }

    return {
      start() {
        const es = new deps.EventSource("/stream");
        es.addEventListener("state", e => onState(JSON.parse(e.data)));
        es.onerror = onError;
      },
    };
  }

  window.MHApp = { create };
  if (typeof EventSource === "undefined") return;     // 시험 환경

  const $ = id => document.getElementById(id);
  const last = (arr, n) => (arr || []).slice(-n);

  function renderA(state) {
    const now = state.now, src = state.sources || {};
    const stacked = ["claude", "codex"].filter(k => src[k]);
    MH.kpis($("kpis"), state);
    MH.legend($("legend"), stacked, src);
    const series = {}, states = {};
    for (const k of stacked) { series[k] = last(state.minutes.series[k], 60); states[k] = src[k].state; }
    MH.stackedArea($("area"), series, stacked, states, { xLabels: [[0, "-60분"], [30, "-30분"], [59, "지금"]] });
    const kimiState = (src.kimi || {}).state;
    MH.requestStrip($("strip"), state.kimi_requests, kimiState);
    $("kimi-tag").textContent = kimiState === "down" ? "끊김" : "";
    MH.limitList($("limits"), state.limits || [], now, src);
  }

  create({
    render: renderA,                                  // B·C는 M3
    setOffline: v => { $("offline").hidden = !v; },
    EventSource,
    fetchState: () => fetch("/api/state", { cache: "no-store" }).then(r => r.json()),
    setInterval: (fn, ms) => setInterval(fn, ms),
    clearInterval: id => clearInterval(id),
  }).start();
})();
