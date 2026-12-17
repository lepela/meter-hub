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

  // 최근 세션 한 줄의 제목·보조 글. 「New session」이나 빈 제목은 구분이 안 되므로 작업 폴더 이름을 제목으로 쓴다
  const CLIENT_TEXT = { app: '앱', cli: 'CLI' };
  const DEFAULT_TITLE = /^\s*new session\s*$/i;
  function recentLabel(r) {
    const client = CLIENT_TEXT[r.client] || '';
    const named = r.title && !DEFAULT_TITLE.test(r.title);
    if (named) return { title: r.title, sub: [r.folder || '', client].filter(Boolean).join(' · ') };
    return { title: r.folder || String(r.id || '').slice(0, 8), sub: client };
  }

  // 한도 줄 끝 칸: 리셋이 지났으면 at=null. 소진 예상이 리셋보다 빠르면 경고와 소진 시각, 아니면 리셋 시각
  function limitTail(l, now) {
    if (l.reset_passed || !l.resets_at) return { warn: false, at: null };
    if (l.exhaust_at && l.exhaust_at < l.resets_at && l.exhaust_at > now) return { warn: true, at: l.exhaust_at };
    return { warn: false, at: l.resets_at };
  }

  window.HUBW = { visibleRows, recentLabel, limitTail };
})();
