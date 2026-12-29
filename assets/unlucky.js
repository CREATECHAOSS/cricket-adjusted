/* The Unluckiest Cricketers: the words (scripts/test_unlucky.js runs them), then the page. Draws data/unlucky/page.json (scripts/unlucky.py); men.json, everybody else, comes when somebody searches. */
(function (root) {
  'use strict';
  const FORMATS = [['TEST', 'Tests', 'Test', 'Test matches'], ['ODI', 'ODIs', 'ODI', 'ODIs'], ['T20I', 'T20Is', 'T20I', 'T20Is']];
  const MONTHS = 'January February March April May June July August September October November December'.split(' ');
  const when = (d) => { const [y, m, x] = d.split('-').map(Number); return `${x} ${MONTHS[m - 1]} ${y}`; };
  const years = (a, b) => (a === b ? `${a}` : `${a}–${b}`);
  const plural = (n, w) => `${n.toLocaleString('en-GB')} ${w}${n === 1 ? '' : 's'}`;
  /* One man's row in a format, as an object. Shares are out of 100; lo and hi are how far his is from the usual one. */
  const man = (v, F) => { const [n, won, drew, gave, lo, hi, first, last, team, above, keeper] = v, share = 100 * (won + drew / 2) / n; return {n, won, drew, lost: n - won - drew, gave, lo, hi, first, last, team, above, keeper, share, usual: Math.max(0, Math.min(100, 100 * (F.a + F.b * gave / n)))}; };
  function gap(r) {
    if (r.hi < 0) return `He was ${-r.hi} to ${-r.lo} points short of that.`;
    if (r.lo > 0) return `He was ${r.lo} to ${r.hi} points above that.`;
    return `That’s too close to call: he could be anywhere from ${r.lo ? `${-r.lo} points short` : 'level'} to ${r.hi ? `${r.hi} above` : 'level'}.`;
  }
  const ended = (r) => `won ${r.won}${r.drew ? `, drew or tied ${r.drew}` : ''} and lost ${r.lost}`;
  function gave(r) {
    const x = Math.abs(r.gave).toFixed(1), what = x === '0.0' ? 'about what a stand-in would' : `${x} wins ${r.gave > 0 ? 'more' : 'less'} than a stand-in would`;
    return `He gave ${what}${r.above == null ? '' : `: more a match than ${r.above} in 100 regulars`}.`;
  }
  const story = (r) => `${gave(r)} His side ${ended(r)}. Men who gave as much a match win about ${Math.round(r.usual)}%. ${gap(r)}`;
  /* What chance alone would do, beside what happened. */
  function chance(F, key, which) {
    const [n, mean, most] = F.chance[key][0], less = key === 'unlucky';
    const lead = `Of the ${F.quarter} ${which} who gave ${less ? 'most' : 'least'} a match, ${n} won at least 10 points ${less ? 'less' : 'more'} often than men who gave as much. If each result were a weighted coin toss, about ${Math.round(mean)} would, and rarely over ${most}.`;
    return `${lead} ${n > most ? `That’s more than luck in the matches makes. The likelier reason for the rest is ${less ? 'the sides these men were in' : 'the men around them'}.` : 'So luck in the matches could explain them all.'}`;
  }
  const figures = (runs, wkts, conc) => [runs === null ? '' : plural(runs, 'run'), wkts === null ? '' : `${wkts} for ${conc}`].filter(Boolean).join(' and ');
  const lib = {FORMATS, when, years, plural, man, gap, ended, gave, story, chance, figures};
  if (typeof module === 'object' && module.exports) { module.exports = lib; return; }

  const $ = (id) => document.getElementById('ul-' + id);
  let D, F, key = 'TEST', who = '', all = null;
  const people = {};
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
  const row = (cells) => { const tr = el('tr'); cells.forEach((c, i) => { const td = el(i ? 'td' : 'th', c instanceof Node ? undefined : String(c), i && /^[−\d][\d.,%]*$/.test(c) ? 'is-n' : ''); if (!i) td.scope = 'row'; if (c instanceof Node) td.append(c); tr.append(td); }); return tr; };
  const go = (p, f, text) => { const b = el('button', text || people[p][0]); b.type = 'button'; b.onclick = () => { if (f !== key) format(f); pick(p); $('man').scrollIntoView({block: 'nearest'}); }; return b; };
  const side = (r) => D.teams[r.team];
  const pc = (x) => `${Math.round(x)}%`;

  function bar(label, value, text, cls, r) {
    const d = el('div', undefined, `ul-bar ${cls}`), track = el('div', undefined, 'ul-track'), i = el('i');
    i.style.width = `${value}%`; track.append(i);
    if (r) { const s = el('s'); s.style.left = `${Math.max(0, r.usual + r.lo)}%`; s.style.width = `${Math.min(100, r.usual + r.hi) - Math.max(0, r.usual + r.lo)}%`; track.append(s); }
    d.append(el('span', label), track, el('b', text)); return d;
  }
  function dots(r) {
    const w = 640, h = 330, L = 58, B = 36, xs = F.dots.map((d) => d[0]).concat(r ? 1000 * r.gave / r.n : []), a = Math.min(...xs) - 4, b = Math.max(...xs) + 4;
    const X = (v) => L + (v - a) / (b - a) * (w - L - 10), Y = (s) => 10 + (1000 - s) / 1000 * (h - B - 10), NS = 'http://www.w3.org/2000/svg', svg = $('dots');
    const put = (tag, at, text) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); if (text) e.textContent = text; svg.append(e); };
    svg.replaceChildren(); svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    for (const s of [0, 250, 500, 750, 1000]) { put('line', {x1: L, x2: w - 10, y1: Y(s), y2: Y(s), class: 'ul-grid'}); put('text', {x: L - 6, y: Y(s) + 4, 'text-anchor': 'end'}, `${s / 10}%`); }
    for (const [v, s] of F.dots) put('circle', {cx: X(v).toFixed(1), cy: Y(s).toFixed(1), r: 3.5, class: 'ul-dot'});
    put('line', {x1: X(a), x2: X(b), y1: Y(1000 * F.a + F.b * a), y2: Y(1000 * F.a + F.b * b), class: 'ul-usual'});
    if (r) put('circle', {cx: X(1000 * r.gave / r.n).toFixed(1), cy: Y(10 * r.share).toFixed(1), r: 8, class: 'ul-him'});
    put('text', {x: L, y: h - 8}, '← gave less a match'); put('text', {x: w - 10, y: h - 8, 'text-anchor': 'end'}, 'gave more a match →');
    svg.setAttribute('aria-label', `Every regular as a dot: what he gave a match, and how often he won.${r ? ` ${people[who][0]} is lit.` : ''}`);
  }
  function pick(p) {
    who = p;
    const v = people[p][1], had = v[key], r = had && man(had, F);
    $('name').textContent = people[p][0];
    document.querySelectorAll('#ul-top button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.p === p));
    const others = FORMATS.filter(([k]) => k !== key && v[k]), more = $('others');
    more.replaceChildren(...others.map(([k, many]) => { const b = go(p, k, `His ${many}`); return b; }));
    $('bars').replaceChildren();
    if (!r) { $('when').textContent = ''; $('story').textContent = `He played fewer than 20 ${FORMATS.find((f) => f[0] === key)[1]} between full members.`; dots(null); return; }
    $('when').textContent = `${side(r)}, ${plural(r.n, FORMATS.find((f) => f[0] === key)[2])}, ${years(r.first, r.last)}`;
    $('story').textContent = story(r) + (r.n < F.enough ? ` With under ${F.enough} matches he’s too few for the lists.` : '');
    if (r.above != null) $('bars').append(bar('What he gave', r.above, `more than ${r.above} in 100`, 'is-gave'));
    $('bars').append(bar('What his side did', r.share, `won ${pc(r.share)}`, 'is-side', r), bar('What men like him do', r.usual, `win ${pc(r.usual)}`, 'is-usual'));
    dots(r);
  }
  const table = (id, list, make) => $(id).replaceChildren(...list.map(make));
  function format(k) {
    key = k; F = D.formats[k];
    const [, , one] = FORMATS.find((f) => f[0] === k);
    document.querySelectorAll('#ul-formats button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.k === k));
    $('top').replaceChildren(...F.unlucky.map((p) => { const b = el('button', people[p][0]); b.type = 'button'; b.dataset.p = p; b.onclick = () => pick(p); return b; }));
    const line = (p) => { const r = man(people[p][1][k], F); return row([go(p, k), side(r), r.n, r.gave.toFixed(1).replace('-', '−'), pc(r.share), pc(r.usual)]); };
    table('unlucky', F.unlucky, line); table('lucky', F.lucky, line); table('weak', F.weak, (p) => { const r = man(people[p][1][k], F); return row([go(p, k), side(r), r.n, r.gave.toFixed(1), `${r.share.toFixed(1)}%`]); });
    $('unlucky-say').textContent = chance(F, 'unlucky', `${one} regulars`);
    $('lucky-say').textContent = chance(F, 'lucky', `${one} regulars`);
    table('defeat', F.defeat, ([, n, t, foe, d, w, ...x]) => row([n, `${D.teams[t]} v ${D.teams[foe]}, ${when(d)}`, figures(...x), (w / 100).toFixed(2)]));
  }

  fetch(root.UNLUCKY.page).then((r) => r.json()).then((d) => {
    D = d; Object.assign(people, d.people);
    $('formats').replaceChildren(...FORMATS.map(([k, many]) => { const b = el('button', many); b.type = 'button'; b.dataset.k = k; b.onclick = () => { format(k); pick(F.unlucky[0]); }; return b; }));
    format('TEST'); pick(F.unlucky[0]);
    table('never', D.never, ([, n, t, g, m, w, c, a, b]) => row([n, D.teams[t], years(a, b), c, m, w, g.toFixed(1)]));
    root.FindMan.finder($('q'), $('hits'), () => (all = all || fetch(root.UNLUCKY.men).then((r) => { if (!r.ok) throw r; return r.json(); }).then((M) => {
      M.men.forEach(([p, n, v]) => { people[p] = [n, v]; });
      const played = (v) => Object.values(v).reduce((s, x) => s + x[0], 0);
      return M.men.map(([p, n, v]) => { const x = Object.values(v); return [n, p, D.teams[x[0][8]], Math.min(...x.map((y) => y[6])), Math.max(...x.map((y) => y[7])), '', played(v)]; }).sort((x, y) => y[6] - x[6]);
    }).catch((e) => { all = null; throw e; })), (r) => { const v = people[r[1]][1]; if (!v[key]) format(FORMATS.map((f) => f[0]).find((f) => v[f])); pick(r[1]); });
  }).catch(() => { $('story').textContent = 'The figures didn’t load. Please try again.'; });
}(typeof window === 'undefined' ? globalThis : window));
