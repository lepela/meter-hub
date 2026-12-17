// 허브 위젯. /api/state를 처음 한 번 읽고, 그 뒤로는 /stream(event: state)을 받아 다시 그린다.
// 창 프로그램(widget_host.py)이 있으면 pywebview.api로 창 크기·투명도를 맞추고, 브라우저에서는 페이지 안에서만 흉내 낸다.
'use strict';

const ORDER = ['claude', 'codex', 'agy', 'ghcp', 'azsql'];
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
  const d = new Date(ts * 1000);
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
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
const money = (usd, estimated) => (estimated ? '≈' : '') + '$' + usd.toFixed(2);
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
  const rst = l.resets_at && !l.reset_passed ? left(l.resets_at - nowSec()) : '';
  return `<div class="lim${first ? ' first' : ''}" title="${esc(l.label)}${rst ? ' · 리셋 ' + clock(l.resets_at) : ''}">`
    + `<span class="lab">${esc(limitLabel(name, l.label))}</span>`
    + `<div class="bar"><div class="${sev}" style="width:${width}%"></div></div>`
    + `<span class="pct">${pct}</span><span class="rst">${rst}</span></div>`;
}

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
    + `<div class="src-head"><i class="dot ${esc(src.state)}"></i><b>${NAMES[name]}</b>`
    + `<span class="src-sub">${esc(sub)}</span><span class="cost">${esc(costText)}</span></div>${rows}</div>`;
}

function renderSources(s) {
  const names = ORDER.filter(n => s.sources[n]);
  $('sources').innerHTML = names.map(n => sourceCard(n, s)).join('');
  const costs = Object.values(s.today.cost_by_source || {}).filter(c => c.usd != null);
  const sum = costs.reduce((a, c) => a + c.usd, 0);
  $('total').textContent = costs.length ? '오늘 ' + money(sum, costs.some(c => c.basis === 'estimated')) : '';
  const down = names.filter(n => s.sources[n].state === 'down').map(n => NAMES[n]);
  $('status-text').textContent = `갱신 ${clock(s.now)} · ` + (down.length ? `끊김: ${down.join(', ')}` : `${names.length}곳 모두 연결`);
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
function fitWindow() {
  const api = hostApi(), size = document.body.dataset.size;
  const h = size === 'mini' ? MINI_HEIGHT : Math.ceil($('stage').getBoundingClientRect().height);
  if (api) api.set_size(size, WIDTH, h);
}

function render() {
  if (!state) return;
  renderSources(state);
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
// 출처 칸을 누르면 그 계측기의 대시보드를 연다
$('sources').addEventListener('click', e => {
  const el = e.target.closest('.src');
  if (!el || document.body.dataset.size === 'mini') return;
  const url = state && state.sources[el.dataset.src] && state.sources[el.dataset.src].dashboard;
  if (!url) return;
  const api = hostApi();
  if (api && api.open_url) api.open_url(url); else window.open(url, '_blank');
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
  if (api.get_state) api.get_state().then(st => { showOpacity(st.opacity); if (st.size) applySize(st.size); });
  fitWindow();
});
setInterval(() => {
  if (lastMessageAt && Date.now() - lastMessageAt > HEARTBEAT_TIMEOUT_MS) document.body.classList.add('offline');
  render();
}, 15000);
connect();
