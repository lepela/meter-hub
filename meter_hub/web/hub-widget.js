// 허브 위젯. /api/state를 처음 한 번 읽고, 그 뒤로는 /stream(event: state)을 받아 다시 그린다.
// 창 프로그램(widget_host.py)이 있으면 pywebview.api로 창 크기·투명도를 맞추고, 브라우저에서는 페이지 안에서만 흉내 낸다.
'use strict';

const ORDER = ['claude', 'codex', 'agy', 'ghcp', 'azsql'];     // 설정에서 끈 출처는 state.sources에 없다
const NAMES = { claude: 'Claude', codex: 'Codex', agy: 'Antigravity', ghcp: 'GHCP', azsql: 'Azure SQL' };
const STACKED = ['claude', 'codex', 'agy', 'ghcp'];
const WIDTH = 320, MINI_HEIGHT = 38;
const OPACITY_LEVELS = [100, 85, 70, 55, 40];
const HEARTBEAT_TIMEOUT_MS = 45000;

const $ = id => document.getElementById(id);
const hostApi = () => (window.pywebview && window.pywebview.api) || null;
const store = {
  get(k, d) { try { return localStorage.getItem(k) || d; } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* 저장 못 해도 동작한다 */ } },
};
let state = null, lastMessageAt = 0, opacity = 100, lastFull = 'm';

