// 허브 상태를 받아 배치에 맞게 그린다. SSE가 끊기면 5초마다 /api/state를 읽는다.
(function () {
  // 연결 로직. 브라우저 객체를 deps로 받아 시험할 수 있게 한다
  function create(deps) {
    let timer = null;
    // SSE 세대. SSE 상태가 올 때만 올린다. 그 전에 시작한 폴링의 응답은 늦은 것이므로 버린다
    // (clearInterval은 진행 중인 요청을 멈추지 않는다)
    let sseEpoch = 0;
    // 폴링은 한 번에 하나만 둔다. 응답이 늦으면 다음 타이머는 건너뛴다(새 요청이 앞 요청을 무효화하지 않는다)
    let inFlight = false;

    function poll() {
      if (inFlight) return;
      inFlight = true;
      const epoch = sseEpoch;
      deps.fetchState()
        .then(s => { if (epoch === sseEpoch) { deps.setOffline(false); deps.render(s); } })
        .catch(() => { if (epoch === sseEpoch) deps.setOffline(true); })
        .finally(() => { inFlight = false; });
    }

    function onState(state) {
      sseEpoch++;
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
  // extra: 이 화면에서만 고를 수 있는 배치(배경화면 /wall의 w). 순환과 설정 기본값에는 쓰지 않는다
  function pickLayout(search, def, rotateSeconds, elapsedSeconds, extra = []) {
    // 값 없는 ?layout 도 「주소에 layout이 있다」로 본다(순환하지 않고 a)
    const m = /[?&]layout(?:=([^&]*))?(?:&|$)/.exec(search || "");
    if (m) return LAYOUTS.includes(m[1]) || extra.includes(m[1]) ? m[1] : "a";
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
    const extra = location.pathname === "/wall" ? ["w"] : [];
    const pick = pickLayout(location.search, layout.default, layout.rotate_seconds || 0, Date.now() / 1000 - started,
                            extra);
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
