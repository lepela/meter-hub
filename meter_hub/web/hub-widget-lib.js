// 허브 위젯의 순수 규칙. DOM에 손대지 않아 node 시험으로 확인한다(tests/js/hub-widget-lib.test.js).
'use strict';
(function () {
  // 세션 띠에 보일 줄과 더보기·접기 버튼.
  // keepActive(기본 참): 접혀 있어도 완료가 아닌 세션은 모두 보인다(목록은 완료가 맨 아래로 정렬돼 온다).
  // 돌려주는 값: { rows, toggle }. toggle은 { text, expand } 또는 null(버튼 없음)
  function visibleRows(items, expanded, base, opts = {}) {
    const all = items || [];
    const keepActive = opts.keepActive !== false;
    const limit = keepActive ? Math.max(base, all.filter(i => i.state !== 'done').length) : base;
    if (all.length <= limit) return { rows: all, toggle: null };
    if (expanded) return { rows: all, toggle: { text: '접기', expand: false } };
    return { rows: all.slice(0, limit), toggle: { text: `외 ${all.length - limit}개 · 더보기`, expand: true } };
  }

  window.HUBW = { visibleRows };
})();
