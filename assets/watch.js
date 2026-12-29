/* The Second Screen's page: the form, the buttons, the words and the line. The keeping of the score and every sum are in assets/watch-core.js. */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id), C = window.WatchCore, E = window.EchoesCore, S = window.WATCH, KEY = 'second-screen';
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const day = (d) => new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  const files = {}, L = {};
  const get = (k) => files[k] || (files[k] = fetch(S.files[k]).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).catch((e) => { delete files[k]; throw e; }));
  let M = null, P = null, mine = true;                                   // the match, its positions, and whether it is kept on this device
  const form = { f: 'T20', bat: 0, inn: 0 };

  // ---------------------------------------------------------------- keeping it
  const keep = () => { if (M && mine) try { localStorage.setItem(KEY, C.write(M)); } catch (e) { /* private browsing: it lasts until the page is closed */ } };
  const kept = () => { try { return C.open(localStorage.getItem(KEY)); } catch (e) { return null; } };
  const now = () => P.at[P.at.length - 1];

  function begin(m, own) {
    M = m; P = C.play(m.start, m.log.join('')); M.log = P.log; mine = own;
    keep();
    $('wa-form').hidden = true; $('wa-live').hidden = false; $('wa').classList.add('is-on'); $('wa-told').hidden = true;
    const want = M.f === 'TEST' ? [get('table').then((d) => { L.ask = L.ask || window.LongGameCore.table(d); })]
      : M.f === 'T20' ? [Promise.all([get('rain'), get('check')]).then(([r, k]) => { L.R = L.R || window.RainRule.make(r); L.average = r.first.average; L.K = k; }), looks()] : [looks()];
    draw();
    Promise.allSettled(want).then((r) => { draw(); if (r.some((x) => x.status === 'rejected')) tell('Some of our numbers didn’t load. Your score is safe. Try again when you have a signal.'); });
  }
  const looks = () => get(M.f).then((d) => { if (!d.games) E.open(d); L[M.f] = d; });
  function tell(words) { $('wa-told').textContent = words; $('wa-told').hidden = false; }

  function tap(c) {
    if (!C.may(now(), c)) return;
    if (!mine) { mine = true; tell('This match is now kept on your device.'); }
    M.log.push(c); P.at.push(C.next(now(), c));
    keep(); draw();
  }
  function undo() { if (!M.log.length) return; M.log.pop(); P.at.pop(); keep(); draw(); }

  // ---------------------------------------------------------------- the form
  const press = (id, v) => { for (const b of $(id).children) b.setAttribute('aria-pressed', String(b.dataset.v === String(v))); };
  const typed = (i) => C.clean($(i ? 'wa-b' : 'wa-a').value) || ['Side one', 'Side two'][i];
  function shape() {
    const test = form.f === 'TEST', n = test ? 4 : 2;
    if (form.inn >= n) form.inn = 0;
    press('wa-f', form.f);
    $('wa-inn').innerHTML = ['First', 'Second', 'Third', 'Fourth'].slice(0, n).map((w, i) => `<button type="button" data-v="${i}">${test ? ['1st', '2nd', '3rd', '4th'][i] : w}</button>`).join('');
    press('wa-inn', form.inn);
    [...$('wa-bat').children].forEach((b, i) => { b.textContent = typed(i); }); press('wa-bat', form.bat);
    $('wa-comp').hidden = form.f !== 'T20'; $('wa-overs-box').hidden = test; $('wa-t-box').hidden = test || !form.inn;
    $('wa-time').hidden = !test; $('wa-lead-box').hidden = !test || !form.inn; $('wa-way-box').hidden = form.inn === 3;
    $('wa-lead-name').textContent = form.inn === 3 ? 'Runs they still need' : 'Runs';
  }
  function fill(m, s) {
    Object.assign(form, { f: m.f, bat: s.bat, inn: s.inn });
    if (m.f === 'T20') $('wa-c').value = m.c;
    m.names.forEach((n, i) => { $(i ? 'wa-b' : 'wa-a').value = n; });
    $('wa-r').value = s.r; $('wa-w').value = s.w; $('wa-overs').value = C.overs(s.n); $('wa-t').value = s.t || '';
    if (m.f === 'TEST') {
      const gone = Math.min(449, Math.floor((C.DAYS - s.left) / 6));
      $('wa-lead').value = s.inn === 3 ? 1 - s.lead : Math.abs(s.lead); $('wa-way').value = s.lead < 0 ? 'behind' : 'ahead';
      $('wa-day').value = Math.floor(gone / 90) + 1; $('wa-session').value = Math.floor((gone % 90) / 30) + 1; $('wa-gone').value = gone % 30;
    }
    shape();
  }
  function showForm(fix) {
    $('wa-form').hidden = false; $('wa-live').hidden = true; $('wa-pad').hidden = true; $('wa').classList.remove('is-on');
    $('wa-back').hidden = !M; $('wa-eg').hidden = !!fix; $('wa-fix').hidden = !!fix; $('wa-go').textContent = fix ? 'Use this score' : 'Start'; form.fix = !!fix;
    $('wa-f').parentNode.hidden = !!fix;
    fault(null); shape();
  }
  function fault(e) {
    $('wa-err').hidden = !e; $('wa-err').textContent = e ? e.error : '';
    for (const x of $('wa-form').querySelectorAll('[aria-invalid]')) x.removeAttribute('aria-invalid');
    const box = e && $(`wa-${e.at}`);
    if (box) { box.setAttribute('aria-invalid', 'true'); box.focus(); }
  }
  $('wa-form').addEventListener('submit', (ev) => {
    ev.preventDefault();
    const q = { ...form };
    for (const k of ['r', 'w', 'overs', 't', 'lead', 'way', 'day', 'session', 'gone']) q[k] = $(`wa-${k}`).value;
    const s = C.read(q);
    if (s.error) { fault(s); return; }
    fault(null);
    const names = [typed(0), typed(1)], c = form.f === 'T20' ? $('wa-c').value : form.f;
    if (form.fix && M) {
      M.names = names; M.c = c;
      if (C.pack(s) !== C.pack({ ...now(), n: M.f === 'TEST' ? 0 : now().n })) M.log.push(`[${C.pack(s)}]`);
      begin(M, true);
    } else begin({ f: form.f, c, names, start: s, log: [] }, true);
    window.scrollTo(0, 0);
  });
  for (const id of ['wa-f', 'wa-bat', 'wa-inn']) $(id).addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { form[id.slice(3)] = id === 'wa-f' ? b.dataset.v : +b.dataset.v; shape(); } });
  for (const id of ['wa-a', 'wa-b']) $(id).addEventListener('input', shape);
  $('wa-c').innerHTML = C.COMPS.map((k) => `<option value="${k}">${esc(C.cap(E.NAMES[k]))}</option>`).join('');
  $('wa-eg').addEventListener('click', () => { begin({ ...C.open(S.example), id: S.id }, false); tell('A real match, the 2024 T20 World Cup final, with five overs to go. Tap what happened next, or start your own with New match.'); window.scrollTo(0, 0); });
  $('wa-back').addEventListener('click', () => begin(M, mine));
  $('wa-edit').addEventListener('click', () => { fill(M, now()); showForm(true); $('wa-r').focus(); });
  $('wa-new').addEventListener('click', () => {
    if (mine && M.log.length > 6 && !C.over(now()) && !window.confirm('Start a new match? This one will be lost.')) return;
    for (const k of ['a', 'b', 'r', 'w', 'overs', 't', 'lead', 'gone']) $(`wa-${k}`).value = '';
    Object.assign(form, { bat: 0, inn: 0 }); $('wa-day').value = 1; $('wa-session').value = 1; showForm(false);
  });
  $('wa-share').addEventListener('click', () => {
    const url = `${location.origin}${location.pathname}#${C.link(M, now())}`, title = `${M.names[0]} v ${M.names[1]}`;
    const by = () => tell(`Copy this link: ${url}`);
    if (navigator.share) navigator.share({ title, url }).catch((e) => { if (e.name !== 'AbortError') by(); });
    else if (navigator.clipboard) navigator.clipboard.writeText(url).then(() => tell('Link copied. It opens the match as it stands now.'), by);
    else by();
  });

  // ---------------------------------------------------------------- the match
  const name = (i) => M.names[i], runs = (n) => C.many(Math.abs(Math.round(n)), 'run');
  const odds = (rows) => `<dl class="wa-odds">${rows.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${C.pct(v).replace('under ', '&lt;').replace('over ', '&gt;')}</dd></div>`).join('')}</dl><div class="wa-bar" aria-hidden="true">${rows.map(([, v, c]) => `<i style="--c:${c};flex:${Math.max(.0001, v)} 1 0"></i>`).join('')}</div>`;
  const HUE = ['var(--accent)', 'var(--series-2)', 'var(--cds-chart-muted)'];
  const three = (p, s) => (s.bat ? [p.bowl, p.bat] : [p.bat, p.bowl]);

  function verdict(s, end) {
    const bat = esc(name(s.bat)), bowl = esc(name(1 - s.bat));
    if (end && !end.inn) return `<p class="wa-big">${end.won === null ? (end.how === 'drawn' ? 'Match drawn' : 'A tie') : `${esc(name(end.won))} won ${end.how}`}</p>`;
    if (s.f === 'TEST') {
      if (!L.ask) return '<p>Loading our numbers…</p>';
      const p = C.test(L.ask, s), [a, b] = three(p, s), at = C.level(L.ask, s), off = at === null ? null : s.lead - at;
      const lead = off === null ? '' : `<p>${Math.abs(off) < 10 ? 'The two sides are about level.' : `<b>${bat} are about ${runs(off)} ${off > 0 ? 'better' : 'worse'} off than level.</b>`} ${s.inn === 3 ? `Needing ${1 - at} from here would make it even.` : s.inn ? `A ${at < 0 ? 'deficit' : 'lead'} of ${Math.abs(at)} from here would make it even.` : `${at}/${s.w} from here would make it even.`}</p>`;
      return `${odds([[name(0), a, HUE[0]], ['Draw', p.draw, HUE[2]], [name(1), b, HUE[1]]])}${lead}${Math.abs(s.lead) > 600 ? '<p class="wa-note">Our numbers stop at 600 runs, so this is read as 600.</p>' : ''}`;
    }
    if (end) return `<p class="wa-big">${bowl} need ${s.r + 1} to win</p>`;
    if (s.f === 'ODI') {
      const left = 300 - s.n;
      return s.inn ? `<p class="wa-big">${bat} need ${((s.t - s.r) / left * 6).toFixed(1)} an over</p><p>${s.n ? `They’ve made ${(s.r / s.n * 6).toFixed(1)} an over so far. ` : ''}No live chance of ours has passed its test for ODIs, so we don’t give one.</p>`
        : `<p class="wa-big">${s.n ? `${(s.r / s.n * 6).toFixed(1)} runs an over so far` : 'Nothing bowled yet'}</p><p>No live forecast of ours has passed its test for ODIs. The matches most like this one say where such scores have ended.</p>`;
    }
    if (!L.R) return '<p>Loading our numbers…</p>';
    const g = C.t20(L.R, L.K, s);
    if (!g) return `<p class="wa-big">${s.inn ? `${bat} need ${((s.t - s.r) / (120 - s.n) * 6).toFixed(1)} an over` : 'Too early to say'}</p><p>Our numbers start after five overs. Before that they haven’t been tested.</p>`;
    if (!s.inn) {
      const d = g.total - L.average;
      return `<p class="wa-big">${bat} are heading for ${Math.round(g.total)}</p><p>Most likely between ${Math.round(g.low)} and ${Math.round(g.high)}: eight times in ten the total ended inside a range like that.</p><p>${Math.abs(d) < 3 ? `That is about the usual T20 total, ${Math.round(L.average)}.` : `That is ${runs(d)} ${d > 0 ? 'more' : 'fewer'} than the usual T20 total of ${Math.round(L.average)}.`}</p>`;
    }
    const lead = Math.round(g.lead), even = Math.round(s.r - g.lead);
    const words = `${lead === 0 ? 'The chase is dead level' : `${lead > 0 ? bat : bowl} are ahead by ${runs(lead)}`}`;
    const why = `<p>With ${s.w === 1 ? 'one wicket' : s.w ? `${s.w} wickets` : 'no wicket'} down and ${C.many(120 - s.n, 'ball')} left, ${even}/${s.w} would make it an even match.</p>`;
    if (g.chance === undefined) return `<p class="wa-big">${words}</p>${why}<p class="wa-note">${120 - s.n <= L.K.quiet ? 'Our chances were wrong too often over the last three balls, so they stop here.' : 'Each side’s chance comes in the last two overs. Before that ours have been too low for the side chasing, so we don’t show them.'}</p>`;
    const [a, b] = s.bat ? [1 - g.chance, g.chance] : [g.chance, 1 - g.chance];
    return `${odds([[name(0), a, HUE[0]], [name(1), b, HUE[1]]])}<p><b>${words}.</b></p>${why}`;
  }

  function swing(s) {
    const ready = s.f === 'TEST' ? L.ask : s.f === 'T20' && L.R, list = ready ? C.swings(L, s) : [];
    $('wa-swing').hidden = !list.length;
    if (!list.length) return;
    const odd = s.f === 'TEST' || (s.inn && C.shown(L.K, 120 - s.n)), who = name(s.bat);
    $('wa-swing-note').textContent = odd ? `${who}’s chance of winning, now and after.` : s.inn ? `Runs ${who} would gain or lose against an even match.` : `Runs on or off ${who}’s likely total.`;
    $('wa-swings').innerHTML = list.map(([what, a, b]) => {
      const d = Math.round(b - a);
      return `<li><span>${what}</span><b>${odd ? `${C.pct(a)} → ${C.pct(b)}` : d === 0 ? 'No change' : `${d > 0 ? '+' : '−'}${Math.abs(d)}`}</b></li>`;
    }).join('');
  }

  function echo(s) {
    const q = C.echo(M, s), D = q && L[s.f], list = D ? E.nearest(D, q, S.wicket[s.f], { k: E.NEAR + 1 }).filter((b) => b.g.id !== M.id).slice(0, E.NEAR) : [];
    $('wa-echo').hidden = !list.length;
    if (!list.length) return null;
    const b = list[0], g = b.g, side = g.sides[b.side], other = g.sides[1 - b.side], card = (r, w) => (w === 10 ? `${r} all out` : `${r}/${w}`), whole = q.over === C.FULL[s.f] / 6;
    const tail = `${E.ended(b).won ? 'They won' : 'They lost'} by ${E.ended(b).by}.`;
    $('wa-echo-one').innerHTML = `<b>${esc(side)} v ${esc(other)}, ${day(g.date)}.</b> ${esc(side)} ${whole ? `made ${card(b.runs, b.down)}` : `were ${card(b.runs, b.down)} after ${C.many(q.over, 'over')}`}${q.inn ? `, chasing ${g.inns[0].r[g.inns[0].n] + 1}` : Math.abs(b.today - b.runs) >= 5 ? ` (${Math.round(b.today)} in today’s runs)` : ''}. ${whole ? '' : `They ended on ${card(b.inn.r[b.inn.n], b.inn.w[b.inn.n])}. `}${tail}${g.linked ? ` <a href="../greatest-matches/?m=${encodeURIComponent(`${g.comp}-${g.id}`)}">Follow that match</a>` : ''}`;
    const [lo, hi] = q.inn || whole ? [] : C.finish(list);
    $('wa-echo-all').innerHTML = `Of the ${list.length} matches most like this one, the side batting won <b>${E.count(list)}</b>.${lo ? ` Half of them finished between ${lo} and ${hi}, in today’s runs.` : ''}${b.d > 1.5 ? ' Few matches have looked like this one, so these are only roughly like it.' : ''}`;
    $('wa-echo-link').href = `../echoes/?q=${encodeURIComponent(C.ask(q))}`;
    return b;
  }

  // the line: a Test's chances, a T20 innings' likely total, a chase's runs ahead, an ODI against its look-alike
  function line(s, like) {
    const at = P.at.filter((x) => s.f === 'TEST' || x.inn === s.inn), sets = [];
    let title, note, zero, unit = '', x = (o) => o.n / 6, from = 0, to = C.FULL[s.f] / 6;
    if (s.f === 'TEST') {
      if (!L.ask) return void ($('wa-line').hidden = true);
      x = (o) => (C.DAYS - o.left) / 540; to = 5; unit = '%'; title = 'Each side’s chance so far';
      const step = Math.max(1, Math.floor(at.length / 400)), some = at.filter((o, i) => i % step === 0 || i === at.length - 1), p = some.map((o) => [x(o), C.test(L.ask, o), o]);
      sets.push([name(0), HUE[0], p.map(([v, q, o]) => [v, 100 * three(q, o)[0]])], [name(1), HUE[1], p.map(([v, q, o]) => [v, 100 * three(q, o)[1]])], ['Draw', 'var(--color-warn)', p.map(([v, q]) => [v, 100 * q.draw])]);
      from = Math.min(4, Math.floor(p[0][0])); note = 'By day of the match.';
    } else if (s.f === 'T20') {
      if (!L.R) return void ($('wa-line').hidden = true);
      const p = at.map((o) => [x(o), C.t20(L.R, L.K, o)]).filter((v) => v[1]);
      from = 5;
      if (s.inn) { title = `${name(s.bat)}: runs ahead or behind`; zero = [0, 'Even']; sets.push(['', HUE[0], p.map(([v, g]) => [v, g.lead])]); note = 'Above the dotted line the side chasing is ahead. By over.'; }
      else { title = `The total ${name(s.bat)} are heading for`; zero = [L.average, 'Usual']; sets.push(['', HUE[0], p.map(([v, g]) => [v, g.total]), p.map(([v, g]) => [v, g.low, g.high])]); note = 'The shaded part is the likely range. By over.'; }
    } else {
      title = 'Against the match most like it'; note = 'Runs, by over.';
      sets.push([name(s.bat), HUE[0], at.map((o) => [x(o), o.r])]);
      if (like) sets.push([`${like.g.sides[like.side]} ${like.g.date.slice(0, 4)}`, HUE[1], like.inn.r.map((r, i) => [i, r])]);
    }
    const n = sets.length ? sets[0][2].length : 0;
    $('wa-line').hidden = n < 2;
    if (n < 2) return;
    const all = sets.flatMap((q) => q[2].map((v) => v[1]).concat((q[3] || []).flatMap((v) => [v[1], v[2]]))).concat(zero ? zero[0] : []);
    let lo = unit ? 0 : Math.min(...all), hi = unit ? 100 : Math.max(...all);
    const step = unit ? 25 : [5, 10, 20, 25, 50, 100].find((k) => (hi - lo) / k <= 5) || 100;
    lo = Math.floor(lo / step) * step; hi = Math.max(lo + step, Math.ceil(hi / step) * step);
    const box = $('wa-svg'), W = Math.max(280, Math.min(720, box.clientWidth || 340)), H = 220, l = 42, r = sets.length > 1 ? 14 : 12, X = (v) => l + (v - from) / (to - from) * (W - l - r), Y = (v) => 10 + (hi - v) / (hi - lo) * (H - 38);
    const path = (p) => p.map((v, i) => `${i ? 'L' : 'M'}${X(v[0]).toFixed(1)} ${Y(v[1]).toFixed(1)}`).join('');
    let out = '';
    for (let v = lo; v <= hi; v += step) out += `<line class="grid" x1="${l}" x2="${W - r}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${l - 8}" y="${Y(v) + 4}" text-anchor="end">${v}${unit}</text>`;
    if (s.f === 'TEST') for (let d = from; d < to; d++) out += `<text x="${X(d + .5)}" y="${H - 6}" text-anchor="middle">${to - from > 3 ? d + 1 : `Day ${d + 1}`}</text>`;
    else for (let o = from; o <= to; o += to === 50 ? 10 : 5) out += `<text x="${X(o)}" y="${H - 6}" text-anchor="${o === from ? 'start' : o === to ? 'end' : 'middle'}">${o}</text>`;
    if (zero) out += `<line class="zero" x1="${l}" x2="${W - r}" y1="${Y(zero[0])}" y2="${Y(zero[0])}"/><text x="${W - r}" y="${Y(zero[0]) - 6}" text-anchor="end">${zero[1]}</text>`;
    for (const [, c, p, band] of sets) {
      if (band) out += `<path class="band" d="${band.map((v, i) => `${i ? 'L' : 'M'}${X(v[0]).toFixed(1)} ${Y(v[2]).toFixed(1)}`).join('')}${[...band].reverse().map((v) => `L${X(v[0]).toFixed(1)} ${Y(v[1]).toFixed(1)}`).join('')}Z"/>`;
      out += `<path class="ln" style="stroke:${c}" d="${path(p)}"/>`;
    }
    const end = sets[0][2][n - 1];
    out += `<circle r="5" cx="${X(end[0])}" cy="${Y(end[1])}" style="fill:${sets[0][1]}"/>`;
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)}. Now ${sets.map((q) => `${q[0]} ${Math.round(q[2][q[2].length - 1][1])}${unit}`).join(', ')}.">${out}</svg>${sets.length > 1 ? `<p class="wa-note">${sets.map((q) => `<span style="white-space:nowrap;margin-right:16px"><i style="display:inline-block;width:18px;height:3px;margin-right:6px;vertical-align:middle;background:${q[1]}"></i>${esc(q[0])}</span>`).join('')}</p>` : ''}`;
    $('wa-line-name').textContent = title; $('wa-line-note').textContent = note;
  }

  const WORD = { W: 'W', x: '+1', m: 'maiden', 0: '•' };
  const KEYS = [['0', '0'], ['1', '1'], ['2', '2'], ['3', '3'], ['4', '4'], ['6', '6'], ['x', 'Wide or no‑ball', 'is-word'], ['m', 'Maiden over', 'is-word'], ['W', 'Wicket', 'is-wicket'], ['u', 'Undo', 'is-word']];
  function pad(s, end) {
    const test = s.f === 'TEST', turn = $('wa-turn');
    $('wa-pad').hidden = false;
    $('wa-keys').hidden = !!end;
    $('wa-keys').innerHTML = KEYS.filter(([k]) => test || k !== 'm').map(([k, w, c]) => `<button type="button" data-k="${k}" class="${c || ''}${k === 'W' && !test ? ' is-wide' : ''}"${k === 'u' && !M.log.length ? ' disabled' : ''}>${w}</button>`).join('');
    const b = [];
    if (end && end.inn) b.push(['N', test ? `${name(1 - s.bat)} bat` : 'Start the chase', 'wa-main']);
    if (C.may(s, 'F')) b.push(['F', `${name(s.bat)} follow on`]);
    if (end && M.log.length) b.push(['u', 'Undo']);
    if (!end && test && C.may(s, 'N') && s.r) b.push(['N', `${name(s.bat)} declared`]);
    if (!end && s.w >= 8) b.push(['E', 'All out, a man short']);
    turn.hidden = !b.length;
    turn.innerHTML = b.map(([k, w, c]) => `<button type="button" data-k="${k}" class="${c || ''}">${esc(w)}</button>`).join('');
  }
  $('wa-pad').addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b) return;
    const k = b.dataset.k, inn = b.parentNode.id === 'wa-keys';
    if (k === 'u') undo(); else tap(k);
    const again = inn && $('wa-keys').querySelector(`[data-k="${k}"]`); if (again) again.focus({ preventScroll: true });
  });

  function draw() {
    if (!M || $('wa-live').hidden) return;
    const s = now(), end = C.over(s);
    $('wa-who').textContent = `${name(s.bat)} batting, against ${name(1 - s.bat)}`;
    $('wa-score').textContent = C.score(s); $('wa-where').textContent = end ? '' : C.where(s);
    const last = [];
    for (let i = M.log.length - 1; i >= 0 && last.length < 12 && /^[0-7Wxm]$/.test(M.log[i]); i--) last.unshift(WORD[M.log[i]] || M.log[i]);
    $('wa-last').textContent = last.length ? `Last balls: ${last.join(' ')}` : '';
    $('wa-say').innerHTML = verdict(s, end);
    pad(s, end); swing(s);
    line(s, echo(s));
  }

  let wait; window.addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(draw, 200); });
  function arrive() {
    const sent = location.hash.length > 1 ? C.open(location.hash.slice(1)) : null, had = kept();
    if (location.hash.length > 1) try { history.replaceState(null, '', location.pathname + location.search); } catch (e) { /* opened from a file */ }
    if (sent && !(had && C.write(had) === C.write(sent))) { begin(sent, false); tell(had ? 'A match somebody sent you. Your own is still kept: open this page again to go back to it. If you tap a ball here, this one takes its place.' : 'A match somebody sent you. Tap a ball to carry it on yourself.'); }
    else if (had) begin(had, true);
    else { showForm(false); }
  }
  window.addEventListener('hashchange', () => { if (location.hash.length > 1) arrive(); });
  arrive();
}());
