/* Unfinished Business: the words and lists (scripts/test_unfinished.js runs them), then the page. Draws data/unfinished/page.json (scripts/unfinished.py). */
(function (root) {
  'use strict';
  const NUMBERS = 'no one two three four five six seven eight nine ten'.split(' ');
  const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;

  /* A row of the file as a Test. p: the chance (%) that the side batting first would have won. */
  const open = (D, i) => {
    const [date, a, b, ground, country, no, inn, side, lead, down, p, lo, hi, balls, series] = D.rows[i];
    const t = {i, date, first: D.teams[a], other: D.teams[b], ground, country, no, inn, side, lead, down, p, lo, hi, balls, series};
    t.bat = side ? t.other : t.first;
    t.bowl = side ? t.first : t.other;
    t.up = p >= 50;                                                     // the side batting first was on top
    t.top = t.up ? p : 100 - p;
    t.fav = t.up ? t.first : t.other;
    t.saved = t.up ? t.other : t.first;
    return t;
  };

  /* Where play stopped. */
  function score(t) {
    const left = 10 - t.down, wickets = `${NUMBERS[left]} wicket${left === 1 ? '' : 's'} left`;
    if (t.inn === 3) {
      if (t.lead === 0) return `The scores were level: ${t.bat} needed one more run, with ${wickets}.`;
      return `${t.bat} needed ${plural(1 - t.lead, 'more run')} to win, with ${wickets}.`;
    }
    const at = t.lead === 0 ? 'level' : `${plural(Math.abs(t.lead), 'run')} ${t.lead > 0 ? 'ahead' : 'behind'}`;
    if (t.inn === 0) return `Only the first innings was under way: ${t.bat} had ${plural(t.lead, 'run')}, with ${wickets}.`;
    const nth = t.inn === 1 ? 'first' : 'second';
    return t.down ? `${t.bat} were ${at} in their ${nth} innings, with ${wickets}.` : `${t.bat} were ${at}, with all ten wickets left in their ${nth} innings.`;
  }

  const pc = (v) => (v > 99 ? 'over 99%' : v < 1 ? 'under 1%' : `${Math.round(v)}%`);

  function verdict(t) {
    const x = t.top;
    const how = x >= 99 ? `${t.fav} had it as good as won.` : x >= 90 ? `${t.fav} would very likely have won.` : x >= 75 ? `${t.fav} were well on top.` : x > 60 ? `${t.fav} were ahead, but ${t.saved} had a real chance.` : 'Nobody was clearly ahead.';
    const [lo, hi] = t.up ? [t.lo, t.hi] : [100 - t.hi, 100 - t.lo];
    if (x >= 98.5) return `${how} Played out from there a hundred times, they’d win nearly all, and at least ${Math.floor(lo)} allowing for how well we can tell.`;
    return `${how} Played out from there a hundred times, they’d win about ${Math.min(99, Math.round(x))}, and ${Math.round(lo)} to ${Math.min(99, Math.round(hi))} allowing for how well we can tell.`.replace('they’d win', x > 60 ? 'they’d win' : `${t.fav} would win`);
  }

  /* What the series would have become. */
  function series(D, t) {
    const [when, a, b, land, wa, wb, drawn, pa, level, pb] = D.series[t.series], [A, B] = [D.teams[a], D.teams[b]];
    const was = wa === wb ? (wa ? `The series was level, ${wa}–${wb}` : 'Nobody won the series') : `${wa > wb ? A : B} won the series ${Math.max(wa, wb)}–${Math.min(wa, wb)}`;
    if (wa + wb + drawn === 1) return '';
    const parts = [[pa, A], [level, 'level'], [pb, B]].filter((x) => x[0] >= .5).sort((x, y) => y[0] - x[0]).map(([p, w]) => `${w} ${pc(p)}`);
    return `${was}, with ${plural(drawn, 'draw')}. With ${drawn > 1 ? 'every draw' : 'it'} played out: ${parts.join(', ')}.`;
  }

  /* Every word typed must start a word of the Test's sides, ground, country or year. */
  const plain = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f’'.]/g, '');
  const text = (t) => ` ${plain(`${t.first} ${t.other} ${t.ground} ${t.country} ${t.date.slice(0, 4)}`).replace(/[^a-z0-9]+/g, ' ')}`;
  function find(all, q) {
    const w = plain(q).split(/[^a-z0-9]+/).filter((x) => x && !['v', 'vs', 'test', 'in', 'at', 'the', 'and'].includes(x));
    return w.length ? all.filter((t) => w.every((x) => t.text.includes(` ${x}`))) : [];
  }

  const KINDS = [
    ['Saved by the last pair', (t) => t.inn === 3 && t.down === 9 && t.bat === t.saved],
    ['Denied in the chase', (t) => t.inn === 3 && t.bat === t.fav],
    ['All the rest', (t) => !(t.inn === 3 && (t.down === 9 || t.bat === t.fav))],
  ];
  const stolen = (all, k) => all.filter((t) => t.top >= 90 && KINDS[k][1](t)).sort((x, y) => Math.round(y.top) - Math.round(x.top) || y.date.localeCompare(x.date));

  /* Series that somebody won and that would more likely than not have ended otherwise. */
  const flips = (D) => D.series.map((s, i) => ({i, s, now: s[4] > s[5] ? s[7] : s[9]})).filter((x) => x.s[4] !== x.s[5] && x.now < 50).sort((x, y) => x.now - y.now || y.i - x.i);
  function flip(D, x) {
    const [when, a, b, land, wa, wb, drawn, pa, level, pb] = x.s, win = wa > wb ? a : b, lose = wa > wb ? b : a, turned = wa > wb ? pb : pa;
    return {what: `${D.teams[win]} beat ${D.teams[lose]} ${Math.max(wa, wb)}–${Math.min(wa, wb)}`, where: `${when}, ${land || ''}`.replace(/, $/, ''),
      then: level >= turned ? `Level: ${pc(level)}` : `${D.teams[lose]}: ${pc(turned)}`};
  }

  const api = {open, score, verdict, series, find, text, stolen, flips, flip, KINDS, pc};
  if (typeof module !== 'undefined') { module.exports = api; return; }

  // ---------------------------------------------------------------- the page
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const day = (s) => new Date(`${s}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
  fetch(root.UNFINISHED).then((r) => { if (!r.ok) throw new Error('page.json'); return r.json(); }).then((D) => {
    const all = D.rows.map((_, i) => { const t = open(D, i); t.text = text(t); return t; });
    const place = (t) => (t.ground.includes(t.country) || !t.country ? t.ground : `${t.ground}, ${t.country}`);
    const row = (t) => `<li><button type="button" data-i="${t.i}"><b>${esc(t.first)} v ${esc(t.other)}, ${t.date.slice(0, 4)}</b><em>${t.top > 60 ? `${esc(t.fav)} ${pc(t.top)}` : 'Level'}</em><small>${esc(place(t))}. ${esc(score(t))}</small></button></li>`;

    function show(i, move) {
      const t = all[i];
      $('ub-where').textContent = `${place(t)}, from ${day(t.date)}. Test number ${t.no.toLocaleString('en-GB')}.`;
      $('ub-what').textContent = `${t.first} v ${t.other}`;
      $('ub-score').textContent = score(t);
      $('ub-ends').innerHTML = `<span><b>${pc(t.p)}</b>${esc(t.first)}</span><span><b>${pc(100 - t.p)}</b>${esc(t.other)}</span>`;
      $('ub-bar').innerHTML = `<i style="width:${t.p}%"></i><u style="left:${t.lo}%;width:${t.hi - t.lo}%"></u>`;
      $('ub-bar').setAttribute('aria-label', `${t.first} ${pc(t.p)}, range ${pc(t.lo)} to ${pc(t.hi)}; ${t.other} ${pc(100 - t.p)}`);
      $('ub-say').textContent = verdict(t);
      $('ub-series').textContent = series(D, t);
      $('ub-famous').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', +b.dataset.i === i));
      if (move) { history.replaceState(null, '', `#${t.no}`); $('ub-panel').scrollIntoView({block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'}); }
    }
    $('ub-famous').innerHTML = D.famous.map(([n, i]) => `<button type="button" data-i="${i}">${esc(n)}</button>`).join('');

    function look() {
      const q = $('ub-q').value, got = find(all, q).reverse();
      $('ub-hits').hidden = !got.length;
      $('ub-hits').innerHTML = got.slice(0, 8).map(row).join('');
      $('ub-count').hidden = !q.trim();
      $('ub-count').textContent = !got.length ? 'No drawn Test fits that. Try a side, a ground or a year.' : got.length > 8 ? `The latest 8 of ${got.length}. Add a word or a year to narrow it.` : `${plural(got.length, 'drawn Test')}.`;
    }
    $('ub-q').addEventListener('input', look);

    let kind = 0, whole = false;
    $('ub-kinds').innerHTML = KINDS.map(([n], k) => `<button type="button" data-k="${k}">${n} (${stolen(all, k).length})</button>`).join('');
    function list() {
      const got = stolen(all, kind);
      $('ub-stolen').innerHTML = got.slice(0, whole ? got.length : 8).map(row).join('');
      $('ub-more').hidden = whole || got.length <= 8;
      $('ub-kinds').querySelectorAll('button').forEach((b, k) => b.setAttribute('aria-pressed', k === kind));
    }
    $('ub-kinds').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { kind = +b.dataset.k; whole = false; list(); } });
    $('ub-more').addEventListener('click', () => { whole = true; list(); });
    list();

    $('ub-eras').innerHTML = D.eras.map(([y, n, ...v]) => `<li><span>${y}s</span><div role="img" aria-label="${v[0]} as good as won, ${v[1]} well on top, ${v[2]} ahead, ${v[3]} level">${v.map((x) => `<i style="flex:${x}"></i>`).join('')}</div><span>${n}</span></li>`).join('');

    const F = flips(D), one = new Map();
    all.forEach((t) => one.set(t.series, t.i));
    const turn = (n) => { $('ub-flips').innerHTML = F.slice(0, n).map((x) => { const f = flip(D, x); return `<li><button type="button" data-i="${one.get(x.i)}"><b>${esc(f.what).replace(/\S+$/, '<span style="white-space:nowrap">$&</span>')}</b><em>${esc(f.then)}</em><small>${esc(f.where)}</small></button></li>`; }).join(''); $('ub-flips-more').hidden = n >= F.length; };
    $('ub-flips-more').addEventListener('click', () => turn(F.length));
    turn(8);

    ['ub-famous', 'ub-hits', 'ub-stolen', 'ub-flips'].forEach((id) => $(id).addEventListener('click', (e) => { const b = e.target.closest('button[data-i]'); if (b) show(+b.dataset.i, true); }));
    const asked = all.find((t) => `#${t.no}` === location.hash);
    show(asked ? asked.i : D.famous[0][1]);
  }).catch(() => { $('ub-say').textContent = 'The Tests didn’t load. Try the page again.'; });
}(typeof window === 'undefined' ? globalThis : window));
