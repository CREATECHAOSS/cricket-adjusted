// The Stat Machine page. assets/stat-machine-core.js has the sums and wording; window.STAT_MACHINE_DATA the files' addresses.
(function () {
  'use strict';
  const C = StatMachineCore, FORMATS = [['TEST', 'Tests'], ['ODI', 'ODIs'], ['T20', 'T20s']], ROLES = [['bat', 'Batters'], ['bowl', 'Bowlers']], NAMES = Object.fromEntries([...FORMATS, ...ROLES]);
  const $ = (id) => document.getElementById(id), dark = matchMedia('(prefers-color-scheme: dark)');
  function make(tag, props, ...kids) {
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') e.style.cssText = v; else if (k in e) e[k] = v; else e.setAttribute(k, v);
    }
    e.append(...kids.flat().filter((x) => x != null && x !== false));
    return e;
  }
  const get = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
  const colour = (name) => getComputedStyle($('sm')).getPropertyValue(name).trim();
  const matches = (n) => `${C.whole(n)} match${n === 1 ? '' : 'es'}`;
  let page, map, men = {}, at = {format: 'T20', role: 'bat'}, who = {};
  const key = () => `${at.format}-${at.role}`, group = () => page.groups[key()];
  const usual = () => (at.role === 'bat' ? 'average and strike rate' : 'average and economy rate');
  const plural = () => `${at.format === 'TEST' ? 'Test' : at.format} ${NAMES[at.role].toLowerCase()}`;

  // A canvas as wide as its box, sharp on any screen
  function sheet(canvas, width, height) {
    const k = Math.min(3, window.devicePixelRatio || 1), g = canvas.getContext('2d');
    canvas.width = Math.round(width * k); canvas.height = Math.round(height * k); canvas.style.height = height + 'px';
    g.setTransform(k, 0, 0, k, 0, 0);
    return g;
  }

  // ---- The specks: one for every question, in the order the machine wrote them ----
  function specks() {
    const box = $('sm-specks'), all = (r) => page.law.reduce((a, x) => [a[0] + x[r].n, a[1] + x[r].lit.length], [0, 0]);
    const col = (r) => {
      const [n, lit] = all(r);
      return make('div', {}, make('h3', {}, `${NAMES[r]}: ${C.whole(lit)} of ${C.whole(n)} lit`), page.law.filter((x) => x[r].n).map((x) => {
        const canvas = make('canvas', {role: 'img', 'aria-label': `${x.name}: ${x[r].lit.length} of ${C.whole(x[r].n)} questions lit`});
        canvas.band = x[r];
        return make('figure', {}, make('figcaption', {}, x.name, make(x[r].lit.length ? 'b' : 'b.is-none', {}, x[r].lit.length ? `${x[r].lit.length} of ${C.whole(x[r].n)}` : `none of ${C.whole(x[r].n)}`)), canvas);
      }));
    };
    box.replaceChildren(make('div.sm-field', {}, ROLES.map(([r]) => col(r))));
    paintSpecks();
  }
  function paintSpecks() {
    for (const canvas of $('sm-specks').querySelectorAll('canvas')) {
      const {n, lit} = canvas.band, width = canvas.clientWidth, cell = width < 420 ? 3 : 3.5, across = Math.floor(width / cell), g = sheet(canvas, width, Math.ceil(n / across) * cell + 2);
      const xy = (i) => [i % across * cell, Math.floor(i / across) * cell + 1];
      g.fillStyle = '#2a3b52';
      for (let i = 0; i < n; i++) g.fillRect(...xy(i), cell - 1.2, cell - 1.2);
      g.fillStyle = 'rgba(255,196,107,.22)';
      for (const i of lit) { const [x, y] = xy(i); g.beginPath(); g.arc(x + cell / 2 - .6, y + cell / 2 - .6, cell * 1.15, 0, 7); g.fill(); }
      g.fillStyle = '#ffc46b';
      for (const i of lit) { const [x, y] = xy(i); g.fillRect(x - .3, y - .3, cell - .6, cell - .6); }
    }
  }

  // ---- The bar that chooses a format and a role ----
  function bar() {
    const seg = (list, part, label) => make('div.tc-seg', {role: 'group', 'aria-label': label}, list.map(([k, name]) => make('button', {type: 'button', 'aria-pressed': String(at[part] === k), onclick: () => { at = {...at, [part]: k}; choose(); $('sm-bar').querySelectorAll('button').forEach((b) => { if (b.textContent === name) b.focus({preventScroll: true}); }); }}, name)));
    $('sm-bar').replaceChildren(seg(FORMATS, 'format', 'Format'), seg(ROLES, 'role', 'Role'), make('p', {}, 'for the next four sections'));
  }

  // ---- A dot with its range ----
  const track = (lo, mid, hi, ...more) => make('div.sm-track', {}, more, make('i', {style: `left:${lo}%;width:${hi - lo}%`}), make('u', {style: `left:${mid}%`}));

  // ---- One player ----
  async function player(i) {
    const k = key(), late = !men[k];
    men[k] = men[k] || await get(STAT_MACHINE_DATA.men[k]);
    if (k !== key()) return;
    if (late) hits();                                          // a name typed while the list was on its way
    const m = men[k], g = group();
    if (i == null) i = who[k] == null ? m.balls.indexOf(Math.max(...m.balls)) : who[k];
    who[k] = i;
    const rows = C.profile(m, g.rungs, i), clear = rows.filter((r) => r.clear).length, spot = (x) => Math.max(0, Math.min(100, 50 + x / 3.6 * 50));
    $('sm-man').replaceChildren(
      make('div.sm-head', {}, make('h3.tc-h3', {}, m.names[i]), make('p.tc-note', {}, `${plural()[0].toUpperCase()}${plural().slice(1)}, ${m.first[i]}–${m.last[i]}, ${C.whole(m.balls[i])} balls. ${clear ? `Clearly different from the usual on ${clear} of ${rows.length}.` : 'Nothing here clearly sets him apart from the usual.'}`)),
      make('dl.sm-rows', {}, rows.map((r, j) => make(r.clear ? 'div.sm-row.is-clear' : 'div.sm-row', {}, make('dt', {}, r.name, make('small', {}, `${C.show(g.rungs[j], r.value)}${g.rungs[j].unit === '%' ? '%' : ' ' + g.rungs[j].unit}`)),
        make('dd', {}, track(spot(r.lo), spot(r.e), spot(r.hi)), make('div.sm-ends', {'aria-hidden': 'true'}, make('span', {}, g.rungs[j].bottom), make('span', {}, g.rungs[j].top))), make('dd', {}, r.says)))));
    $('sm-live').textContent = `${m.names[i]}, ${plural()}`;
  }
  function hits() {
    const box = $('sm-hits'), typed = $('sm-find').value, m = men[key()];
    if (!typed.trim() || !m) { box.hidden = true; return; }
    const found = C.find(m, typed);
    box.replaceChildren(...(found.length ? found.map((i) => make('button', {type: 'button', onclick: () => pick(i)}, m.names[i], make('small', {}, `${m.first[i]}–${m.last[i]}`))) : [make('p', {}, `No ${plural()} by that name with enough balls.`)]));
    box.hidden = false;
  }
  function pick(i) {
    $('sm-hits').hidden = true; $('sm-find').value = '';
    history.replaceState(null, '', `#${key()}/${men[key()].ids[i]}`);
    player(i);
  }

  // ---- What survived ----
  function forest(r) {
    const all = [...r.most, ...r.least], lo = Math.min(...all.map((q) => q.lo), r.usual), hi = Math.max(...all.map((q) => q.hi), r.usual), x = (v) => (v - lo) / (hi - lo) * 100;
    const line = (q) => make('div', {title: `${q.name}, ${q.years}: ${C.show(r, q.v)}, 90% range ${C.show(r, q.lo)} to ${C.show(r, q.hi)}`}, make('span', {}, q.name), track(x(q.lo), Math.max(0, x(q.v)), x(q.hi), make('s', {style: `left:${x(r.usual)}%`})), make('b', {}, C.show(r, Math.max(r.rate ? 0 : -1e9, q.v))));
    return make('div.sm-forest', {}, make('h4', {}, r.top), r.most.map(line), make('h4', {}, r.bottom), r.least.slice().reverse().map(line));
  }
  function kept() {
    const g = group(), n = g.rungs.length, Plural = plural()[0].toUpperCase() + plural().slice(1);
    $('sm-h-kept').textContent = n === 1 ? `${Plural}: one thing worth knowing beyond the usual numbers` : `${Plural}: ${n} things worth knowing beyond the usual numbers`;
    $('sm-kept-words').textContent = (at.role === 'bat' ? 'Start with a batter’s average and strike rate. Each stat here, in the order the machine added them, still tells you something new after all those before it.'
      : 'Once you know a bowler’s average and economy rate, almost nothing else the machine built tells you more about him. What’s left is about bowling straight and behind the line.')
      + ` The lists show the five highest and lowest among men with at least ${C.whole(g.least)} balls, with 90% ranges. The thin line is the usual.`;
    $('sm-kept').replaceChildren(...g.rungs.map((r) => make('article.tc-card', {}, make('h3.tc-h3', {}, r.name), make('p.tc-note', {}, r.says, r.often && !r.rate ? ' Shown as so many more or fewer than usual.' : '', r.rate ? ` The usual is ${C.show(r, r.usual)}${r.unit === '%' ? '%' : ''}.` : ''), forest(r),
      make('p.sm-facts', {}, `As much him as luck after ${C.whole(r.half)} balls, about ${matches(r.games)}. `, r.left > .97 ? `A${usual().slice(1)} tell you nothing about it.` : `A${usual().slice(1)} explain ${100 - Math.round(100 * r.left)}% of it.`, r.site ? ' The site shows a version of this on other pages.' : ''))));
  }

  // ---- From skill to luck ----
  let dots = [];
  const LOW = 2, HIGH = 5;
  async function piled() {
    map = map || await get(STAT_MACHINE_DATA.map);
    const g = group(), rows = map[key()], none = g.tried - g.repeat;
    $('sm-map-words').textContent = `Each dot is one of the ${C.whole(rows.length)} ${at.role === 'bat' ? 'batting' : 'bowling'} stats that did repeat in ${NAMES[at.format]}. The further left, the fewer balls it takes to tell a man’s own number from luck. Another ${C.whole(none)} never repeated, so they have no place on this line at all.`;
    $('sm-key').replaceChildren(...[['--cds-chart-reference', `Mostly ${usual()} again`], ['--series-2', 'Says something they don’t'], ['--series-1', 'Survived to the end']].map(([c, t]) => make('span', {}, make('i', {style: `background:var(${c})`}), t)));
    const canvas = make('canvas', {role: 'img', 'aria-label': `${rows.length} stats by the balls each needs. The quickest are listed under the chart.`}), tip = make('div.tc-tip', {hidden: true});
    const ticks = [100, 300, 1000, 3000, 10000, 30000, 100000], narrow = $('sm-map').clientWidth < 520;
    const axis = make('div.sm-axis', {}, ticks.filter((t, i) => !narrow || i % 2 === 0).map((t) => make('span', {style: `left:${(Math.log10(t) - LOW) / (HIGH - LOW) * 100}%`}, C.whole(t) + (t === 100 ? ' balls' : ''))));
    $('sm-map').replaceChildren(canvas, axis, tip);
    const quick = rows.filter((r) => r[1] >= 50).sort((a, b) => a[0] - b[0]).slice(0, 4).map((r) => r[2].toLowerCase());
    $('sm-map-note').textContent = `Quickest to show among those ${usual()} miss: ${quick.join('; ')}. The longest career here is ${g.longest_name}’s ${C.whole(g.longest)} balls.`;
    paintMap(canvas);
    const show = (e) => {
      const b = canvas.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top;
      let best = null, near = 144;
      for (const d of dots) { const far = (d.px - x) ** 2 + (d.py - y) ** 2; if (far < near) { near = far; best = d; } }
      tip.hidden = !best;
      if (!best) return;
      tip.replaceChildren(make('strong', {}, best.name), make('span', {}, `${C.whole(Number(best.balls.toPrecision(2)))} balls. ${best.left < 3 ? 'All of it' : best.left > 97 ? 'None of it' : `${100 - best.left}% of it`} is ${usual()}.`));
      tip.style.left = Math.max(0, Math.min(b.width - tip.offsetWidth, best.px - tip.offsetWidth / 2)) + 'px';
      tip.style.top = (best.py - tip.offsetHeight - 10) + 'px';
    };
    canvas.addEventListener('pointermove', show); canvas.addEventListener('pointerdown', show); canvas.addEventListener('pointerleave', () => { tip.hidden = true; });
  }
  function paintMap(canvas) {
    const width = canvas.clientWidth || $('sm-map').clientWidth, step = width < 520 ? 5 : 8, columns = Math.floor(width / step), laid = C.piles(map[key()], columns, LOW, HIGH), top = Math.max(...laid.map((d) => d.y)) + 1;
    const rise = Math.min(step, 340 / top), height = Math.max(150, top * rise + 16), g = sheet(canvas, width, height), r = Math.max(1.4, Math.min(step, rise) / 2 - .5), ink = {no: colour('--cds-chart-reference'), yes: colour('--series-2'), kept: colour('--series-1')};
    g.strokeStyle = colour('--cds-chart-axis'); g.beginPath(); g.moveTo(0, height - .5); g.lineTo(width, height - .5); g.stroke();
    dots = laid.map((d) => ({...d, px: (d.x + .5) * step, py: height - 4 - (d.y + .5) * rise}));
    for (const d of dots) { g.fillStyle = d.kept ? ink.kept : d.left < 20 ? ink.no : ink.yes; g.beginPath(); g.arc(d.px, d.py, d.kept ? Math.max(3, r) : r, 0, 7); g.fill(); }
  }

  // ---- How long to wait ----
  function wait() {
    const x = (n) => Math.max(0, Math.min(100, (Math.log10(n) - LOW) / (HIGH - LOW) * 100));
    $('sm-wait').replaceChildren(...page.known[key()].map((k) => make(k.ok ? 'div' : 'div.is-none', {}, make('span', {}, k.name), make('div.sm-track', {}, make('i', {style: `left:0;width:${x(k.half || k.least)}%`}), make('u', {style: `left:${x(k.half || k.least)}%`})),
      make('b', {title: `about ${matches(k.games)}`}, k.ok ? `${C.whole(k.half)} balls` : `${C.whole(k.least)}+ balls`))));
  }

  // ---- The graveyard and the pairs ----
  const WORDS = {real: 'Real', faint: 'Faint', nothing: 'Nothing seen'};
  function grave() {
    const cell = (c) => {
      if (!c) return make('td.is-blank', {}, '–');
      const v = C.verdict(c);
      return make(`td.is-${v}`, {}, make('b', {}, WORDS[v]), make('small', {}, v === 'real' ? `after ${C.whole(c.half)} balls` : `${C.whole(c.least)}+ balls`));
    };
    const best = (f) => Math.max(...Object.values(f.cells).map((c) => ['nothing', 'faint', 'real'].indexOf(C.verdict(c)))), body = (r) => [make('tr.is-group', {}, make('th', {colSpan: 4, scope: 'rowgroup'}, NAMES[r])),
      ...page.famous.filter((f) => f.who === r).map((f, i) => ({f, i})).sort((a, b) => best(a.f) - best(b.f) || a.i - b.i).map(({f}) => make('tr', {}, make('th', {scope: 'row'}, `“${f.words}”`), FORMATS.map(([k]) => cell(f.cells[k]))))];
    $('sm-grave').replaceChildren(make('thead', {}, make('tr', {}, make('th', {scope: 'col'}, 'The saying'), FORMATS.map(([, n]) => make('th', {scope: 'col'}, n)))), ...ROLES.map(([r]) => make('tbody', {}, body(r))));
  }
  function pairs() {
    const cell = (c) => make(c.runs.t >= 3 ? 'td.is-real' : 'td', {}, make('b', {}, c.runs.t >= 3 ? `Runs ±${Math.round(c.runs.size)}%` : `Runs under ${Math.ceil(c.runs.most)}%`), make('small', {}, `wickets under ${Math.ceil(c.wkt.most)}%`));
    $('sm-pairs').replaceChildren(make('thead', {}, make('tr', {}, make('th', {scope: 'col'}, 'What might matter to a batter'), FORMATS.map(([, n]) => make('th', {scope: 'col'}, n)))),
      make('tbody', {}, page.pairs.rows.map((r) => make('tr', {}, make('th', {scope: 'row'}, r.name), FORMATS.map(([k]) => cell(r.cells[k]))))));
  }

  function choose(i, first) {
    bar(); kept(); wait();
    if (!first) { $('sm-hits').hidden = true; $('sm-find').value = ''; }
    return Promise.all([player(i), piled()]);
  }
  async function start() {
    page = await get(STAT_MACHINE_DATA.page);
    const [g, id] = decodeURIComponent(location.hash.slice(1)).split('/');
    if (page.groups[g]) { const [format, role] = g.split('-'); at = {format, role}; }
    specks(); grave(); pairs();
    let i = null;
    if (id && page.groups[g]) { men[g] = await get(STAT_MACHINE_DATA.men[g]); i = men[g].ids.indexOf(id); if (i < 0) i = null; }
    $('sm-find').addEventListener('input', hits);
    $('sm-find').addEventListener('keydown', (e) => {
      if (e.key === 'Escape') $('sm-hits').hidden = true;
      if (e.key === 'Enter' && !$('sm-hits').hidden) { const b = $('sm-hits').querySelector('button'); if (b) b.click(); }
      if (e.key === 'ArrowDown') { const b = $('sm-hits').querySelector('button'); if (b) { e.preventDefault(); b.focus(); } }
    });
    $('sm-hits').addEventListener('keydown', (e) => {
      const to = e.key === 'ArrowDown' ? 'nextElementSibling' : e.key === 'ArrowUp' ? 'previousElementSibling' : null;
      if (e.key === 'Escape') { $('sm-hits').hidden = true; $('sm-find').focus(); }
      if (to) { e.preventDefault(); (document.activeElement[to] || $('sm-find')).focus(); }
    });
    document.addEventListener('click', (e) => { if (!e.target.closest('.sm-ask')) $('sm-hits').hidden = true; });
    let last = innerWidth, timer;
    const again = () => { paintSpecks(); paintMap($('sm-map').querySelector('canvas')); };
    addEventListener('resize', () => { if (innerWidth !== last) { last = innerWidth; clearTimeout(timer); timer = setTimeout(again, 120); } });
    dark.addEventListener('change', again);
    await choose(i, true);
  }
  start().catch((e) => { console.error(e); $('sm-specks').replaceChildren(make('p', {}, 'The numbers didn’t load. Check your connection, then reload the page.')); });
})();
