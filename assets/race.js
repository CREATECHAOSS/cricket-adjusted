/* The Race: the sums (scripts/race_try.js runs them for the second program), then the page. Draws data/race/*.json (scripts/race.py). */
(function (root) {
  'use strict';
  const LISTS = [['TEST-runs', 'Test runs'], ['TEST-hundreds', 'Test hundreds'], ['TEST-wickets', 'Test wickets'], ['ODI-runs', 'ODI runs'], ['ODI-hundreds', 'ODI hundreds'], ['ODI-wickets', 'ODI wickets'],
    ['T20I-runs', 'T20I runs'], ['T20I-hundreds', 'T20I hundreds'], ['T20I-wickets', 'T20I wickets']];
  const MONTHS = 'January February March April May June July August September October November December'.split(' '), ZERO = Date.UTC(1820, 0, 1), YEAR = 365.25;
  const title = (list) => LISTS.find((l) => l[0] === list)[1], what = (list) => list.split('-')[1], file = (list) => `${list.split('-')[0]}-${what(list) === 'wickets' ? 'bowl' : 'bat'}`;
  const num = (n) => n.toLocaleString('en-GB'), units = (n, k) => `${num(n)} ${n === 1 ? k.slice(0, -1) : k}`;
  const date = (d) => { const t = new Date(ZERO + d * 864e5); return `${t.getUTCDate()} ${MONTHS[t.getUTCMonth()]} ${t.getUTCFullYear()}`; };
  const year = (d) => new Date(ZERO + d * 864e5).getUTCFullYear();
  const plain = (n, w) => `${num(n)} ${w}${n === 1 ? '' : 's'}`;
  const age = (d) => { const y = Math.floor(d / YEAR), r = Math.floor(d - y * YEAR); return `${y} years${r ? ` and ${plain(r, 'day')}` : ''}`; };
  const span = (d) => { const y = Math.floor(d / YEAR), m = Math.floor((d - y * YEAR) / 30.44); return y ? `${plain(y, 'year')}${m ? `, ${plain(m, 'month')}` : ''}` : d < 61 ? plain(d, 'day') : plain(m, 'month'); };
  const and = (a) => (a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`);
  const at = (x, by) => (by === 'date' ? date(x) : by === 'age' ? `Aged ${age(x)}` : `After ${num(x)} innings`);

  /* The file as men with their innings: day and score, in order. */
  function open(D) {
    let d = 0; const days = D.days.map((x) => (d += x));
    D.all = D.men.map(([name, slug, team, born, flat], i) => {
      let g = 0; const inns = [];
      for (let q = 0; q < flat.length; q += 2) { g += flat[q]; inns.push([days[g], flat[q + 1]]); }
      return {i, name, slug, team, born, inns, key: slug || name.toLowerCase().replace(/[^a-z]+/g, '-')};
    });
    return D;
  }
  /* A man's line: [where, total so far] after each day (by date or age) or each innings. */
  function line(man, list, by) {
    const h = what(list) === 'hundreds', out = []; let t = 0;
    man.inns.forEach(([d, v], n) => {
      t += h ? +(v >= 100) : v;
      const x = by === 'innings' ? n + 1 : by === 'age' ? d - man.born : d, last = out[out.length - 1];
      if (last && last[0] === x) last[1] = t; else out.push([x, t]);
    });
    return out;
  }
  /* His total at x, or null before he starts. */
  function total(L, x) { let a = -1, b = L.length - 1; while (a < b) { const m = (a + b + 1) >> 1; if (L[m][0] <= x) a = m; else b = m - 1; } return a < 0 ? null : L[a][1]; }
  /* Every time the lead passed: [where, men now ahead, men they passed, total]. Level isn't enough. Left out while either was under a third of the way to the lesser man's final total. */
  function passes(lines) {
    const ev = lines.flatMap((L, k) => L.map(([x, t]) => [x, k, t])).sort((a, b) => a[0] - b[0]), now = lines.map(() => 0), end = lines.map((L) => L[L.length - 1][1]), out = [];
    let hold = [];
    for (let i = 0; i < ev.length;) {
      const x = ev[i][0];
      while (i < ev.length && ev[i][0] === x) { now[ev[i][1]] = ev[i][2]; i++; }
      const top = Math.max(...now), kept = hold.filter((k) => now[k] === top);
      if (!top || kept.length) { if (kept.length) hold = kept; continue; }
      const next = now.map((_, k) => k).filter((k) => now[k] === top), floor = hold.length ? Math.min(end[next[0]], end[hold[0]]) / 3 : 0;
      if (hold.length && Math.min(now[next[0]], now[hold[0]]) >= floor) out.push([x, next, hold, top]);
      hold = next;
    }
    return out;
  }
  /* The spells at the top of the world, with the day each ended. */
  const reigns = (D, k) => D.leads[k].map(([from, men, t], i, a) => ({from, men, total: t, until: i + 1 < a.length ? a[i + 1][0] : null, days: (i + 1 < a.length ? a[i + 1][0] : D.last) - from}));
  const holder = (R, d) => { let r = null; for (const x of R) { if (x.from > d) break; r = x; } return r; };
  /* The leader's total as a line, from one spell to the next. */
  function worldLine(D, list) {
    const out = [];
    for (const r of reigns(D, what(list))) {
      out.push([r.from, r.total]);
      for (const [x, t] of line(D.all[r.men[0]], list, 'date')) if (x > r.from && (r.until === null || x < r.until)) out.push([x, t]);
    }
    return out;
  }
  function standing(men, lines, x) {
    return men.map((m, k) => ({k, name: m.name, t: total(lines[k], x), done: x >= lines[k][lines[k].length - 1][0]})).sort((a, b) => (b.t === null ? -1 : b.t) - (a.t === null ? -1 : a.t));
  }
  function say(S, list) {
    const on = S.filter((s) => s.t !== null), k = what(list);
    if (!on.length) return 'Nobody has started yet.';
    if (on.length === 1) return `${on[0].name} has ${units(on[0].t, k)}. ${S.length > 2 ? 'The others haven’t' : `${S[1].name} hasn’t`} started yet.`;
    const top = on.filter((s) => s.t === on[0].t);
    return top.length > 1 ? `${and(top.map((s) => s.name))} are level on ${units(on[0].t, k)}.` : `${on[0].name} leads with ${units(on[0].t, k)}, ${num(on[0].t - on[1].t)} ahead of ${on[1].name}.`;
  }
  const lib = {LISTS, title, what, file, date, age, span, at, open, line, total, passes, reigns, holder, worldLine, standing, say};
  if (typeof module === 'object' && module.exports) { module.exports = lib; return; }

  const $ = (id) => document.getElementById('rc-' + id), still = root.matchMedia('(prefers-reduced-motion: reduce)');
  const SVG = 'http://www.w3.org/2000/svg', files = {};
  let P, D, list, by = 'date', men = [], slot = [], lines = [], world = [], P_ = [], lo = 0, hi = 1, x = 0, timer = 0, draw = () => {};
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
  const button = (text, act, cls) => { const b = el('button', text, cls); b.type = 'button'; b.onclick = act; return b; };
  const get = (f) => files[f] || (files[f] = fetch(root.RACE[f]).then((r) => { if (!r.ok) throw r.status; return r.json(); }).then(open).catch((e) => { delete files[f]; throw e; }));
  const node = (tag, a, text) => { const e = document.createElementNS(SVG, tag); for (const k in a) e.setAttribute(k, a[k]); if (text !== undefined) e.textContent = text; return e; };
  const dot = (k) => { const i = el('i', undefined, 'rc-dot'); i.style.background = `var(--rc${slot[k] + 1})`; return i; };
  const short = (n) => n.split(' ').slice(1).join(' ') || n;

  async function load(next, keys, how, x0) {
    stop();
    let d;
    try { d = await get(file(next)); } catch (e) { $('say').textContent = 'This didn’t load. Check your connection and try again.'; return; }
    let pick = keys.map((k) => d.all.find((m) => m.key === k)).filter(Boolean).slice(0, 6);
    if (!pick.length) { const r = P.races.find((q) => q[0] === next); pick = r ? r[1].map((k) => d.all.find((m) => m.key === k)) : d.all.slice(0, 2); }
    const colour = new Map(men.map((m, k) => [m.key, slot[k]]));
    D = d; list = next; by = how; men = pick;
    slot = men.map((m) => (colour.has(m.key) ? colour.get(m.key) : -1));
    slot = slot.map((s, k) => { if (s >= 0) return s; const free = [0, 1, 2, 3, 4, 5].find((q) => !slot.includes(q)); slot[k] = free; return free; });
    $('names').replaceChildren(...D.all.map((m) => { const o = el('option'); o.value = m.name; o.label = m.team; return o; }));
    race(x0);
    top();
  }
  function race(x0) {
    const out = by === 'age' ? men.filter((m) => !m.born) : [], run = men.filter((m) => !out.includes(m));
    $('left').textContent = out.length ? `Not shown by age: ${and(out.map((m) => m.name))}. We have no full birth date.` : '';
    lines = men.map((m) => (out.includes(m) ? [] : line(m, list, by)));
    const L = lines.filter((q) => q.length);
    lo = L.length ? Math.min(...L.map((q) => q[0][0])) : 0; hi = L.length ? Math.max(...L.map((q) => q[q.length - 1][0])) : 1;
    if (by === 'innings') lo = 0;
    const seen = by === 'date' && !!D.leads[what(list)];
    $('world-pick').hidden = !seen;
    world = seen && $('world').checked ? worldLine(D, list) : [];
    const ix = lines.map((_, k) => k).filter((k) => lines[k].length);
    P_ = ix.length > 1 ? passes(ix.map((k) => lines[k])).map(([w, a, b, t]) => [w, a.map((k) => ix[k]), b.map((k) => ix[k]), t]) : [];
    for (const g of ['lists', 'by']) for (const b of $(g).children) b.setAttribute('aria-pressed', b.dataset.k === (g === 'by' ? by : list));
    $('men').replaceChildren(...men.map((m, k) => { const b = button('', () => { men.splice(k, 1); slot.splice(k, 1); race(); }); b.append(dot(k), `${m.name} ×`); b.setAttribute('aria-label', `Take out ${m.name}`); b.disabled = men.length < 2; return b; }));
    $('add').disabled = men.length > 5; $('add').placeholder = men.length > 5 ? 'Six is the most' : 'Add a player';
    $('title').textContent = `${and(men.map((m) => m.name))}: ${title(list)}`;
    $('slide').min = lo; $('slide').max = hi;
    $('back').disabled = $('on').disabled = !P_.length;
    const n = P_.length;
    $('count').textContent = run.length < 2 ? '' : n ? `The lead changed hands ${n === 1 ? 'once' : n === 2 ? 'twice' : `${n} times`}, once both men were well on their way.` : 'Once both men were well on their way, the lead never changed hands.';
    $('passes').replaceChildren(...P_.map(([w, a, b, t]) => { const r = el('tr'), h = el('th'); h.scope = 'row'; h.append(button(at(w, by), () => { move(w); $('title').scrollIntoView({block: 'start'}); })); r.append(h, el('td', and(a.map((k) => men[k].name))), el('td', and(b.map((k) => men[k].name))), el('td', num(t), 'is-n')); return r; }));
    $('passes-box').hidden = !n;
    const q = new URLSearchParams({list, by, men: men.map((m) => m.key).join(',')});
    history.replaceState(null, '', `?${q.toString().replace(/%2C/g, ',')}`);
    chart();
    move(x0 === undefined ? hi : x0);
  }

  function chart() {
    const box = $('chart'), W = Math.max(300, box.clientWidth), small = W < 560, H = small ? 330 : 430, R = small ? 108 : 170, Lf = 56, T = 14, B = 30;
    const inside = world.filter((p) => p[0] >= lo && p[0] <= hi), before = total(world, lo);
    if (world.length && before !== null) inside.unshift([lo, before]);
    const max = Math.max(5, ...lines.filter((q) => q.length).map((q) => q[q.length - 1][1]), ...inside.map((p) => p[1])) * 1.03;
    const X = (v) => Lf + (v - lo) / Math.max(1, hi - lo) * (W - Lf - R), Y = (v) => H - B - v / max * (H - T - B);
    const nice = (r, n) => { const p = 10 ** Math.floor(Math.log10(r / n)), m = r / n / p; return Math.max(1, (m > 5 ? 10 : m > 2 ? 5 : m > 1 ? 2 : 1) * p); };
    const s = node('svg', {viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': `${$('title').textContent}, ${by === 'date' ? 'by date' : by === 'age' ? 'by age' : 'by innings'}. The figures are in the table below.`});
    for (let v = 0, k = nice(max, 5); v <= max; v += k) s.append(node('path', {d: `M${Lf} ${Y(v)}H${W - R}`, class: v ? 'rc-grid' : 'rc-base'}), node('text', {x: Lf - 7, y: Y(v) + 4, 'text-anchor': 'end', class: 'rc-tick'}, num(v)));
    if (by === 'innings') for (let v = 0, k = nice(hi, small ? 4 : 7); v <= hi; v += k) s.append(node('text', {x: X(v), y: H - 8, 'text-anchor': 'middle', class: 'rc-tick'}, v));
    else {
      const a = by === 'age' ? lo / YEAR : year(lo), b = by === 'age' ? hi / YEAR : year(hi), k = nice(Math.max(1, b - a), small ? 3 : 6);
      for (let y = Math.ceil(a / k) * k; y <= b; y += k) { const v = by === 'age' ? y * YEAR : (Date.UTC(y, 0, 1) - ZERO) / 864e5; if (v >= lo && v <= hi) s.append(node('text', {x: X(v), y: H - 8, 'text-anchor': 'middle', class: 'rc-tick'}, y)); }
    }
    const step = (q) => q.map(([a, b], i) => (i ? `H${X(a).toFixed(1)}V${Y(b).toFixed(1)}` : `M${X(a).toFixed(1)} ${Y(b).toFixed(1)}`)).join('');
    const clip = node('clipPath', {id: 'rc-clip'}), rect = node('rect', {x: 0, y: 0, width: W, height: H}), g = node('g', {'clip-path': 'url(#rc-clip)'}), hair = node('path', {class: 'rc-hair'});
    clip.append(rect);
    if (inside.length) g.append(node('path', {d: `${step(inside)}H${X(hi)}`, class: 'rc-world'}));
    lines.forEach((q, k) => q.length && g.append(node('path', {d: step(q), class: 'rc-line', style: `stroke:var(--rc${slot[k] + 1})`})));
    const marks = lines.map((q, k) => [node('circle', {r: 5, class: 'rc-mark', style: `fill:var(--rc${slot[k] + 1})`}), node('circle', {r: 4, cx: W - R + 12, style: `fill:var(--rc${slot[k] + 1})`}), node('text', {x: W - R + 21, class: 'rc-name'}, small ? short(men[k].name) : men[k].name)]);
    const grey = node('text', {x: W - R + 21, class: 'rc-tick'}, small ? 'World lead' : 'World’s leader');
    s.append(clip, g, hair, ...marks.flat(), grey);
    box.replaceChildren(s);
    draw = () => {
      rect.setAttribute('width', X(x) + 1); hair.setAttribute('d', `M${X(x)} ${T}V${H - B}`);
      const put = [];
      lines.forEach((q, k) => {
        const t = q.length ? total(q, x) : null, [m, d, n] = marks[k];
        [m, d, n].forEach((e) => e.setAttribute('visibility', t === null ? 'hidden' : 'visible'));
        if (t === null) return;
        m.setAttribute('cx', X(Math.min(x, q[q.length - 1][0]))); m.setAttribute('cy', Y(t));
        put.push([Y(t), (y) => { d.setAttribute('cy', y); n.setAttribute('y', y + 4.5); }]);
      });
      const w = inside.length ? total(inside, x) : null;
      grey.setAttribute('visibility', w === null ? 'hidden' : 'visible');
      if (w !== null) put.push([Y(w), (y) => grey.setAttribute('y', y + 4.5)]);
      put.sort((a, b) => a[0] - b[0]);
      let y = T - 12; put.forEach((p) => (p[0] = y = Math.max(p[0], y + 17)));
      let z = H - B + 6; for (let i = put.length - 1; i >= 0; i--) put[i][0] = z = Math.min(put[i][0], z - 17);
      put.forEach((p) => p[1](p[0]));
    };
    const reach = (e) => { const r = s.getBoundingClientRect(), v = lo + ((e.clientX - r.left) / r.width * W - Lf) / (W - Lf - R) * (hi - lo); if (e.buttons || e.type === 'pointerdown') { stop(); move(v); } };
    s.onpointerdown = reach; s.onpointermove = reach;
  }
  function move(v, playing) {
    x = Math.round(Math.min(hi, Math.max(lo, v)));
    $('slide').value = x;
    const ix = lines.map((_, k) => k).filter((k) => lines[k].length), S = standing(ix.map((k) => men[k]), ix.map((k) => lines[k]), x).map((s) => ({...s, k: ix[s.k]})), w = at(x, by), text = say(S, list);
    $('when').textContent = w; $('say').textContent = text;
    $('box').setAttribute('aria-live', playing ? 'off' : 'polite');
    $('slide').setAttribute('aria-valuetext', `${w}. ${text}`);
    const last = P_.filter((p) => p[0] <= x).pop(), R = by === 'date' && D.leads[what(list)] ? holder(reigns(D, what(list)), x) : null;
    $('last').textContent = last ? `Last change: ${and(last[1].map((k) => men[k].name))} went past ${and(last[2].map((k) => men[k].name))}${last[0] === x ? ' here' : by === 'date' ? ` on ${date(last[0])}` : by === 'age' ? ` at ${age(last[0])}` : ` after ${num(last[0])} innings`}.` : '';
    $('led').textContent = R ? `The world’s leader ${x === hi && hi === D.last ? 'now' : 'that day'}: ${and(R.men.map((i) => D.all[i].name))}, with ${units(total(line(D.all[R.men[0]], list, 'date'), x), what(list))}.` : '';
    $('table').replaceChildren(...S.map((s) => { const r = el('tr'), h = el('th'); h.scope = 'row'; h.append(dot(s.k), s.name); r.append(h, el('td', s.t === null ? '–' : num(s.t), 'is-n'), el('td', s.t === null ? 'Not started' : s.t === S[0].t ? '' : `${num(S[0].t - s.t)} behind`, 'is-n')); return r; }));
    draw();
  }
  function stop() { root.cancelAnimationFrame(timer); timer = 0; $('play').textContent = '▶ Play'; $('box').setAttribute('aria-live', 'polite'); }
  function play() {
    if (timer) { stop(); return; }
    if (x >= hi) move(lo, true);
    const from = x, t0 = performance.now(), whole = 14000;
    $('play').textContent = '❚❚ Pause';
    const tick = (t) => { const v = from + Math.max(0, t - t0) / whole * (hi - lo); move(v, true); if (v >= hi) { stop(); move(hi); } else timer = root.requestAnimationFrame(tick); };
    timer = root.requestAnimationFrame(tick);
  }

  /* Who led the world. */
  function top() {
    const k = what(list), had = !!D.leads[k];
    $('top-title').textContent = had ? `Who has led the world: ${title(list)}` : `Who has led the world in ${title(list)}?`;
    $('top-box').hidden = !had;
    if (!had) { $('top-say').textContent = 'We can’t say. Our files hold few of Afghanistan’s T20Is, so Rashid Khan’s wickets, and other men’s runs against his side, are missing. T20I races here leave out every match against Afghanistan, for everybody.'; return; }
    const R = reigns(D, k), sum = new Map(), long = [...R].sort((a, b) => b.days - a.days)[0], now = R[R.length - 1], names = (r) => and(r.men.map((i) => D.all[i].name));
    R.forEach((r) => r.men.forEach((i) => sum.set(i, (sum.get(i) || 0) + r.days)));
    const [most, d] = [...sum].sort((a, b) => b[1] - a[1])[0];
    $('top-say').textContent = `The lead has changed hands ${R.length - 1} times. ${names(now)} ${now.men.length > 1 ? 'have' : 'has'} had it since ${date(now.from)}. ${now.men.length === 1 && now.men[0] === most ? `Nobody has had it longer in all: ${span(d)}` : `${D.all[most].name} held it longest in all, ${span(d)}`}${long.men[0] === most && long.days === d ? '' : `; the longest single spell was ${names(long)}’s, ${span(long.days)}`}.`;
    $('top').replaceChildren(...R.map((r, i) => {
      const t = el('tr'), h = el('th'); h.scope = 'row';
      const pair = i ? [...new Set([...r.men, ...R[i - 1].men])] : r.men;
      if (pair.length > 1) { const b = button(date(r.from), () => { men = []; slot = []; load(list, pair.map((q) => D.all[q].key), 'date', r.from); $('title').scrollIntoView({block: 'start'}); }); b.setAttribute('aria-label', `${date(r.from)}: watch this race`); h.append(b); } else h.textContent = date(r.from);
      t.append(h, el('td', names(r)), el('td', num(r.total), 'is-n'), el('td', `${span(r.days)}${r.until === null ? ' so far' : ''}`, 'is-n'));
      return t;
    }).reverse());
  }
  const ready = (r) => button(`${and(r[3])}, ${title(r[0])} (${r[2]})`, () => { men = []; slot = []; load(r[0], r[1], 'date'); $('title').scrollIntoView({block: 'start'}); });

  function start(p) {
    P = p;
    $('lists').replaceChildren(...LISTS.map(([k, n]) => { const b = button(n, () => load(k, men.map((m) => m.key), by)); b.dataset.k = k; return b; }));
    $('by').replaceChildren(...[['date', 'By date'], ['age', 'By age'], ['innings', 'By innings']].map(([k, n]) => { const b = button(n, () => { stop(); by = k; race(); }); b.dataset.k = k; return b; }));
    $('races').replaceChildren(...P.races.map(ready)); $('fights').replaceChildren(...P.fights.map(ready));
    $('slide').oninput = (e) => { stop(); move(+e.target.value); };
    $('play').onclick = play; $('play').hidden = still.matches; still.addEventListener('change', () => { stop(); $('play').hidden = still.matches; });
    $('back').onclick = () => { stop(); const q = P_.filter((r) => r[0] < x).pop(); move(q ? q[0] : lo); };
    $('on').onclick = () => { stop(); const q = P_.find((r) => r[0] > x); move(q ? q[0] : hi); };
    $('world').onchange = () => race(x);
    const add = () => {
      const v = $('add').value.trim().toLowerCase(); if (!v) return;
      const m = D.all.find((q) => q.name.toLowerCase() === v) || (v.length > 3 && D.all.filter((q) => q.name.toLowerCase().includes(v)).length === 1 && D.all.find((q) => q.name.toLowerCase().includes(v)));
      if (!m) { $('left').textContent = 'Nobody by that name is in this list. Pick one from the suggestions.'; return; }
      $('add').value = '';
      if (men.includes(m) || men.length > 5) return;
      stop(); men.push(m); slot.push([0, 1, 2, 3, 4, 5].find((q) => !slot.includes(q))); race();
    };
    $('add').onchange = add; $('add-go').onclick = add;
    let w = 0; new ResizeObserver(() => { const n = $('chart').clientWidth; if (D && n !== w) { w = n; chart(); draw(); } }).observe($('chart'));
    const q = new URLSearchParams(location.search), l = q.get('list'), b = q.get('by');
    const first = P.races[0], own = LISTS.some((r) => r[0] === l);
    load(own ? l : first[0], own ? (q.get('men') || '').split(',') : first[1], ['date', 'age', 'innings'].includes(b) ? b : 'date');
  }
  fetch(root.RACE.page).then((r) => r.json()).then(start).catch(() => { $('say').textContent = 'This didn’t load. Check your connection and try again.'; });
})(typeof window === 'object' ? window : globalThis);
