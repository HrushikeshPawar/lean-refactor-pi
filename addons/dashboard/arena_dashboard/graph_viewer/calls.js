/* Tool-call view: the request (tool, arguments) and the reply exactly as the model received it, read from the run journal.
   The reply is shown line by line in monospace with line numbers. Every line of the recorded text is kept in a `.cl-t` element,
   so the DOM text equals the recorded string; tags, numbers and bars are drawn around it (CSS pseudo-elements or text-free elements).
   Recognised: `## ` sections, the result line, errors with their goal states, warnings, step lines, the heartbeat split header,
   the split lines of the `diagnose` tool (`L35 simp 1295 HB: unify 64%, reduction 21%, elab 12%, instances 2%`), which get a stacked bar
   drawn from the percentages, and the closing note about the traced run (kept in the text, drawn muted and italic). */
(() => {
  const esc = v => String(v ?? '').replace(/[&<>"']/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[ch]));
  const FOLD_AFTER = 40, PEEK = 12;
  const SPLIT = /^L(\d+) (\S*) (\d+) HB: (.+)$/;
  const SHARE = /^(\w+) (\d+)%$/;
  const SPLIT_KINDS = {instances: 'instance', unify: 'unify', simplifier: 'simp', reduction: 'reduce', elab: 'elab'};
  const SPLIT_HEAD = /^(?:\S+: )?where the own heartbeats of its costliest steps go\.$/;
  const NOTE_RE = /^Shares come from a slower traced run\b/;
  const ERROR_RE = /^(?:[\w.\-]+\.e\d+ line \d+:|(?:[\w.\-]+ )?line \d+ error:)/;
  const WARN_RE = /^(?:[\w.\-]+\.w\d+ line \d+:|(?:[\w.\-]+ )?line \d+ warning:|\(\+\d+ more warnings? not shown\))/;
  const STEP_RE = /^s\d+ \d+ tok \d+ HB\b/;

  function parseSplit(line) {
    const m = SPLIT.exec(line);
    if (!m) return null;
    const parts = [];
    for (const piece of m[4].split(', ')) {
      const p = SHARE.exec(piece);
      if (!p || !Object.hasOwn(SPLIT_KINDS, p[1])) return null;
      parts.push({kind: SPLIT_KINDS[p[1]], label: p[1], pct: Number(p[2])});
    }
    return {line: Number(m[1]), head: m[2], hb: Number(m[3]), parts};
  }

  const rows_prev_is_more = (raw, i) => i > 0 && /^\(\+\d+ more warnings? not shown\)/.test(raw[i - 1]);

  // One entry per line of the text, in order. `group` numbers consecutive lines that belong together (an error and its goal state).
  function parse(text) {
    const raw = String(text ?? '').split('\n');
    let group = 0, inResult = false, resultSeen = false;
    return raw.map((line, i) => {
      const row = {n: i + 1, text: line, kind: 'text', group: null};
      if (/^#{2,3} /.test(line)) { row.kind = 'head'; group = 0; inResult = /^## Result\b/.test(line); resultSeen = false; return row; }
      // The breakdown header is the first line of a diagnose result, so it takes the result slot.
      if (SPLIT_HEAD.test(line)) { row.kind = 'splithead'; group = 0; resultSeen = true; return row; }
      const split = parseSplit(line);
      if (split) { row.kind = 'split'; row.split = split; group = 0; return row; }
      if (NOTE_RE.test(line)) { row.kind = 'note'; group = 0; return row; }
      if (inResult && !resultSeen && line.trim()) { row.kind = 'result'; resultSeen = true; return row; }
      if (ERROR_RE.test(line)) { row.kind = 'error'; row.group = ++group; return row; }
      if (/^\(\+\d+ more warnings? not shown\)/.test(line)) { row.kind = 'warning'; row.group = ++group; return row; }
      if (WARN_RE.test(line)) { row.kind = 'warning'; row.group = ++group; return row; }
      if (STEP_RE.test(line)) { row.kind = 'step'; group = 0; return row; }
      if (group && /^\S.*:$/.test(line) && !/^Goal:/.test(line)) group = 0;
      if (group && rows_prev_is_more(raw, i)) group = 0;
      if (group) { row.group = group; row.kind = 'goal'; }
      return row;
    });
  }

  const emph = (kind, line) => {
    const t = esc(line);
    if (kind === 'result') return t.replace(/(score -?\d+(?:\.\d+)?)/g, '<b>$1</b>').replace(/(does not compile|compiles)/g, '<b>$1</b>');
    if (kind === 'step') return t.replace(/(\d+ tok|\d+ HB)/g, '<b>$1</b>');
    return t;
  };
  const TAGS = {error: 'ERROR', warning: 'WARNING'};

  function barHtml(split) {
    // Widths are the shares as given; they need not sum to 100.
    const title = split.parts.map(p => `${p.label} ${p.pct}%`).join(', ');
    return `<span class="sbar" title="${esc(title)}">${split.parts.map(p => `<i class="sk sk-${p.kind}" data-flex="${p.pct}" title="${esc(p.label)} ${p.pct}%"></i>`).join('')}</span>`;
  }
  const legendHtml = () => `<span class="slegend">${Object.entries(SPLIT_KINDS).map(([label, kind]) => `<span><i class="sk sk-${kind}"></i>${label}</span>`).join('')}</span>`;

  function lineHtml(row, hidden) {
    const tag = TAGS[row.kind] ? ` data-tag="${TAGS[row.kind]}"` : '';
    const extra = row.kind === 'split' ? barHtml(row.split) : row.kind === 'splithead' ? legendHtml() : '';
    return `<div class="cl k-${row.kind}${hidden ? ' cfold' : ''}" data-n="${row.n}"${tag}><span class="cl-t">${emph(row.kind, row.text)}</span>${extra}</div>`;
  }

  // Reply text -> HTML. Lines past FOLD_AFTER are in the DOM but hidden until "expand".
  function replyHtml(text) {
    const rows = parse(text), long = rows.length > FOLD_AFTER, peek = long ? PEEK : rows.length;
    const out = [];
    for (let i = 0; i < rows.length;) {
      const g = rows[i].group;
      if (g == null) { out.push(lineHtml(rows[i], long && i >= peek)); i++; continue; }
      let j = i;
      while (j < rows.length && rows[j].group === g) j++;
      out.push(`<div class="cgrp k-${rows[i].kind}">${rows.slice(i, j).map((r, k) => lineHtml(r, long && i + k >= peek)).join('')}</div>`);
      i = j;
    }
    const counts = {error: 0, warning: 0};
    for (const r of rows) if (counts[r.kind] != null) counts[r.kind]++;
    const note = (counts.error ? `<span class="tag small bad">${counts.error} error${counts.error === 1 ? '' : 's'}</span> ` : '') + (counts.warning ? `<span class="tag small warn">${counts.warning} warning${counts.warning === 1 ? '' : 's'}</span> ` : '');
    const toggle = long ? `<button type="button" class="cfold-btn" data-expand data-more="${rows.length - peek}">expand (${rows.length - peek} more lines)</button>` : '';
    return `<div class="creply${long ? ' folded' : ''}" data-lines="${rows.length}"><div class="creply-head">${note}<span class="muted small">${rows.length} line${rows.length === 1 ? '' : 's'}</span> ${toggle}</div><div class="cbody">${out.join('') || '<span class="muted">(empty reply)</span>'}</div></div>`;
  }

  // The arguments: one row per key; a multi-line string (code, a draft) is a numbered monospace block, the rest compact JSON.
  function argsHtml(args) {
    if (args == null || (typeof args === 'object' && !Object.keys(args).length)) return '<span class="muted">no arguments</span>';
    if (typeof args !== 'object') return replyHtml(String(args));
    return `<dl class="cargs">${Object.entries(args).map(([k, v]) => {
      const strings = Array.isArray(v) && v.length && v.every(x => typeof x === 'string' && x.includes('\n'));
      const body = typeof v === 'string' && v.includes('\n') ? replyHtml(v) : strings ? v.map((x, i) => `<div class="muted small">[${i}]</div>${replyHtml(x)}`).join('')
        : `<code>${esc(typeof v === 'string' ? v : JSON.stringify(v, null, 1))}</code>`;
      return `<dt>${esc(k)}</dt><dd>${body}</dd>`;
    }).join('')}</dl>`;
  }

  function html(call, opts = {}) {
    if (!call) return '';
    if (call.missing) return '<p class="muted">This call is not in the run journal.</p>';
    const tags = [call.is_error ? '<span class="tag small bad">tool error</span>' : '', call.trimmed ? '<span class="tag small warn">trimmed for the model</span>' : ''].join(' ');
    const untrimmed = call.trimmed ? `<details class="cuntrimmed"><summary>Untrimmed result (before trimming)</summary>${replyHtml(call.untrimmed)}</details>` : '';
    return `<section class="call"><header class="call-h"><b class="mono">${esc(call.name)}</b> <span class="muted mono small" title="${esc(call.tool_call_id)}">${esc(String(call.tool_call_id ?? '').slice(0, 24))}</span> ${tags}${opts.extra || ''}</header>
      <h4 class="sub-h">Request</h4>${argsHtml(call.args)}
      <h4 class="sub-h">Reply <span class="muted small">exactly what the model received</span></h4>${replyHtml(call.delivered)}${untrimmed}${call.footer ? `<h4 class="sub-h">Footer</h4>${replyHtml(call.footer)}` : ''}</section>`;
  }

  // Segment widths come from data-flex (inline styles are blocked by the page policy; the CSSOM is not).
  function bind(root) {
    root.querySelectorAll('[data-flex]').forEach(el => { el.style.flexGrow = el.dataset.flex; });
    root.querySelectorAll('[data-expand]').forEach(btn => {
      btn.onclick = () => {
        const box = btn.closest('.creply'), open = box.classList.toggle('open');
        btn.textContent = open ? 'collapse' : `expand (${btn.dataset.more} more lines)`;
      };
    });
  }

  const api = {parse, parseSplit, replyHtml, argsHtml, html, bind, FOLD_AFTER};
  if (typeof module !== 'undefined') module.exports = api;
  if (typeof window !== 'undefined') window.CallView = api;
})();
