// The Record Book page: data/records/records.json (scripts/records.py). Pure bits first; they are tested by scripts/test_records.js.
(function (root) {
  'use strict';
  const FORMATS = {test: 'Tests', odi: 'ODIs', t20i: 'T20Is', ipl: 'IPL'};
  const LABEL = {runs: 'Most runs', hundreds: 'Most hundreds', caps: 'Most matches batted or bowled in', wickets: 'Most wickets', fifers: 'Most five-wicket hauls', ducks: 'Most ducks', doubles: 'Most double hundreds',
    average: 'Highest average, 20 innings or more', nohundred: 'Most runs without a hundred', yruns: 'Most runs in a year', yhundreds: 'Most hundreds in a year', ywickets: 'Most wickets in a year',
    score: 'Highest score', mruns: 'Most runs in a match', spell: 'Best bowling in an innings', mwickets: 'Most wickets in a match'};
  const label = (k, fmt) => fmt === 'ipl' ? LABEL[k].replace('in a year', 'in a season') : LABEL[k];
  const num = (k, v) => k === 'average' ? v.toFixed(2) : Math.round(v).toLocaleString('en-GB') + (k === 'spell' || k === 'mwickets' ? ' wickets' : '');
  const pct = (p) => p < .01 ? 'under 1%' : p > .99 ? 'over 99%' : Math.round(p * 100) + '%';
  const often = (p) => p < .005 ? 'under 1 in 100' : p > .995 ? 'nearly all' : `${Math.round(p * 100)} in 100`;
  const word = (p) => p < .05 ? 'A freak' : p < .2 ? 'Rare' : p < .5 ? 'Took some luck' : p < .8 ? 'To be expected' : 'Bound to happen';
  const steps = (r, end) => { const out = []; r.steps.forEach(([y, v], i) => { if (i) out.push([y, r.steps[i - 1][1]]); out.push([y, v]); }); out.push([end, r.value]); return out; };
  function order(rows, by) {
    const v = by === 'freak' ? (r) => r.freak == null ? 9 : r.freak : (r) => r.next ? -r.next[1].p : 9;
    return rows.slice().sort((a, b) => v(a) - v(b));
  }
  // the men likeliest to hold it, and everybody else, as chances that add up to the chance it falls
  function men(r, i) {
    const n = r.next[i], named = r.theirs ? Object.entries(r.theirs).filter((m) => m[1] >= .005) : n.men.filter((m) => m[1] >= .01).slice(0, 3);
    return {named, fresh: r.theirs ? null : n.new};
  }
  const core = {FORMATS, label, num, pct, often, word, steps, order, men};
  if (typeof module !== 'undefined') { module.exports = core; return; }

  const $ = (id) => document.getElementById(id), SVG = 'http://www.w3.org/2000/svg';
  function make(tag, props, ...kids) {
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) { if (v == null) continue; if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') e.style.cssText = v; else e.setAttribute(k, v); }
    e.append(...kids.flat().filter((x) => x != null && x !== false));
    return e;
  }
  const draw = (name, a, text) => { const e = document.createElementNS(SVG, name); for (const k in a) e.setAttribute(k, a[k]); if (text != null) e.textContent = text; return e; };
  let D, fmt = 'test', by = 'freak', key = 'score', last = -1;
  const F = () => D.formats[fmt], rec = () => F().records.find((r) => r.key === key) || F().records[0];

  function tabs() {
    $('rb-formats').replaceChildren(...Object.keys(FORMATS).map((f) => make('button', {type: 'button', 'aria-pressed': f === fmt, onclick: () => { fmt = f; if (!F().records.some((r) => r.key === key)) key = 'score'; all(); }}, FORMATS[f])));
    $('rb-order').replaceChildren(...[['freak', 'Biggest freaks first'], ['next', 'Likeliest to fall first']].map(([k, t]) => make('button', {type: 'button', 'aria-pressed': k === by, onclick: () => { by = k; tabs(); list(); }}, t)));
  }

  function list() {
    $('rb-list').replaceChildren(...order(F().records, by).map((r) => make('li', null, make('button', {type: 'button', 'aria-pressed': r.key === key, onclick: () => { key = r.key; list(); one(); $('one').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start'}); }},
      make('span.rb-name', null, make('b', null, label(r.key, fmt)), make('small', null, `${num(r.key, r.value)}, ${r.who}`)),
      make('span.rb-freak', null, r.freak == null ? make('small', null, 'Can’t be judged') : [make('b', null, often(r.freak)), make('span.rb-bar', {'aria-hidden': 'true'}, make('i', {style: `width:${Math.max(1, r.freak * 100)}%`})), make('small', null, word(r.freak))]),
      make('span.rb-next', null, r.next ? r.next.map((n, i) => make('span', null, make('small', null, `by ${D.end[i]}`), make('b', null, pct(n.p)))) : make('small', null, 'Can’t be beaten, only matched'))))));
  }

  function chart(r) {
    const w = $('rb-chart').clientWidth, h = w < 560 ? 230 : 300, y0 = r.steps[0][0], end = r.next ? D.end[2] : 2027, top = Math.max(r.value, r.next ? r.next[2].range[2] : 0) * 1.08;
    const x = (y) => 4 + (w - 8) * (y - y0) / (end - y0), y = (v) => 14 + (h - 14) * (1 - v / top), pt = (p) => `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`;
    const svg = draw('svg', {viewBox: `0 0 ${w} ${h + 28}`, height: h + 28, role: 'img', 'aria-label': `${label(r.key, fmt)} since ${y0}, now ${num(r.key, r.value)}`});
    svg.append(draw('line', {x1: 0, x2: w, y1: h, y2: h, stroke: 'var(--color-border-line)'}));
    if (r.next) {
      const f = [[2026, r.value, r.value]].concat(r.next.map((n, i) => [D.end[i], n.range[0], n.range[2]]));
      svg.append(draw('polygon', {points: f.map((p) => pt([p[0], p[2]])).concat(f.slice().reverse().map((p) => pt([p[0], p[1]]))).join(' '), fill: 'var(--accent)', opacity: .22}));
      svg.append(draw('polyline', {points: [[2026, r.value]].concat(r.next.map((n, i) => [D.end[i], n.range[1]])).map(pt).join(' '), fill: 'none', stroke: 'var(--accent)', 'stroke-width': 2, 'stroke-dasharray': '5 4'}));
    }
    svg.append(draw('polyline', {points: steps(r, 2026).map(pt).join(' '), fill: 'none', stroke: 'var(--color-fg)', 'stroke-width': 2.5, 'stroke-linejoin': 'round'}));
    let free = -99;
    const named = r.steps.map((s, i) => [s, (i + 1 < r.steps.length ? r.steps[i + 1][0] : 2026) - s[0]]).sort((a, b) => b[1] - a[1]).slice(0, w < 560 ? 3 : 5).sort((a, b) => a[0][0] - b[0][0]);
    for (const [s] of named) {
      const px = x(s[0]), right = px > w * .72, text = `${s[2].split(' ').pop()} ${num(r.key, s[1])}`, wide = text.length * 7.4, left = right ? px - wide : px;
      if (left < free) continue;
      free = left + wide + 6;
      svg.append(draw('circle', {cx: px, cy: y(s[1]), r: 4, fill: 'var(--color-fg)'}), draw('text', {x: right ? px - 7 : px, y: y(s[1]) - 9, 'text-anchor': right ? 'end' : 'start'}, text));
    }
    svg.append(draw('text', {x: 0, y: h + 20}, y0), draw('text', {x: x(2026), y: h + 20, 'text-anchor': end > 2027 && x(end) - x(2026) > 60 ? 'middle' : 'end'}, 2026));
    if (end > 2027 && x(end) - x(2026) > 60) svg.append(draw('text', {x: w, y: h + 20, 'text-anchor': 'end'}, end));
    $('rb-chart').replaceChildren(svg);
  }

  function one() {
    const r = rec(), say = [], n = r.next;
    $('rb-title').textContent = `${label(r.key, fmt)}, ${FORMATS[fmt]}: ${num(r.key, r.value)} by ${r.who}`;
    if (r.freak != null) say.push(make('p', null, make('b', null, `${word(r.freak)}. `), `The best man got this far or further in ${often(r.freak)} replays. Four replays in five ended between ${num(r.key, r.range[0])} and ${num(r.key, r.range[2])}, with ${num(r.key, r.range[1])} in the middle.`,
      r.freak > .97 ? ' When nearly every replay beats the real thing, suspect the replays: they may make this too easy.' : ''));
    else say.push(make('p', null, make('b', null, 'Can’t be judged. '), `The tenth-best man here has ${num(r.key, r.off[0])}, but in the replays he usually has ${num(r.key, r.off[1])}. That’s too far from real cricket to call this record a freak or not.`));
    if (n) say.push(make('p', null, make('b', null, `${pct(n[1].p)} to fall by ${D.end[1]}. `), n[1].range[0] === n[1].range[2] ? 'More likely than not it stands exactly where it is now.' : `Four times in five the record will stand between ${num(r.key, n[1].range[0])} and ${num(r.key, n[1].range[2])} by then. The holder can break his own record.`,
      r.off && r.off[1] > r.off[0] ? ' The replays make this one a little too easy, so read the chance as on the high side.' : ''));
    if (r.key === 'caps') say.push(make('p.rb-note', null, `Only matches in which he batted or bowled count here, because that’s what the replays play.${r.played ? ` ${r.who} was picked for ${num(r.key, r.played)}.` : ''}`));
    $('rb-say').replaceChildren(...say);
    chart(r);
    const box = $('rb-men');
    if (!n || n[2].p < .01) { box.replaceChildren(); return; }
    const m = men(r, 2), rows = m.named.map(([who, p]) => [who, p]);
    if (m.fresh >= .01) rows.push(['Somebody yet to make his debut', m.fresh]);
    box.replaceChildren(make('h3', null, r.theirs ? 'Who may pass it' : `Who would hold it in ${D.end[2]}`), rows.length ? make('ul', null, rows.map(([who, p]) => make('li', null, make('span', null, who), make('b', null, pct(p))))) : make('p', null, 'No one man stands out.'),
      r.theirs ? make('p.rb-note', null, 'These are from ', make('a', {href: '../careers/'}, 'Career Forecasts'), `, which follows each man more closely and to the end of his career. Nobody gets a better chance here than there.${n[1].own.p - n[1].p > .05 ? ` Left to themselves, this page’s replays said ${pct(n[1].own.p)} by ${D.end[1]}, which was too bold about ${n[1].own.men[0][0]}.` : ''}`)
        : make('p.rb-note', null, 'The rest is spread over many others. The replays don’t know who is injured or has said he’ll retire.'));
  }

  function again() {
    const f = F(), n = f.books.length;
    let i = Math.floor(Math.random() * n);
    if (i === last) i = (i + 1) % n;
    last = i;
    $('rb-universe').textContent = `${FORMATS[fmt]}, replay ${i + 1} of ${n}`;
    $('rb-book').replaceChildren(...f.booked.map((k, j) => {
      const b = f.books[i][j], r = f.records.find((x) => x.key === k);
      return make('tr', null, make('th', {scope: 'row'}, label(k, fmt)), make('td', null, make('b', null, num(k, r.value)), make('small', null, r.who)),
        make('td', {class: b && b[0] > r.value ? 'is-more' : null}, b ? [make('b', null, num(k, b[0])), make('small', null, `${b[1]}, ${b[2]}`)] : 'Nobody'));
    }));
  }

  function all() { tabs(); list(); one(); again(); }
  fetch(window.RECORDS).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).then((d) => {
    D = d;
    all();
    $('rb-again').addEventListener('click', again);
    let w = innerWidth;
    addEventListener('resize', () => { if (innerWidth !== w) { w = innerWidth; chart(rec()); } });
    $('records-app').setAttribute('data-ready', '');
  }).catch(() => { $('rb-list').replaceChildren(make('li', null, 'The records didn’t load. Reload the page to try again.')); });
}(this));
