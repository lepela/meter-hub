// Wallpaper Engine 웹 배경화면 껍데기. 화면은 허브가 내주는 /wall 이다.
// 허브가 응답할 때까지 5초마다 확인하고, 응답하면 /wall 을 전체 화면 iframe 에 불러온다.
// Wallpaper Engine 2.9.0.50부터 배경화면 페이지는 다른 주소로 이동하지 못한다(이동 요청이 무시된다).
// 예전에는 iframe 대신 이동을 썼다. usage-monitor 에서 iframe 때문에 렌더러가 죽은 적이 있어서다.
(function () {
  // 여백(pad)은 넘기지 않는다. /wall 의 기본값(작업 표시줄 높이를 더한 값)을 쓴다
  function wallUrl(base, p) {
    return base.replace(/\/+$/, "") +
      `/wall?scale=${encodeURIComponent(p.scale)}&pos=${encodeURIComponent(p.pos)}` +
      `&layout=${encodeURIComponent(p.layout)}`;
  }

  // Wallpaper Engine 설정 값은 { 이름: { value } } 꼴로 온다. 바뀐 항목만 온다
  function applyProps(current, props) {
    const next = Object.assign({}, current);
    if (props.scale) next.scale = props.scale.value;
    if (props.position) next.pos = props.position.value;
    if (props.layout) next.layout = props.layout.value;
    if (props.huburl) next.base = props.huburl.value;
    return next;
  }

  // 배치 기본값은 W(배경화면 전체). 크기·위치는 A·B·C에서만 쓴다
  const DEFAULTS = { scale: 90, pos: "bc", layout: "w", base: "http://127.0.0.1:4340" };

  window.MHShell = { wallUrl, applyProps, DEFAULTS };
  if (typeof fetch === "undefined") return;          // 시험 환경

  let current = Object.assign({}, DEFAULTS);
  let timer = null;
  const wait = document.getElementById("wait");
  const frame = document.getElementById("wall");
  const two = n => String(n).padStart(2, "0");

  function probe() {
    clearTimeout(timer);
    // no-cors: 응답 내용은 읽지 못하지만 서버가 살아 있는지는 알 수 있다
    fetch(current.base.replace(/\/+$/, "") + "/api/state", { mode: "no-cors", cache: "no-store" })
      .then(() => {
        const url = wallUrl(current.base, current);
        if (frame.src !== url) frame.src = url;      // 같은 주소를 다시 넣으면 화면을 처음부터 다시 불러온다
        frame.hidden = false;
        wait.hidden = true;
      })
      .catch(() => {
        const d = new Date();
        wait.textContent = `meter-hub 대기 중 · ${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())} 확인`;
        timer = setTimeout(probe, 5000);
      });
  }

  window.wallpaperPropertyListener = {
    applyUserProperties(props) { current = applyProps(current, props); probe(); },
  };
  // Wallpaper Engine은 처음에 설정 값을 한 번 넘긴다. 그 전에 기본값으로 불러오지 않게 잠시 기다린다
  timer = setTimeout(probe, 1500);
})();
