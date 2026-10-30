/* Node popup: one component for every kind of graph item (root, draft, merge, sketch, failed compile, scratch).
   A header, then four groups: Idea, Result, Structure, Proof. app.js hands in a context `c` (see popupContext there).
   Everything shown comes from run files; a field a run did not record is hidden or said to be missing, never invented. */
(() => {
  const esc = v => String(v ?? '').replace(/[&<>"']/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[ch]));
  const mmss = s => s == null ? '' : `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const tag = (text, kind = '') => `<span class="tag ${kind}">${esc(text)}</span>`;
  const facts = rows => `<dl class="facts">${rows.filter(r => r && r[1] != null).map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>`;
  const none = text => `<span class="muted">${esc(text)}</span>`;
  const group = (n, title, hint, body) => `<div class="card grp"><h3><span class="gnum">${n}</span>${title}${hint ? `<span class="muted small ghint">${hint}</span>` : ''}</h3>${body}</div>`;

  // A signed difference; green when it is an improvement. Tokens and heartbeats: lower is better; score: higher.
  function delta(value, base, lowerBetter, digits = 0) {
    if (value == null || base == null) return '<span class="muted">n/a</span>';
    const d = value - base;
    if (d === 0) return '<span class="muted">±0</span>';
    const text = `${d > 0 ? '+' : '−'}${Math.abs(d).toFixed(digits)}`;
    return `<span class="dlt ${(d < 0) === lowerBetter ? 'good' : 'bad'}">${text}</span>`;
  }
  const kindOf = (it, c) => it.kind === 'scratch' ? 'scratch' : it.kind === 'probe' ? (it.status === 'skeleton' ? 'sketch' : it.status === 'fail' ? 'failed' : 'probe')
    : it.origin === 'reference' || (!it.parents?.length && !c.ideaFor(it)) ? 'root' : it.origin === 'auto_merge' ? 'merge' : 'draft';
  const KIND_TEXT = {root: 'Root · reference', draft: 'Draft', merge: 'Merge', sketch: 'Sketch (sorry)', failed: 'Failed compile', probe: 'Compiled probe', scratch: 'Scratch experiment'};
  const KIND_CLASS = {root: 'root', failed: 'failed', sketch: 'sketch', scratch: 'scratch'};

  function parents(it, c) {
    const named = it.named_parent || it.parents?.[0] || null;
    const measured = it.measured_parent && it.measured_parent !== named ? it.measured_parent : null;
    return {named, measured, similarity: it.measured_similarity};
  }
  const pct = x => x == null ? '' : `${Math.round(100 * x)}% similar`;

  function header(it, c, kind) {
    const row = c.ideaFor(it), isProbe = it.kind === 'probe', isScratch = it.kind === 'scratch';
    const best = c.bestId && it.id === c.bestId;
    const actor = isScratch ? c.actorOf(it) : row?.actor || c.actorOf(it);
    const model = c.modelOf(actor);
    const t = isScratch ? (it.ts && c.runStart ? it.ts - c.runStart : null) : row?.t ?? (it.edge?.ts && c.runStart ? it.edge.ts - c.runStart : null);
    const actorChip = kind === 'root' ? `<span class="actor-chip"><i class="sw dot" data-bg="${c.actorColor('sol')}"></i><b>${esc(c.actorName('sol'))}</b> <span class="muted">· ${esc(model)} (pinned reference)</span></span>`
      : `<span class="actor-chip"><i class="sw dot" data-bg="${c.actorColor(actor)}"></i><b>${esc(c.actorName(actor))}</b> <span class="muted">· ${esc(c.modelOf(actor))}</span></span>`;
    const timeText = t == null ? '' : ` <span class="muted">· ${mmss(t)} into run${isScratch && it.elapsed_ms != null ? ` · ran ${esc(it.elapsed_ms)} ms` : ''}</span>`;
    let title, status = '', rel = '';
    if (isScratch) {
      title = `Scratch ${esc(it.index)} <span class="muted mono small" title="${esc(it.experiment_id || '')}">${esc(String(it.experiment_id || it.code_sha256 || '').slice(0, 12))}</span>`;
      status = `${tag(it.outcome || it.phase || 'accepted', c.scratchResult(it) === 'ok' ? 'good' : c.scratchResult(it) === 'failed' ? 'bad' : '')} ${it.promotion?.state ? tag(it.promotion.state.replace('_', ' ') + (it.promotion.reason ? `: ${it.promotion.reason}` : '')) : ''}`;
      const anchor = it.parents?.[0];
      const why = /unanchored; attached to current best/.test(it.anchorNote || '') ? 'no `from` was given, so it sits beside the best verified proof'
        : /parent of promoted/.test(it.anchorNote || '') ? 'it sits under the parent of the node it was promoted into' : (it.anchorNote || '');
      rel = `<div class="ph-line rel"><span class="rel-k">attached to</span> ${anchor ? c.goBtn(anchor) : none('nothing')} <span class="muted small">${esc(why)}</span></div>`;
    } else {
      title = `${isProbe ? 'Probe ' : ''}${esc(c.label(it.id))} <span class="muted">${esc(it.id.slice(0, 8))}</span>${it.origin === 'auto_merge' ? ' <span class="merge-mark">⊕ merge</span>' : ''}`;
      const st = c.stat(it);
      status = it.kind === 'probe' ? tag(it.status === 'fail' ? `failed · ${it.errors ?? '?'} error${it.errors === 1 ? '' : 's'}` : it.status === 'skeleton' ? 'skeleton · sorry' : 'compiled', `st-tag st-${st}`)
        : kind === 'root' ? tag('full (pinned reference)', `st-tag st-${st}`) : tag(st === 'verified' ? 'full · verified' : c.statusLabel(st), `st-tag st-${st}`);
      if (best) status += ' <span class="tag best-tag">★ best verified</span>';
      const p = parents(it, c), bits = [];
      const filed = it.filed_under;
      if (p.named) bits.push(`<span class="rel-k">${isProbe && it.status === 'skeleton' && it.salvaged_from ? 'salvaged from' : 'made from'}</span> ${c.goBtn(p.named)}<span class="muted small"> ${isProbe && it.salvaged_from ? '' : '(named with `from`)'}</span>`);
      else if (filed) bits.push(`<span class="rel-k">filed under</span> ${c.goBtn(filed)}`);
      if (p.measured) bits.push(`<span class="rel-k">closest saved</span> ${c.goBtn(p.measured)}<span class="muted small"> (measured${p.similarity != null ? `, ${pct(p.similarity)}` : ''})</span>`);
      if (isProbe && it.status === 'fail' && it.salvage?.sketch_id && c.itemOf(it.salvage.sketch_id)) bits.push(`<span class="rel-k">salvaged into</span> ${c.goBtn(it.salvage.sketch_id)}`);
      if (kind === 'root') {
        const kids = (it.children || []).map(c.goBtn).join(' '), probes = (c.probeKids(it.id)).map(c.goBtn).join(' ');
        bits.push(`<span class="rel-k">children</span> ${kids || none('none')} ${probes ? `<span class="rel-k">probes</span> ${probes}` : ''}`);
      }
      rel = bits.length ? `<div class="ph-line rel">${bits.join(' ')}</div>` : '';
    }
    return `<div class="card sumcard phead"><h2>${title}</h2>
      <div class="tags"><span class="tag kind-tag ${KIND_CLASS[kind] || ''}">${KIND_TEXT[kind]}</span>${status}</div>
      <div class="ph-line">${actorChip}${timeText}</div>${rel}</div>`;
  }

  function ideaGroup(it, c, kind, row) {
    if (it.kind === 'scratch') {
      const near = c.ideaRows().filter(r => r.actor === it.actor_id && r.ts <= (it.ts || Infinity)).at(-1);
      return group(1, 'Idea', 'what the actor tried', facts([
        it.note ? ['Note', esc(it.note)] : null,
        ['Idea row', `none: scratch trials are not logged as ideas${near ? `; the nearest one from this actor is <button type="button" class="node-ref-btn" data-idea="${esc(near.id)}">${esc(near.id)} ↗ Ideas tab</button>` : ''}`]]));
    }
    if (!row) return '';
    const salv = row.kind === 'salvaged_from';
    const cards = row.cards?.length ? row.cards.map(x => `<span class="tag card-chip" title="shown via ${esc(x.how)} at ${mmss(x.t)}, best was ${esc(x.best)}">${esc(x.card)}</span>`).join(' ') : none('none shown before this attempt');
    return group(1, 'Idea', 'what the actor tried, and why', facts([
      ['Move', `<b>${esc(row.move || '')}</b>`],
      ['When', row.when ? esc(row.when) : none('not given')],
      ['Kind', salv ? `salvaged from ${c.goBtn(c.byNodeLabel(row.parent))}` : 'structure change'],
      row.shape_text ? ['Shape', `<span class="mono">${esc(row.shape_text)}</span>`] : null,
      ['Made by', row.harness ? 'the harness (automatic salvage)' : 'the agent'],
      ['Cards shown', cards],
      ['Idea row', `<button type="button" class="node-ref-btn" data-idea="${esc(row.id)}">${esc(row.id)} ↗ Ideas tab</button>`]]));
  }

  // Lines added and removed against a parent, counted from the two proofs.
  function lineCounts(a, b) {
    const x = new Set(String(a ?? '').split('\n')), y = new Set(String(b ?? '').split('\n'));
    const added = String(b ?? '').split('\n').filter(l => !x.has(l)).length, removed = String(a ?? '').split('\n').filter(l => !y.has(l)).length;
    return {added, removed};
  }

  function resultGroup(it, c, kind, row) {
    if (it.kind === 'scratch') return scratchResult(it, c);
    const p = parents(it, c), pn = p.named ? c.itemOf(p.named) : null, pm = p.measured ? c.itemOf(p.measured) : null, best = c.bestItem;
    const tok = it.tokens, hb = it.heartbeat, score = it.local_proxy;
    const isBest = best && it.id === best.id;
    const cols = [['this', null]];
    const head = ['', 'this'];
    if (pn) head.push(`vs ${kind === 'sketch' ? 'parent' : 'named'} ${esc(c.label(pn.id))}${kind === 'sketch' ? ' (measured)' : ''}`);
    if (pm) head.push(`vs measured ${esc(c.label(pm.id))}`);
    if (best && kind !== 'root') head.push(`vs run best ${esc(c.label(best.id))}`);
    const cell = (value, getter, lower, digits) => {
      const out = [`<td><b>${value ?? '—'}</b></td>`];
      if (pn) out.push(`<td>${delta(value, getter(pn), lower, digits)}</td>`);
      if (pm) out.push(`<td>${delta(value, getter(pm), lower, digits)}</td>`);
      if (best && kind !== 'root') out.push(`<td>${isBest ? '<span class="tag good">best</span>' : delta(value, getter(best), lower, digits)}</td>`);
      return out.join('');
    };
    const unscored = it.kind === 'probe';
    const rows = [`<tr><td class="rl">Tokens</td>${cell(tok, x => x.tokens, true, 0)}</tr>`];
    if (hb != null || !unscored) rows.push(`<tr><td class="rl">Heartbeats</td>${cell(hb, x => x.heartbeat, true, 0)}</tr>`);
    else rows.push(`<tr><td class="rl">Heartbeats</td><td colspan="${head.length - 1}" class="muted">${it.status === 'skeleton' ? 'sketch: not measured' : 'not measured: the compile failed'}</td></tr>`);
    if (!unscored) rows.push(`<tr><td class="rl">Score</td>${cell(score != null ? Number(score.toFixed(2)) : null, x => x.local_proxy, false, 2)}</tr>`);
    else rows.push(`<tr><td class="rl">Score</td><td colspan="${head.length - 1}" class="muted">no score: a probe is a quick compile and is not evaluated</td></tr>`);
    const table = `<table class="rtab"><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr>${rows.join('')}</table>`;
    const out = [];
    const outcomeBadge = row ? `<span class="badge wrap ${row.closed ? 'good' : row.status === 'failed' ? 'bad' : 'mid'}" title="${esc(row.outcome)}">${esc(row.outcome)}</span>${row.new_best ? ' <span class="badge good">new best</span>' : ''}` : null;
    out.push(['Outcome', outcomeBadge]);
    if (kind === 'draft' || kind === 'merge') {
      if (pn) {
        const lc = lineCounts(pn.proof, it.proof);
        out.push(['Delivered', `${lc.added} lines added, ${lc.removed} removed${row?.steps?.length ? ` · <span class="mono small">steps ${esc(row.steps.join(','))}</span>` : ''}`]);
      }
      out.push(['Checks', c.verificationHtml(it)]);
      out.push(['Evaluations', it.evaluations.map(e => `<span class="muted small">#${e.number} ${esc(e.mode)}</span>`).join(' ') + ' ' + Object.entries(c.bestEval(it)?.result.compat || {}).map(([v, r]) => tag(`${v} ${r.passed ? '✓' : '✗'}`, r.passed ? 'good' : 'bad')).join(' ')]);
    }
    if (kind === 'root') out.push(['Role', 'pinned original reference; every delta is measured against it']);
    let errors = '';
    if (kind === 'failed') errors = errorList(it);
    if (kind === 'sketch') out.push(['Open goals', `<span>${it.goals} open ${it.goals === 1 ? 'goal' : 'goals'} left as <span class="mono">sorry</span>. A sketch compiles; it has no score because it is not evaluated.</span>`]);
    return group(2, 'Result', kind === 'root' ? '' : 'deltas: green is better', table + facts(out) + errors);
  }

  function errorList(p) {
    const list = p.errors_full || [];
    if (!list.length) return p.headlines?.length ? p.headlines.map(h => `<p class="hyp">${esc(h)}</p>`).join('') : '';
    return `<h4 class="sub-h">Lean errors (${list.length}) <span class="muted small">all of them, with the offending proof line</span></h4>` + list.map(e => {
      const [head, ...rest] = String(e.message || '').split('\n');
      return `<div class="err-item"><div><span class="tag small bad">line ${esc(e.file_line)}</span> <span class="muted small">proof line ${esc(e.line)}:${esc(e.column)}</span> <b>${esc(head)}</b></div>
        ${e.source ? `<pre class="errsrc lean">${window.LeanHL ? window.LeanHL.line(String(e.source), {block: 0}) : esc(e.source)}</pre>` : ''}
        ${rest.length ? `<details><summary class="muted small">has type / expected</summary><pre class="wrap">${esc(rest.join('\n'))}</pre></details>` : ''}</div>`;
    }).join('');
  }

  function scratchResult(x, c) {
    const rows = [['Outcome', `${tag(x.outcome || '?', c.scratchResult(x) === 'ok' ? 'good' : c.scratchResult(x) === 'failed' ? 'bad' : '')} ${x.promotion?.state ? tag(`${x.promotion.state.replace('_', ' ')}: ${x.promotion.reason || x.outcome || ''}`) : ''}`],
      ['Checks', [`validity: ${x.validity ?? '?'}`, `compat: ${x.compatibility ?? '?'}`, `cold: ${x.cold ?? '?'}`].map(t => tag(t)).join(' ')]];
    const promo = x.promotion;
    if (promo?.node) {
      const to = c.byNodeLabel(promo.node);
      rows.push(['Promotion', promo.state === 'promoted' ? `promoted into ${to ? c.goBtn(to) : esc(promo.node)}` : `filed as probe ${to ? c.goBtn(to) : esc(promo.node)} instead; not promoted to a draft`]);
    } else if (promo?.state) rows.push(['Promotion', esc(promo.state)]);
    if (x.headline) rows.push(['Diagnostics', `<span class="wrapnote">${esc(x.headline)}</span>`]);
    return group(2, 'Result', '', facts(rows));
  }

  function structureGroup(it, c, kind, row) {
    if (it.kind === 'scratch') return '';
    const rows = [];
    if (row?.steps?.length) rows.push(['Step tried', esc(row.steps.join(', '))]);
    if (kind === 'draft' || kind === 'merge') rows.push(['Holes', it.holes?.length ? `${it.holes.length} open` : '0 (closed proof)']);
    const label = [it.route, it.origin && it.origin !== 'model' ? `origin ${it.origin}` : (it.kind === 'probe' ? null : 'origin model')].filter(Boolean);
    if (it.label || label.length) rows.push(['Label', esc([it.route, it.label && it.label !== it.route ? it.label : null, ...(label.slice(1))].filter(Boolean).join(' · '))]);
    if (kind !== 'root') {
      if (it.kind !== 'probe') {
        rows.push(['Children', it.children?.length ? it.children.map(c.goBtn).join(' ') : none('none')]);
      }
      const probes = c.probeKids(it.id);
      if (it.kind !== 'probe') rows.push(['Probes', probes.length ? probes.map(c.goBtn).join(' ') : none('none')]);
      else if (probes.length) rows.push(['Probes under it', probes.map(c.goBtn).join(' ')]);
      const scratch = c.scratchFor(it);
      if (scratch.length) rows.push(['Scratch', scratch.map(x => `${c.goBtn(x.id)} <span class="muted small">anchored here</span>`).join(' ')]);
    } else {
      rows.push(['Children', it.children?.length ? it.children.map(c.goBtn).join(' ') : none('none')]);
      const probes = c.probeKids(it.id);
      rows.push(['Probes', probes.length ? probes.map(c.goBtn).join(' ') : none('none')]);
    }
    let body = facts(rows);
    if (kind === 'sketch' || kind === 'failed') body += salvageHtml(it, c, kind);
    if (kind === 'sketch') body += holesHtml(it);
    if (kind === 'root') return group(3, 'Structure', '', body + '<p class="muted small">Idea, holes, evaluations and attempt fields are hidden because a reference proof has none.</p>');
    if (kind === 'draft' || kind === 'merge') {
      body += c.attemptsHtml(it.attempts, it.evaluations) + c.derivationsHtml(it.alternate_derivations, 'Alternate derivations');
      const chain = c.ancestry(it), FOLD = 8;
      const line = n => `<div class="eval-line">${c.goBtn(n.id, n.id === it.id)}<span class="tag ${n.kind === 'probe' ? (n.status === 'fail' ? 'bad' : '') : n.status === 'full' ? 'good' : n.status === 'fail' ? 'bad' : ''}">${esc(n.kind === 'probe' ? (n.status === 'fail' ? 'probe fail' : 'probe') : c.status(n))}</span><span>${esc(n.tokens ?? '?')} tok · ${n.heartbeat != null ? `${esc(n.heartbeat)} hb` : 'not scored'}${n.local_proxy != null ? ` · ${esc(n.local_proxy.toFixed(2))}` : ''}</span></div>`;
      body += `<h4 class="sub-h">Ancestry (${chain.length})</h4><div class="evals foldlist">${chain.map((n, i) => i < FOLD ? line(n) : line(n).replace('class="eval-line"', 'class="eval-line more" hidden')).join('')}</div>${chain.length > FOLD ? `<button type="button" class="linkish" data-showall>show all ${chain.length}</button>` : ''}`;
      body += `<button type="button" data-collapse="${esc(it.id)}">${c.isCollapsed(it.id) ? 'Expand descendants' : 'Collapse descendants'}</button>`;
    }
    return group(3, 'Structure', '', body);
  }

  function salvageHtml(it, c, kind) {
    const s = it.salvage;
    if (!s) return '';
    const rounds = (s.rounds || []).map(r => `<tr><td>${esc(r.round)}</td><td>${esc(r.errors)}</td><td>${esc((r.strategies || []).join(', '))}</td></tr>`).join('');
    const into = s.sketch_id && c.itemOf(s.sketch_id) ? c.goBtn(s.sketch_id) : '';
    return `<h4 class="sub-h">Salvage rounds <span class="muted small">${esc(s.compiles ?? '?')} compiles · ${esc(s.seconds ?? '?')} s · status ${esc(s.status)}</span></h4>
      <table class="rtab"><tr><th>round</th><th>errors left</th><th>strategies</th></tr>${rounds}</table>
      ${s.kept != null ? `<p>Kept <b>${Math.round(100 * s.kept)}%</b> of the original lines in the sketch ${into}.</p>` : ''}`;
  }

  function holesHtml(p) {
    if (!p.holes?.length) return '';
    const rows = p.holes.map(h => `<tr><td>${esc(h.id)}</td><td>${h.goal ? esc(h.goal.slice(0, 90)) : '<span class="muted">goal text not recorded</span>'}</td><td>${esc(h.status)}</td><td>${h.fills?.length ? esc(h.fills.join(', ')) : '<span class="muted">none</span>'}</td></tr>`).join('');
    return `<table class="rtab holes"><tr><th>hole</th><th>goal</th><th>status</th><th>fills</th></tr>${rows}</table>${p.first_goal ? `<details><summary>First goals in full</summary><pre class="wrap lean">${esc(p.first_goal)}</pre></details>` : ''}`;
  }

  // The proof with line numbers; `marks` maps a proof line to a note shown under it (Lean errors); `sorry` is highlighted by the lexer.
  function proofBox(text, marks = new Map()) {
    const L = window.LeanHL, state = {block: 0};
    return `<div class="diff proofbox">${String(text ?? '').split('\n').map((line, i) => {
      const note = marks.get(i + 1);
      return `<div class="diff-row ${note ? 'del' : 'same'}"><span class="diff-gutter">${i + 1}</span><span class="diff-gutter"></span><span class="diff-sign"></span><span class="diff-text">${L ? L.line(line, state) : esc(line)}</span></div>${note ? `<div class="diff-row err-note"><span class="diff-gutter"></span><span class="diff-gutter"></span><span class="diff-sign">!</span><span class="diff-text">${esc(note)}</span></div>` : ''}`;
    }).join('')}</div>`;
  }

  function proofTabs(it, c, kind) {
    if (it.kind === 'scratch') {
      const code = it.code != null ? proofBox(it.code) : '<p class="muted">Code is loading…</p>';
      return group(3, 'Code', '', `<div class="tpanel">${code}</div><p class="muted small ids">actor <span title="${esc(it.actor_id)}">${esc(String(it.actor_id || '').slice(0, 12))}…</span> · session <span title="${esc(it.session_id)}">${esc(String(it.session_id || '').slice(0, 12))}…</span> · call <span title="${esc(it.tool_call_id)}">${esc(it.tool_call_id || '')}</span> · full id on hover</p>`);
    }
    const p = parents(it, c), tabs = [['proof', 'Proof']];
    const pn = p.named ? c.itemOf(p.named) : null, pm = p.measured ? c.itemOf(p.measured) : null;
    if (pn) tabs.push(['dnamed', `Diff vs ${kind === 'sketch' ? '' : 'named '}${c.label(pn.id)}`]);
    if (pm) tabs.push(['dmeas', `Diff vs measured ${c.label(pm.id)}`]);
    if (it.kind !== 'probe' && kind !== 'root') tabs.push(['lean', 'Lean feedback']);
    if (kind !== 'root') tabs.push(['calls', 'Calls']);
    return group(kind === 'root' ? 3 : 4, 'Proof', '', `<nav class="dtabs">${tabs.map(([id, label]) => `<button type="button" data-t="${id}" aria-selected="false">${esc(label)}</button>`).join('')}</nav><div class="tpanel" id="ptab"></div>`);
  }

  function render(it, c) {
    const kind = kindOf(it, c), row = it.kind === 'scratch' ? null : c.ideaFor(it);
    const parts = [header(it, c, kind)];
    if (kind !== 'root') parts.push(ideaGroup(it, c, kind, row));
    parts.push(resultGroup(it, c, kind, row), structureGroup(it, c, kind, row), proofTabs(it, c, kind));
    // Group numbers follow the groups actually shown.
    let n = 0;
    return `<div class="side popup">${parts.filter(Boolean).join('').replace(/<span class="gnum">\d<\/span>/g, () => `<span class="gnum">${++n}</span>`).replace(/^/, '')}</div>`;
  }

  function showTab(root, it, c, kind, id) {
    const box = root.querySelector('#ptab'); if (!box) return;
    root.querySelectorAll('[data-t]').forEach(b => b.setAttribute('aria-selected', String(b.dataset.t === id)));
    const p = parents(it, c);
    const diffAgainst = ref => {
      const other = c.itemOf(ref);
      box.innerHTML = `<div class="diff-controls"><label><input type="checkbox" id="diff-all"> Show unchanged lines</label></div><div class="diff" id="diff"></div>`;
      const paint = () => { box.querySelector('#diff').innerHTML = c.diff(other?.proof ?? '', it.proof, box.querySelector('#diff-all').checked); };
      box.querySelector('#diff-all').onchange = paint; paint();
    };
    if (id === 'proof') {
      const marks = new Map((it.errors_full || []).filter(e => e.line != null).map(e => [e.line, String(e.message || '').split('\n')[0]]));
      box.innerHTML = proofBox(it.proof, marks);
    } else if (id === 'dnamed') diffAgainst(p.named);
    else if (id === 'dmeas') diffAgainst(p.measured);
    else if (id === 'lean') c.leanFeedback(it, box);
    else if (id === 'calls') c.loadCalls(it, box);
  }

  function bind(root, it, c) {
    const kind = kindOf(it, c);
    root.querySelectorAll('[data-go]').forEach(el => el.onclick = () => c.select(el.dataset.go));
    root.querySelectorAll('[data-idea]').forEach(el => el.onclick = () => c.openIdea(el.dataset.idea));
    root.querySelectorAll('[data-showall]').forEach(b => b.onclick = () => {
      const open = b.previousElementSibling.classList.toggle('open');
      b.previousElementSibling.querySelectorAll('.more').forEach(x => { x.hidden = !open; });
      b.textContent = open ? 'show fewer' : `show all ${b.previousElementSibling.children.length}`;
    });
    root.querySelectorAll('[data-collapse]').forEach(el => el.onclick = () => c.toggleCollapse(el.dataset.collapse));
    root.querySelectorAll('[data-t]').forEach(b => b.onclick = () => showTab(root, it, c, kind, b.dataset.t));
    const first = root.querySelector('[data-t]');
    if (first) {
      const p = parents(it, c);
      showTab(root, it, c, kind, root.querySelector('[data-t="dnamed"]') && kind !== 'sketch' && kind !== 'failed' ? 'dnamed' : 'proof');
    }
  }

  // One line for the side tab: what the node is, its numbers, and the button that opens the modal.
  function summary(it, c) {
    const kind = kindOf(it, c), isScratch = it.kind === 'scratch', isProbe = it.kind === 'probe';
    const name = isScratch ? `Scratch ${esc(it.index)}` : `${isProbe ? 'Probe ' : ''}${esc(c.label(it.id))}`;
    const nums = isScratch || isProbe ? '' : ` · ${esc(it.tokens ?? '?')} tok · ${it.heartbeat != null ? esc(it.heartbeat) + ' hb' : 'not scored'}${it.local_proxy != null ? ' · ' + esc(it.local_proxy.toFixed(2)) : ''}`;
    return `<div class="card nsum"><div><b>${name}</b> <span class="tag kind-tag ${KIND_CLASS[kind] || ''}">${KIND_TEXT[kind]}</span><span class="muted small">${nums}</span></div><button type="button" data-open-modal>open details</button></div>`;
  }

  window.NodePopup = {render, bind, kindOf, delta, summary};
})();
