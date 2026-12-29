/* The Belt: the words and lists (scripts/test_belt.js runs them), then the page. Draws data/belt/page.json (scripts/belt.py). */
(function (root) {
  'use strict';
  const FORMATS = [['TEST', 'Tests', 'Test'], ['ODI', 'ODIs', 'ODI'], ['T20I', 'T20Is', 'T20I']];
  const MONTHS = 'January February March April May June July August September October November December'.split(' ');
  const SHORT = {'United Arab Emirates': 'UAE', 'United States of America': 'USA'};
  const name = (s) => SHORT[s] || s;
  const when = (d) => { const [y, m, x] = d.split('-').map(Number); return `${x} ${MONTHS[m - 1]} ${y}`; };
  const day = (d) => Math.round(Date.parse(d + 'T00:00:00Z') / 864e5);
  const iso = (n) => new Date(n * 864e5).toISOString().slice(0, 10);
  const plural = (n, w, more) => `${n.toLocaleString('en-GB')} ${n === 1 ? w : more || (/ch$/.test(w) ? w + 'es' : w + 's')}`;
  const list = (a) => (a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`);

  /* The reigns of a format, as objects. until: when it was lost, or null. */
  const reigns = (F) => F.reigns.map(([s, from, kept, beat, by, at, wins, met, ever], i) => {
    const until = i + 1 < F.reigns.length ? F.reigns[i + 1][1] : null;
    return {i, side: name(F.teams[s]), from, until, to: until && name(F.teams[F.reigns[i + 1][0]]), kept, beat: name(F.teams[beat]), by, at, wins, met, ever, days: day(until || F.last) - day(from)};
  });
  /* Who held it on a day: the last reign begun by then. */
  const on = (R, d) => { let a = 0, b = R.length - 1; while (a < b) { const m = (a + b + 1) >> 1; if (R[m].from <= d) a = m; else b = m - 1; } return R[a]; };
  const by = (r) => (r.by === 'awarded' ? 'when the match was awarded to them' : `by ${r.by}`);
  function how(r, one) {
    const start = r.i === 0 ? `They won the first ${one} of all, beating ${r.beat} ${by(r)} ${r.at}.` : `They took it on ${when(r.from)}, beating ${r.beat} ${by(r)} ${r.at}.`;
    const kept = r.kept ? `kept it in ${plural(r.kept, 'match')}` : '';
    if (!r.until) return `${start} ${r.kept ? `They’ve ${kept} since.` : 'They haven’t played for it since.'}`;
    return `${start} They ${kept ? kept + ', then lost it' : 'lost it the next time they played,'} on ${when(r.until)}, to ${r.to}.`;
  }
  const longest = (R, n) => [...R].sort((a, b) => b.days - a.days).slice(0, n);
  /* The holders with the fewest wins behind them, once a format was ten years old, and the winners that had met the holder most without beating it. */
  function tales(R, one) {
    const old = String(+R[0].from.slice(0, 4) + 10), out = [], few = Math.min(...R.filter((r) => r.from > old).map((r) => r.wins)), small = R.filter((r) => r.from > old && r.wins === few);
    const shock = R.filter((r) => r.ever === 0 && r.met > 0).sort((a, b) => b.met - a.met);
    if (shock[0]) out.push([`The biggest surprise: ${shock[0].side}, ${shock[0].from.slice(0, 4)}`, `${shock[0].side} had met ${shock[0].beat} ${plural(shock[0].met, 'time')} in ${one}s without a win. Then on ${when(shock[0].from)} ${shock[0].at} they won ${by(shock[0])} and took the belt.`]);
    if (shock[1]) out.push([`Next: ${shock[1].side}, ${shock[1].from.slice(0, 4)}`, `No win in ${plural(shock[1].met, 'match')} against ${shock[1].beat}, until ${when(shock[1].from)} ${shock[1].at}.`]);
    out.push([`The smallest side to hold it: ${list(small.map((r) => r.side))}`, few === 0 ? `${small.length > 1 ? 'Each' : 'They'} took the belt with ${small.length > 1 ? 'its' : 'their'} first ${one} win (${list(small.map((r) => r.from.slice(0, 4)))}).`
      : `They’d won only ${plural(few, one)} before beating ${small[0].beat} on ${when(small[0].from)}. They held it for ${plural(small[0].days, 'day')}. This leaves out the first ten years, when every side was new.`]);
    return out;
  }
  function champions(F, one) {
    const never = F.champions.filter((c) => !c[2]), off = F.champions.filter((c) => c[1] !== c[3]);
    const a = never.length ? `${list(never.map((c) => `${name(c[1])} (${c[0].slice(0, 4)})`))} never held the belt while champions.` : 'Every world champion held the belt at some point while champions.';
    return `${a} ${off.length ? `The belt was elsewhere after ${off.length} of the ${F.champions.length} finals.` : 'And every final left the belt with the champions.'}`;
  }
  const lib = {FORMATS, name, when, day, iso, plural, list, reigns, on, how, longest, tales, champions};
  if (typeof module === 'object' && module.exports) { module.exports = lib; return; }

  const $ = (id) => document.getElementById('bt-' + id);
  let D, F, R, key = 'TEST', at = 0, side = '', all = false;
  const el = (tag, text, cls) => { const e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; return e; };
  const row = (cells) => { const tr = document.createElement('tr'); cells.forEach((c, i) => { const n = typeof c === 'number', x = c instanceof Node; const td = el(i ? 'td' : 'th', x ? '' : n ? c.toLocaleString('en-GB') : c, n || /%$/.test(c) ? 'is-n' : ''); if (!i) td.scope = 'row'; if (x) td.append(c); tr.append(td); }); return tr; };
  const go = (d) => { const b = el('button', when(d)); b.type = 'button'; b.onclick = () => { move(day(d)); $('holder').scrollIntoView({block: 'center'}); }; return b; };
  const span = () => [day(R[0].from), day(F.last)];

  function strip() {
    const c = $('strip'), w = c.clientWidth, h = 46, k = root.devicePixelRatio || 1, css = getComputedStyle(c), [a, b] = span();
    if (!w) return;
    c.width = w * k; c.height = h * k;
    const x = c.getContext('2d'); x.scale(k, k);
    const X = (d) => (day(d) - a) / (b - a) * w;
    x.fillStyle = css.getPropertyValue('--accent');
    R.forEach((r) => { if (r.side === side) x.fillRect(X(r.from), 0, Math.max(1.5, X(r.until || F.last) - X(r.from)), h); });
    x.fillStyle = css.getPropertyValue('--color-bg'); x.globalAlpha = .55;
    if (R.length / w < .5) R.forEach((r) => { if (r.i) x.fillRect(X(r.from) - .5, 0, 1, h); });
    c.setAttribute('aria-label', `Every reign since ${R[0].from.slice(0, 4)}, with those of ${side} coloured`);
  }
  function move(d) {
    const [a, b] = span(), one = FORMATS.find((f) => f[0] === key)[2];
    at = Math.min(b, Math.max(a, d));
    const r = on(R, iso(at)), now = at === b;
    $('slide').value = at - a;
    $('slide').setAttribute('aria-valuetext', `${when(iso(at))}: ${r.side}`);
    $('mark').style.left = `${(at - a) / (b - a) * 100}%`;
    $('when').textContent = now ? `${one} belt holders now (matches to ${when(F.last)})` : `${one} belt holders on ${when(iso(at))}`;
    $('holder').textContent = r.side;
    $('how').textContent = how(r, one);
    $('back').disabled = r.i === 0 && at === a;
    $('on').disabled = !r.until;
  }
  function country() {
    const mine = R.filter((r) => r.side === side).reverse(), total = mine.reduce((s, r) => s + r.days, 0);
    $('side-say').textContent = `${side} have held it ${plural(mine.length, 'time')}, for ${plural(total, 'day')} in all.`;
    $('side-rows').replaceChildren(...(all ? mine : mine.slice(0, 8)).map((r) => row([go(r.from), r.beat, r.by, r.days, r.kept])));
    $('side-more').hidden = all || mine.length <= 8;
    strip();
  }
  function show(k) {
    key = k; F = D.formats[k]; R = reigns(F); all = false;
    const one = FORMATS.find((f) => f[0] === k)[2], [a, b] = span(), top = longest(R, 8), last = R[R.length - 1];
    [...$('formats').children].forEach((x) => x.setAttribute('aria-pressed', x.dataset.k === k));
    $('slide').max = b - a;
    $('axis').replaceChildren(...[0, .25, .5, .75, 1].map((s) => el('span', iso(Math.round(a + (b - a) * s)).slice(0, 4))));
    const sides = [...F.sides].map((s) => name(s[0])).sort();
    side = sides.includes(side) ? side : last.side;
    $('side').replaceChildren(...sides.map((s) => { const o = el('option', s); o.value = s; return o; })); $('side').value = side;
    $('next').textContent = F.next ? `Next on the World Test Championship list: ${name(F.next[1])} v ${name(F.next[2])}, from ${when(F.next[0])} at ${F.next[3]}.` : '';
    $('next').hidden = !F.next;
    $('long').replaceChildren(...top.map((r) => row([r.side, go(r.from), r.until ? when(r.until) : 'now', r.days, r.kept])));
    $('long-say').textContent = k === 'TEST' ? 'South Africa took the belt in January 1967, then were banned from 1970. Nobody could play them for it until they came back in 1992, so they had it for 25 years.' : `${top[0].side} had the longest: ${plural(top[0].days, 'day')} from ${when(top[0].from)}.`;
    $('days').replaceChildren(...F.sides.map((s) => row([name(s[0]), s[2], s[2] / (b - a) < .005 ? 'under 1%' : `${Math.round(100 * s[2] / (b - a))}%`, s[1], s[3]])));
    $('tales').replaceChildren(...tales(R, one).map(([h, t]) => { const li = el('li', ''); li.append(el('b', h), t); return li; }));
    $('champ-say').textContent = champions(F, one);
    $('champ').replaceChildren(...F.champions.map((c) => row([when(c[0]), name(c[1]), c[1] === c[3] ? 'The champions' : name(c[3])])));
    $('facts').replaceChildren(...facts(F, one, R).map((t) => el('li', t)));
    country(); move(b);
  }
  function facts(F, one, R) {
    const g = F.gaps, last = R[R.length - 1], out = [
      `We followed ${F.matches.toLocaleString('en-GB')} men’s ${one}s to ${when(F.last)}. A match counts on the day it ended.`,
      'World XIs and the Asia and Africa XIs are left out.'];
    if (F.added) out.push(`${plural(F.added, 'match', 'matches')} missing from our scorecards ${F.added === 1 ? 'was' : 'were'} found by official number in public season lists, and ${F.added === 1 ? 'is' : 'are'} counted.`);
    out.push(g.n ? `${plural(g.n, 'official match number')} still ${g.n === 1 ? 'has' : 'have'} no result here. On ${when(D.read)} we checked the season lists: no match by a holder was among those missing.` : 'Every official match number is accounted for.');
    if (g.now.length) out.push(`${plural(g.now.length, 'number')} since then ${g.now.length === 1 ? 'is' : 'are'} missing from ${last.side}’s reign. If they lost one of those, the belt has moved.`);
    const t = F.ties;
    out.push(t[3] ? `A Super Over doesn’t move the belt, because the match is still a tie. If it did, the path would differ from ${when(t[3])}, and ${name(t[0]) === last.side && t[1] === last.from ? `${last.side} would still hold it now` : `${name(t[0])} would hold it now`}.` : 'Letting Super Overs settle ties would change nothing.');
    return out;
  }
  fetch(root.BELT).then((r) => r.json()).then((d) => {
    D = d;
    $('formats').replaceChildren(...FORMATS.map(([k, n]) => { const b = el('button', n); b.type = 'button'; b.dataset.k = k; b.onclick = () => show(k); return b; }));
    $('slide').oninput = (e) => move(span()[0] + +e.target.value);
    $('side').onchange = (e) => { side = e.target.value; all = false; country(); };
    $('side-more').onclick = () => { all = true; country(); };
    $('back').onclick = () => { const r = on(R, iso(at)); move(day(iso(at) === r.from && r.i ? R[r.i - 1].from : r.from)); };
    $('on').onclick = () => { const r = on(R, iso(at)); if (r.until) move(day(r.until)); };
    $('now').onclick = () => move(span()[1]);
    root.addEventListener('resize', strip);
    const h = root.location.hash.slice(1).toUpperCase();
    show(D.formats[h] ? h : 'TEST');
  });
})(typeof self !== 'undefined' ? self : this);
