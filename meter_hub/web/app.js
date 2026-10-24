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

  const LAYOUTS = ["a", "b", "c"];

  // 주소의 ?layout= → (순환이 켜져 있으면 순환) → 설정 기본값 → a
  function pickLayout(search, def, rotateSeconds, elapsedSeconds) {
    const m = /[?&]layout=([^&]*)/.exec(search || "");
    if (m) return LAYOUTS.includes(m[1]) ? m[1] : "a";
    if (rotateSeconds > 0) return LAYOUTS[Math.floor(elapsedSeconds / rotateSeconds) % LAYOUTS.length];
    return LAYOUTS.includes(def) ? def : "a";
  }

  window.MHApp = { create, pickLayout };
  if (typeof EventSource === "undefined") return;     // 시험 환경

  const $ = id => document.getElementById(id);
  const started = Date.now() / 1000;
  let current = null, lastState = null;

  function render(state) {
    lastState = state;
    const layout = state.layout || {};
    const pick = pickLayout(location.search, layout.default, layout.rotate_seconds || 0, Date.now() / 1000 - started);
    if (pick !== current) {
      $("app").className = "layout-" + pick;
      $("app").innerHTML = MH.layouts[pick].skeleton;   // 골격은 정적 HTML이다
      current = pick;
    }
    MH.layouts[pick].fill(state);
  }

  // 순환 중이면 상태가 오지 않아도 1초마다 배치를 다시 고른다
  setInterval(() => {
    if (lastState && ((lastState.layout || {}).rotate_seconds || 0) > 0) render(lastState);
  }, 1000);

  create({
    render,
    setOffline: v => { $("offline").hidden = !v; },
    EventSource,
    fetchState: () => fetch("/api/state", { cache: "no-store" }).then(r => r.json()),
    setInterval: (fn, ms) => setInterval(fn, ms),
    clearInterval: id => clearInterval(id),
  }).start();
})();
