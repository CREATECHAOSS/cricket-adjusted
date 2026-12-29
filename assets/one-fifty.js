/* One Hundred and Fifty: one chart that follows the reader through fifteen decades. The words are already on the page; this draws data/one-fifty/page.json (scripts/one_fifty.py).
   A birth year is kept in the box it's typed in and nowhere else. scripts/test_one_fifty.js runs the first half. */
(function (root) {
  'use strict';
  /** The years a chapter covers. */
  const span = (d, last) => [d === 1880 ? 1877 : d, Math.min(d + 9, last)];
  const say = (v, m) => `${m.dp ? v.toFixed(m.dp) : Math.round(v)}${m.unit === '%' ? '%' : ''}`;

  /** The words for a birth year, or null if it isn't one. */
  function born(text, years) {
    const y = /^\d{4}$/.test((text || '').trim()) ? +text : 0, last = years[years.length - 1][0];
    if (y < 1877 || y > last) return null;
    const all = years.reduce((s, r) => s + r[1], 0), then = (years.find((r) => r[0] === y) || [0, 0])[1], since = years.reduce((s, r) => s + (r[0] > y ? r[1] : 0), 0);
    const share = 100 * since / all;
    return {y, words: `${then ? `${then} ${then === 1 ? 'Test' : 'Tests'} began in ${y}` : `No Test was played in ${y}`}. ${since ? `There have been ${since.toLocaleString('en-GB')} since: ${share < 1 ? 'fewer than one' : Math.round(share)} in every 100 ever played.` : 'That’s the latest year we have.'}`};
  }

  /** Round marks for an axis from zero. */
  function ticks(top) {
    const step = [0.5, 1, 2, 5, 10, 20, 25, 50, 100, 200].find((s) => top / s <= 4) || 500, out = [];
    for (let v = 0; v <= top + 1e-9; v += step) out.push(v);
    return out;
  }
  const FEWEST = 5;                                            // a year of one Test says nothing
  const T = {span, say, born, ticks};
  if (typeof module !== 'undefined') { module.exports = T; return; }

  const $ = (id) => document.getElementById(id), svg = $('of-svg'), still = root.matchMedia('(prefers-reduced-motion: reduce)');
  const chapters = [...document.querySelectorAll('.of-ch')];
  let D = null, at = 0, you = null, shown = null, frame = 0;

  const measure = () => ($('of-pick').value || D.chapters[at].about);
  function levels(key) {                                       // each point as a share of the height, so one measure can slide into another
    const m = D.measures[key], n = new Map(D.years), by = new Map(m.years.filter((r) => n.get(r[0]) >= FEWEST)), top = Math.max(...m.decades, ...by.values()) * 1.04;
    return {key, top, dec: m.decades.map((v) => v / top), years: D.years.map(([y]) => (by.has(y) ? by.get(y) / top : null))};
  }

  function draw(L, mix) {
    const W = Math.max(280, svg.clientWidth), small = root.matchMedia('(max-width: 860px)').matches, H = small ? 168 : Math.max(300, Math.min(440, root.innerHeight - 260)), left = 34, right = W - 8, top = 18, base = H - 24;
    const last = D.years[D.years.length - 1][0], X = (y) => left + (right - left) * (y - 1876.5) / (last + 1 - 1876.5), Y = (v) => base - (base - top) * v;
    const m = D.measures[L.key], [a, b] = span(D.chapters[at].d, last), xs = D.chapters.map((c) => { const s = span(c.d, last); return (X(s[0] - .5) + X(s[1] + .5)) / 2; });
    const pts = L.dec.map((v, i) => `${xs[i].toFixed(1)},${Y(v).toFixed(1)}`);
    let s = `<rect class="band" x="${X(a - .5)}" y="${top}" width="${X(b + .5) - X(a - .5)}" height="${base - top}" rx="4"/>`;
    for (const v of ticks(L.top)) s += `<line class="grid" x1="${left}" x2="${right}" y1="${Y(v / L.top)}" y2="${Y(v / L.top)}"/><text x="${left - 7}" y="${Y(v / L.top) + 4}" text-anchor="end">${v}</text>`;
    for (const y of [1880, 1900, 1920, 1940, 1960, 1980, 2000, 2020]) if (!small || y % 40 === 0) s += `<text x="${X(y)}" y="${H - 5}" text-anchor="middle">${y}</text>`;
    D.years.forEach(([y, n], i) => {
      const v = L.years[i];
      if (v !== null) s += `<circle class="year" cx="${X(y).toFixed(1)}" cy="${Y(v).toFixed(1)}" r="${(1 + Math.sqrt(n) / 2.6).toFixed(1)}" opacity="${((y >= a && y <= b ? .6 : y < a ? .26 : .1) * mix).toFixed(2)}"/>`;
    });
    if (at < pts.length - 1) s += `<polyline class="line later" points="${pts.slice(at).join(' ')}"/>`;
    s += `<polyline class="line" points="${pts.slice(0, at + 1).join(' ')}"/>`;
    pts.forEach((p, i) => { const [x, y] = p.split(','); s += `<circle class="dec${i > at ? ' later' : ''}" data-i="${i}" cx="${x}" cy="${y}" r="${i === at ? 8 : 4.5}"/>`; });
    if (you) { const x = X(you), flip = x > W * .7; s += `<line class="you" x1="${x}" x2="${x}" y1="${top - 4}" y2="${base}"/><text class="youtext" x="${x + (flip ? -6 : 6)}" y="${top + 6}" text-anchor="${flip ? 'end' : 'start'}">You, ${you}</text>`; }
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('height', H);
    svg.innerHTML = s;
    $('of-dots').style.visibility = m.years.length ? '' : 'hidden';
    const c = D.chapters[at], who = m.who[at];
    svg.setAttribute('aria-label', `${m.name}, decade by decade. ${c.name}: ${say(m.decades[at], m)}${m.unit === '%' ? '' : ` ${m.unit}`}.`);
    $('of-name').textContent = m.name;
    $('of-now').textContent = who ? `${c.name}: ${who}` : c.name;
    $('of-value').innerHTML = `${say(m.decades[at], m)}${m.unit === '%' ? '' : `<small>${m.unit}</small>`}`;
  }

  function show() {
    const to = levels(measure()), from = shown;
    cancelAnimationFrame(frame);
    if (!from || from.key === to.key || still.matches) { shown = to; draw(to, 1); return; }
    const start = performance.now();
    const go = (now) => {
      const t = Math.min(1, (now - start) / 420), e = 1 - (1 - t) ** 3, mix = (p, q) => (p === null || q === null ? q : p + (q - p) * e);
      const L = {...to, dec: to.dec.map((v, i) => mix(from.dec[i], v)), years: to.years.map((v, i) => mix(from.years[i], v))};
      shown = L;
      draw(L, from.years.some((v) => v !== null) ? 1 : e);
      if (t < 1) frame = requestAnimationFrame(go); else shown = to;
    };
    frame = requestAnimationFrame(go);
  }

  function where() {                                           // the chapter that crosses a line a little below the chart (phones) or a third of the way down
    const small = root.matchMedia('(max-width: 860px)').matches, line = small ? $('of-chart').getBoundingClientRect().bottom + 110 : root.innerHeight * .4;
    let i = 0;
    chapters.forEach((c, k) => { if (c.getBoundingClientRect().top <= line) i = k; });
    if (i !== at) { at = i; show(); }
  }

  fetch(root.ONE_FIFTY).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).then((d) => {
    D = d;
    $('of-pick').innerHTML = '<option value="">What changed most in each decade</option>' + Object.entries(D.measures).map(([k, m]) => `<option value="${k}">${m.name}</option>`).join('');
    $('of-chart').hidden = $('of-born').hidden = false;
    show(); where();
    let wait = false;
    addEventListener('scroll', () => { if (!wait) { wait = true; requestAnimationFrame(() => { wait = false; where(); }); } }, {passive: true});
    addEventListener('resize', () => { draw(shown, 1); where(); });
    $('of-pick').addEventListener('change', show);
    svg.addEventListener('click', (e) => { const i = e.target.dataset && e.target.dataset.i; if (i) chapters[i].scrollIntoView({behavior: still.matches ? 'auto' : 'smooth'}); });
    const read = () => {
      const t = $('of-year').value, b = born(t, D.years);
      you = b && b.y;
      $('of-say').textContent = b ? b.words : t.length === 4 ? `Type a year from 1877 to ${D.years[D.years.length - 1][0]}.` : '';
      draw(shown, 1);
    };
    $('of-year').addEventListener('input', read);
    read();
  }).catch(() => {});                                          // the words stand without the chart
})(typeof window === 'undefined' ? globalThis : window);
