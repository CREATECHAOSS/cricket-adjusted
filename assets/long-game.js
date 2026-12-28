// The Long Game page. assets/long-game-core.js does the sums; window.LONG_GAME says where the files are.
(function () {
  'use strict';
  const C = LongGameCore, $ = (id) => document.getElementById(id), COLOUR = ['var(--first)', 'var(--draw)', 'var(--second)'], SVG = 'http://www.w3.org/2000/svg';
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
  const draw = (name, a, text) => { const e = document.createElementNS(SVG, name); for (const k in a) e.setAttribute(k, a[k]); if (text != null) e.textContent = text; return e; };
  const odds = (names, p) => names.map((n, i) => make('div', {style: `--c:${COLOUR[i]}`}, make('dt', null, n), make('dd', null, C.pct(p[i]))));
  const url = (f) => window.LONG_GAME[f];
  let D, M, now = 0, box = {}, asked = 0;
  const years = {}, year = (y) => (years[y] = years[y] || fetch(url(y)).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).catch((e) => { delete years[y]; throw e; }));

  // ---------------------------------------------------------------- the river
  function river() {
    const w = $('lg-chart').clientWidth, h = w < 560 ? 250 : 330, n = M.n, x = (t) => (t / n) * w, y = (v) => v * h;
    const svg = draw('svg', {viewBox: `0 0 ${w} ${h + 40}`, height: h + 40, 'aria-hidden': 'true'});
    const edge = (f) => M.at.map((s) => `${x(s.t).toFixed(1)},${y(f(s)).toFixed(1)}`), band = (a, b, fill) => svg.append(draw('polygon', {points: `${edge(a).join(' ')} ${edge(b).reverse().join(' ')}`, style: `fill:${fill}`}));
    band(() => 0, (s) => s.b, COLOUR[2]); band((s) => s.b, (s) => s.b + s.d, COLOUR[1]); band((s) => s.b + s.d, () => 1, COLOUR[0]);
    svg.append(draw('line', {x1: 0, x2: w, y1: y(.5), y2: y(.5), stroke: '#fff', 'stroke-opacity': .45, 'stroke-dasharray': '3 5'}));
    for (const i of M.innings.slice(1)) svg.append(draw('line', {x1: x(i.from), x2: x(i.from), y1: 0, y2: h, stroke: '#fff', 'stroke-width': 2}));
    const early = M.at.slice(0, Math.max(2, Math.ceil(n * Math.min(.5, 110 / w)))), room = (f) => Math.min(...early.map(f)) * h > 24, first = early[0];
    if (room((s) => s.b)) svg.append(draw('text', {x: 10, y: 21, class: 'on-dark'}, M.names[1]));
    if (room((s) => s.a)) svg.append(draw('text', {x: 10, y: h - 11, class: 'on-dark'}, M.names[0]));
    if (early.every((s) => Math.abs(s.b + s.d / 2 - first.b - first.d / 2) * h < s.d * h / 2 - 9)) svg.append(draw('text', {x: 10, y: y(first.b + first.d / 2) + 5, class: 'on-sand'}, 'Draw'));
    M.at.forEach((s, i) => { const u = M.at[i + 1]; if (u && !s.done && (u.done || u.inn !== s.inn ? M.innings[s.inn].wkts > s.wkts : u.wkts > s.wkts)) svg.append(draw('line', {x1: x(s.t + .5), x2: x(s.t + .5), y1: h + 4, y2: h + 12, style: `stroke:${COLOUR[2 * s.side]}`, 'stroke-width': 2})); });
    for (let t = 90; t < n - 20; t += 90) svg.append(draw('text', {x: x(t), y: h + 32, 'text-anchor': 'middle'}, `${t}`));
    svg.append(draw('text', {x: 0, y: h + 32}, 'Overs'));
    const line = draw('g', {}); line.append(draw('line', {y1: -4, y2: h + 4, style: 'stroke:var(--color-fg)', 'stroke-width': 2}), draw('circle', {cy: -4, r: 5, style: 'fill:var(--color-fg)'}));
    svg.append(line); box = {w, line, x};
    svg.addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse' || e.buttons) go(seek(e)); });
    svg.addEventListener('pointerdown', (e) => go(seek(e)));
    $('lg-chart').replaceChildren(svg);
  }
  const seek = (e) => { const r = $('lg-chart').getBoundingClientRect(); return Math.round(((e.clientX - r.left) / r.width) * M.n); };
  function go(i) {
    now = Math.min(M.n, Math.max(0, i));
    const s = M.at[now], text = C.position(M, now);
    box.line.setAttribute('transform', `translate(${Math.min(box.w - 1, Math.max(1, box.x(now)))} 0)`);
    $('lg-state').replaceChildren(make('small', null, s.done ? `After ${M.n} overs` : now ? `After ${now} over${now > 1 ? 's' : ''} of the match` : 'Before the first ball'), text);
    $('lg-odds').replaceChildren(...odds([M.names[0], 'Draw', M.names[1]], [s.a, s.d, s.b]));
    $('lg-scrub').value = now;
    $('lg-scrub').setAttribute('aria-valuetext', `Over ${now}: ${text}. ${M.names[0]} ${C.pct(s.a)}, draw ${C.pct(s.d)}, ${M.names[1]} ${C.pct(s.b)}`);
  }
  /** The moment to open on: where the eventual winner looked least likely, or a drawn Test was nearest to being lost. */
  function turning() {
    const f = M.end === 0 ? (s) => -s.a : M.end === 2 ? (s) => -s.b : (s) => Math.max(s.a, s.b);
    return M.at.slice(0, -1).reduce((b, s) => (f(s) > f(b) + 1e-9 ? s : b)).t;
  }
  async function open(id, at, quiet) {
    const t = D.tests.find((r) => r[0] === id), mine = ++asked;
    let d;
    try { d = await year(t[1].slice(0, 4)); } catch (e) { $('lg-title').textContent = 'That Test could not load. Please try again.'; return; }
    if (mine !== asked) return;
    M = C.match(t, d[id]);
    $('lg-title').textContent = C.title(t); $('lg-sub').textContent = `${C.when(t[1])}. ${t[5]}.`;
    $('lg-scrub').max = M.n;
    $('lg-inns').replaceChildren(...M.innings.map((x) => make('li', null, make('button', {type: 'button', style: `--c:${COLOUR[2 * x.side]}`, title: 'Go to the start of this innings', onclick: () => go(x.from)}, `${x.name} `, make('b', null, C.total(x)), x.again ? ' following on' : ''))));
    $('lg-stars').replaceChildren(...M.stars.map(([who, side, u, bat, ball]) => make('li', {style: `--c:${COLOUR[2 * side]}`}, make('b', null, `+${u}`), make('span', null, who, make('small', null, `${M.names[side]}, ${Math.abs(bat) < 1 ? 'all with the ball' : Math.abs(ball) < 1 ? 'all with the bat' : `${bat} batting, ${ball} bowling`}`)))));
    river(); go(at == null ? turning() : at);
    if (!quiet) {
      $('lg-live').textContent = `${C.title(t)}. ${t[5]}.`;
      try { history.replaceState(null, '', `?t=${id}`); } catch (e) { /* opened from a file */ }
      $('river').scrollIntoView({block: 'start'}); $('lg-title').focus({preventScroll: true});
    }
  }

  // ---------------------------------------------------------------- the lists
  const test = (id) => D.tests.find((r) => r[0] === id), low = (p) => (p < .005 ? '<0.5%' : `${(100 * p).toFixed(1)}%`), side = (t, i) => t[2 + i];
  const LISTS = {
    back: ['Turnarounds', 'Sides that won from the least likely places. The number is their lowest chance.', (r) => { const t = test(r[0]); return [r[0], r[1], C.title(t), t[5], low(r[2])]; }],
    drawn: ['Escapes', 'Draws that were nearly defeats. The number is how likely the loss was at its worst. Rain did some of the saving, and the files don’t say when.', (r) => { const t = test(r[0]); return [r[0], r[1], C.title(t), `${side(t, r[3])} got away with a draw`, `${(100 * r[2]).toFixed(1)}%`]; }],
    spells: ['Biggest spells', () => `The ${D.stretch} overs, about a session, that moved a Test furthest. The number is points of win chance, with a draw worth half.`, (r) => { const t = test(r[0]); return [r[0], r[1] + D.stretch, C.title(t), `Overs ${r[1] + 1} to ${r[1] + D.stretch}, ${side(t, r[3])}’s way`, `${r[2]}`]; }],
    swings: ['Players', 'The men who moved one Test furthest with their own balls, batting and bowling. More than 100 means he won it more than once over.', (r) => { const t = test(r[0]); return [r[0], null, r[1], `${side(t, r[2])}, ${C.title(t)}`, `+${r[3]}`]; }],
    wild: ['Wildest rides', 'Tests where the odds travelled furthest in all, up and down. The number is every over’s move added up.', (r) => { const t = test(r[0]); return [r[0], null, C.title(t), t[5], r[1].toLocaleString('en-GB')]; }],
  };
  function list(k) {
    const [, about, f] = LISTS[k];
    for (const b of $('lg-tabs').children) b.setAttribute('aria-pressed', String(b.dataset.k === k));
    $('lg-about').textContent = typeof about === 'function' ? about() : about;
    $('lg-list').replaceChildren(...D[k].slice(0, 12).map((r) => { const [id, at, a, b, n] = f(r); return make('li', null, make('button', {type: 'button', onclick: () => open(id, at)}, make('span', null, a), make('small', null, b), make('b', null, n))); }));
  }

  // ---------------------------------------------------------------- any position
  const P = {inn: 3, lead: -250, w: 3, left: 90};
  const READY = [['Chase 250 on the last day, three down', {inn: 3, lead: -250, w: 3, left: 90}], ['Bat out the last day, 400 behind', {inn: 3, lead: -400, w: 1, left: 90}], ['Follow on, 250 behind, two days left', {inn: 2, lead: -250, w: 0, left: 180}], ['400 for 4 on the second morning', {inn: 0, lead: 400, w: 4, left: 350}], ['Need 60 with five wickets left', {inn: 3, lead: -60, w: 5, left: 200}]];
  let ask;
  function position(from) {
    if (from) Object.assign(P, from);
    const range = $('lg-lead'), chase = P.inn === 3, batting = P.inn === 0;
    [range.min, range.max] = chase ? [5, 600] : batting ? [0, 600] : [-600, 600];
    range.value = chase ? -P.lead : P.lead;
    P.lead = chase ? -range.value : +range.value;
    $('lg-w').value = P.w; $('lg-left').value = P.left;
    for (const b of $('lg-seg').children) b.setAttribute('aria-pressed', String(+b.dataset.i === P.inn));
    $('lg-lead-name').textContent = chase ? 'Runs still needed' : batting ? 'Runs made' : P.lead < 0 ? 'Runs behind' : 'Runs ahead';
    $('lg-lead-out').textContent = Math.abs(P.lead); $('lg-w-out').textContent = P.w; $('lg-left-out').textContent = C.left(P.left);
    const o = ask(P.inn, chase ? P.lead + 1 : P.lead, P.w, P.left), p = [o.win, o.draw, o.lose];
    $('lg-said').textContent = `${chase ? `${-P.lead} to win` : batting ? `${P.lead} on the board` : P.lead ? `${Math.abs(P.lead)} ${P.lead < 0 ? 'behind' : 'ahead'}` : 'Level'}, ${P.w ? `${P.w} down` : 'no wicket down'}, ${C.left(P.left)} left.`;
    $('lg-try-odds').replaceChildren(...odds(['Batting side wins', 'Draw', 'Bowling side wins'], p));
    $('lg-bar').replaceChildren(...p.map((v, i) => make('i', {style: `--c:${COLOUR[i]};flex:${Math.max(.0001, v)} 1 0`})));
  }

  // ---------------------------------------------------------------- is it honest
  function honest() {
    const S = 360, L = 40, T = 10, W = S - 70, x = (v) => L + (v / 100) * (S - L - 14), y = (v) => T + W - (v / 100) * W, svg = draw('svg', {viewBox: `0 0 ${S} ${T + W + 44}`, role: 'img', 'aria-label': `What was said against what happened. ${['win', 'draw'].map((k) => `${k}: ${D.honest[k].map((r) => `said ${r[0]}%, happened ${r[1]}%`).join('; ')}`).join('. ')}`});
    for (const v of [0, 25, 50, 75, 100]) svg.append(draw('line', {x1: x(0), x2: x(100), y1: y(v), y2: y(v), style: 'stroke:var(--cds-chart-grid)'}), draw('text', {x: L - 8, y: y(v) + 4, 'text-anchor': 'end'}, `${v}%`), draw('text', {x: x(v), y: T + W + 18, 'text-anchor': 'middle'}, `${v}%`));
    svg.append(draw('line', {x1: x(0), x2: x(100), y1: y(0), y2: y(100), style: 'stroke:var(--cds-chart-reference)', 'stroke-dasharray': '4 4'}), draw('text', {x: x(50), y: T + W + 38, 'text-anchor': 'middle'}, 'Chance given'));
    [['win', 'var(--first)', -3], ['draw', 'var(--color-warn)', 3]].forEach(([k, c, off]) => D.honest[k].forEach(([said, was, lo, hi]) => { const g = draw('g', {style: `stroke:${c};fill:${c}`}); g.append(draw('line', {x1: x(said) + off, x2: x(said) + off, y1: y(lo), y2: y(hi), 'stroke-width': 2}), k === 'win' ? draw('circle', {cx: x(said) + off, cy: y(was), r: 4.5}) : draw('rect', {x: x(said) + off - 4, y: y(was) - 4, width: 8, height: 8})); svg.append(g); }));
    [['win', 'var(--first)', 'A win'], ['draw', 'var(--color-warn)', 'A draw']].forEach(([k, c, name], i) => svg.append(k === 'win' ? draw('circle', {cx: x(6), cy: 26 + 20 * i, r: 4.5, style: `fill:${c}`}) : draw('rect', {x: x(6) - 4, y: 22 + 20 * i, width: 8, height: 8, style: `fill:${c}`}), draw('text', {x: x(6) + 11, y: 30 + 20 * i}, name)));
    $('lg-honest').replaceChildren(svg);
  }

  function start() {
    $('lg-q').addEventListener('input', (e) => $('lg-found').replaceChildren(...C.search(D.tests, e.target.value).map((t) => make('li', null, make('button', {type: 'button', onclick: () => { e.target.value = ''; $('lg-found').replaceChildren(); open(t[0]); }}, C.title(t), make('small', null, t[5]))))));
    $('lg-q').addEventListener('keydown', (e) => { if (e.key === 'Enter') { const b = $('lg-found').querySelector('button'); if (b) b.click(); } else if (e.key === 'Escape') $('lg-found').replaceChildren(); });
    $('lg-any').addEventListener('click', () => open(D.tests[Math.floor(Math.random() * D.tests.length)][0]));
    $('lg-scrub').addEventListener('input', (e) => go(+e.target.value));
    $('lg-tabs').append(...Object.entries(LISTS).map(([k, [name]]) => make('button', {type: 'button', 'data-k': k, onclick: () => list(k)}, name)));
    list('back'); honest();
    let wide = 0;
    new ResizeObserver(() => { const w = $('lg-chart').clientWidth; if (M && w && w !== wide) { wide = w; river(); go(now); } }).observe($('lg-chart'));
    const want = new URLSearchParams(location.search).get('t'), known = want && test(want), star = D.tests.find((t) => t[1] === '2019-08-22' && t[4] === 'Headingley') || test(D.back[0][0]);
    open((known || star)[0], null, true);
  }
  fetch(url('index')).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).then((d) => { D = d; start(); }).catch((e) => { $('lg-title').textContent = 'The Tests could not load. Please try again.'; throw e; });
  fetch(url('table')).then((r) => r.json()).then((d) => {
    ask = C.table(d);
    $('lg-seg').append(...['1st', '2nd', '3rd', '4th'].map((n, i) => make('button', {type: 'button', 'data-i': i, onclick: () => position({inn: i, lead: i === 3 ? -Math.max(5, Math.abs(P.lead)) : i === 0 ? Math.abs(P.lead) : P.lead})}, n)));
    $('lg-ready').append(...READY.map(([n, p]) => make('button', {type: 'button', onclick: () => position(p)}, n)));
    $('lg-lead').addEventListener('input', (e) => position({lead: P.inn === 3 ? -e.target.value : +e.target.value}));
    $('lg-w').addEventListener('input', (e) => position({w: +e.target.value}));
    $('lg-left').addEventListener('input', (e) => position({left: +e.target.value}));
    position();
  }).catch(() => { $('try').hidden = true; });
})();
