// The Career Forecasts page. assets/careers-core.js reads the numbers; window.CAREERS_DATA has the files' addresses.
(function () {
  'use strict';
  const {Careers, about, ticks} = CareersCore, FORMATS = {test: 'Tests', odi: 'ODIs', t20i: 'T20Is'}, FIRST = {test: 'Joe Root', odi: 'Virat Kohli', t20i: 'Babar Azam'};
  const WORLD = {test: ['Tendulkar', 15921], odi: ['Tendulkar', 18426]}, SHORT = 15;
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
  const $ = (id) => document.getElementById(id), num = (n) => n.toLocaleString('en-GB'), pct = (p) => (p < .01 ? 'under 1%' : p > .99 ? 'over 99%' : `${Math.round(100 * p)}%`);
  const day = (iso) => new Date(`${iso}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'});
  const range = (a, b) => (about(a) === about(b) ? num(about(a)) : `${num(about(a))}–${num(about(b))}`);
  const files = {};
  let C, man, fmt = 'test', all = false, extra, then = 'test';

  function svg(p, W) {
    const H = W < 520 ? 270 : 340, L = 54, R = W < 520 ? 66 : 78, T = 14, B = 30, y0 = p.debut - 1, y1 = Math.max(C.lastYear(p), C.meta.cut + 2), cut = C.meta.cut;
    const top = Math.max(p.finish.hi, p.now, 50) * 1.06, x = (y) => L + ((W - L - R) * (y - y0)) / (y1 - y0), y = (v) => H - B - ((H - T - B) * v) / top, f = (n) => n.toFixed(1);
    const line = (pts) => pts.map(([a, b], i) => `${i ? 'L' : 'M'}${f(x(a))} ${f(y(b))}`).join('');
    const fan = [[cut, p.now, p.now, p.now, p.now, p.now], ...p.fan.map((q, i) => [cut + 1 + i, ...q])];
    const area = (a, b) => `${line(fan.map((q) => [q[0], q[b]]))}L${line(fan.map((q) => [q[0], q[a]]).reverse()).slice(1)}Z`;
    const past = [[y0, 0], ...p.history.map((v, i) => [p.debut + i, v])], step = [1, 2, 5, 10].find((s) => (y1 - y0) / s <= (W < 520 ? 5 : 9)) || 10, years = [], rec = WORLD[fmt];
    for (let k = Math.ceil(y0 / step) * step; k <= y1; k += step) years.push(k);
    const end = p.fan[p.fan.length - 1], ly = (v) => f(Math.min(H - B - 2, Math.max(T + 8, y(v) + 4)));
    const apart = y(end[0]) - y(end[2]) > 15 && y(end[2]) - y(end[4]) > 15;
    return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true">`
      + ticks(top).map((v) => `<path class="cf-grid" d="M${L} ${f(y(v))}H${W - R}"/><text class="cf-tick" x="${L - 7}" y="${f(y(v) + 4)}" text-anchor="end">${num(v)}</text>`).join('')
      + years.map((k) => `<text class="cf-tick" x="${f(x(k))}" y="${H - 8}" text-anchor="middle">${k}</text>`).join('')
      + (rec && rec[1] < top && rec[1] > p.now ? `<path class="cf-record" d="M${L} ${f(y(rec[1]))}H${W - R}"/><text class="cf-tick" x="${L + 4}" y="${f(y(rec[1]) - 6)}">${rec[0]} ${num(rec[1])}</text>` : '')
      + `<path class="cf-wide" d="${area(1, 5)}"/><path class="cf-half" d="${area(2, 4)}"/><path class="cf-mid" d="${line(fan.map((q) => [q[0], q[3]]))}"/><path class="cf-past" d="${line(past)}"/>`
      + `<circle class="cf-now" cx="${f(x(cut))}" cy="${f(y(p.now))}" r="4.5"/>`
      + `<text class="cf-end" x="${W - R + 7}" y="${ly(end[2])}">${num(about(end[2]))}</text>`
      + (apart ? `<text class="cf-tick" x="${W - R + 7}" y="${ly(end[4])}">${num(about(end[4]))}</text><text class="cf-tick" x="${W - R + 7}" y="${ly(end[0])}">${num(about(end[0]))}</text>` : '')
      + `<path class="cf-hair" d="M0 ${T}V${H - B}" visibility="hidden"/></svg>`;
  }
  function chart() {
    const box = $('cf-chart'), W = Math.max(280, Math.round(box.clientWidth)), p = man;
    box.innerHTML = svg(p, W);
    const s = box.firstChild, hair = s.querySelector('.cf-hair'), L = 54, R = W < 520 ? 66 : 78, y0 = p.debut - 1, y1 = Math.max(C.lastYear(p), C.meta.cut + 2);
    const read = (e) => {
      const b = s.getBoundingClientRect(), k = Math.round(y0 + ((e.clientX - b.left) * (W / b.width) - L) / (W - L - R) * (y1 - y0)), year = Math.min(y1, Math.max(p.debut, k)), q = C.at(p, year), at = L + ((W - L - R) * (year - y0)) / (y1 - y0);
      hair.setAttribute('transform', `translate(${at.toFixed(1)} 0)`); hair.setAttribute('visibility', 'visible');
      $('cf-read').textContent = q.real != null ? `End of ${year}: ${num(q.real)} runs.` : `By the end of ${year}: about ${num(about(q.mid))}; four in five between ${num(about(q.lo))} and ${num(about(q.hi))}.`;
    };
    s.addEventListener('pointermove', read); s.addEventListener('pointerdown', read);
    s.addEventListener('pointerleave', () => { hair.setAttribute('visibility', 'hidden'); $('cf-read').textContent = 'Point at a year to read it.'; });
  }
  function headline(p) {
    const what = FORMATS[fmt].replace(/s$/, ''), f = p.finish;
    if (p.over >= .5) return `He may already be done: in ${pct(p.over)} of the futures he never plays another ${what}.`;
    const until = `${p.until[0] <= C.meta.cut ? 'he may have played his last, or go on' : `he plays on until ${p.until[0]} at least, and perhaps`} to ${p.until[2]}`;
    return `Likely to finish with about ${num(about(f.mid))} ${what} runs. Four times in five, he ends on ${range(f.lo, f.hi)}, and ${p.until[0] === p.until[2] ? `plays until ${p.until[2]}` : until}.`;
  }
  function drawMan() {
    const p = man, what = FORMATS[fmt].replace(/s$/, '');
    $('cf-name').textContent = p.name;
    $('cf-about').textContent = `${p.side} · ${p.age === null ? 'age not on file' : `${Math.floor(p.age)} years old`} · ${num(p.now)} runs in ${fmt === 'test' ? '' : 'the '}${num(p.matches)} ${p.matches === 1 ? what : FORMATS[fmt]}${fmt === 'test' ? '' : ' he batted or bowled in'} · last one: ${day(p.last)}`;
    $('cf-headline').textContent = headline(p);
    $('cf-quiet').textContent = p.quiet ? `He hasn’t played ${/^O/.test(what) ? 'an' : 'a'} ${what} since ${day(p.last)}. The model counts that against him, but it isn’t told of injuries or retirements.` : '';
    if (p.side === 'Afghanistan') $('cf-quiet').textContent = `${$('cf-quiet').textContent} Our files lack ${fmt === 't20i' ? 'most of Afghanistan’s T20Is' : fmt === 'odi' ? '15 of Afghanistan’s ODIs since September 2024' : 'Afghanistan’s seven Tests since March 2024'}, so his runs, and the forecast with them, may be too low.`.trim();
    chart();
    $('cf-read').textContent = 'Point at a year to read it.';
    $('cf-table').replaceChildren(make('table', null, make('thead', null, make('tr', null, ['End of', 'Low', 'Middle', 'High'].map((t) => make('th', {scope: 'col'}, t)))),
      make('tbody', null, p.fan.map((q, i) => make('tr', null, make('th', {scope: 'row'}, String(C.meta.cut + 1 + i)), [q[0], q[2], q[4]].map((v) => make('td', null, num(about(v)))))))));
    const marks = $('cf-marks');
    if (fmt === 't20i') marks.replaceChildren(make('p.tc-note', null, 'No odds here. On past T20Is they were too low: more men reached the big totals than the model expected.'));
    else if (!p.marks.length) marks.replaceChildren(make('p.tc-note', null, 'No round number is within reach. Odds are shown only for a mark he is at least a quarter of the way to; on longer shots the model has been too bold.'));
    else marks.replaceChildren(make('ul.cf-odds', null, p.marks.map(([k, q]) => make('li', null, make('span', null, `${num(k)} runs`), bar(q), make('b', null, pct(q))))));
  }
  const bar = (q) => make('span.cf-bar', {'aria-hidden': 'true'}, make('i', {style: `width:${(100 * q).toFixed(1)}%`}));
  const who = (p) => make('button.cf-who', {type: 'button', onclick: () => { pick(p); $('cf-man').scrollIntoView({block: 'start'}); $('cf-name').focus({preventScroll: true}); }}, p.name);
  function pick(p, quiet) {
    man = p; drawMan(); $('cf-q').value = ''; $('cf-found').replaceChildren();
    if (!quiet) { $('cf-live').textContent = `${p.name}. ${headline(p)}`; try { history.replaceState(null, '', `?f=${fmt}&p=${encodeURIComponent(p.name)}`); } catch (e) { /* opened from a file */ } }
  }
  function drawList() {
    const l = C.list($('cf-side').value, $('cf-by').value), shown = all ? l : l.slice(0, SHORT);
    $('cf-list').replaceChildren(make('li.cf-head', {'aria-hidden': 'true'}, make('span', null, 'Player'), make('span', null, 'Now'), make('span', null, 'Likely finish'), make('span', null, 'Four in five')),
      ...shown.map((p) => make('li', null, make('span.cf-man', null, who(p), make('small', null, `${p.side}${p.age === null ? '' : `, ${Math.floor(p.age)}`}${p.quiet ? `, last played ${day(p.last)}` : ''}`)),
        make('span', null, make('span.tc-vh', null, 'now '), num(p.now)), make('b', null, make('span.tc-vh', null, 'likely finish '), num(about(p.finish.mid))), make('span', null, make('span.tc-vh', null, 'range '), range(p.finish.lo, p.finish.hi)))));
    $('cf-more').hidden = all || l.length <= SHORT; $('cf-more').textContent = `Show all ${l.length}`;
  }
  function drawRecords() {
    const mine = extra.records.filter((r) => r[1] !== 'World' && r[3] >= 1000), row = ([f, side, holder, mark, on, p, men]) => make('li', null,
      make('span.cf-man', null, make('b', null, `${side}, ${FORMATS[f]}`), make('small', null, `${holder}${on ? ' now has' : ','} ${num(mark)}${men.length ? `. ${on ? 'To end above him' : 'Nearest'}: ${men.map((m) => `${m[0]} ${pct(m[1])}`).join(', ')}` : '. Nobody near enough to name'}`)), bar(p), make('b', null, pct(p)));
    $('cf-likely').replaceChildren(...mine.slice(0, 7).map(row)); $('cf-safe').replaceChildren(...mine.slice(-7).reverse().map(row));
  }
  function drawPast() {
    const d = extra.past[then], TOP = then === 'test' ? 23000 : 28000, at = (v) => `${(100 * Math.min(TOP, v)) / TOP}%`;
    const row = ([name, side, cut, had, lo, mid, hi, real, on]) => make('li', null, make('span.tc-vh', null, `${name}, end of ${cut}: had ${num(had)}, forecast ${num(about(mid))}, range ${range(lo, hi)}, ${on ? 'now on' : 'finished on'} ${num(real)}`),
      make('span.cf-man', {'aria-hidden': 'true'}, make('b', null, name), make('small', null, `end of ${cut}, on ${num(had)}`)),
      make('span.cf-track', {'aria-hidden': 'true'}, make('i.cf-r', {style: `left:${at(lo)};width:calc(${at(hi)} - ${at(lo)})`}), make('i.cf-m', {style: `left:${at(mid)}`}), make(on ? 'i.cf-d.is-on' : 'i.cf-d', {style: `left:${at(real)}`})),
      make('span', {'aria-hidden': 'true'}, num(about(mid))), make('b', {'aria-hidden': 'true'}, num(real)));
    const head = () => make('li.cf-head', {'aria-hidden': 'true'}, make('span', null, 'At 25'), make('span.cf-track'), make('span', null, 'Forecast'), make('span', null, 'Real'));
    $('cf-great').replaceChildren(head(), ...d.great.slice(0, 14).map(row)); $('cf-missed').replaceChildren(head(), ...d.missed.slice(0, 7).map(row));
    $('cf-then').textContent = `Both lists were picked with hindsight. The fair count is everybody: of ${num(d.men)} men of 25 since ${d.since} whose careers are over, ${Math.round(100 * d.inside)}% finished inside the range. For the ${d.top} men it expected to make 4,000 or more, the range held for ${Math.round(100 * d.top_inside)}%, and they averaged ${num(d.top_real)} runs against a forecast of ${num(d.top_said)}.`;
    for (const b of document.querySelectorAll('#cf-when button')) b.setAttribute('aria-pressed', String(b.dataset.f === then));
  }
  const load = (k) => (files[k] = files[k] || fetch(window.CAREERS_DATA[k]).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }));
  async function show(f, name, quiet) {
    const file = await load(f);
    fmt = f; C = Careers(file); all = false;
    for (const b of document.querySelectorAll('#cf-format button')) b.setAttribute('aria-pressed', String(b.dataset.f === f));
    $('cf-side').replaceChildren(make('option', {value: ''}, 'Every side'), ...C.sides.map((s) => make('option', {value: s}, s)));
    $('cf-body').hidden = false; $('cf-wait').hidden = true;
    pick((name && C.named(name)) || C.named(FIRST[f]) || C.men[0], quiet); drawList();
  }
  const failed = () => { $('cf-wait').hidden = false; $('cf-wait').textContent = 'The numbers didn’t load. Reload the page to try again.'; };
  const q = $('cf-q'), found = $('cf-found');
  q.addEventListener('input', () => { const l = C.find(q.value); found.replaceChildren(...l.map((p) => make('button', {type: 'button', onclick: () => pick(p)}, p.name, make('small', null, `${p.side}, ${num(p.now)} runs`))), ...(q.value.trim() && !l.length ? [make('p.tc-note', null, `Nobody by that name has played ${FORMATS[fmt]} in the last two years.`)] : [])); });
  q.addEventListener('keydown', (e) => { const b = found.querySelector('button'); if (b && e.key === 'Enter') { e.preventDefault(); b.click(); } if (b && e.key === 'ArrowDown') { e.preventDefault(); b.focus(); } });
  for (const b of document.querySelectorAll('#cf-format button')) b.addEventListener('click', () => show(b.dataset.f, man && man.name).catch(failed));
  for (const b of document.querySelectorAll('#cf-when button')) b.addEventListener('click', () => { then = b.dataset.f; drawPast(); });
  $('cf-side').addEventListener('change', drawList); $('cf-by').addEventListener('change', drawList);
  $('cf-more').addEventListener('click', () => { all = true; drawList(); });
  let wide = 0;
  if (window.ResizeObserver) new ResizeObserver(() => { const w = $('cf-chart').clientWidth; if (man && w && w !== wide) { wide = w; chart(); } }).observe($('cf-chart'));
  const ask = new URLSearchParams(location.search), first = FORMATS[ask.get('f')] ? ask.get('f') : 'test';
  show(first, ask.get('p'), true).then(() => Promise.all([load('records'), load('past')])).then(([r, p]) => { extra = {records: r.records, past: p}; drawRecords(); drawPast(); $('cf-extra').hidden = false; }).catch(failed);
}());
