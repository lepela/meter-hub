// Wallpaper Engine 웹 배경화면 껍데기. 화면은 허브가 내주는 /wall 과 같다.
// 허브가 응답할 때까지 5초마다 확인하고, 응답하면 허브의 화면 파일(styles.css, wall.js 등)을 이 페이지에 불러온다.
// Wallpaper Engine 2.9.0.50부터 배경화면 페이지는 다른 주소로 이동하지 못한다(이동 요청이 무시된다).
// 다른 출처의 하위 창(프레임)에 넣은 화면은 잠깐 돌다가 그 렌더러가 사라졌다. 그래서 이 페이지에 직접 불러온다.
// 허브 주소와 인자는 window.MH_PAGE 로 넘긴다(app.js·wall.js가 읽는다).
(function () {
  const FILES = ["wall.js", "render.js", "layouts.js", "app.js"];

  // 여백(pad)은 넘기지 않는다. /wall 의 기본값(작업 표시줄 높이를 더한 값)을 쓴다
  function query(p) {
    return `?scale=${encodeURIComponent(p.scale)}&pos=${encodeURIComponent(p.pos)}` +
      `&layout=${encodeURIComponent(p.layout)}`;
  }

  function trim(base) { return String(base).replace(/\/+$/, ""); }

  function wallUrl(base, p) { return trim(base) + "/wall" + query(p); }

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

  window.MHShell = { wallUrl, query, applyProps, DEFAULTS };
  if (typeof fetch === "undefined") return;          // 시험 환경

  let current = Object.assign({}, DEFAULTS);
  let timer = null;
  let loadedBase = null;                             // 화면 파일을 불러온 허브 주소. 불러오기 전에는 null
  const wait = document.getElementById("wait");
  const two = n => String(n).padStart(2, "0");

  function loadScreen() {
    const base = trim(current.base);
    window.MH_PAGE = { base, search: query(current), wall: true, embedded: true };
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = base + "/static/styles.css";
    document.head.appendChild(link);
    for (const f of FILES) {                         // async=false: 붙인 순서대로 실행한다
      const s = document.createElement("script");
      s.async = false;
      s.src = base + "/static/" + f;
      document.body.appendChild(s);
    }
    loadedBase = base;
    wait.hidden = true;
  }

  function probe() {
    clearTimeout(timer);
    // no-cors: 응답 내용은 읽지 못하지만 서버가 살아 있는지는 알 수 있다
    fetch(trim(current.base) + "/api/state", { mode: "no-cors", cache: "no-store" })
      .then(() => { if (loadedBase === null) loadScreen(); })
      .catch(() => {
        const d = new Date();
        wait.textContent = `meter-hub 대기 중 · ${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())} 확인`;
        timer = setTimeout(probe, 5000);
      });
  }

  window.wallpaperPropertyListener = {
    applyUserProperties(props) {
      current = applyProps(current, props);
      if (loadedBase === null) return probe();
      // 허브 주소가 바뀌면 불러온 파일과 연결이 옛 허브를 가리킨다. 껍데기를 처음부터 다시 연다
      if (trim(current.base) !== loadedBase) return location.reload();
      window.MH_PAGE.search = query(current);
      if (window.MHWall && window.MHWall.place) window.MHWall.place();
      if (window.MHApp && window.MHApp.refresh) window.MHApp.refresh();
    },
  };
  // Wallpaper Engine은 처음에 설정 값을 한 번 넘긴다. 그 전에 기본값으로 불러오지 않게 잠시 기다린다
  timer = setTimeout(probe, 1500);
})();
