/* The Pairs: the sums and the words (scripts/test_stands.js runs them), then the page. page.json has the lists; men.json and two of the 256 shelves come for a pair (scripts/stands.py). */
(function (root) {
  'use strict';
  const FORMATS = [['TEST', 'Tests', 'Test'], ['ODI', 'ODIs', 'ODI'], ['T20I', 'T20Is', 'T20I']], WICKETS = ['Any', '1st', '2nd', '3rd', '4th', '5th', '6th', '7th', '8th', '9th', '10th'];
  const MONTHS = 'January February March April May June July August September October November December'.split(' '), START = Date.UTC(1877, 2, 15);
  const when = (n) => { const d = new Date(START + n * 864e5); return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };
  const plural = (n, w) => `${n.toLocaleString('en-GB')} ${w}${n === 1 ? '' : 's'}`;
  const shelf = (slug) => { let h = 0; for (const c of slug) h = (h * 33 + c.charCodeAt(0)) % 65521; return (h % 256).toString(16).padStart(2, '0'); };
  const avg = (runs, outs) => (outs ? (runs / outs).toFixed(1) : '–');
  const score = (runs, out) => `${runs}${out ? '' : '*'}`, mark = (m) => score(m >> 1, !(m & 1));
  /* What two men did together in format f, and each with everyone else. a, b: places in men.json; A, B: their records. */
  function pair(A, B, a, b, f) {
    const r = A[0][f].find((x) => x[0] === b), all = (R) => R[0][f].reduce((t, x) => [t[0] + x[1], t[1] + x[2], t[2] + x[3]], [0, 0, 0]);
    const [, n, outs, runs, top, hundreds, fifties] = r || [b, 0, 0, 0, 0, 0, 0], rest = (R) => { const t = all(R); return {n: t[0] - n, outs: t[1] - outs, runs: t[2] - runs}; };
    const own = (a < b ? A[1][b] : B[1][a]) || [];
    return {n, outs, runs, top, hundreds, fifties, a: rest(A), b: rest(B), stands: own.filter((s) => s[0] === f)};
  }
  /* The sentence under a pair's figures. It counts; it never says that one lifted the other. */
  function story(p, A, B, many) {
    if (!p.n) return `We have no stand between them in ${many}.`;
    const un = p.n - p.outs, first = `${plural(p.runs, 'run')} in ${plural(p.n, 'stand')}${un ? `, ${un} of them not ended by a wicket` : ''}. Their best was ${mark(p.top)}.`;
    const marks = [p.hundreds && `${plural(p.hundreds, 'stand')} of 100 or more`, p.fifties && `${p.fifties} from 50 to 99`].filter(Boolean).join(' and ');
    return `${first}${marks ? ` They had ${marks}.` : ''}`;
  }
  function against(p, A, B, many) {
    if (!p.outs) return p.n ? 'No wicket ever ended one, so there’s no average.' : '';
    const t = p.runs / p.outs, rest = [p.a, p.b].map((x) => (x.outs ? x.runs / x.outs : null));
    if (rest.some((x) => x === null)) return '';
    const over = rest.filter((x) => t > x).length;
    const how = over === 2 ? `Together they averaged more than either did with everyone else in ${many}.` : over === 0 ? `Each averaged at least as much with everyone else in ${many}.` : `That’s more than ${t > rest[0] ? A : B} averaged with everyone else in ${many}, but not more than ${t > rest[0] ? B : A} did.`;
    return p.n < 10 ? `${how} ${plural(p.n, 'stand')} is too few to read much into.`.replace('1 stand is', 'One stand is').replace(/(\d) stands is/, '$1 stands are') : how;
  }
  const lib = {FORMATS, WICKETS, when, plural, shelf, avg, score, mark, pair, story, against};
  if (typeof module === 'object' && module.exports) { module.exports = lib; return; }

  const $ = (id) => document.getElementById('pr-' + id), F = root.FindMan, U = root.PAIRS, FIRST = ['jack-hobbs', 'herbert-sutcliffe'];
  let D, men = null, place = null, key = 0, two = [], recs = [], all = false, wicket = 0, by = 'avg', how = 'runs', asked = 0;
  const kept = {};
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
  const row = (cells, head) => { const tr = el('tr'); cells.forEach((c, i) => { const node = c instanceof Node, td = el(i || head ? 'td' : 'th', node ? undefined : String(c), !node && /^[\d–][\d.,*]*$/.test(c) ? 'is-n' : ''); if (!i && !head) td.scope = 'row'; if (node) td.append(c); tr.append(td); }); return tr; };
  const heads = (id, names) => { const tr = el('tr'); names.forEach(([t, n]) => { const th = el('th', t, n ? 'is-n' : ''); th.scope = 'col'; tr.append(th); }); $(id).replaceChildren(tr); };
  const json = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(u); return r.json(); });
  const load = () => (men ? Promise.resolve(men) : json(U.men).then((m) => { men = m; place = new Map(m.map((r, i) => [r[1], i])); return m; }));
  const byCount = () => load().then((m) => [...m].sort((x, y) => y[7] - x[7]));
  const rec = (slug) => { const k = shelf(slug); return (kept[k] = kept[k] || json(`${U.shelves}${k}.json?v=${U.v}`).catch((e) => { delete kept[k]; throw e; })).then((s) => s[slug]); };
  const go = (slugs) => { const h = slugs.join('+'); if (root.location.hash === '#' + h) open(); else root.location.hash = h; };
  const link = (a, b) => { const x = el('a', `${D.names[a][0]} and ${D.names[b][0]}`); x.href = `#${D.names[a][1]}+${D.names[b][1]}`; x.onclick = () => $('panel').scrollIntoView({block: 'start'}); return x; };
  const chips = (box, list, now, pick) => box.replaceChildren(...list.map(([k, name, off]) => { const b = el('button', name); b.type = 'button'; b.setAttribute('aria-pressed', k === now); b.disabled = !!off; b.onclick = () => pick(k); return b; }));

  function drawPair() {
    const [a, b] = two, solo = b === undefined, name = (i) => men[i][0], many = FORMATS[key][1];
    const had = (f) => (solo ? recs[0][0][f].length : recs[0][0][f].some((x) => x[0] === b));
    chips($('formats'), FORMATS.map((f, i) => [i, f[1], !had(i)]), key, (k) => { key = k; all = false; draw(); });
    const h = $('name'); h.replaceChildren();
    two.forEach((i, n) => { if (n) h.append(' and '); if (men[i][6]) { const x = el('a', name(i)); x.href = `../player/#${men[i][1]}`; h.append(x); } else h.append(name(i)); });
    for (const id of ['big', 'story', 'against', 'bars', 'more']) $(id).hidden = false;
    if (solo) {
      const rows = [...recs[0][0][key]].sort((x, y) => y[3] - x[3] || x[0] - y[0]);
      for (const id of ['big', 'against', 'bars']) $(id).hidden = true;
      $('story').textContent = rows.length ? `He batted with ${plural(rows.length, 'man').replace('mans', 'men')} in ${many}. Most runs together first. Pick one to see every stand.` : `We have no stand of his in ${many}.`;
      heads('stands-head', [['With'], ['Stands', 1], ['Runs', 1], ['Average', 1], ['Best', 1]]);
      $('stands').replaceChildren(...rows.slice(0, all ? rows.length : 12).map(([q, n, outs, runs, top]) => { const x = el('a', name(q)); x.href = `#${men[a][1]}+${men[q][1]}`; return row([x, n, runs.toLocaleString('en-GB'), avg(runs, outs), mark(top)]); }));
      more(rows.length, 12, 'partners'); return;
    }
    const p = pair(recs[0], recs[1], a, b, key), t = p.outs ? p.runs / p.outs : 0, v = [p.a, p.b].map((x) => (x.outs ? x.runs / x.outs : 0)), most = Math.max(t, ...v, 1);
    $('big').hidden = !p.outs; $('big').textContent = `${avg(p.runs, p.outs)} together`;
    $('story').textContent = story(p, name(a), name(b), many); $('against').textContent = against(p, name(a), name(b), many);
    $('bars').hidden = !p.outs;
    $('bars').replaceChildren(...[['Together', t, 1], [`${name(a)} with everyone else`, v[0]], [`${name(b)} with everyone else`, v[1]]].map(([label, x, lit]) => { const li = el('li', undefined, lit ? 'is-lit' : ''), i = el('i'); i.style.setProperty('--w', `${100 * x / most}%`); li.append(el('span', label), i, el('b', x ? x.toFixed(1) : '–')); return li; }));
    heads('stands-head', [['Runs', 1], ['Wicket'], ['From', 1], ['Match']]);
    const s = [...p.stands].sort((x, y) => y[7] - x[7] || x[8] - y[8] || x[1] - y[1]);
    $('stands').replaceChildren(...s.slice(0, all ? s.length : 10).map(([, day, side, opp, city, w, start, runs, out]) => row([score(runs, out), WICKETS[w], start, `${D.sides[side]} v ${D.sides[opp]}, ${D.cities[city]}, ${when(day)}`], 1)));
    more(s.length, 10, 'stands');
  }
  function more(n, shown, what) { const b = $('more'); $('scroll').hidden = !n; b.hidden = n <= shown; b.textContent = all ? 'Show fewer' : `Show all ${n} ${what}`; b.onclick = () => { all = !all; drawPair(); }; }
  function best() {
    const B = D.formats[key].best[wicket], many = FORMATS[key][1];
    chips($('by'), [['avg', 'Best average'], ['runs', 'Most runs'], ['high', 'Biggest stand']], by, (k) => { by = k; best(); });
    document.querySelectorAll('#pr-wickets button').forEach((b, i) => b.setAttribute('aria-pressed', i === wicket));
    const what = wicket ? `the ${WICKETS[wicket]} wicket` : 'any wicket';
    $('best-say').textContent = by === 'avg' ? `${many}, ${what}: pairs with at least ${B.least} stands for it. There are ${B.of.toLocaleString('en-GB')}.${B.least < 10 ? ' That few can owe a lot to one big day.' : ''}` : by === 'runs' ? `${many}, ${what}: most runs together, from any number of stands.` : `${many}, ${what}: the biggest single stands.`;
    if (by === 'high') { heads('best-head', [['Pair'], ['Runs', 1], ['Match']]); $('best').replaceChildren(...B.high.map((s) => row([link(s[0], s[1]), score(s[2], s[3]), match(s)]))); }
    else { heads('best-head', [['Pair'], ['Average', 1], ['Runs', 1], ['Stands', 1], ['Best', 1]]); $('best').replaceChildren(...B[by].map(([a, b, n, outs, runs, top]) => row([link(a, b), avg(runs, outs), runs.toLocaleString('en-GB'), n, mark(top)]))); }
  }
  const match = (s) => `${D.sides[s[6]]} v ${D.sides[s[7]]}, ${D.cities[s[8]]}, ${when(s[9]).split(' ').pop()}`;
  function rescues() {
    const R = D.formats[key].rescues;
    chips($('how'), [['runs', 'Most runs added'], ['times', 'Most times over']], how, (k) => { how = k; rescues(); });
    $('rescue-say').textContent = how === 'runs' ? 'By runs added.' : 'By how many times over they multiplied the score they came in at.';
    $('rescues').replaceChildren(...R[how].slice(0, 15).map((s) => row([link(s[0], s[1]), `${s[5]} for ${s[4] - 1}`, score(s[2], s[3]), s[10], match(s)])));
  }
  function draw() {
    if (men && recs.length) drawPair();
    document.querySelectorAll('.pr-same').forEach((box) => chips(box, FORMATS.map((f, i) => [i, f[1]]), key, (k) => { key = k; all = false; draw(); }));
    best(); rescues();
  }
  function open() {
    const me = ++asked, want = F.parse(root.location.hash), slugs = want.length ? want : FIRST;
    load().then(() => {
      const at = slugs.map((s) => place.get(s)).filter((i, n, l) => i !== undefined && l.indexOf(i) === n);
      const ok = at.length ? at : FIRST.map((s) => place.get(s));
      return Promise.all(ok.map((i) => rec(men[i][1]))).then((r) => {
        if (me !== asked) return;
        two = ok; recs = r; all = false;
        const has = (f) => (two.length > 1 ? r[0][0][f].some((x) => x[0] === two[1]) : r[0][0][f].length);
        if (!has(key)) { const f = [0, 1, 2].find(has); if (f !== undefined) key = f; }
        $('miss').hidden = at.length === slugs.length; $('q').placeholder = men[two[0]][0]; $('q2').placeholder = two[1] === undefined ? 'Type another name' : men[two[1]][0];
        draw();
      });
    }).catch(() => { if (me === asked) { $('story').hidden = false; $('story').textContent = 'That didn’t load. Try again in a moment.'; } });
  }
  F.finder($('q'), $('hits'), byCount, (r) => go(two[1] === undefined || !root.location.hash || men[two[1]][1] === r[1] ? [r[1]] : [r[1], men[two[1]][1]]));
  F.finder($('q2'), $('hits2'), byCount, (r) => go(men && two.length && men[two[0]][1] !== r[1] ? [men[two[0]][1], r[1]] : [r[1]]));
  root.addEventListener('hashchange', open);
  json(U.page).then((d) => {
    D = d; chips($('wickets'), WICKETS.map((w, i) => [i, w]), 0, (k) => { wicket = k; best(); });
    draw(); open();
  }).catch(() => { $('story').textContent = 'That didn’t load. Try again in a moment.'; });
}(typeof window !== 'undefined' ? window : globalThis));
