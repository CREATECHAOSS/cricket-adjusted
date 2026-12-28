// The Captain's Call page. assets/captains-core.js does the sums; window.CAPTAINS says where the file is.
(function () {
  'use strict';
  const C = CaptainsCore, $ = (id) => document.getElementById(id), SVG = 'http://www.w3.org/2000/svg';
  const COLOUR = {right: 'var(--fine)', soon: 'var(--soon)', late: 'var(--late)', unknown: 'var(--fine)'};
  function make(tag, props, ...kids) {
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) { if (v == null || v === false) continue; if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k in e) e[k] = v; else e.setAttribute(k, v); }
    e.append(...kids.flat().filter((x) => x != null && x !== false));
    return e;
  }
  const draw = (name, a, text) => { const e = document.createElementNS(SVG, name); for (const k in a) e.setAttribute(k, a[k]); if (text != null) e.textContent = text; return e; };
  const pc = (x) => (x < 1 ? '<1%' : x > 99 ? '>99%' : `${Math.round(x)}%`);
  const who = (r) => r.captain || r.side;
  let D, now, box = {};

  // ---------------------------------------------------------------- the game
  let deck = [], G, played = 0, total = 0;
  const NAME = () => ['Declare now', ...D.ask.map((n) => `Bat ${n} more overs`)];
  function deal() {
    if (!deck.length) { deck = [...D.game]; for (let i = deck.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [deck[i], deck[j]] = [deck[j], deck[i]]; } }
    G = deck.pop();
    $('cc-spot').textContent = `${G.m.side} are batting for the third innings of the Test against ${G.m.other}. ${G.m.ground}, ${G.m.date.slice(0, 4)}.`;
    $('cc-facts').replaceChildren(...[['Lead', G.lead], ['Wickets down', G.wkts], ['Overs left, roughly', G.left]].map(([t, v]) => make('div', null, make('dt', null, t), make('dd', null, String(v)))));
    $('cc-choose').replaceChildren(...NAME().map((n, i) => make('button.cc-btn', {type: 'button', onclick: () => pick(i)}, n)));
    $('cc-choose').hidden = false; $('cc-answer').hidden = true; $('cc-next').hidden = true;
  }
  function pick(i) {
    const m = C.marked(G, i), names = NAME(), off = Math.round(m.off * 10) / 10;
    played++; total += m.off;
    const did = G.before ? `${who(G.m)} batted ${G.before} more overs and declared ${G.m.lead} ahead` : `${who(G.m)} declared there and then`;
    const said = i === m.best ? 'The best of the four, on the odds.' : off < 1 ? `Near enough: ${names[m.best].toLowerCase()} was better by less than a point.` : `${names[m.best]} was better, by ${C.pts(off)}.`;
    $('cc-answer').replaceChildren(make('p', null, make('b', null, said), ` ${did}. ${C.result(G.m)}.`),
      make('table.cc-odds', null, make('thead', null, make('tr', null, ...['', 'Win', 'Draw', 'Defeat', 'Points'].map((t) => make('th', {scope: 'col'}, t)))),
        make('tbody', null, ...G.odds.map(([w, d], j) => make('tr', {className: j === m.best ? 'is-best' : ''}, make('th', {scope: 'row'}, names[j], j === i && make('small', null, ' (you)')), ...[w, d, 100 - w - d].map((v) => make('td', null, pc(v))), make('td', null, m.v[j].toFixed(1)))))));
    $('cc-choose').hidden = true; $('cc-answer').hidden = false; $('cc-next').hidden = false;
    $('cc-tally').textContent = `${played} played. You’ve given up ${C.pts(total / played)} a call.`;
    $('cc-live').textContent = said;
    $('cc-next').focus({preventScroll: true});
  }

  // ---------------------------------------------------------------- every declaration
  function map() {
    const w = $('cc-map').clientWidth, small = w < 560, h = small ? 360 : 440, L = 40, B = 44, T = 14, R = 8;
    const X = Math.max(...D.rows.map((r) => r.left)) + 8, Y = Math.max(...D.rows.map((r) => r.lead)) + 20, x = (v) => L + (v / X) * (w - L - R), y = (v) => T + (1 - v / Y) * (h - T - B);
    const svg = draw('svg', {viewBox: `0 0 ${w} ${h}`, height: h, role: 'img', 'aria-label': `${D.rows.length} declarations by overs left and lead. Use the search box to open one.`});
    for (let v = 0; v < Y; v += 100) svg.append(draw('line', {x1: L, x2: w - R, y1: y(v), y2: y(v), style: 'stroke:var(--cds-chart-grid)'}), draw('text', {x: L - 8, y: y(v) + 4, 'text-anchor': 'end'}, v));
    for (let v = 0; v < X; v += 45) svg.append(draw('text', {x: x(v), y: h - B + 20, 'text-anchor': 'middle'}, v));
    svg.append(draw('text', {x: (L + w) / 2, y: h - 4, 'text-anchor': 'middle'}, 'Overs left when he declared, as best we can tell'), draw('text', {x: L + 4, y: T + 2}, 'Lead'));
    const order = {unknown: 0, right: 1, late: 2, soon: 3};
    for (const r of [...D.rows].sort((a, b) => order[a.kind] - order[b.kind])) {
      const open = r.kind === 'unknown';
      svg.append(draw('circle', {cx: x(r.left), cy: y(r.lead), r: small ? 4.5 : 5.5, style: open ? 'fill:var(--color-bg);stroke:var(--fine);stroke-width:2' : `fill:${COLOUR[r.kind]};stroke:var(--color-bg);stroke-width:1.5`}));
    }
    const ring = draw('circle', {r: small ? 8 : 10, style: 'fill:none;stroke:var(--color-fg);stroke-width:2.5'}), name = draw('text', {class: 'is-named'});
    svg.append(ring, name);
    const nearest = (e) => { const b = svg.getBoundingClientRect(), k = w / b.width, px = (e.clientX - b.left) * k, py = (e.clientY - b.top) * k; return D.rows.map((r) => [Math.hypot(x(r.left) - px, y(r.lead) - py), r]).sort((a, b) => a[0] - b[0])[0]; };
    svg.addEventListener('click', (e) => { const [d, r] = nearest(e); if (d < 30) open(r); });
    svg.addEventListener('pointermove', (e) => { if (e.pointerType !== 'mouse') return; const [d, r] = nearest(e); point(d < 30 ? r : now); });
    svg.addEventListener('pointerleave', () => point(now));
    box = {ring, name, x, y, w};
    $('cc-map').replaceChildren(svg);
    if (now) point(now);
  }
  function point(r) {
    const cx = box.x(r.left), cy = box.y(r.lead), right = cx < box.w / 2;
    box.ring.setAttribute('cx', cx); box.ring.setAttribute('cy', cy);
    box.name.textContent = `${who(r)}, ${r.date.slice(0, 4)}`;
    box.name.setAttribute('x', cx + (right ? 16 : -16)); box.name.setAttribute('y', cy + 4); box.name.setAttribute('text-anchor', right ? 'start' : 'end');
    box.name.setAttribute('style', 'paint-order:stroke;stroke:var(--color-bg);stroke-width:5px;stroke-linejoin:round');
  }
  function curve(r) {
    const w = $('cc-curve').clientWidth, h = 250, L = 34, B = 40, T = 26, R = 12, p = C.curve(r, D.wait);
    const lo = Math.max(0, Math.floor((Math.min(...p.map((q) => q.v)) - 4) / 10) * 10), hi = Math.min(100, Math.ceil((Math.max(...p.map((q) => q.v)) + 4) / 10) * 10);
    const x = (v) => L + ((v + 40) / 80) * (w - L - R), y = (v) => T + (1 - (v - lo) / (hi - lo)) * (h - T - B), line = (a) => a.map((q) => `${x(q.x).toFixed(1)},${y(q.v).toFixed(1)}`).join(' ');
    const svg = draw('svg', {viewBox: `0 0 ${w} ${h}`, height: h, role: 'img', 'aria-label': `Closing when he did was worth ${p.find((q) => q.x === 0).v.toFixed(0)} points; ${D.ahead} overs later, ${p.find((q) => q.x === D.ahead).v.toFixed(0)}.`});
    for (let v = lo; v <= hi; v += hi - lo > 40 ? 20 : 10) svg.append(draw('line', {x1: L, x2: w - R, y1: y(v), y2: y(v), style: 'stroke:var(--cds-chart-grid)'}), draw('text', {x: L - 8, y: y(v) + 4, 'text-anchor': 'end'}, v));
    for (const v of [-40, -20, 20, 40]) svg.append(draw('text', {x: x(v), y: h - B + 20, 'text-anchor': v < -20 ? 'start' : v > 20 ? 'end' : 'middle'}, w < 560 ? (v < 0 ? `−${-v}` : v === 40 ? '+40 overs' : `+${v}`) : v < 0 ? `${-v} overs before` : `${v} overs after`));
    svg.append(draw('text', {x: x(0), y: h - B + 20, 'text-anchor': 'middle'}, 'Declared'), draw('text', {x: 0, y: 12}, 'Points'));
    svg.append(draw('line', {x1: x(0), x2: x(0), y1: T, y2: h - B, style: 'stroke:var(--cds-chart-reference)', 'stroke-dasharray': '4 4'}));
    svg.append(draw('polyline', {points: line(p.filter((q) => q.x <= 0)), style: 'fill:none;stroke:var(--color-fg);stroke-width:2.5'}), draw('polyline', {points: line(p.filter((q) => q.x >= 0)), style: 'fill:none;stroke:var(--accent);stroke-width:2.5;stroke-dasharray:7 4'}));
    const z = p.find((q) => q.x === 0), dot = draw('circle', {r: 6, style: 'fill:var(--color-fg);stroke:var(--color-panel);stroke-width:2'}), said = draw('text', {x: w - R, y: 12, 'text-anchor': 'end'});
    svg.append(dot, said);
    const at = (q) => { dot.setAttribute('cx', x(q.x)); dot.setAttribute('cy', y(q.v)); said.textContent = `${q.x < 0 ? `${-q.x} overs before, ${q.lead} ahead: ` : q.x ? `${q.x} over${q.x > 1 ? 's' : ''} later: ` : 'When he declared: '}win ${pc(q.w)}, draw ${pc(q.d)}`; };
    const seek = (e) => { const b = svg.getBoundingClientRect(), px = (e.clientX - b.left) * (w / b.width); at(p.reduce((a, q) => (Math.abs(x(q.x) - px) < Math.abs(x(a.x) - px) ? q : a))); };
    svg.addEventListener('pointermove', seek); svg.addEventListener('pointerdown', seek); svg.addEventListener('pointerleave', () => at(z));
    at(z);
    $('cc-curve').replaceChildren(svg);
  }
  function open(r, move) {
    now = r;
    $('cc-title').textContent = `${who(r)} ${r.captain ? 'declares' : 'declare'} ${r.lead} ahead of ${r.other}`;
    $('cc-sub').textContent = `${r.side} ${C.total(r)} declared, ${r.ground}, Test starting ${C.when(r.date)}. About ${r.left} overs left. ${C.result(r)}.`;
    $('cc-verdict').textContent = C.verdict(r);
    curve(r); point(r);
    $('cc-live').textContent = `${$('cc-title').textContent}. ${C.verdict(r)}`;
    if (move) { $('call').scrollIntoView({block: 'center'}); $('cc-title').focus({preventScroll: true}); }
    if (move !== null) { try { history.replaceState(null, '', `?t=${r.id}`); } catch (e) { /* opened from a file */ } }
  }
  const item = (r, n) => make('li', null, make('button', {type: 'button', onclick: () => open(r, true)}, make('span', null, `${who(r)}, ${r.lead} ahead of ${r.other}`), make('small', null, `${r.ground}, ${r.date.slice(0, 4)}. ${C.result(r)}.`), make('b', null, n)));

  function start() {
    deal(); $('cc-next').addEventListener('click', () => { deal(); $('cc-spot').focus({preventScroll: true}); });
    map();
    $('cc-cost').replaceChildren(...C.LISTS.cost(D.rows).slice(0, 10).map((r) => item(r, (r.early + r.late).toFixed(1))));
    $('cc-best').replaceChildren(...C.LISTS.best(D.rows).slice(0, 10).map((r) => item(r, `+${r.saved.toFixed(1)}`)));
    const q = $('cc-q'), found = $('cc-found'), choose = (r) => { q.value = ''; found.replaceChildren(); open(r, true); };
    q.addEventListener('input', () => found.replaceChildren(...C.search(D.rows, q.value).slice(0, 8).map((r) => make('li', null, make('button', {type: 'button', onclick: () => choose(r)}, `${who(r)}, ${r.lead} ahead of ${r.other}`, make('small', null, `${r.ground}, ${C.when(r.date)}`))))));
    q.addEventListener('keydown', (e) => { if (e.key === 'Enter') { const b = found.querySelector('button'); if (b) b.click(); } else if (e.key === 'Escape') found.replaceChildren(); });
    const want = D.by.get(new URLSearchParams(location.search).get('t'));
    open(want || C.LISTS.cost(D.rows)[0], want ? true : null);
    let wide = $('cc-map').clientWidth;
    new ResizeObserver(() => { const w = $('cc-map').clientWidth; if (w && w !== wide) { wide = w; map(); curve(now); } }).observe($('cc-map'));
  }
  fetch(window.CAPTAINS).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).then((d) => { D = C.read(d); start(); }).catch((e) => { $('cc-spot').textContent = 'The Tests could not load. Please try again.'; throw e; });
}());
