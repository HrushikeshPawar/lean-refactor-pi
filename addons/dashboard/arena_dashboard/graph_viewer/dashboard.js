/* Per-run dashboard: one screen of key charts, then a few drill-down views. Desktop only. */
(() => {
  const C = window.Charts;
  const $ = id => document.getElementById(id);
  const esc = v => String(v ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const money = v => v == null ? '—' : '$' + (Math.abs(v) >= 0.1 ? v.toFixed(3) : v.toFixed(4));
  const num = (v, d = 0) => v == null ? '—' : Number(v).toLocaleString(undefined, {maximumFractionDigits: d});
  const dur = s => s == null ? '—' : C.dur(s);
  const ALL_TABS = [['tools', 'Tool calls'], ['ideas', 'Ideas'], ['evaluations', 'Evaluations'], ['spend', 'Spend and cache'], ['langfuse', 'Langfuse']];
  const tabs = () => ALL_TABS.filter(([id]) => id !== 'langfuse' || !(lf && lf.disabled));
  let data = null, lf = null, tab = 'tools', selectedTool = null, obsType = 'GENERATION';
  try { tab = localStorage.getItem('arena-dash-tab') || tab; } catch {}
  if (!ALL_TABS.some(([id]) => id === tab)) tab = 'tools';

  let hideInit = false;  // shared with the graph page's "Hide original point & rescale"
  try { hideInit = localStorage.getItem('arena-hideinit') === '1'; } catch {}
  const lab = c => (data.node_labels || {})[c] || c;
  const beatRef = (v, fmt) => v == null ? [] : [{y: v, cls: 'beat', label: `to beat ${fmt(v)}`}];

  const toolIndex = new Map();
  const toolClass = name => { if (!toolIndex.has(name)) toolIndex.set(name, toolIndex.size % 8); return 'k' + toolIndex.get(name); };
  const badge = (text, kind = '') => `<span class="badge ${kind}">${esc(text)}</span>`;
  const applyWidths = root => root.querySelectorAll('[data-width]').forEach(el => el.style.width = `${el.dataset.width}%`);  // the CSP forbids style attributes
  const place = (id, html) => { const el = $(id); el.innerHTML = html; C.mount(el); applyWidths(el); };

  /* ---- header and KPIs ---- */
  function statusInfo() {
    const s = data.summary || {};
    if (data.finished) return {text: data.stop_label, kind: data.stop_reason === 'finished' ? 'good' : 'mid'};
    if (data.last_activity && Date.now() / 1000 - data.last_activity > 900) return {text: 'stalled', kind: 'bad'};
    return {text: 'live', kind: 'good'};
  }
  function header() {
    const s = data.summary || {}, c = data.config || {}, st = statusInfo();
    $('title').textContent = data.run_id;
    $('status').textContent = st.text; $('status').className = `badge ${st.kind}`;
    $('sub').textContent = `${s.model || c.model || ''} · ${s.theorem || c.theorem || ''} · thinking ${s.thinking || c.thinking || '—'}`;
    document.title = `Dashboard ${data.run_id}`;
  }
  /* A KPI subline: signed delta of `v` against `base`, green when better, red when worse (lowerBetter flips the direction). */
  const dline = (label, base, v, lowerBetter, d = 0, pct = false) => {
    if (base == null) return null;
    if (v == null) return {t: `${label} ${num(base, d)}`};
    const diff = v - base, better = lowerBetter ? diff < 0 : diff > 0, p = pct && base ? ` (${diff <= 0 ? '−' : '+'}${Math.abs(100 * diff / base).toFixed(0)}%)` : '';
    return {t: `${label} ${num(base, d)} · ${signed(diff, d)}${p}`, c: diff === 0 ? '' : better ? 'good' : 'bad'};
  };
  function kpis() {
    const s = data.summary || {}, cost = s.cost || {}, cache = s.cache || {}, best = (s.progress || {}).best_verified_candidate, sub = data.submission;
    const ref = data.reference || {}, tg = data.target || {};
    const mine = key => best ? best[key] : null;
    const items = [
      ['Best verified', best ? best.proxy : '—', [best && {t: `${lab(best.candidate)} · ${signed(best.proxy - data.baseline_proxy)} vs original ${data.baseline_proxy}`, c: best.proxy > data.baseline_proxy ? 'good' : ''},
        dline('to beat', tg.proxy, mine('proxy'), false, 2)], best && (tg.proxy != null ? best.proxy > tg.proxy : best.proxy > data.baseline_proxy)],
      ['Tokens', best ? num(best.tokens) : '—', [dline('orig', ref.tokens, mine('tokens'), true, 0, true), dline('to beat', tg.tokens, mine('tokens'), true)], best && tg.tokens != null && best.tokens < tg.tokens],
      ['Heartbeats', best ? num(best.heartbeats) : '—', [dline('orig', ref.heartbeats, mine('heartbeats'), true, 0, true), dline('to beat', tg.heartbeats, mine('heartbeats'), true)], best && tg.heartbeats != null && best.heartbeats < tg.heartbeats],
      ['Spend', money(data.spend.spent_usd), [{t: `limit $${+(data.spend.limit_usd ?? 0).toFixed(2)}`}, {t: `post-best ${money(cost.spent_after_best_usd)} · overhead ${cost.bookkeeping_and_rejected_pct ?? '—'}%`}]],
      ['Requests', num(cost.requests ?? data.spend.points.length), [{t: `${cost.retries ?? 0} retries · ${cost.requests_after_best ?? '—'} after best`}, {t: `${num((s.tools || {}).results)} tool results · ${(s.tools || {}).error_total ?? 0} errors`}]],
      ['Cache hit rate', cache.reuse_pct != null ? cache.reuse_pct + '%' : '—', [{t: `recent 10: ${cache.reuse_pct_recent_10 ?? '—'}%`}, {t: `cost savings ${cache.savings_pct ?? '—'}%`}]],
      ['Submission', sub ? `${lab(sub.candidate)} · ${sub.proxy}` : 'none', [{t: sub ? (sub.verified_by === 'cold compile' ? 'cold-verified' : `verified by ${sub.verified_by || '?'}`) : (data.finished ? 'not submitted' : 'running')},
        tg.proxy != null ? {t: `best to beat from ${tg.submission}`} : null]]];
    $('kpis').innerHTML = items.map(([l, v, lines, good]) => { const rows = lines.filter(Boolean), tip = rows.map(r => r.t).join('\n');
      return `<div class="kpi" title="${esc(tip)}"><div class="l">${esc(l)}</div><div class="v${good ? ' good' : ''}">${esc(v)}</div>${rows.map(r => `<div class="n ${r.c || ''}">${esc(r.t)}</div>`).join('')}</div>`; }).join('');
  }

  /* ---- overview widgets: x is the evaluation number (0 = the original proof) or the API request number ---- */
  const evalEnd = () => Math.max(1, ...data.scores.map(r => r.n || 0));
  const signed = (v, d = 2) => `${v > 0 ? '+' : v < 0 ? '−' : '±'}${Math.abs(+v.toFixed(d))}`;
  /* A "vs original" delta for a tooltip row; lowerBetter flips which direction is green. */
  const vs = (v, base, lowerBetter, d = 2) => {
    if (v == null || base == null) return {};
    const diff = v - base, better = lowerBetter ? diff < 0 : diff > 0;
    return {delta: `${signed(diff, d)} vs original`, good: diff !== 0 && better, bad: diff !== 0 && !better};
  };
  const evalTip = (r, key, sw) => {
    const ref = data.reference || {}, score = r.proxy ?? r.estimated_proxy, mark = k => k === key ? {sw, bold: true} : {};
    return C.tipCard({title: `Evaluation ${r.n} · candidate ${lab(r.candidate)}`, sub: `${r.mode} check${r.compiled === false ? ' · did not compile' : ''} · at ${dur(r.t)}`,
      rows: [{label: r.proxy == null ? 'Fast estimate' : 'Score', value: score == null ? '—' : String(score), ...mark('proxy'), ...vs(score, data.baseline_proxy, false)},
             {label: 'Tokens', value: num(r.tokens), ...mark('tokens'), ...vs(r.tokens, ref.tokens, true, 0)},
             {label: 'Heartbeats', value: num(r.heartbeats), ...mark('heartbeats'), ...vs(r.heartbeats, ref.heartbeats, true, 0)}],
      foot: 'click to select this candidate in the graph'});
  };
  const origTip = (label, value) => C.tipCard({title: 'Original proof · evaluation 0', rows: [{sw: 'korig', label, value: String(value), bold: true}], foot: 'the proof the run started from'});

  function scoreHtml(spark) {
    const rows = data.scores, full = rows.filter(r => r.mode === 'full' && r.proxy != null), fast = rows.filter(r => r.mode !== 'full' && r.estimated_proxy != null), end = evalEnd();
    const bestFull = full.reduce((m, r) => !m || r.proxy > m.proxy ? r : m, null);
    const ptF = r => [r.n, r.proxy, evalTip(r, 'proxy', 'k0'), r.proof_id];
    const ptE = r => [r.n, r.estimated_proxy, evalTip(r, 'proxy', 'k2'), r.proof_id];
    return C.line([
      {cls: 'k1', step: true, dots: false, points: [...(hideInit ? [] : [[0, data.baseline_proxy]]), ...rows.filter(r => r.best_verified != null).map(r => [r.n, r.best_verified])]},
      {cls: 'korig', noLine: true, r: 6, points: hideInit ? [] : [[0, data.baseline_proxy, origTip('Score', data.baseline_proxy)]]},
      {cls: 'k0', noLine: true, r: 5, points: full.map(ptF)},
      {cls: 'k2', noLine: true, hollow: true, r: 4, points: fast.map(ptE)}],
      {refs: [...(hideInit ? [] : [{y: data.baseline_proxy, cls: 'base', label: ''}]), ...beatRef((data.target || {}).proxy, v => v.toFixed(2))], includeRefs: true,
       pointLabels: hideInit ? [] : [{x: 0, y: data.baseline_proxy, text: `original ${data.baseline_proxy}`, dy: -12}],
       extendTo: end, xMin: hideInit ? 1 : 0, xMax: end, xTime: false, intX: true, better: 'max', yMax: 100, yMin: 0, height: spark ? 64 : 360, spark,
       fmtY: C.fmt.score, yLabel: 'proxy score (0 to 100)', xLabel: hideInit ? 'evaluation number (original hidden)' : 'evaluation number (0 = original proof)',
       best: bestFull && {x: bestFull.n, y: bestFull.proxy, text: `best ${bestFull.proxy} (${lab(bestFull.candidate)})`},
       legend: [...(hideInit ? [] : [['korig', 'original proof (evaluation 0)']]), ['k0', 'full evaluation, all versions checked'], ['k2', 'fast estimate (hollow)'], ['k1', 'best verified so far']], label: 'score by evaluation'});
  }

  const PARTS = [['cache_read', 'Cache read', 'cp0'], ['input', 'Input', 'cp1'], ['cache_write', 'Cache write', 'cp2'], ['output', 'Output', 'cp3']];
  const sumParts = obj => PARTS.reduce((a, [k]) => a + (obj[k] || 0), 0);

  function spendHtml(spark) {
    const sp = data.spend, pts = sp.points;
    const sums = Object.fromEntries(PARTS.map(([k]) => [k, 0])), area = [{x: 0, parts: PARTS.map(() => 0)}];
    for (const p of pts) {
      for (const [k] of PARTS) sums[k] += p.parts[k] || 0;
      const tools = (p.tools || []).map(n => n.replace(/^arena_/, ''));
      area.push({x: p.n, parts: PARTS.map(([k]) => sums[k]), tip: C.tipCard({
        title: `Request #${p.n}${p.kind ? ` · ${p.kind} turn` : ''}`, sub: `at ${dur(p.t)} · ${num(p.tokens?.output)} output tokens`,
        table: {head: ['', 'this request', 'running total'], rows: [...PARTS.slice().reverse().map(([k, label, cls]) => ({sw: cls, label, cells: [money(p.parts[k] || 0), money(sums[k])]})),
                {sw: 'toptot', label: 'Total', bold: true, cells: [money(p.request_usd), money(sumParts(sums))]}]},
        foot: `cache hit rate ${p.reuse_pct ?? '—'}%${tools.length ? ` · ${tools.slice(0, 3).join(', ')}${tools.length > 3 ? ` +${tools.length - 3}` : ''}` : ''}`})});
    }
    const grand = sumParts(sums), top = Math.max(grand, sp.limit_usd || 0, 1e-9);
    const refs = [], notes = [];
    if (sp.limit_usd) refs.push({y: sp.limit_usd, cls: 'soft', label: 'limit ' + money(sp.limit_usd)});
    const legend = [['toptot', `Total ${money(grand)}`], ...PARTS.slice().reverse().map(([k, label, cls]) => [cls, `${label} ${money(sums[k])}${grand ? ` (${(100 * sums[k] / grand).toFixed(0)}%)` : ''}`])];
    return C.area(area, PARTS.map(([, label, cls]) => ({cls, label})),
      {refs, notes, xMin: 0, xMax: Math.max(1, pts.length), yMin: 0, yMax: top * 1.15, exact: true, height: spark ? 64 : 360, spark,
       fmtY: C.fmt.money, yLabel: 'cumulative spend (USD)', xLabel: 'API request number', legend, label: 'API spend by component'});
  }

  function metricHtml(key, ref, unit, cls, spark) {
    const ok = data.scores.filter(r => r.compiled && r[key] != null), end = evalEnd();
    // The original proof is evaluation 0, so the best-so-far line starts from it.
    let low = ref ?? Infinity; const steps = ref != null && !hideInit ? [[0, ref]] : [];
    for (const r of ok) { low = Math.min(low, r[key]); steps.push([r.n, low]); }
    const lowest = ok.reduce((m, r) => !m || r[key] < m[key] ? r : m, null);
    const pt = r => [r.n, r[key], evalTip(r, key, cls), r.proof_id];
    return C.line([
      {cls, step: true, dots: false, points: steps},
      {cls: 'korig', noLine: true, r: 6, points: ref != null && !hideInit ? [[0, ref, origTip(unit[0].toUpperCase() + unit.slice(1), num(ref))]] : []},
      {cls, noLine: true, r: 4, points: ok.filter(r => r.mode === 'full').map(pt)},
      {cls, noLine: true, r: 4, hollow: true, points: ok.filter(r => r.mode !== 'full').map(pt)}],
      {refs: [...(ref != null && !hideInit ? [{y: ref, cls: 'base', label: ''}] : []), ...beatRef((data.target || {})[key === 'tokens' ? 'tokens' : 'heartbeats'], num)],
       pointLabels: ref != null && !hideInit ? [{x: 0, y: ref, text: `original ${num(ref)}`, dy: 24}] : [],
       includeRefs: true, extendTo: end, xMin: hideInit ? 1 : 0, xMax: end, xTime: false, intX: true, better: 'min', yMin: 0, height: spark ? 64 : 360, spark, fmtY: C.fmt.num,
       yLabel: unit, xLabel: hideInit ? 'evaluation number (original hidden)' : 'evaluation number (0 = original proof)', best: lowest && {below: true, x: lowest.n, y: lowest[key], text: `${num(lowest[key])} (${lab(lowest.candidate)})`},
       legend: [['korig', 'original proof'], [cls, 'full evaluation (hollow = fast)']], label: unit});
  }

  /* Each widget: headline for the card, the sparkline, the full chart and a data table for the modal. */
  function widgetInfo(k) {
    const ref = data.reference || {}, rows = data.scores, sp = data.spend;
    const pctOf = (v, base) => base ? `${v <= base ? '−' : '+'}${Math.abs(100 * (v - base) / base).toFixed(0)}%` : '';
    if (k === 'score') {
      const full = rows.filter(r => r.mode === 'full' && r.proxy != null), best = Math.max(data.baseline_proxy ?? 0, ...full.map(r => r.proxy));
      return {title: 'Score', value: String(best), sub: `${signed(best - data.baseline_proxy)} vs original ${data.baseline_proxy} · ${rows.length} candidates evaluated`, good: best > data.baseline_proxy, spark: scoreHtml(true), full: scoreHtml(false),
              sup: 'best so far', modalSub: 'proxy 0 to 100, higher is better; evaluation 0 is the original proof. Click a point or row to select that candidate in the graph.', table: evalTable('proxy')};
    }
    if (k === 'tokens' || k === 'hb') {
      const key = k === 'tokens' ? 'tokens' : 'heartbeats', base = ref[key], ok = rows.filter(r => r.compiled && r[key] != null), low = Math.min(base ?? Infinity, ...ok.map(r => r[key]));
      return {title: k === 'tokens' ? 'Tokens' : 'Heartbeats', value: isFinite(low) ? num(low) : '—', sub: `${base != null && isFinite(low) ? `${pctOf(low, base)} vs original ${num(base)}` : 'no original'} · lower is better`, good: base != null && low < base,
              spark: metricHtml(key, base, key, k === 'tokens' ? 'k3' : 'k5', true), full: metricHtml(key, base, key, k === 'tokens' ? 'k3' : 'k5', false), sup: 'lowest so far',
              modalSub: `${key} per evaluation that compiled; lower is better. Click a point or row to select that candidate in the graph.`, table: evalTable(key)};
    }
    const limit = sp.limit_usd;
    return {title: 'API spend', value: money(sp.spent_usd), sub: `${limit ? `${(100 * sp.spent_usd / limit).toFixed(0)}% of limit ${money(limit)}` : 'no limit'} · ${sp.points.length} requests`, good: false, sup: 'total',
            spark: spendHtml(true), full: spendHtml(false), modalSub: `${money(sp.spent_usd)} spent · cumulative, stacked by billed component`, table: spendTable()};
  }
  const WIDGETS = ['score', 'tokens', 'hb', 'spend'];
  function syncToggle() { const t = $('hide-init'); if (t) t.checked = hideInit; }
  function widgets() {
    syncToggle();
    $('widgets').innerHTML = WIDGETS.map(k => { const w = widgetInfo(k);
      return `<button type="button" class="widget" data-w="${k}" aria-label="Open the ${esc(w.title)} chart"><div class="w-head"><span class="w-title">${esc(w.title)}</span><span class="w-open" aria-hidden="true">&#10530;</span></div>
        <div class="w-val${w.good ? ' good' : ''}">${esc(w.value)} <span class="w-sup">${esc(w.sup)}</span></div><div class="w-sub">${esc(w.sub)}</div><div class="w-chart">${w.spark}</div></button>`; }).join('');
    C.mount($('widgets'));
    $('widgets').querySelectorAll('[data-w]').forEach(el => el.onclick = () => openModal(el.dataset.w));
  }

  /* ---- modal with the full chart and its data table ---- */
  let modalKey = null;
  function evalTable(key) {
    const ref = data.reference || {}, rows = data.scores.filter(r => key === 'proxy' ? true : r.compiled && r[key] != null);
    const cell = (v, base, lower, d) => v == null ? '—' : `${num(v, d)}${base != null ? ` <span class="${(lower ? v < base : v > base) ? 'good' : v === base ? 'muted' : 'bad'}">${signed(v - base, d)}</span>` : ''}`;
    return `<table><thead><tr><th class="num">#</th><th>candidate</th><th>mode</th><th class="num">score</th><th class="num">tokens</th><th class="num">heartbeats</th><th>compiled</th><th class="num">at</th></tr></thead><tbody>
      <tr><td class="num">0</td><td>original proof</td><td>reference</td><td class="num">${num(data.baseline_proxy, 2)}</td><td class="num">${num(ref.tokens)}</td><td class="num">${num(ref.heartbeats)}</td><td></td><td></td></tr>
      ${rows.map(r => { const v = r.proxy ?? r.estimated_proxy; return `<tr class="click" data-cand="${esc(r.proof_id)}"><td class="num">${r.n}</td><td>${esc(lab(r.candidate))}</td><td>${esc(r.mode)}</td><td class="num">${v == null ? '—' : cell(v, data.baseline_proxy, false, 2)}${r.proxy == null && v != null ? ' <span class="muted">est.</span>' : ''}</td>
        <td class="num">${cell(r.tokens, ref.tokens, true, 0)}</td><td class="num">${cell(r.heartbeats, ref.heartbeats, true, 0)}</td><td>${r.compiled ? 'yes' : badge('no', 'bad')}</td><td class="num">${dur(r.t)}</td></tr>`; }).join('')}</tbody></table>`;
  }
  function spendTable() {
    const pts = data.spend.points;
    return `<table><thead><tr><th class="num">#</th><th>kind</th><th class="num">at</th><th class="num">this request</th><th class="num">running total</th>${PARTS.slice().reverse().map(([, l, c]) => `<th class="num"><i class="sw box ${c}"></i>${l}</th>`).join('')}<th class="num">cache hit rate</th><th>tools</th></tr></thead><tbody>
      ${pts.map(p => `<tr><td class="num">${p.n}</td><td>${esc(p.kind || '')}</td><td class="num">${dur(p.t)}</td><td class="num"><b>${money(p.request_usd)}</b></td><td class="num">${money(p.spent_usd)}</td>${PARTS.slice().reverse().map(([k]) => `<td class="num">${money(p.parts[k] || 0)}</td>`).join('')}<td class="num">${p.reuse_pct ?? '—'}%</td><td class="small muted">${esc((p.tools || []).map(n => n.replace(/^arena_/, '')).join(', '))}</td></tr>`).join('')}</tbody></table>`;
  }
  function renderModal() {
    if (!modalKey || !data) return;
    const w = widgetInfo(modalKey), body = $('modal-body');
    $('modal-title').textContent = w.title === 'API spend' ? 'API spend by component' : `${w.title} by evaluation`;
    $('modal-sub').textContent = w.modalSub;
    const scroll = body.querySelector('.scroll'), top = scroll ? scroll.scrollTop : 0;
    body.innerHTML = `${w.full}<div class="scroll modal-table">${w.table}</div>`;
    C.mount(body);
    const fresh = body.querySelector('.scroll'); if (fresh) fresh.scrollTop = top;
  }
  function openModal(key) { modalKey = key; $('modal').hidden = false; renderModal(); $('modal-close').focus(); }
  function closeModal() { modalKey = null; $('modal').hidden = true; $('modal-body').innerHTML = ''; }
  $('modal-close').onclick = closeModal;
  $('modal').addEventListener('mousedown', e => { if (e.target === $('modal')) closeModal(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && modalKey) closeModal(); });

  /* ---- tool activity: tall rows filling the card, rich tooltips ---- */
  const argSummary = t => {
    let text = String(t.args ?? '');
    try { const o = JSON.parse(text); if (o && typeof o === 'object') text = Object.entries(o).map(([k, v]) => `${k}=${typeof v === 'string' ? v : JSON.stringify(v)}`).join(', '); } catch {}
    return text.length > 150 ? text.slice(0, 149) + '…' : text;
  };
  function toolsTimeline() {
    const all = data.tools;
    if (!all.length) return place('c-tools', '<p class="muted">No tool calls yet.</p>');
    const short = n => String(n).replace(/^mcp__arena_/, '').replace(/^arena_/, '');
    const counts = new Map(), errs = new Map(); all.forEach(t => { counts.set(t.name, (counts.get(t.name) || 0) + 1); if (t.is_error) errs.set(t.name, (errs.get(t.name) || 0) + 1); });
    const names = [...counts.keys()].sort((a, b) => counts.get(b) - counts.get(a));
    const shown = names.slice(0, 13), rowOf = t => { const i = shown.indexOf(t.name); return i < 0 ? shown.length : i; };
    const rows = shown.map(n => [short(n), counts.get(n), errs.get(n) || 0]);
    if (names.length > shown.length) rows.push(['other', names.slice(shown.length).reduce((a, n) => a + counts.get(n), 0), 0]);
    const end = Math.max(1, ...data.tools.map(t => t.t_end || 0));
    const mount = C.box((w, hh) => {
      const left = 190, foot = 40, avail = Math.max(260, hh || 440) - foot, rowH = Math.max(24, Math.min(84, avail / rows.length)), plotH = rows.length * rowH, h = plotH + foot, sx = v => left + v / end * (w - left - 14);
      const barH = Math.min(28, rowH - 8);
      let g = '';
      rows.forEach(([name, n, e], i) => g += `<rect class="rowband${i % 2 ? ' odd' : ''}" x="0" y="${i * rowH}" width="${w}" height="${rowH}"/><text class="gname" x="6" y="${i * rowH + rowH / 2 + 4}">${esc(name.length > 24 ? name.slice(0, 23) + '…' : name)} <tspan class="tick">×${n}</tspan>${e ? ` <tspan class="errn">${e} err</tspan>` : ''}</text>`);
      for (const v of C.timeTicks(0, end, Math.max(4, Math.floor((w - left) / 90)))) g += `<line class="vgrid" x1="${sx(v)}" x2="${sx(v)}" y1="0" y2="${plotH}"/><text class="tick" x="${sx(v)}" y="${plotH + 16}" text-anchor="middle">${C.tickTime(Math.round(v))}</text>`;
      g += `<text class="axtitle" x="${(left + w) / 2}" y="${h - 4}" text-anchor="middle">time since run start</text>`;
      all.forEach((t, k) => {
        const x = sx(t.t || 0), bw = Math.max(4, sx(t.t_end || 0) - x);
        const tip = C.tipCard({title: short(t.name), sub: t.is_error ? 'ended in an error' : t.running ? 'still running' : 'completed ok',
          rows: [{sw: toolClass(t.name) + (t.is_error ? ' errsw' : ''), label: 'Start', value: `${dur(t.t)} into the run`}, {label: 'Duration', value: t.running ? 'running' : `${t.duration_s}s`, bold: true},
                 {label: 'Status', value: t.is_error ? 'error' : t.running ? 'running' : 'ok', ...(t.is_error ? {bad: true} : {good: !t.running})},
                 ...(argSummary(t) ? [{label: 'Args', value: argSummary(t), wrap: true}] : []),
                 ...(t.is_error && t.result ? [{label: 'Result', value: String(t.result).slice(0, 160), wrap: true, bad: true}] : [])], foot: 'click for arguments and result'});
        g += `<rect class="gbar ${toolClass(t.name)}${t.is_error ? ' err' : ''}${selectedTool === k ? ' sel' : ''}" data-tool="${k}" x="${x}" y="${rowOf(t) * rowH + (rowH - barH) / 2}" width="${bw}" height="${barH}" rx="3" data-tip="${esc(tip)}"/>`;
      });
      return `<svg class="gantt" width="${w}" height="${h}" role="img" aria-label="tool activity timeline">${g}</svg>`;
    }, 'fill');
    place('c-tools', mount);
  }
  $('c-tools').addEventListener('click', e => { const bar = e.target.closest('[data-tool]'); if (bar) openTool(+bar.dataset.tool); });

  function routesCard() {
    const routes = (data.routes || []).filter(r => r.attempts || r.original);
    const routeHtml = routes.length ? `<div class="route-group"><div class="t">Routes (harness fingerprints)</div>${routes.map(r => `<div class="small muted">${esc(r.route)} ${esc(r.label)}${r.original ? ' · original proof' : ''} · ${r.attempts} attempt${r.attempts === 1 ? '' : 's'} · ${r.depth ?? 0} goal state${r.depth === 1 ? '' : 's'}${r.min_holes != null ? ` · min holes ${r.min_holes}` : ''}${r.stale_streak ? ` · stale streak ${r.stale_streak}` : ''} · ${r.explored ? 'explored' : 'opened'}${r.credited ? ` · credited${r.skeleton ? ' (skeleton)' : ''}` : ''} · best proxy ${r.best_proxy ?? '—'}</div>`).join('')}</div>` : '';
    $('h-routes').textContent = `${routes.length} route${routes.length === 1 ? '' : 's'}`;
    place('c-routes', routeHtml || '<p class="muted">No routes recorded.</p>');
  }

  function leanCard() {
    const mix = data.lean, paths = Object.entries(mix.paths), total = paths.reduce((a, [, v]) => a + v.runs, 0), cold = mix.cold_verification;
    const compile = total ? `<div class="line1"><span class="lbl">Compiles</span><div class="stack">${paths.map(([k, v], i) => `<span class="k${i}" data-width="${(100 * v.runs / total).toFixed(1)}" title="${esc(k)} ${v.runs}"></span>`).join('')}</div>
      <span class="small">${paths.map(([k, v]) => `${esc(k)} ${v.runs} · ${v.seconds}s`).join(' · ')}</span></div>` : '<div class="line1 muted">No Lean runs recorded.</div>';
    const coldOutcome = cold?.outcome || (cold?.confirmed ? 'passed' : 'inconclusive');
    const pinBadges = Object.entries(cold?.passed || {}).map(([pin, passed]) => {
      const info = cold.compat?.[pin] || {};
      const outcome = info.outcome || (passed ? 'passed' : 'inconclusive');
      return badge(`${pin} ${outcome === 'passed' ? '✓' : outcome === 'proof_error' ? '✗' : '?'}`,
        outcome === 'passed' ? 'good' : outcome === 'proof_error' ? 'bad' : 'mid');
    }).join('');
    const versions = cold ? `<div class="line1"><span class="lbl">Cold</span>${badge(coldOutcome, coldOutcome === 'passed' ? 'good' : coldOutcome === 'proof_error' ? 'bad' : 'mid')}${cold.cause ? badge(cold.cause, 'mid') : ''}${pinBadges}</div>
      <div class="line1"><span class="lbl">Heartbeats</span><span>recorded ${num(cold.recorded_heartbeats)} · cold ${num(cold.cold_heartbeats)}</span>${cold.recorded_heartbeats === cold.cold_heartbeats ? badge('match', 'good') : badge('differ', 'mid')}</div>` : '<div class="line1"><span class="lbl">Cold</span><span class="muted">not run yet</span></div>';
    place('c-lean', `${compile}${versions}${data.submission ? `<div class="line1 small muted">Submission ${esc(data.submission.candidate)}: proxy ${esc(data.submission.proxy)}, ${esc(data.submission.tokens)} tok / ${esc(data.submission.heartbeats)} hb, ${esc(data.submission.verified_by)}</div>` : ''}`);
  }

  /* Plan: the orchestrator's latest saved plan; ids are shown as saved (nN), not relabelled. */
  const PLAN_KIND = {done: 'good', failed: 'bad', running: 'mid'};
  const MERGE_END = {compile_cap: 'stopped at the compile cap', not_beating: 'stopped: not beating its base',
    stale: 'stopped: no recent improvement', cancelled: 'cancelled', run_stopped: 'run stopped'};
  const ROLES = () => window.IdeasView.ROLES;
  const roleDot = role => `<i class="sw dot" data-bg="${(ROLES()[role] || ['#6f7f93'])[0]}"></i>`;
  const paintDots = root => root.querySelectorAll('[data-bg]').forEach(el => { el.style.background = el.dataset.bg; });
  const mmss = s => s == null ? '' : `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  /* Ideas: attempts by outcome, win rate per role and the six latest attempts; the full log is the Ideas drill tab. */
  function planCard() {
    const ideas = data.ideas;
    if (ideas && ideas.rows.length) {
      const s = ideas.summary;
      $('t-ideas').textContent = 'Ideas';
      $('h-plan').innerHTML = '<a href="#drill" data-open-ideas>open the Ideas tab &#8599;</a>';
      const roles = Object.entries(s.roles).sort((a, b) => b[1].attempts - a[1].attempts);
      const latest = ideas.rows.slice(-6).reverse().map(r => `<tr><td class="num">${mmss(r.t)}</td><td><span class="role-pill">${roleDot(r.role)}${esc(r.role === 'sol' ? 'orchestrator' : r.role)}</span></td><td title="${esc(r.move)}">${esc(r.move.length > 58 ? r.move.slice(0, 57) + '…' : r.move)}</td>
        <td><span class="badge ${r.closed ? 'good' : /^holes \d+$/.test(r.outcome || '') ? 'mid' : 'bad'}" title="${esc(r.outcome)}">${esc(String(r.outcome).slice(0, 30))}</span></td><td><span class="badge ${r.status === 'win' ? 'good' : r.status === 'kept' ? 'mid' : 'bad'}">${esc(r.status)}</span>${r.new_best ? ' <span class="best-star-i">&#9733;</span>' : ''}</td></tr>`).join('');
      place('c-plan', `<div class="mini"><div><div class="l">attempts</div><div class="v">${s.attempts}</div></div><div><div class="l">wins</div><div class="v good">${s.wins}</div></div><div><div class="l">kept</div><div class="v mid">${s.kept}</div></div><div><div class="l">failed</div><div class="v bad">${s.failed}</div></div></div>
        ${roles.map(([role, x]) => `<div class="line1"><span class="lbl">${esc(role)}</span><span class="stack"><span data-bg="${(ROLES()[role] || ['#6f7f93'])[0]}" data-width="${Math.round(100 * x.win_rate)}"></span></span><span class="small muted">${x.wins}/${x.attempts} won</span></div>`).join('')}
        <div class="scroll"><table><thead><tr><th class="num">t</th><th>role</th><th>move</th><th>outcome</th><th>status</th></tr></thead><tbody>${latest}</tbody></table></div>`);
      paintDots($('c-plan'));
      const link = $('c-plan').parentElement.querySelector('[data-open-ideas]') || document.querySelector('[data-open-ideas]');
      if (link) link.onclick = e => { e.preventDefault(); selectTab('ideas'); $('drill').scrollIntoView({behavior: 'smooth', block: 'start'}); };
      return;
    }
    const plan = data.plan || {}, steps = plan.steps || [], warnings = plan.warnings || [];
    $('t-ideas').textContent = 'Plan';
    if (plan.version == null) { $('h-plan').textContent = ''; return place('c-plan', '<p class="muted">No idea log in this run.</p>'); }
    const best = plan.best ? esc(plan.best) : 'the original proof';
    $('h-plan').innerHTML = `v${esc(plan.version)} · saved against ${best}`;
    const rows = steps.map(s => `<tr><td>${esc(s.kind)}</td><td>${esc(s.target)}</td><td>${esc(s.expect)}</td><td>${badge(s.status, PLAN_KIND[s.status] || '')}</td>
      <td class="small">${esc([s.note, s.cards && `cards ${s.cards}`].filter(Boolean).join(' · '))}</td></tr>`).join('');
    const history = (plan.history || []).map(h => `v${esc(h.version)} · best ${esc(h.best ?? 'original')} · ${h.counts.open} open / ${h.counts.running} running / ${h.counts.done} done / ${h.counts.failed} failed`);
    place('c-plan', `<div class="scroll"><table><thead><tr><th>kind</th><th>target</th><th>expect</th><th>status</th><th>note</th></tr></thead><tbody>${rows}</tbody></table></div>
      ${warnings.map(w => `<div class="warn">${esc(w)}</div>`).join('')}
      <div class="small muted plan-history">${history.join('<br>')}</div>`);
  }

  /* Merge jobs: one row per merge job; ready nodes are the ones a merge job could combine now. */
  function mergeCard() {
    const jobs = data.merges || [], ready = data.merge_ready || [];
    $('h-merge').textContent = jobs.length ? `${jobs.length} job${jobs.length === 1 ? '' : 's'}` : '';
    const rows = jobs.map(m => `<tr><td>${esc(m.label || m.job_id)}</td><td>${(m.nodes || []).map(esc).join(', ')}</td><td>${badge(m.state || '—', m.end ? '' : 'mid')}</td>
      <td>${m.end ? esc(MERGE_END[m.end] || m.end) : 'open'}</td></tr>`).join('');
    place('c-merge', `${jobs.length ? `<div class="scroll"><table><thead><tr><th>job</th><th>nodes (base first)</th><th>state</th><th>end</th></tr></thead><tbody>${rows}</tbody></table></div>` : '<p class="muted">No merge jobs</p>'}
      ${ready.length ? `<p class="small">Ready to merge: ${ready.map(esc).join(', ')}</p>` : ''}`);
  }

  function lfCard() {
    $('lf-card').hidden = !!(lf && lf.disabled);  // --no-langfuse: nothing to show and no error to report
    if (lf && lf.disabled) return;
    if (!lf) return place('c-lf', '<p class="muted">Loading Langfuse…</p>');
    if (!lf.available) return place('c-lf', `<div class="warn">Langfuse unavailable: ${esc(lf.error || 'unknown error')}. <button id="lf-retry">Retry</button></div>`), ($('lf-retry').onclick = () => loadLangfuse(true));
    const t = lf.totals, ledger = data.spend.spent_usd, diff = t.cost_usd - ledger, ok = Math.abs(diff) <= Math.max(0.0005, 0.02 * ledger);
    $('h-lf').innerHTML = lf.session_url ? `<a href="${esc(lf.session_url)}" target="_blank" rel="noopener">session &#8599;</a>` : 'no project link';
    const gens = lf.observations.filter(o => o.type === 'GENERATION').map((o, i) => [i + 1, o.latency_s, C.tipCard({title: `Generation #${i + 1}`, sub: o.name, rows: [{sw: 'k5', label: 'Latency', value: `${o.latency_s} s`, bold: true}, ...(o.cost_usd != null ? [{label: 'Cost', value: money(o.cost_usd)}] : [])]})]).filter(g => g[1] != null);
    const slowest = gens.reduce((m, g) => !m || g[1] > m[1] ? g : m, null);
    place('c-lf', `${lf.stale ? `<div class="warn">Cached data; refresh failed: ${esc(lf.error)}</div>` : ''}
      <div class="mini"><div><div class="l">Traces</div><div class="v">${lf.traces.length}</div></div><div><div class="l">Generations</div><div class="v">${t.generations}</div></div>
      <div><div class="l">Mean latency</div><div class="v">${t.mean_generation_latency_s ?? '—'}s</div></div><div><div class="l">Errors</div><div class="v">${t.errors}</div></div></div>
      <div class="line1"><span class="lbl">Cost</span><span>${money(t.cost_usd)}</span>${ok ? badge('matches ledger', 'good') : badge(`ledger ${money(ledger)}, differs ${money(Math.abs(diff))}`, 'mid')}</div>
      ${C.line([{cls: 'k5', points: gens}], {xMin: 0, xTime: false, fmtY: C.fmt.sec, yLabel: '', xLabel: 'generation #', height: 118, yTicks: 3, better: 'min',
        best: slowest && {x: slowest[0], y: slowest[1], text: `slowest ${slowest[1]} s`}, label: 'generation latency'})}`);
  }

  /* ---- drill-down panels ---- */
  function toolsPanel() {
    const all = data.tools, chosen = selectedTool != null ? all[selectedTool] : null;
    $('panel').innerHTML = `<div class="card"><div class="head"><h2>${chosen ? `${esc(chosen.name)} at ${dur(chosen.t)} (${chosen.duration_s}s)${chosen.is_error ? ' ' + badge('error', 'bad') : ''}` : 'Selected call'}</h2></div>
      ${chosen ? `<h3>Arguments</h3><pre>${esc(chosen.args)}</pre><h3>Result</h3><pre>${esc(chosen.result ?? (chosen.running ? '(still running)' : ''))}</pre>` : '<p class="muted">Select a bar above or a row below.</p>'}</div>
      <div class="card"><div class="head"><h2>All calls (${all.length})</h2></div><div class="scroll"><table><thead><tr><th>t</th><th>tool</th><th class="num">duration</th><th>result</th></tr></thead><tbody>
      ${all.map((t, k) => `<tr class="click${selectedTool === k ? ' sel' : ''}" data-tool="${k}"><td>${dur(t.t)}</td><td>${esc(t.name)}</td><td class="num">${t.duration_s}s</td><td>${t.is_error ? badge('error', 'bad') : t.running ? badge('running', 'mid') : ''} <span class="muted small">${esc((t.result || '').slice(0, 140))}</span></td></tr>`).join('')}</tbody></table></div></div>`;
    $('panel').querySelectorAll('tr[data-tool]').forEach(el => el.onclick = () => { selectedTool = +el.dataset.tool; renderPanel(); toolsTimeline(); });
  }

  function evaluationsPanel() {
    const rows = data.scores;
    $('panel').innerHTML = `<div class="card"><div class="head"><h2>Evaluations (${rows.length})</h2></div><div class="scroll"><table><thead><tr><th>t</th><th>candidate</th><th>mode</th><th class="num">proxy</th><th class="num">est.</th><th class="num">tokens</th><th class="num">heartbeats</th><th>compiled</th></tr></thead><tbody>
      ${rows.map(r => `<tr><td>${dur(r.t)}</td><td>${esc(lab(r.candidate))}</td><td>${esc(r.mode)}</td><td class="num">${r.proxy ?? '—'}</td><td class="num">${r.estimated_proxy ?? '—'}</td><td class="num">${num(r.tokens)}</td><td class="num">${num(r.heartbeats)}</td><td>${r.compiled ? 'yes' : badge('no', 'bad')}</td></tr>`).join('')}</tbody></table></div></div>`;
  }

  /* Cost by who made the request, set against what each actor produced (attempts, wins, new bests from the idea log). */
  function spendByActorHtml() {
    const rows = (data.ideas || {}).spend_by_actor || [];
    if (!rows.length) return '';
    const model = a => a.role === 'sol' ? ((data.config || {}).model || '') : ((data.config || {}).worker_model || '');
    const name = a => a.actor === 'sol' ? 'orchestrator' : `${a.job || String(a.actor).slice(0, 8)} ${ROLE_NAMES[a.role] || ''}`.trim();
    const sum = key => rows.reduce((t, r) => t + (r[key] || 0), 0), cost = sum('usd'), wins = sum('wins'), bests = sum('new_bests');
    const per = v => v == null ? '—' : money(v);
    return `<div class="card"><div class="head"><h2>Spend by actor</h2><span class="hint">cost by who made the request, set against what they produced</span></div>
      <table><thead><tr><th>actor</th><th class="num">requests</th><th class="num">cost</th><th>share</th><th class="num">attempts</th><th class="num">wins</th><th class="num">new bests</th><th class="num">$ per win</th><th class="num">$ per new best</th></tr></thead><tbody>
      ${rows.map(a => `<tr><td>${roleDot(a.role)}<b>${esc(name(a))}</b> <span class="muted small">${esc(model(a))}</span></td><td class="num">${a.requests}</td><td class="num">${money(a.usd)}</td><td><span class="bars"><span data-width="${(100 * a.share).toFixed(0)}"></span></span>${(100 * a.share).toFixed(1)}%</td><td class="num">${a.attempts}</td><td class="num">${a.wins}</td><td class="num">${a.new_bests}</td><td class="num">${per(a.usd_per_win)}</td><td class="num">${per(a.usd_per_best)}</td></tr>`).join('')}
      <tr class="tot"><td><b>Total</b></td><td class="num">${sum('requests')}</td><td class="num"><b>${money(cost)}</b></td><td></td><td class="num">${sum('attempts')}</td><td class="num">${wins}</td><td class="num">${bests}</td><td class="num">${per(wins ? cost / wins : null)}</td><td class="num">${per(bests ? cost / bests : null)}</td></tr></tbody></table></div>`;
  }
  const ROLE_NAMES = {sol: 'orchestrator', heartbeats: 'HB island', family: 'family island', tokens: 'token island', trim: 'trim', merge: 'merge'};
  function rejectedHtml() {
    const rows = (data.ideas || {}).rejected || [];
    if (!rows.length) return '';
    return `<div class="card"><div class="head"><h2>Rejected calls (${rows.length})</h2><span class="hint">tool calls the harness refused; they cost a turn but no result</span></div>
      <table><thead><tr><th class="num">t</th><th>actor</th><th>tool</th><th>code</th><th>reason</th></tr></thead><tbody>
      ${rows.map(r => `<tr><td class="num">${mmss(r.t)}</td><td>${esc(r.actor === 'sol' ? 'orchestrator' : r.job || String(r.actor).slice(0, 8))}</td><td><span class="tag">${esc(r.tool)}</span></td><td><span class="tag bad">${esc(r.code)}</span></td><td class="mono small">${esc(r.reason)}</td></tr>`).join('')}</tbody></table></div>`;
  }
  function spendPanel() {
    const pts = data.spend.points, cache = data.summary.cache || {}, byType = Object.entries((data.summary.cost || {}).by_turn_type || {}), spent = data.spend.spent_usd;
    $('panel').innerHTML = `${spendByActorHtml()}${rejectedHtml()}<div class="grid2"><div class="card"><div class="head"><h2>Cache tokens per request</h2><span class="hint">overall hit rate ${cache.reuse_pct ?? '—'}% · read ${num(cache.read_tokens)} / write ${num(cache.write_tokens)} · alarms ${cache.alarms ?? 0}</span></div>
      ${C.stacked(pts.map(p => ({parts: [p.tokens.cache_read || 0, p.tokens.cache_write || 0], title: `#${p.n}: read ${num(p.tokens.cache_read)}, write ${num(p.tokens.cache_write)}, reuse ${p.reuse_pct ?? '—'}%`})),
        [{cls: 'k2', label: 'cache read'}, {cls: 'k3', label: 'cache write'}], {fmtY: C.fmt.num, yLabel: 'tokens per request', height: 260, label: 'cache tokens'})}</div>
      <div class="card"><div class="head"><h2>Cache hit rate per request</h2><span class="hint">cache read over all prompt tokens; low after the first requests means the prompt prefix is not reused</span></div>
      ${C.line([{cls: 'k1', points: pts.filter(p => p.reuse_pct != null).map(p => [p.n, p.reuse_pct, `request #${p.n}: ${p.reuse_pct}% of prompt tokens were cache reads`])}], {yMin: 0, yMax: 100, exact: true, xTime: false, xMin: 0, xMax: Math.max(1, pts.length), fmtY: C.fmt.pct, yLabel: 'cache hit rate (%)', xLabel: 'request #', height: 260, label: 'cache hit rate'})}</div></div>
      <div class="card"><div class="head"><h2>Cost per request</h2><span class="hint">each request's own cost by billed component; the overview chart shows the running total</span></div>
      ${C.stacked(pts.map(p => ({parts: PARTS.map(([k]) => p.parts[k] || 0), title: `#${p.n} ${p.kind || ''}: ${money(p.request_usd)}\ncache hit rate ${p.reuse_pct ?? '—'}%\n${(p.tools || []).join(', ')}`})),
        PARTS.map(([, label, cls]) => ({cls, label})), {fmtY: C.fmt.money, yLabel: 'cost per request (USD)', xLabel: 'API request number', height: 240, label: 'cost per request'})}</div>
      <div class="card"><div class="head"><h2>By turn type</h2></div><table><thead><tr><th>type</th><th class="num">requests</th><th class="num">cost</th><th class="num">share</th></tr></thead><tbody>
      ${byType.map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num">${v.requests}</td><td class="num">${money(v.usd)}</td><td class="num">${spent ? (100 * v.usd / spent).toFixed(1) : 0}%</td></tr>`).join('')}</tbody></table></div>`;
  }

  function lfPanel() {
    if (!lf) { $('panel').innerHTML = '<p class="muted">Loading Langfuse…</p>'; return; }
    if (lf.disabled) { selectTab('tools'); return; }
    if (!lf.available) { $('panel').innerHTML = `<div class="warn">Langfuse unavailable: ${esc(lf.error || 'unknown error')}. <button id="lf-retry2">Retry</button></div>`; $('lf-retry2').onclick = () => loadLangfuse(true); return; }
    const obs = lf.observations.filter(o => !obsType || o.type === obsType), maxLat = Math.max(0.001, ...obs.map(o => o.latency_s || 0)), types = [...new Set(lf.observations.map(o => o.type))];
    $('panel').innerHTML = `<div class="card"><div class="head"><h2>Traces (${lf.traces.length})</h2></div><div class="scroll"><table><thead><tr><th>start</th><th>name</th><th class="num">latency</th><th class="num">cost</th><th class="num">gens</th><th class="num">tools</th><th class="num">errors</th><th>models</th><th></th></tr></thead><tbody>
      ${lf.traces.map(x => `<tr><td>${x.start ? new Date(x.start * 1000).toLocaleTimeString() : ''}</td><td>${esc(x.name || x.trace_id.slice(0, 8))}</td><td class="num">${x.latency_s != null ? dur(x.latency_s) : '—'}</td><td class="num">${money(x.cost_usd)}</td><td class="num">${x.generations}</td><td class="num">${x.tools}</td><td class="num">${x.errors || ''}</td><td class="small">${esc(x.models.join(', '))}</td><td>${x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">open</a>` : ''}</td></tr>`).join('')}</tbody></table></div></div>
      <div class="card"><div class="head"><h2>Observations</h2><span class="hint">type <select id="obs-type"><option value="">all</option>${types.map(x => `<option ${x === obsType ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select> ${obs.length} shown</span></div>
      <div class="scroll"><table><thead><tr><th>start</th><th>type</th><th>name</th><th>model</th><th>latency</th><th class="num">cost</th><th class="num">in / out</th><th class="num">cache r / w</th><th></th></tr></thead><tbody>
      ${obs.map(o => `<tr><td>${o.start ? new Date(o.start * 1000).toLocaleTimeString() : ''}</td><td>${esc(o.type)}${o.level === 'ERROR' ? ' ' + badge('error', 'bad') : ''}</td><td>${esc(o.name)}</td><td class="small">${esc(o.model || '')}</td>
      <td><span class="bars"><span data-width="${(100 * (o.latency_s || 0) / maxLat).toFixed(1)}"></span></span>${o.latency_s ?? '—'}s</td><td class="num">${o.cost_usd != null ? money(o.cost_usd) : ''}</td>
      <td class="num">${o.input_tokens || o.output_tokens ? num(o.input_tokens) + ' / ' + num(o.output_tokens) : ''}</td><td class="num">${o.cache_read_tokens || o.cache_write_tokens ? num(o.cache_read_tokens) + ' / ' + num(o.cache_write_tokens) : ''}</td>
      <td>${o.url ? `<a href="${esc(o.url)}" target="_blank" rel="noopener">open</a>` : ''}</td></tr>`).join('')}</tbody></table></div></div>`;
    $('obs-type').onchange = e => { obsType = e.target.value; renderPanel(true); };
  }

  function folds() {
    const rows = data.controls;
    $('d-events').innerHTML = rows.length ? `<table><thead><tr><th>t</th><th>event</th><th>details</th></tr></thead><tbody>${rows.map(r => `<tr><td>${dur(r.t)}</td><td>${badge(r.kind, r.kind === 'cache_alarm' ? 'bad' : r.kind === 'limit' ? 'mid' : '')} ${esc(r.label)}</td><td class="small"><code>${esc(JSON.stringify(r.detail))}</code></td></tr>`).join('')}</tbody></table>` : '<p class="muted">No finish or control events yet.</p>';
    $('d-packet').innerHTML = data.packet ? `<p class="muted small">${num(data.packet.length)} characters</p><pre>${esc(data.packet)}</pre>` : '<p class="muted">No packet.txt in this run.</p>';
  }

  document.addEventListener('click', event => {
    const el = event.target.closest && event.target.closest('[data-cand]');
    const frame = $('graph-frame');
    if (!el || !frame || !frame.contentWindow) return;
    if (modalKey) closeModal();
    frame.contentWindow.postMessage({type: 'arena-select', id: el.dataset.cand}, location.origin);
    frame.scrollIntoView({behavior: 'smooth', block: 'nearest'});
  });

  // The graph (an iframe) asks to be brought fully into view before it opens a detail modal.
  addEventListener('message', e => { if (e.origin === location.origin && e.data && e.data.type === 'arena-focus') $('graph-frame').scrollIntoView({behavior: 'instant', block: 'center'}); });

  // The Ideas drill tab keeps one view alive so its filters and open rows survive the polls that rebuild the panel.
  let ideasView = null;
  const ideasHost = document.createElement('div');
  function ideasPanel() {
    if (!ideasView) ideasView = window.IdeasView.mount(ideasHost, {
      lookup: label => label === 'n1' && data.reference ? {tokens: data.reference.tokens, heartbeat: data.reference.heartbeats, local_proxy: data.baseline_proxy} : null,
      onNode: label => {
        const id = Object.keys(data.node_labels || {}).find(k => data.node_labels[k] === label), frame = $('graph-frame');
        if (id && frame && frame.contentWindow) { frame.contentWindow.postMessage({type: 'arena-select', id}, location.origin); frame.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }
      },
    });
    $('panel').replaceChildren(ideasHost);
    ideasView.update(data.ideas);
  }
  const panels = {tools: toolsPanel, ideas: ideasPanel, evaluations: evaluationsPanel, spend: spendPanel, langfuse: lfPanel};
  // The panel is rebuilt by polls (new data, Langfuse refresh); doing that while a <select> inside it has focus
  // tears down its open menu and snaps it to the first option, so the rebuild waits until the control blurs.
  function renderPanel(force = false) {
    if (!data) return;
    const active = document.activeElement;
    if (!force && active && active.tagName === 'SELECT' && $('panel').contains(active)) {
      if (!active.dataset.deferred) { active.dataset.deferred = '1'; active.addEventListener('blur', () => renderPanel(true), {once: true}); }
      return;
    }
    if (!tabs().some(([id]) => id === tab)) tab = 'tools';
    $('tabs').innerHTML = tabs().map(([id, label]) => `<button role="tab" data-tab="${id}" aria-selected="${id === tab}">${label}</button>`).join('');
    $('tabs').querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { selectTab(b.dataset.tab); });
    safely(() => panels[tab]());
    C.mount($('panel')); applyWidths($('panel')); paintDots($('panel'));
  }
  function selectTab(id) { tab = id; try { localStorage.setItem('arena-dash-tab', tab); } catch {} renderPanel(); }
  function openTool(k) { selectedTool = k; selectTab('tools'); toolsTimeline(); $('drill').scrollIntoView({behavior: 'smooth', block: 'start'}); }
  $('hide-init').onchange = e => {
    hideInit = e.target.checked;
    try { localStorage.setItem('arena-hideinit', hideInit ? '1' : '0'); } catch {}
    safely(widgets); safely(renderModal);
  };
  function safely(fn) { try { fn(); } catch (error) { console.error(error); } }  // one broken card must never blank the others

  function render() {
    if (!data) return;
    for (const fn of [header, kpis, widgets, toolsTimeline, routesCard, leanCard, planCard, mergeCard, lfCard, folds, renderPanel, renderModal]) safely(fn);
  }

  async function loadLangfuse(refresh = false) {
    try { lf = await (await fetch(`langfuse.json${refresh ? '?refresh=1' : ''}`, {cache: 'no-store'})).json(); }
    catch (e) { lf = {available: false, error: 'viewer server did not answer'}; }
    if (lf.session_url) { $('lf-link').href = lf.session_url; $('lf-link').hidden = false; }
    if (data) { safely(lfCard); if (tab === 'langfuse') renderPanel(); }
  }

  let busy = false, last = '';
  async function refresh() {
    if (busy) return;
    busy = true;
    try {
      const r = await fetch('dashboard.json', {cache: 'no-store'});
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const text = await r.text();
      data = JSON.parse(text);
      $('live').textContent = `Live · ${new Date().toLocaleTimeString()}`;
      $('live').classList.add('ok');
      if (text !== last) { last = text; render(); }
    } catch (e) {
      $('live').textContent = `Disconnected: ${e.message}`;
      $('live').classList.remove('ok');
    }
    busy = false;
  }
  refresh();
  loadLangfuse();
  setInterval(() => { if (!document.hidden) refresh(); }, 10000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
  setInterval(() => loadLangfuse(), 45000);
})();
