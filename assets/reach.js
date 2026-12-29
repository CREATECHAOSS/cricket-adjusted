/* Within Reach: the words (scripts/test_reach.py runs them), then the page. Draws data/reach/page.json (scripts/reach.py). */
(function (root) {
  'use strict';
  const FORMATS = {TEST: ['Test', 'Tests'], ODI: ['ODI', 'ODIs'], T20I: ['T20I', 'T20Is']};
  const KINDS = ['runs', 'hundreds', 'wickets', 'catches', 'matches'];
  const MONTHS = 'January February March April May June July August September October November December'.split(' ');
  const num = (n) => n.toLocaleString('en-GB'), one = (k) => (k === 'catches' ? 'catch' : k === 'matches' ? 'match' : k.slice(0, -1));
  const date = (d) => { const [y, m, x] = d.split('-').map(Number); return `${x} ${MONTHS[m - 1]} ${y}`; };
  const nth = (n) => n + (n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');
  const and = (a) => (a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`);
  /* "2 catches", "1 Test", "985 Test runs" */
  const thing = (n, k, f) => (k === 'matches' ? `${num(n)} ${FORMATS[f][n === 1 ? 0 : 1]}` : `${num(n)} ${n === 1 ? one(k) : k}`);
  const full = (n, k, f) => (k === 'matches' ? thing(n, k, f) : `${num(n)} ${FORMATS[f][0]} ${n === 1 ? one(k) : k}`);
  const row = ([name, slug, side, f, kind, now, [got, of], missing, last, quiet, goals]) => ({name, slug, side, f, kind, now, rate: got / of, got, of, missing, last, quiet, goals: goals.map(([what, at, n, men]) => ({what, need: at - now, at, n, men}))});
  const far = (r, g) => Math.ceil(g.need / r.rate - 1e-9);
  function goal(r, g) {
    const need = thing(g.need, r.kind, r.f), list = r.kind === 'matches' ? `for most ${FORMATS[r.f][1]}` : `for ${FORMATS[r.f][0]} ${r.kind}`;
    if (g.what === 'round') return `${need} short of ${full(g.at, r.kind, r.f)}`;
    if (g.what === 'side') return `${need} from ${r.side}’s record ${list}, now ${num(g.n)} by ${and(g.men)}`;
    return g.n === 1 ? `${need} from the world record ${list}, held by ${and(g.men)}` : `${need} from passing ${and(g.men)} and going ${nth(g.n)} in the world ${list}`;
  }
  function pace(r, g) {
    const n = far(r, g), [a, b] = FORMATS[r.f];
    const has = `${r.f === 'T20I' || !r.missing ? 'He has' : 'He has at least'} ${num(r.now)}.`;
    if (r.kind === 'matches') return has;
    const rate = r.rate >= 10 ? Math.round(r.rate) : r.rate >= 1 ? r.rate.toFixed(1).replace('.0', '') : null;
    const made = rate ? `${+rate === 1 ? `1 ${one(r.kind)}` : `${rate} ${r.kind}`} a match in his last ${r.of}` : `${thing(r.got, r.kind, r.f)} in his last ${r.of} ${b}`;
    return `${has} At his usual rate (${made}) that’s ${n === 1 ? `one more ${a}` : `about ${n} ${b}`}.`;
  }
  const happened = ([d, name, slug, side, f, kind, what, n, now]) => ({d, name, slug, side, f, kind, say: what === 'round' ? `reached ${full(n, kind, f)}` : what === 'side' ? `took ${side}’s record for ${kind === 'matches' ? `most ${FORMATS[f][1]}` : `${FORMATS[f][0]} ${kind}`}, with ${num(n)}`
    : `went ${n === 1 ? 'top of' : `${nth(n)} on`} the world’s list for ${kind === 'matches' ? `most ${FORMATS[f][1]}` : `${FORMATS[f][0]} ${kind}`}, with ${num(now)}`});
  const lib = {row, far, goal, pace, happened, nth, date, KINDS};
  if (typeof module === 'object' && module.exports) { module.exports = lib; return; }

  const $ = (id) => document.getElementById('wr-' + id), STEP = 15;
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
  let P, rows, news, side = '', format = '', kind = '', shown = STEP;
  const fits = (r) => (!side || r.side === side) && (!format || r.f === format) && (!kind || r.kind === kind);
  const man = (r) => { if (!r.slug) return el('b', r.name); const a = el('a', r.name); a.href = `../player/#${r.slug}`; return a; };
  function card(r) {
    const li = el('li'), h = el('h3'), ul = el('ul', undefined, 'wr-goals');
    h.append(man(r), el('span', ` ${r.side}`));
    const goals = [...r.goals].sort((a, b) => a.need - b.need);
    ul.append(...goals.map((g) => el('li', goal(r, g) + '.')));
    li.append(h, ul, el('p', pace(r, goals[0]) + (r.quiet ? ` He last played ${r.f === 'ODI' ? 'an ODI' : `a ${FORMATS[r.f][0]}`} on ${date(r.last)}.` : '') + (r.missing ? ' †' : '')));
    return li;
  }
  function draw() {
    const all = rows.filter(fits), now = all.filter((r) => !r.quiet), still = all.filter((r) => r.quiet), fresh = news.filter(fits);
    for (const [g, v] of [['formats', format], ['kinds', kind]]) for (const b of $(g).children) b.setAttribute('aria-pressed', b.dataset.k === v);
    $('count').textContent = now.length ? `${num(now.length)} ${now.length === 1 ? 'mark' : 'marks'}, the nearest first.` : 'Nobody is that close to anything here.';
    $('list').replaceChildren(...now.slice(0, shown).map(card));
    $('more').hidden = now.length <= shown; $('more').textContent = `Show ${Math.min(STEP * 2, now.length - shown)} more`;
    $('quiet-box').hidden = !still.length; $('quiet').replaceChildren(...still.map(card)); $('quiet-n').textContent = `Not seen lately (${still.length})`;
    $('none').hidden = !!fresh.length;
    $('news').replaceChildren(...fresh.map((r) => { const li = el('li'); li.append(el('span', date(r.d), 'wr-when'), man(r), ` (${r.side}) ${r.say}.`); return li; }));
    const q = new URLSearchParams(Object.entries({side, format, kind}).filter((x) => x[1])).toString();
    history.replaceState(null, '', q ? `?${q}` : location.pathname);
  }
  function chips(id, list, pick) { $(id).replaceChildren(...list.map(([k, n]) => { const b = el('button', n); b.type = 'button'; b.dataset.k = k; b.onclick = () => { shown = STEP; pick(k); draw(); }; return b; })); }
  fetch(root.REACH).then((r) => r.json()).then((d) => {
    P = d; rows = d.men.map(row); news = d.done.map(happened);
    const q = new URLSearchParams(location.search), sides = [...new Set([...rows, ...news].map((r) => r.side))].sort(), ok = (v, a) => (a.includes(v) ? v : '');
    side = ok(q.get('side'), sides); format = ok(q.get('format'), Object.keys(FORMATS)); kind = ok(q.get('kind'), KINDS);
    $('side').append(...sides.map((s) => { const o = el('option', s); o.value = s; return o; })); $('side').value = side;
    $('side').onchange = (e) => { side = e.target.value; shown = STEP; draw(); };
    chips('formats', [['', 'All'], ...Object.entries(FORMATS).map(([k, v]) => [k, v[1]])], (k) => { format = k; });
    chips('kinds', [['', 'Everything'], ...KINDS.map((k) => [k, k[0].toUpperCase() + k.slice(1)])], (k) => { kind = k; });
    $('more').onclick = () => { shown += STEP * 2; draw(); };
    $('last').textContent = `Our figures stop at ${date(d.last)}. Anything played since isn’t counted.`;
    $('news-say').textContent = `Round numbers, places in the world’s first ten and side records reached in the ${d.days} days to ${date(d.last)}. Dates are the day the match began.`;
    const late = Object.entries(d.warn).filter((x) => x[1]).map(([k, n]) => `${n} ${FORMATS[k][n === 1 ? 0 : 1]}`);
    $('warn').hidden = !late.length; $('warn').textContent = late.length ? `We haven’t yet traced ${and(late)} by official number, so a man who played in one may be nearer than this says.` : '';
    draw();
  }).catch(() => { $('count').textContent = 'This didn’t load. Check your connection and try again.'; });
})(typeof window === 'object' ? window : globalThis);
