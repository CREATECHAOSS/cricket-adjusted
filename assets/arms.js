// The Arms Race page. window.ARMS says where the files are. The sums and words at the top are checked by scripts/test_arms.js.
const ArmsCore = (function () {
  'use strict';
  const MEASURES = [['six_mid', 'Sixes, overs 7 to 15'], ['six_pp', 'Sixes, overs 1 to 6'], ['six_death', 'Sixes, overs 16 to 20'], ['rr_mid', 'Runs an over, overs 7 to 15'], ['rr', 'Runs an over, whole innings'], ['par', 'First-innings total']];
  const PARTS = [['same risk', 'The same men, scoring faster', 'At the same grounds, in the same overs, for no more wickets'], ['batter', 'Better batters coming in', 'New men against those they replaced'],
    ['extras', 'More wides and no-balls', 'Runs that aren’t off the bat, and the extra balls'], ['situation', 'Wickets in hand', 'More of the innings batted with men already out'],
    ['bowler', 'Bowlers coming and going', 'New men against those they replaced'], ['ground', 'Different grounds', 'Playing more, or less, at the fast-scoring ones'], ['risk', 'More risk', 'Extra wickets given up in return for runs']];
  const digits = (m) => (m === 'par' ? 0 : 1);
  const num = (v, d = 1) => Number(v).toFixed(d).replace(/^-/, '−');
  const signed = (v, d = 1) => (Number(v.toFixed(d)) > 0 ? '+' : '') + num(v, d);
  // {competition: {past: [[season, value]], next: [[season, low, middle, high]]}}, the busiest measure of who is still going first
  function lines(S, F, measure) {
    const out = {};
    for (const [m, c, y, v] of S.rows) if (m === measure && y >= 2008) (out[c] = out[c] || {past: [], next: []}).past.push([y, v]);
    for (const [m, c, y, lo, mid, hi] of F.rows) if (m === measure && out[c]) out[c].next.push([y, lo, mid, hi]);
    for (const c in out) { out[c].past.sort((a, b) => a[0] - b[0]); out[c].next.sort((a, b) => a[0] - b[0]); }
    return out;
  }
  const parts = (why) => PARTS.map(([k, title, what]) => { const p = why.parts[k]; return {title, what, size: 20 * p.size, low: 20 * p.low, high: 20 * p.high, sure: p.passed}; });
  // one man's fastest three seasons in one style: [last season, his rate, the game's then, caught in, early enough to list]
  function story(style, r) {
    if (!r) return '';
    const [y, rate, then, caught] = r, six = style === 'six', unit = (v) => (six ? `${num(v)} balls in 100` : `${num(v, 0)} a 100 balls`);
    const lead = six ? `At his quickest, to ${y}, he hit ${unit(rate)} for six. The whole game hit ${num(then)}.` : `In the first six overs he scored ${unit(rate)} at his quickest, to ${y}. The whole game scored ${num(then, 0)}.`;
    if (rate <= then) return `${lead} He was never ahead of it.`;
    return `${lead} ${caught ? `It got there in ${caught}.` : 'It hasn’t got there yet.'}`;
  }
  const plain = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const search = (men, q) => { const w = plain(q).split(/\s+/).filter(Boolean); return w.length ? men.filter((m) => w.every((x) => plain(`${m[0]} ${m[1]}`).includes(x))).slice(0, 8) : []; };
  const FATE = {spread: 'Spread', 'died out': 'Died out', 'went away': 'Fading', 'no clear change': 'No clear change'};
  return {MEASURES, digits, num, signed, lines, parts, story, search, FATE};
}());
if (typeof module !== 'undefined') module.exports = ArmsCore;
else (async function () {
  'use strict';
  const C = ArmsCore, $ = (id) => document.getElementById(id), SVG = 'http://www.w3.org/2000/svg';
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const draw = (name, a, text) => { const e = document.createElementNS(SVG, name); for (const k in a) e.setAttribute(k, a[k]); if (text != null) e.textContent = text; return e; };
  const [S, F, R, K] = await Promise.all(['seasons', 'frozen', 'race', 'check'].map((k) => fetch(ARMS[k]).then((r) => r.json())));
  const press = (box, items, on, then) => {
    box.innerHTML = items.map(([k, t]) => `<button type="button" data-k="${k}" aria-pressed="${k === on}">${esc(t)}</button>`).join('');
    box.onclick = (e) => { const b = e.target.closest('button'); if (!b) return; box.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x === b)); then(b.dataset.k); };
  };

  // ---------------------------------------------------------------- the seasons and the forecast
  let measure = 'six_mid';
  function grid() {
    const L = C.lines(S, F, measure), d = C.digits(measure), tested = K.forecast[measure].passed, box = $('ar-grid');
    const all = Object.values(L).flatMap((c) => [...c.past.map((p) => p[1]), ...c.next.flatMap((p) => [p[1], p[3]])]), lo = measure === 'par' ? 120 : measure.startsWith('rr') ? 5 : 0, hi = Math.max(...all) * 1.04;
    $('ar-say').textContent = (measure.startsWith('six') ? 'Sixes in one innings. ' : '') + (tested ? '' : 'Our forecast of this didn’t pass its test, so only the past is shown.');
    const order = Object.keys(S.names).filter((c) => L[c]);
    box.replaceChildren(...order.map((c) => {
      const cell = document.createElement('div'), {past, next} = L[c], end = past[past.length - 1], far = next[next.length - 1];
      cell.innerHTML = `<h3>${esc(S.names[c])}</h3><p class="ar-note">${end[0]}: ${C.num(end[1], d)}${far ? `<br>${far[0]}: ${C.num(far[1], d)} to ${C.num(far[3], d)}` : ''}</p>`;
      box.append(cell);
      const w = Math.max(cell.clientWidth, 130), h = 120, l = 24, x = (y) => l + ((y - 2008) / (2029 - 2008)) * (w - l - 4), y = (v) => 8 + (1 - (v - lo) / (hi - lo)) * (h - 30), pts = (a) => a.map(([p, v]) => `${x(p).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
      const svg = draw('svg', {viewBox: `0 0 ${w} ${h}`, height: h, role: 'img', 'aria-label': `${S.names[c]}, ${past[0][0]} to ${end[0]}: from ${C.num(past[0][1], d)} to ${C.num(end[1], d)}`});
      for (const v of [lo, (lo + hi) / 2]) svg.append(draw('line', {x1: l, x2: w, y1: y(v), y2: y(v), style: 'stroke:var(--cds-chart-grid)'}), draw('text', {x: l - 5, y: y(v) + 4, 'text-anchor': 'end'}, C.num(v, measure === 'par' || lo ? 0 : 1)));
      svg.append(draw('text', {x: l, y: h - 4}, '2008'), draw('text', {x: w, y: h - 4, 'text-anchor': 'end'}, '2029'));
      if (next.length) {
        const a = [[end[0], end[1], end[1], end[1]], ...next];
        svg.append(draw('polygon', {points: `${pts(a.map((p) => [p[0], p[1]]))} ${pts(a.map((p) => [p[0], p[3]]).reverse())}`, style: 'fill:var(--accent);opacity:.2'}), draw('polyline', {points: pts(a.map((p) => [p[0], p[2]])), style: 'fill:none;stroke:var(--accent);stroke-width:2;stroke-dasharray:4 3'}));
      }
      svg.append(draw('polyline', {points: pts(past), style: 'fill:none;stroke:var(--color-fg);stroke-width:2;stroke-linejoin:round'}), draw('circle', {cx: x(end[0]), cy: y(end[1]), r: 4, style: 'fill:var(--color-fg)'}));
      cell.append(svg);
      return cell;
    }));
    const rows = order.filter((c) => L[c].next.length);
    $('ar-numbers').parentElement.hidden = !rows.length;
    $('ar-numbers').innerHTML = `<table><thead><tr><th scope="col">Competition</th><th scope="col">2026</th>${[2027, 2028, 2029].map((y) => `<th scope="col">${y}</th>`).join('')}</tr></thead><tbody>${rows.map((c) => `<tr><th scope="row">${esc(S.names[c])}</th><td>${C.num((L[c].past.find((p) => p[0] === 2026) || [0, NaN])[1], d)}</td>${[2027, 2028, 2029].map((y) => { const p = L[c].next.find((q) => q[0] === y); return `<td>${p ? `${C.num(p[1], d)} to ${C.num(p[3], d)}` : 'under way'}</td>`; }).join('')}</tr>`).join('')}</tbody></table>`;
  }
  press($('ar-measure'), C.MEASURES, measure, (k) => { measure = k; grid(); });

  // ---------------------------------------------------------------- what it's made of
  const P = C.parts(K.why), low = Math.min(...P.map((p) => p.low)), high = Math.max(...P.map((p) => p.high)), at = (v) => (100 * (v - low)) / (high - low);
  $('ar-parts').innerHTML = P.map((p) => `<li${p.sure ? '' : ' class="is-unsure"'}><div><b>${p.title}</b><small>${p.what}</small></div>
    <div class="ar-bar"><i style="left:${at(Math.min(0, p.size))}%;width:${Math.abs(at(p.size) - at(0))}%"></i><u style="left:${at(p.low)}%;width:${at(p.high) - at(p.low)}%"></u><s style="left:${at(0)}%"></s></div>
    <em>${p.sure ? C.signed(p.size) : 'Too small to tell'}<small>${C.signed(p.low)} to ${C.signed(p.high)}</small></em></li>`).join('');

  // ---------------------------------------------------------------- ahead of their time
  const STYLE = [['six', 'Hitting sixes'], ['power', 'Scoring in the first six overs']];
  function ahead(k) {
    const d = k === 'six' ? 1 : 0, head = (t) => `<thead><tr><th scope="col">Batter</th><th scope="col">${k === 'six' ? 'Sixes per 100 balls' : 'Runs per 100 balls'}</th><th scope="col">The game then</th>${t ? '<th scope="col">Caught in</th>' : ''}</tr></thead>`;
    const table = (rows, t) => `<table>${head(t)}<tbody>${rows.map(([n, y, rate, then, c]) => `<tr><th scope="row">${esc(n)}<small>to ${y}</small></th><td>${C.num(rate, d)}</td><td>${C.num(then, d)}</td>${t ? `<td>${c}<small> (${c - y} years)</small></td>` : ''}</tr>`).join('')}</tbody></table>`;
    $('ar-caught').innerHTML = table(R.ahead[k].caught, true); $('ar-waiting').innerHTML = table(R.ahead[k].waiting, false);
  }
  press($('ar-style'), STYLE, 'six', ahead); ahead('six');
  const q = $('ar-q'), found = $('ar-found');
  const open = (m) => { $('ar-man').innerHTML = `<h3>${esc(m[0])}</h3>${[C.story('six', m[2]), C.story('power', m[3])].filter(Boolean).map((t) => `<p>${t}</p>`).join('')}`; $('ar-man').hidden = false; found.innerHTML = ''; q.value = m[0]; };
  let hits = [];
  q.addEventListener('input', () => { hits = C.search(R.ahead.all, q.value); found.innerHTML = hits.map((m, i) => `<li><button type="button" data-i="${i}">${esc(m[0])}</button></li>`).join('') || (q.value.trim() ? '<li style="padding:10px">No batter with 250 balls by that name.</li>' : ''); });
  q.addEventListener('keydown', (e) => { if (e.key === 'Enter' && hits[0]) open(hits[0]); if (e.key === 'Escape') found.innerHTML = ''; });
  found.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) open(hits[b.dataset.i]); });
  document.addEventListener('click', (e) => { if (!e.target.closest('.ar-find')) found.innerHTML = ''; });

  // ---------------------------------------------------------------- ideas, big totals, the test
  const pc = (v, s) => `${(100 * v).toFixed(s ? 1 : 0)}%`;
  function ideas() {
    $('ar-ideas').replaceChildren(...R.ideas.map((t) => {
      const cell = document.createElement('div'), small = t.top < .1;
      cell.className = 'ar-idea';
      cell.innerHTML = `<h3>${esc(t.title)}</h3><p class="ar-note">${esc(t.what)}</p><p><b>${C.FATE[t.word]}.</b> ${pc(t.first, small)} at first, ${pc(t.last, small)} now</p>`;
      $('ar-ideas').append(cell);
      const w = Math.max(cell.clientWidth, 130), h = 64, a = t.seasons, top = Math.max(...t.line) * 1.05, x = (i) => 4 + (i / (a.length - 1)) * (w - 8), y = (v) => 4 + (1 - v / top) * (h - 24);
      const svg = draw('svg', {viewBox: `0 0 ${w} ${h}`, height: h, role: 'img', 'aria-label': `${t.title}, ${a[0]} to ${a[a.length - 1]}`});
      svg.append(draw('line', {x1: 0, x2: w, y1: y(0), y2: y(0), style: 'stroke:var(--cds-chart-grid)'}), draw('polyline', {points: t.line.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' '), style: `fill:none;stroke:${t.word === 'spread' ? 'var(--accent)' : 'var(--color-fg)'};stroke-width:2;stroke-linejoin:round`}),
        draw('text', {x: 0, y: h - 2}, a[0]), draw('text', {x: w, y: h - 2, 'text-anchor': 'end'}, a[a.length - 1]));
      cell.append(svg);
      return cell;
    }));
  }
  $('ar-big').innerHTML = `<table><thead><tr><th scope="col">Season</th><th scope="col">Average</th><th scope="col">200 or more</th><th scope="col">250 or more</th><th scope="col">300 or more</th></tr></thead><tbody>${R.big.slice(-10).reverse().map(([y, n, a, b, c, m]) => `<tr><th scope="row">${y}</th><td>${C.num(m, 0)}</td><td>${pc(a / n)}</td><td>${b}</td><td>${c}</td></tr>`).join('')}</tbody></table>`;
  const NAMES = {rr: 'Runs an over', rr_pp: 'Runs an over, 1 to 6', rr_mid: 'Runs an over, 7 to 15', rr_death: 'Runs an over, 16 to 20', six: 'Sixes', six_pp: 'Sixes, 1 to 6', six_mid: 'Sixes, 7 to 15', six_death: 'Sixes, 16 to 20', wk: 'Wickets', wk_pp: 'Wickets, 1 to 6', wk_mid: 'Wickets, 7 to 15', wk_death: 'Wickets, 16 to 20', par: 'First-innings total'};
  $('ar-check').innerHTML = `<table><thead><tr><th scope="col">Measure</th><th scope="col">Ours</th><th scope="col">Same as last year</th><th scope="col">Straight line</th><th scope="col">Ranges held</th><th scope="col">Passed</th></tr></thead><tbody>${Object.entries(K.forecast).sort((a, b) => b[1].passed - a[1].passed).map(([k, v]) => `<tr><th scope="row">${NAMES[k]}</th><td>${C.num(v.error)}%</td><td>${C.num(v.same)}%</td><td>${C.num(v.line)}%</td><td>${pc(v.held)}</td><td>${v.passed ? 'Yes' : 'No'}</td></tr>`).join('')}</tbody></table>`;
  const size = () => { grid(); ideas(); };
  size();
  let wide = innerWidth;
  addEventListener('resize', () => { if (innerWidth !== wide) { wide = innerWidth; size(); } });
}());