// ── 형식 ───────────────────────────────────────────
const pad = n => String(n).padStart(2, '0');
const nowSec = () => Date.now() / 1000;
const esc = v => String(v ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
function clock(ts) {
  if (!ts) return '—';
  const d = new Date(ts * 1000), hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  return d.toDateString() === new Date().toDateString() ? hm : `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${hm}`;   // 오늘이 아니면 날짜도
}
function left(sec) {
  sec = Math.max(0, Math.round(sec));
  const d = Math.floor(sec / 86400), h = Math.floor(sec % 86400 / 3600), m = Math.floor(sec % 3600 / 60);
  if (d) return `${d}일 ${h}시간`;
  if (h) return `${h}시간 ${m}분`;
  return `${m}분`;
}
function compact(n) {
  if (n == null) return '—';
  const trim = (v, d) => v.toFixed(d).replace(/\.0$/, '');
  if (n >= 1e6) return trim(n / 1e6, n >= 1e7 ? 0 : 1) + 'M';
  if (n >= 1e3) return trim(n / 1e3, n >= 1e4 ? 0 : 1) + 'K';
  return String(Math.round(n));
}
const money = usd => '$' + usd.toFixed(2);      // 추정·기록 구분 표시(≈)는 쓰지 않는다(사용자 요청)
const pctText = v => (Number.isInteger(v) ? String(v) : v.toFixed(1));
const severity = p => (p >= 90 ? 'critical' : p >= 70 ? 'warning' : 'good');

// 「Claude 5시간」 → 「5시간」. 허브의 한도 라벨은 앞에 출처 이름이 붙어 온다
function limitLabel(name, label) {
  for (const prefix of [NAMES[name], name, 'agy', 'Claude', 'Codex', 'GHCP', 'Azure SQL']) {
    if (prefix && label.startsWith(prefix + ' ')) return label.slice(prefix.length + 1);
  }
  return label;
}

// ── 출처 칸 ─────────────────────────────────────────
function limitRow(name, l, first) {
  const unknown = l.unlimited || l.used_pct == null || l.reset_passed;
  const pct = l.unlimited ? '∞' : unknown ? '—' : pctText(l.used_pct) + '%';
  const width = unknown ? 0 : Math.min(100, l.used_pct);
  const sev = unknown ? '' : 'sev-' + severity(l.used_pct);
  const tail = window.HUBW.limitTail(l, nowSec());
  const rst = !tail.at ? '' : tail.warn ? `소진 ${clock(tail.at)}` : left(tail.at - nowSec());
  const tip = l.resets_at && !l.reset_passed ? ' · 리셋 ' + clock(l.resets_at) + (tail.warn ? ` · 지금 속도면 ${clock(tail.at)}에 소진` : '') : '';
  return `<div class="lim${first ? ' first' : ''}" title="${esc(l.label)}${tip}">`
    + `<span class="lab">${esc(limitLabel(name, l.label))}</span>`
    + `<div class="bar"><div class="${sev}" style="width:${width}%"></div></div>`
    + `<span class="pct">${pct}</span><span class="rst${tail.warn ? ' warn' : ''}">${rst}</span></div>`;
}

// 출처 아이콘(LobeHub Icons, MIT). 파일은 web/icon-<출처>.svg
const ICONS = { claude: 1, codex: 1, agy: 1, ghcp: 1 };
const icon = name => (ICONS[name] ? `<img class="ico" src="/static/icon-${name}.svg" alt="">` : '');

// 세션 띠마다 펼쳤는지. 창을 다시 띄워도 이어지게 저장한다
const expanded = JSON.parse(store.get('hub-band-expanded', '{}') || '{}');
const bandToggle = (band, t) => (t ? `<div class="band-toggle" data-band="${band}" data-expand="${t.expand ? 1 : 0}">${esc(t.text)}</div>` : '');
document.addEventListener('click', e => {
  const el = e.target.closest('.band-toggle[data-band]');
  if (!el) return;
  expanded[el.dataset.band] = el.dataset.expand === '1';
  store.set('hub-band-expanded', JSON.stringify(expanded));
  render();
});

function sourceCard(name, s) {
  const src = s.sources[name];
  const limits = s.limits_all.filter(l => l.key.startsWith(name + ':') && l.key !== name + ':');
  const t = (s.today.by_source || {})[name];
  const cost = (s.today.cost_by_source || {})[name];
  const sub = t ? `${t.requests}호출 · ${compact(t.input + t.output)}` : '';
  const costText = cost && cost.usd != null ? money(cost.usd, cost.basis === 'estimated') : '';
  const rows = limits.length ? limits.map((l, i) => limitRow(name, l, i === 0)).join('')
    : '<div class="lim none first">한도 관측 없음</div>';
  return `<div class="src ${esc(src.state)}" data-src="${name}" style="--c:var(--${name})">`
    + `<div class="src-head">${icon(name)}<b>${NAMES[name]}</b><i class="dot ${esc(src.state)}"></i>`
    + `<span class="src-sub">${esc(sub)}</span><span class="cost">${esc(costText)}</span></div>${rows}</div>`;
}

function renderSources(s) {
  const names = ORDER.filter(n => s.sources[n]);
  $('sources').innerHTML = names.map(n => sourceCard(n, s)).join('');
  const costs = Object.values(s.today.cost_by_source || {}).filter(c => c.usd != null);
  const sum = costs.reduce((a, c) => a + c.usd, 0);
  $('total').textContent = costs.length ? '오늘 ' + money(sum) : '';
  $('total').title = ORDER.filter(n => (s.today.cost_by_source || {})[n] && s.today.cost_by_source[n].usd != null)
    .map(n => `${NAMES[n]} ${money(s.today.cost_by_source[n].usd)}`).join('\n');
  const down = names.filter(n => s.sources[n].state === 'down').map(n => NAMES[n]);
  if (Date.now() >= flashUntil) $('status-text').textContent = `갱신 ${clock(s.now)} · ` + (down.length ? `끊김: ${down.join(', ')}` : `${names.length}곳 모두 연결`);
}

// ── 60분 차트 ───────────────────────────────────────
function niceMax(v) {
  if (v <= 0) return 1;
  const e = Math.pow(10, Math.floor(Math.log10(v)));
  return [1, 2, 4, 6, 8, 10].map(m => m * e).find(m => m >= v);
}
function renderChart(s) {
  const svg = $('chart');
  if (!svg.getClientRects().length) return;
  const m = s.minutes, n = 60;
  const total = (m.series[STACKED[0]] || []).length;
  const from = Math.max(0, total - n);
  const cols = Array.from({ length: n }, (_, i) => STACKED.map(k => (m.series[k] || [])[from + i] || 0));
  const sums = cols.map(c => c.reduce((a, b) => a + b, 0));
  const W = svg.clientWidth, H = svg.clientHeight, u = 11;
  const right = u * 3.2, top = 4, plotW = W - right, plotH = H - top - 2;
  const max = niceMax(Math.max(...sums));
  const slot = plotW / n, bw = Math.max(1, Math.min(u, slot * 0.7));
  const y = v => top + plotH - (v / max) * plotH;
  let out = '';
  for (const f of [0.5, 1]) {
    out += `<line x1="0" x2="${plotW}" y1="${y(max * f)}" y2="${y(max * f)}" stroke="var(--grid)"/>`;
    out += `<text x="${W - 2}" y="${y(max * f) + 4}" text-anchor="end">${compact(max * f)}</text>`;
  }
  out += `<line x1="0" x2="${plotW}" y1="${top + plotH}" y2="${top + plotH}" stroke="var(--baseline)"/>`;
  cols.forEach((c, i) => {
    let base = top + plotH;
    c.forEach((v, j) => {
      if (!v) return;
      const h = (v / max) * plotH;
      out += `<rect x="${i * slot + (slot - bw) / 2}" y="${base - h}" width="${bw}" height="${h}" fill="var(--${STACKED[j]})"/>`;
      base -= h;
    });
  });
  svg.innerHTML = out;
  const start = m.start_ts + from * m.bin_seconds;
  $('axis').innerHTML = [0, 15, 30, 45, n - 1].map(i => `<span>${clock(start + i * m.bin_seconds)}</span>`).join('');
  $('chart-total').textContent = `합계 ${compact(sums.reduce((a, b) => a + b, 0))}`;
}

// ── 창 크기 ─────────────────────────────────────────
// ── 크기 배율: 위젯 위에서 Ctrl+마우스 휠(5%씩, 50~200%) ──
let scale = 1;
function applyScale(next, tellHost = true) {
  scale = Math.round(Math.min(2, Math.max(0.5, Math.round(next / 0.05) * 0.05)) * 100) / 100;
  document.documentElement.style.zoom = scale === 1 ? '' : String(scale);
  $('btn-size').title = `차트 보이기·숨기기 · 크기 ${Math.round(scale * 100)}% (Ctrl+마우스 휠)`;
  store.set('hub-widget-scale', String(scale));
  const api = hostApi();
  if (api && tellHost && api.set_scale) api.set_scale(scale);
  fitWindow();
}
window.addEventListener('wheel', e => {
  if (!e.ctrlKey) return;
  e.preventDefault();
  applyScale(scale + (e.deltaY < 0 ? 0.05 : -0.05));
}, { passive: false });

function fitWindow() {
  const api = hostApi(), size = document.body.dataset.size;
  const h = size === 'mini' ? MINI_HEIGHT : $('stage').offsetHeight;
  if (api) api.set_size(size, Math.round(WIDTH * scale), Math.ceil(h * scale));
}

// ── Claude 세션 띠 ──────────────────────────────────
const STATE_TEXT = { working: '작업 중', waiting: '승인·응답 대기', decision: '결정 필요', done: '완료', error: '오류' };
const STATE_ORDER = ['waiting', 'decision', 'error', 'done', 'working'];
const LIVE_BASE_ITEMS = 5;          // 기본으로 보이는 세션 수. 완료 아닌 세션이 더 많으면 모두 보인다
const liveTitle = i => i.title || (i.cwd || '').split(/[\\/]/).filter(Boolean).pop() || String(i.session_id).slice(0, 8);
const liveStatus = i => (STATE_TEXT[i.state] || i.state) + (i.detail ? ' · ' + i.detail : '');

function renderLive(s) {
  const claude = s.sources.claude;
  const live = (claude && claude.live) || { items: [], counts: {} };
  const items = live.items || [], now = nowSec();
  const view = window.HUBW.visibleRows(items, !!expanded.claude, LIVE_BASE_ITEMS);
  const rows = view.rows.map(i =>
    `<div class="live-row${i.seen ? '' : ' unseen'}${i.stale ? ' stale' : ''}" data-state="${esc(i.state)}" data-seen="${esc(i.session_id)}" data-app="${esc(i.app_session_id || '')}" title="${esc(liveTitle(i) + ' — ' + liveStatus(i))}">`
    + `<span class="dot-st"></span><span class="t">${esc(liveTitle(i))}</span>`
    + `<span class="s">${esc(liveStatus(i))}</span><span class="e">${left(now - i.state_ts)}</span></div>`);
  const box = $('live');
  box.innerHTML = rows.length ? `<div class="live-head">${icon('claude')}Claude 세션</div>` + rows.join('') + bandToggle('claude', view.toggle) : '';
  box.hidden = !rows.length;
  const counts = live.counts || {};
  $('live-mini').innerHTML = STATE_ORDER.filter(st => counts[st]).map(st =>
    `<span data-state="${st}" title="${STATE_TEXT[st]}"><i></i>${counts[st]}</span>`).join('');
}

// ── Codex·GHCP 최근 세션 ─────────────────────────────
const RECENT_SOURCES = ['codex', 'ghcp'];
const RECENT_ROWS = 3;              // 출처마다 보이는 줄 수

function recentRow(name, r, now) {
  const { title, sub } = window.HUBW.recentLabel(r);
  return `<div class="recent-row" data-link="${esc(r.link)}" style="--c:var(--${name})" title="${esc(title)}${sub ? ' — ' + esc(sub) : ''}">`
    + `<span class="t">${esc(title)}</span><span class="s">${esc(sub)}</span>`
    + `<span class="e">${r.last_activity_at ? left(now - r.last_activity_at) : ''}</span></div>`;
}

function renderRecent(s) {
  const now = nowSec();
  const parts = RECENT_SOURCES.filter(n => s.sources[n] && (s.sources[n].sessions || []).length).map(n => {
    const view = window.HUBW.visibleRows(s.sources[n].sessions, !!expanded[n], RECENT_ROWS, { keepActive: false });
    return `<div class="recent-head">${icon(n)}${NAMES[n]} 최근</div>`
      + view.rows.map(r => recentRow(n, r, now)).join('') + bandToggle(n, view.toggle);
  });
  $('recent').innerHTML = parts.join('');
  $('recent').hidden = !parts.length;
}

$('recent').addEventListener('click', e => {
  const el = e.target.closest('.recent-row[data-link]');
  const api = hostApi();
  if (el && api && api.open_link) api.open_link(el.dataset.link);
});

function render() {
  if (!state) return;
  renderSources(state);
  renderLive(state);
  renderRecent(state);
  renderChart(state);
  fitWindow();
}

function applySize(size) {
  if (!['mini', 'm', 'l'].includes(size)) size = 'm';
  if (size !== 'mini') lastFull = size;
  document.body.dataset.size = size;
  $('btn-mini').textContent = size === 'mini' ? '+' : '−';
  store.set('hub-widget-size', size);
  store.set('hub-widget-last-full', lastFull);
  render();
  fitWindow();
}
function showOpacity(p) {
  opacity = p;
  $('btn-opacity').title = `투명도 (지금 ${p}%)`;
  if (!hostApi()) document.body.style.opacity = p / 100;
}
window.syncOpacity = showOpacity;

$('btn-size').addEventListener('click', () => {
  const cur = document.body.dataset.size;
  applySize(cur === 'mini' ? lastFull : cur === 'l' ? 'm' : 'l');
});
$('btn-mini').addEventListener('click', () => applySize(document.body.dataset.size === 'mini' ? lastFull : 'mini'));
// 캡처: 조작 버튼을 숨기고 한 번 그린 뒤 창 프로그램이 창 영역을 찍는다. 결과는 상태 줄에 4초 보인다
let flashUntil = 0;
function flash(text) {
  flashUntil = Date.now() + 4000;
  $('status-text').textContent = text;
  setTimeout(render, 4100);
}
$('btn-capture').addEventListener('click', async () => {
  const api = hostApi();
  if (!api || !api.capture) return flash('캡처는 위젯 창에서만 됩니다');
  document.body.classList.add('capturing');
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  let res;
  try { res = await api.capture(); } catch (e) { res = { ok: false, error: String(e) }; }
  document.body.classList.remove('capturing');
  flash(res && res.ok ? `캡처 저장 ${res.name}` + (res.clipboard ? ' · 클립보드에 복사' : '') : `캡처 실패: ${res ? res.error : ''}`);
});
$('btn-opacity').addEventListener('click', () => {
  const next = OPACITY_LEVELS[(OPACITY_LEVELS.indexOf(opacity) + 1) % OPACITY_LEVELS.length];
  showOpacity(next);
  const api = hostApi();
  if (api) api.set_opacity(next);
});
$('btn-close').addEventListener('click', () => {
  const api = hostApi();
  if (api) api.close(); else window.close();
});
// 세션 줄을 누르면 확인함으로 표시하고 Claude 앱의 그 세션을 연다(창 프로그램이 usage-monitor에 알린다)
$('live').addEventListener('click', e => {
  const el = e.target.closest('.live-row[data-seen]');
  const api = hostApi();
  if (!el || !api || !api.open_session) return;
  const claude = state && state.sources.claude;
  api.open_session(el.dataset.seen, el.dataset.app || null, claude ? claude.dashboard : null);
});

// ── 연결 ───────────────────────────────────────────
function onState(s) {
  state = s;
  lastMessageAt = Date.now();
  document.body.classList.remove('offline');
  render();
}
function connect() {
  fetch('/api/state').then(r => r.json()).then(onState).catch(() => {});
  const es = new EventSource('/stream');
  es.addEventListener('state', e => onState(JSON.parse(e.data)));
  es.onerror = () => document.body.classList.add('offline');
}

lastFull = store.get('hub-widget-last-full', 'm');
const q = new URLSearchParams(location.search).get('size');
applySize(q || store.get('hub-widget-size', 'm'));
showOpacity(100);
window.addEventListener('pywebviewready', () => {
  const api = hostApi();
  if (api.get_state) api.get_state().then(st => { showOpacity(st.opacity); applyScale(st.scale || 1, false); if (st.size) applySize(st.size); });
  fitWindow();
});
setInterval(() => {
  if (lastMessageAt && Date.now() - lastMessageAt > HEARTBEAT_TIMEOUT_MS) document.body.classList.add('offline');
  render();
}, 15000);
connect();
