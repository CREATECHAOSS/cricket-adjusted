/* At Your Age: the sums and the words (scripts/your_age_check.py tries them), then the page. The birthday stays in this script: nothing saves it, sends it or puts it in the address. */
(function (root) {
  'use strict';
  const ZERO = Date.UTC(1820, 0, 1), DAY = 864e5, FORMATS = ['Test', 'ODI', 'T20I'], WEEK = 3, GONE = 3 * 365;
  const MONTHS = 'January February March April May June July August September October November December'.split(' ');
  const day = (iso) => Math.round((Date.parse(iso + 'T00:00:00Z') - ZERO) / DAY);
  const date = (d) => new Date(ZERO + d * DAY);
  const when = (d) => { const x = date(d); return `${x.getUTCDate()} ${MONTHS[x.getUTCMonth()]} ${x.getUTCFullYear()}`; };
  const num = (n) => n.toLocaleString('en-GB');
  const plural = (n, w) => `${num(n)} ${w}${n === 1 ? '' : 's'}`;
  /* Years and days since the last birthday, for somebody born on day b, on day b + age. A 29 February birthday falls on 1 March in other years. */
  function parts(b, age) {
    const x = date(b), y = date(b + age), on = (k) => Date.UTC(k, x.getUTCMonth(), x.getUTCDate());
    let years = y.getUTCFullYear() - x.getUTCFullYear(), at = on(y.getUTCFullYear());
    if (at > y.getTime()) { years -= 1; at = on(y.getUTCFullYear() - 1); }
    return [years, Math.round((y.getTime() - at) / DAY)];
  }
  const old = (b, age) => { const [y, d] = parts(b, age); return d ? `${plural(y, 'year')} and ${plural(d, 'day')}` : `${plural(y, 'year')} exactly`; };
  const his = (D, i, age) => old(D.born[i], age);
  const mark = (D, i) => D.names[i] + (D.doubted.includes(i) ? '*' : D.thin.includes(i) ? '†' : '');
  const by = (key, down) => (a, b) => (down ? key(b) - key(a) : key(a) - key(b)) || a - b;

  /* Where every man was at this age: not started, playing, finished, or not this old yet. */
  function groups(D, age) {
    const now = day(D.through), out = {before: [], playing: [], finished: [], younger: []};
    D.names.forEach((_, i) => {
      if (D.first[i] > age) out.before.push(i);
      else if (D.last[i] < age && D.born[i] + D.last[i] < now - GONE) out.finished.push(i);
      else if (D.born[i] + age > now) out.younger.push(i);
      else out.playing.push(i);
    });
    return out;
  }
  const soon = (D, age, n = 4) => D.names.map((_, i) => i).filter((i) => D.first[i] > age && D.first[i] <= age + 365).sort(by((i) => D.n[i], true)).slice(0, n);
  const lately = (D, age, G, n = 4) => G.finished.filter((i) => D.last[i] > age - 365 && !D.quiet.includes(i)).sort(by((i) => D.n[i], true)).slice(0, n);
  const latest = (D, n = 5) => D.names.map((_, i) => i).sort(by((i) => D.first[i], true)).slice(0, n);
  const oldest = (D) => D.names.map((_, i) => i).sort(by((i) => D.last[i], true))[0];
  /* Best scores and best figures within three days of this age; if there are none, the nearest three. */
  function week(D, age) {
    const all = D.bat.map((r) => ['bat', ...r]).concat(D.bowl.map((r) => ['bowl', ...r])), off = (r) => Math.abs(r[2] - age);
    const near = all.filter((r) => off(r) <= WEEK).sort((a, b) => D.n[b[1]] - D.n[a[1]] || a[1] - b[1]);
    return near.length ? {near: true, n: near.length, rows: near.slice(0, 6)} : {near: false, n: 0, rows: all.sort((a, b) => off(a) - off(b) || a[1] - b[1]).slice(0, 3)};
  }
  const feat = (r) => (r[0] === 'bat' ? `${r[3]}${r[4] ? ' not out' : ''}` : `${r[3]} for ${r[4]}`);
  const nearest = (D, age, n = 3) => [...D.day].sort((a, b) => Math.abs(a[1] - age) - Math.abs(b[1] - age) || a[0] - b[0]).slice(0, n);
  const deed = (r) => [r[4] === null ? '' : plural(r[4], 'run'), r[5] === null ? '' : `${r[5]} for ${r[6]}`].filter(Boolean).join(' and ');
  /* The ages a thing was done at are kept as steps from one to the next. */
  function older(steps, age) { let a = 0, n = 0; for (const s of steps) { a += s; if (a > age) n += 1; } return n; }
  const twins = (D, dob, n = 3) => D.names.map((_, i) => i).sort((a, b) => Math.abs(D.born[a] - dob) - Math.abs(D.born[b] - dob) || a - b).slice(0, n).filter((i) => Math.abs(D.born[i] - dob) <= 31);
  const since = (D, dob) => D.names.filter((_, i) => D.born[i] + D.first[i] >= dob).length;
  /* The greatest day in each ten years of the reader's life. */
  function life(D, dob) {
    const best = {};
    for (const r of D.day) { const d = D.born[r[0]] + r[1], k = Math.floor((d - dob) / 3652.5); if (d >= dob && (!best[k] || r[7] > best[k][7])) best[k] = r; }
    return Object.keys(best).map(Number).sort((a, b) => a - b).map((k) => best[k]);
  }
  const unpack = (s) => { let a = 0; return s.split(';').map((m) => { const [d, r, w] = m.split(','); a += +d; return [a, +(r || 0), +(w || 0)]; }); };
  /* What one of the greats had done before this age. */
  function done(D, [i, s], age) {
    const M = unpack(s).filter((m) => m[0] < age), sum = (k) => M.reduce((t, m) => t + m[k], 0), now = day(D.through);
    if (D.first[i] >= age) return D.first[i] === age ? 'was playing his first match that very day' : `hadn’t started. First match at ${his(D, i, D.first[i])}`;
    const over = D.last[i] < age && D.born[i] + D.last[i] < now - GONE;
    if (!over && D.born[i] + age > now) return 'isn’t your age yet';
    return `${over ? 'had finished' : 'had played'}: ${[plural(M.length, 'match').replace('matchs', 'matches'), sum(1) ? plural(sum(1), 'run') : '', sum(2) ? plural(sum(2), 'wicket') : ''].filter(Boolean).join(', ')}`;
  }
  function lead(D, age, G) {
    const N = D.names.length, a = G.before.length, b = G.finished.length, o = oldest(D);
    if (a === N) return `All ${num(N)} of these cricketers were still waiting for their first match at your age. The youngest started at ${his(D, D.things[0][1][0], D.things[0][1][1])}.`;
    if (age > D.last[o]) return `You’ve outlasted all ${num(N)} of them. The oldest to play, ${D.names[o]}, stopped at ${his(D, o, D.last[o])}.`;
    if (!a) return `None of these ${num(N)} cricketers started later than your age, and ${num(b)} had already finished.`;
    return `Of ${num(N)} cricketers, ${num(a)} hadn’t played yet when they were your age${b ? `, and ${num(b)} had already finished` : ''}.`;
  }
  function time(D, a) {
    const l = latest(D, 1)[0], s = `${D.names[l]} was ${his(D, l, D.first[l])}`;
    if (!a) return `Nobody has started later than you would. The latest so far: ${s}. The record is there for the taking.`;
    return `${a === 1 ? 'One of them played his first match when he was' : `${num(a)} of them played their first match when they were`} older than you are now. The latest starter of all: ${s}.`;
  }
  /* Rounded on purpose: an exact count would give the birthday away. */
  function share(D, a) {
    const p = a / D.names.length, end = 'What had cricketers done at your age, to the day?';
    if (!a) return `I’ve seen more summers than any man had when he first played international cricket. ${end}`;
    if (p > .95) return `Nearly every international cricketer started later than my age now. Plenty of time. ${end}`;
    if (p < .05) return `Some men first played international cricket when they were older than I am now. Still time. ${end}`;
    return `About ${Math.min(9, Math.max(1, Math.round(p * 10)))} in 10 international cricketers started later than my age now. Still time. ${end}`;
  }
  const lib = {day, when, parts, old, groups, soon, lately, latest, oldest, week, feat, nearest, deed, older, twins, since, life, unpack, done, lead, time, share};
  if (typeof module === 'object' && module.exports) { module.exports = lib; return; }

  const $ = (id) => document.getElementById('ya-' + id);
  let D, greats, asked, me = null, many = 10;
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
  const item = (bold, rest, small) => { const li = el('li'); li.append(el('b', bold), el('span', rest)); if (small) li.append(el('small', small)); return li; };
  const fill = (id, list) => $(id).replaceChildren(...list);
  const today = () => { const t = new Date(); return Math.round((Date.UTC(t.getFullYear(), t.getMonth(), t.getDate()) - ZERO) / DAY); };
  const names = (list) => (list.length < 2 ? list.join('') : `${list.slice(0, -1).join(', ')} and ${list[list.length - 1]}`);
  const from = (i) => D.teams[D.team[i]];

  function bar(G) {
    const N = D.names.length, bits = [['before', 'Hadn’t started'], ['playing', 'Playing'], ['finished', 'Finished'], ['younger', 'Not your age yet']].filter(([k]) => G[k].length);
    fill('bar', bits.map(([k]) => { const i = el('i', undefined, `is-${k}`); i.style.flexGrow = G[k].length / N; return i; }));
    fill('key', bits.map(([k, t]) => { const s = el('span'); s.append(el('i', undefined, `is-${k}`), `${t} `, el('b', num(G[k].length))); return s; }));
  }
  function lives() {
    if (!me || !greats) return;
    fill('greats', greats.slice(0, many).map((g) => item(mark(D, g[0]), done(D, g, me.age), from(g[0]))));
    $('more').hidden = many >= greats.length;
  }
  function draw() {
    const {dob, age} = me, G = groups(D, age), a = G.before.length, w = week(D, age), now = day(D.through);
    $('old').textContent = old(dob, age);
    $('lead').textContent = lead(D, age, G);
    bar(G);
    const s = soon(D, age), l = lately(D, age, G), say = [];
    if (s.length) say.push(item('About to start', `${names(s.map((i) => mark(D, i)))} played ${s.length > 1 ? 'their first matches' : 'his first match'} within a year of your age.`));
    if (l.length) say.push(item('Just finished', `${names(l.map((i) => mark(D, i)))} had played ${l.length > 1 ? 'their last matches' : 'his last match'} in the year before.`));
    fill('say', say);
    $('week-say').textContent = w.near ? `${w.n === 1 ? 'One man was' : `${w.n} men were`} within three days of your age on the day of a career best.` : 'Nobody made a career best within three days of your age. The nearest:';
    fill('week', w.rows.map((r) => item(mark(D, r[1]), `${feat(r)} against ${D.teams[r[6]]}, ${FORMATS[r[5]]}`, `He was ${his(D, r[1], r[2])}. ${when(D.born[r[1]] + r[2])}`)));
    fill('days', nearest(D, age).map((r) => item(mark(D, r[0]), `${deed(r)} against ${D.teams[r[3]]}, ${FORMATS[r[2]]}`, `He was ${his(D, r[0], r[1])}. ${when(D.born[r[0]] + r[1])}`)));
    $('time').textContent = time(D, a);
    fill('late', latest(D).filter((i) => D.first[i] > age).map((i) => item(mark(D, i), `first match at ${his(D, i, D.first[i])}`, from(i))));
    fill('things', D.things.map(([what, y, o, steps]) => {
      const tr = el('tr'), c = (r) => { const td = el('td', mark(D, r[0])); td.append(el('small', his(D, r[0], r[1]))); return td; }, th = el('th', what[0].toUpperCase() + what.slice(1)); th.scope = 'row';
      tr.append(th, c(y), c(o), el('td', !steps ? '–' : older(steps, age) ? `${num(older(steps, age))} of ${num(steps.length)}` : 'none yet', 'is-n')); return tr;
    }));
    $('since').textContent = `${num(since(D, dob))} of these ${num(D.names.length)} men played their first match in your lifetime.`;
    fill('twins', twins(D, dob).map((i) => item(mark(D, i), D.born[i] === dob ? 'born on the same day as you' : `born ${plural(Math.abs(D.born[i] - dob), 'day')} ${D.born[i] < dob ? 'before' : 'after'} you`, from(i))));
    fill('life', life(D, dob).map((r) => { const d = D.born[r[0]] + r[1]; return item(`You were ${parts(dob, d - dob)[0] || 'a baby'}`, `${mark(D, r[0])}: ${deed(r)} against ${D.teams[r[3]]}, ${FORMATS[r[2]]}`, when(d)); }));
    $('life-h').hidden = !$('life').children.length;
    $('out').hidden = false; $('through').textContent = when(now);
    lives();
    if (!asked) { asked = true; fetch(root.YOURAGE.greats).then((r) => r.json()).then((g) => { greats = g; lives(); }).catch(() => { asked = false; }); }
  }
  function set(dob) {
    const now = today(), age = now - dob;
    $('wrong').textContent = age < 0 ? 'That day is still to come.' : age > 120 * 365.25 ? 'Please check the year.' : '';
    if ($('wrong').textContent) { $('out').hidden = true; me = null; return; }
    me = {dob, age}; if (D) draw();
  }
  const read = () => { const v = $('dob').value; if (/^\d{4}-\d\d-\d\d$/.test(v) && +v.slice(0, 4) > 1000) set(day(v)); };

  let words = '';
  $('dob').addEventListener('change', read);
  $('form').addEventListener('submit', (e) => { e.preventDefault(); read(); });
  document.querySelectorAll('#ya-try button').forEach((b) => b.addEventListener('click', () => {
    const t = new Date(); $('dob').value = ''; set(Math.round((Date.UTC(t.getFullYear() - +b.dataset.y, t.getMonth(), t.getDate()) - ZERO) / DAY));
  }));
  $('more').addEventListener('click', () => { many = 50; lives(); });
  $('share').addEventListener('click', () => {
    words = `${share(D, groups(D, me.age).before.length)} ${location.origin}${location.pathname}`;
    const say = (t) => { $('shared').textContent = t; };
    if (navigator.share) navigator.share({text: words}).catch(() => {});
    else navigator.clipboard.writeText(words).then(() => say('Copied. Your birthday isn’t in it.'), () => say(words));
  });
  fetch(root.YOURAGE.men).then((r) => r.json()).then((d) => { D = d; if (me) draw(); else read(); }).catch(() => { $('wrong').textContent = 'The figures didn’t load. Please try again.'; });
}(typeof window === 'undefined' ? globalThis : window));
