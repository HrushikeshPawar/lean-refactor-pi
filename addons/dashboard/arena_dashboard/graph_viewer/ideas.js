/* The idea log: one row per attempt, from ideas.jsonl (arena/ideas.py). Used by the graph page (side tab) and the dashboard
   (drill tab). IdeasView.mount(host, opts) -> {update(ideas), highlight(id), focus(id)}.
   opts.lookup(nodeLabel) -> {tokens, heartbeat, local_proxy} | null     numbers of a node, for the deltas against the parent
   opts.onNode(nodeLabel, {popup})                                         select the node in the graph (popup: also open its popup) */
(() => {
  const esc = v => String(v ?? '').replace(/[&<>"']/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[ch]));
  const mmss = s => s == null ? '' : `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const ROLES = {sol: ['#e9a63a', 'orchestrator'], heartbeats: ['#4a4fd6', 'heartbeats'], family: ['#d9468f', 'family'], tokens: ['#2fbfae', 'tokens'], trim: ['#bccb3c', 'trim'], merge: ['#9b72e0', 'merge']};
  const STATUS_KIND = {win: 'good', kept: 'mid', failed: 'bad'};
  const dot = role => `<i class="sw dot" data-bg="${(ROLES[role] || ['#6f7f93'])[0]}"></i>`;
  const rolePill = (role, job) => `<span class="role-pill">${dot(role)}${esc(role === 'sol' ? 'orchestrator' : role)}</span>${job ? `<div class="muted small">${esc(job)}</div>` : ''}`;
  function delta(value, base, lowerBetter, digits = 0) {
    if (value == null || base == null) return '';
    const d = value - base;
    if (d === 0) return ' <span class="dlt muted">±0</span>';
    return ` <span class="dlt ${(d < 0) === lowerBetter ? 'good' : 'bad'}">${d > 0 ? '+' : '−'}${Math.abs(d).toFixed(digits)}</span>`;
  }

  function mount(host, opts = {}) {
    let ideas = null, view = 'rows', winsOnly = false, highlighted = null, focusId = null;
    const off = {role: new Set(), status: new Set(), kind: new Set()}, open = new Set();
    host.classList.add('ideas-pane');

    // Numbers of a node: the caller knows its nodes; otherwise the idea row that made it carries tokens, heartbeats and score.
    const parentNums = label => opts.lookup?.(label) || (() => { const p = ideas?.rows.find(x => x.node === label); return p ? {tokens: p.tokens, heartbeat: p.hb, local_proxy: p.score} : null; })();
    const visible = r => !(off.role.has(r.role) || off.status.has(r.status) || off.kind.has(r.kind)) && !(winsOnly && r.status !== 'win');

    function summaryHtml(rows) {
      const s = ideas.summary, rate = s.attempts ? Math.round(100 * s.wins / s.attempts) : 0;
      const roles = Object.entries(s.roles).sort((a, b) => b[1].attempts - a[1].attempts);
      return `<div class="sumstrip"><div class="sum"><b>${s.attempts}</b><span>attempts</span></div><div class="sum"><b class="good">${s.wins}</b><span>wins</span></div>
        <div class="sum"><b class="mid">${s.kept}</b><span>kept</span></div><div class="sum"><b class="bad">${s.failed}</b><span>failed</span></div>
        <div class="sum"><b>${s.new_bests}</b><span>new bests</span></div><div class="sum"><b>${rate}%</b><span>win rate</span></div>
        <div class="sum rolebars"><span>win rate by role</span>${roles.map(([role, x]) => `<div class="rb">${dot(role)}<span class="rbn">${esc(role)}</span><span class="bars"><span data-width="${Math.round(100 * x.win_rate)}"></span></span><span class="muted small">${x.wins}/${x.attempts}</span></div>`).join('')}</div></div>`;
    }

    function filtersHtml(rows) {
      const roles = [...new Set(rows.map(r => r.role))], kinds = [...new Set(rows.map(r => r.kind))];
      const chip = (group, key, label, extra = '') => `<button type="button" class="chipbtn" data-f="${group}" data-k="${esc(key)}" aria-pressed="${!off[group].has(key)}">${extra}${esc(label)}</button>`;
      return `<div class="ifilters"><span class="muted small">Role</span>${roles.map(r => chip('role', r, r, dot(r))).join('')}<span class="chip-sep"></span>
        <span class="muted small">Status</span>${['win', 'kept', 'failed'].map(x => chip('status', x, x)).join('')}<span class="chip-sep"></span>
        <span class="muted small">Kind</span>${kinds.map(k => chip('kind', k, k === 'salvaged_from' ? 'salvaged' : k)).join('')}<span class="chip-sep"></span>
        <button type="button" class="chipbtn" id="winsonly" data-wins aria-pressed="${winsOnly}">wins only</button><span class="spacer"></span><span class="muted small">Group by</span>
        <span class="seg">${[['rows', 'Attempts'], ['move', 'Move'], ['shape', 'Shape']].map(([k, l]) => `<button type="button" data-view="${k}" aria-pressed="${view === k}">${l}</button>`).join('')}</span></div>`;
    }

    const nodeBtn = label => label ? `<button type="button" class="node-ref-btn" data-node="${esc(label)}">${esc(label)}</button>` : '<span class="muted">no node</span>';

    function changeHtml(r) {
      const chips = [...(r.removed || []).map(w => `<span class="cchip rm">−${esc(w)}</span>`), ...(r.added || []).map(w => `<span class="cchip ad">+${esc(w)}</span>`)].join('');
      return `${chips || '<span class="muted small">no tactic change</span>'}${r.steps?.length ? `<div class="muted small">steps ${esc(r.steps.join(','))}</div>` : ''}`;
    }

    function outcomeBadge(r) {
      const kind = r.closed ? 'good' : /^holes \d+$/.test(r.outcome || '') ? 'mid' : 'bad';
      return `<span class="badge ${kind}" title="${esc(r.outcome)}">${esc(r.outcome)}</span>`;
    }

    function rowHtml(r) {
      const parent = r.parent ? parentNums(r.parent) : null;
      const metrics = `<div>tok ${esc(r.tokens ?? '—')}${parent ? delta(r.tokens, parent.tokens, true) : ''}</div><div>hb ${esc(r.hb ?? '—')}${parent ? delta(r.hb, parent.heartbeat, true) : ''}</div><div>score ${r.score != null ? esc(r.score.toFixed(2)) : '<span class="muted">—</span>'}${parent && r.score != null ? delta(r.score, parent.local_proxy, false, 2) : ''}</div>`;
      const isOpen = open.has(r.id);
      const cards = r.cards?.length ? r.cards.map(x => `<span class="tag card-chip" title="shown via ${esc(x.how)} at ${mmss(x.t)}, best was ${esc(x.best)}">${esc(x.card)}</span>`).join(' ') : '<span class="muted">none shown before this attempt</span>';
      const goals = Object.keys(r.goals || {}).length;
      return `<tr class="irow${isOpen ? ' open' : ''}${highlighted === r.id ? ' sel' : ''}" data-id="${esc(r.id)}"><td class="mono">${mmss(r.t)}</td><td>${rolePill(r.role, r.job)}</td>
        <td class="nowrap">${r.parent ? nodeBtn(r.parent) + '<span class="muted"> → </span>' : ''}${nodeBtn(r.node)}</td>
        <td class="mv"><b>${esc(r.move)}</b>${r.when ? `<div class="muted small">${esc(r.when)}</div>` : ''}</td><td>${changeHtml(r)}</td><td>${outcomeBadge(r)}</td><td class="mtr">${metrics}</td>
        <td><span class="badge ${STATUS_KIND[r.status] || ''}">${esc(r.status)}</span>${r.new_best ? ' <span class="best-star-i" title="new best of the run">★</span>' : ''}</td>
        <td>${r.node ? `<button type="button" class="linkish" data-node="${esc(r.node)}" data-popup="1" title="${esc(r.call || '')}">call ↗</button>` : ''}</td></tr>
        <tr class="idetail" data-for="${esc(r.id)}"${isOpen ? '' : ' hidden'}><td colspan="9"><div class="det-grid">
        <div><span class="muted">Shape</span> <span class="mono">${esc(r.shape_text || '—')}</span></div><div><span class="muted">Goals per step</span> ${goals} step${goals === 1 ? '' : 's'} recorded</div>
        <div><span class="muted">Sources</span> ${r.sources?.length ? esc(r.sources.join(', ')) : 'none'}</div><div><span class="muted">Call</span> <span class="mono small">${esc(r.call || '—')}</span></div>
        <div class="wide"><span class="muted">Cards shown to this actor</span> ${cards}</div><div class="wide"><span class="muted">Outcome in full</span> ${esc(r.outcome)}</div>
        ${r.node ? `<div class="wide"><button type="button" class="node-ref-btn primary" data-node="${esc(r.node)}" data-popup="1">Open ${esc(r.node)} popup ↗</button> <button type="button" class="node-ref-btn" data-node="${esc(r.node)}">Select ${esc(r.node)} in graph</button></div>` : ''}</div></td></tr>`;
    }

    function groupedHtml(rows, key) {
      const groups = new Map();
      for (const r of rows) {
        const k = (key === 'move' ? r.move : r.shape_text) || '(none)';
        const g = groups.get(k) || {key: k, roles: new Set(), attempts: 0, win: 0, kept: 0, failed: 0, bests: 0, score: null};
        g.roles.add(r.role); g.attempts++; g[r.status]++; g.bests += r.new_best ? 1 : 0;
        if (r.score != null) g.score = Math.max(g.score ?? -Infinity, r.score);
        groups.set(k, g);
      }
      const list = [...groups.values()].sort((a, b) => b.attempts - a.attempts || b.win - a.win);
      return `<div class="iscroll"><table class="itbl"><thead><tr><th>${key}</th><th>role</th><th class="num">attempts</th><th class="num">win</th><th class="num">kept</th><th class="num">failed</th><th class="num">win rate</th><th class="num">new best</th><th class="num">best score</th></tr></thead><tbody>
        ${list.map(g => `<tr><td class="${key === 'shape' ? 'mono' : ''}">${esc(g.key)}</td><td>${[...g.roles].map(r => `<span class="role-pill">${dot(r)}${esc(r)}</span>`).join(' ')}</td><td class="num">${g.attempts}</td><td class="num">${g.win}</td><td class="num">${g.kept}</td><td class="num">${g.failed}</td><td class="num">${Math.round(100 * g.win / g.attempts)}%</td><td class="num">${g.bests}</td><td class="num">${g.score != null ? g.score.toFixed(2) : '—'}</td></tr>`).join('')}</tbody></table></div>`;
    }

    function render() {
      if (!ideas || !ideas.rows.length) { host.innerHTML = '<p class="empty muted">No idea log in this run (ideas.jsonl is missing or empty).</p>'; return; }
      const scrolls = [...host.querySelectorAll('.iscroll')].map(el => el.scrollTop), shown = ideas.rows.filter(visible);
      const body = view === 'rows' ? `<div class="iscroll"><table class="itbl"><thead><tr><th>time</th><th>actor</th><th>parent → node</th><th>move</th><th>change</th><th>outcome</th><th>tokens · hb · score</th><th>status</th><th></th></tr></thead><tbody>${[...shown].reverse().map(rowHtml).join('')}</tbody></table></div>`
        : groupedHtml(shown, view);
      host.innerHTML = `${summaryHtml(ideas.rows)}${filtersHtml(ideas.rows)}${body}<p class="muted small cnt">${shown.length} of ${ideas.rows.length} attempts shown</p>`;
      host.querySelectorAll('[data-bg]').forEach(el => { el.style.background = el.dataset.bg; });
      host.querySelectorAll('[data-width]').forEach(el => { el.style.width = `${el.dataset.width}%`; });
      host.querySelectorAll('.iscroll').forEach((el, i) => { if (scrolls[i]) el.scrollTop = scrolls[i]; });
      if (focusId) { host.querySelector(`.irow[data-id="${CSS.escape(focusId)}"]`)?.scrollIntoView({block: 'center'}); focusId = null; }
    }

    host.addEventListener('click', e => {
      const node = e.target.closest('[data-node]');
      if (node) { e.stopPropagation(); opts.onNode?.(node.dataset.node, {popup: !!node.dataset.popup}); return; }
      const f = e.target.closest('[data-f]');
      if (f) { const set = off[f.dataset.f]; set.has(f.dataset.k) ? set.delete(f.dataset.k) : set.add(f.dataset.k); render(); return; }
      if (e.target.closest('[data-wins]')) { winsOnly = !winsOnly; render(); return; }
      const v = e.target.closest('[data-view]');
      if (v) { view = v.dataset.view; render(); return; }
      const row = e.target.closest('.irow');
      if (row) {
        const id = row.dataset.id;
        open.has(id) ? open.delete(id) : open.add(id);
        row.classList.toggle('open', open.has(id));
        host.querySelector(`.idetail[data-for="${CSS.escape(id)}"]`).hidden = !open.has(id);
        const r = ideas.rows.find(x => x.id === id);
        if (r?.node) opts.onNode?.(r.node, {popup: false, keepTab: true});
      }
    });

    return {
      update(next) { ideas = next || {rows: [], summary: {attempts: 0, roles: {}}}; render(); },
      highlight(id) { if (id === highlighted) return; highlighted = id; host.querySelectorAll('.irow.sel').forEach(el => el.classList.remove('sel')); if (id) host.querySelector(`.irow[data-id="${CSS.escape(id)}"]`)?.classList.add('sel'); },
      focus(id) { highlighted = id; open.add(id); focusId = id; render(); },
    };
  }

  window.IdeasView = {mount, ROLES};
})();
