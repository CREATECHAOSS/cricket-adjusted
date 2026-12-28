/* Beat the Model: call past matches and coming ones, and see how you do against our odds. The sums are in beat-core.js, the matches in data/beat/
   (scripts/beat_data.py) and data/ledger/. An answer file is asked for only once a pick is locked in. Picks are kept in this browser and sent nowhere. */
(function (root) {
  'use strict';
  const C = root.BeatCore, F = root.BEAT, $ = (id) => document.getElementById(id), KEY = 'beat-the-model-1';
  const KINDS = {any: 'Any match', tests: 'Tests, before the start', t20is: 'T20 internationals, before the start', 'mid-tests': 'Tests, part-way', 'mid-odis': 'ODIs, part-way', 'mid-t20s': 'T20s, part-way'};
  const COMPS = {IPL: 'IPL', BBL: 'Big Bash League', PSL: 'Pakistan Super League', CPL: 'Caribbean Premier League', SAT: 'SA20', ILT: 'ILT20', MLC: 'Major League Cricket', NTB: 'T20 Blast', BPL: 'Bangladesh Premier League', LPL: 'Lanka Premier League', SMA: 'Syed Mushtaq Ali Trophy',
    TEST: 'Test', ODI: 'ODI', T20I: 'T20 international'};
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const day = (s) => new Date(`${s}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
  const get = (f) => fetch(f).then((r) => { if (!r.ok) throw new Error(f); return r.json(); });
  const pc = (v) => (v > 0 && v < .005 ? 'under 1%' : v < 1 && v > .995 ? 'over 99%' : `${Math.round(100 * v)}%`), one = (v) => v.toFixed(1), many = (n, a, b) => `${n} ${n === 1 ? a : b}`;
  const NOW = {'Royal Challengers Bangalore': 'Royal Challengers Bengaluru'}, side = (s) => { const t = s.slice(s.indexOf('|') + 1); return NOW[t] || t; };
  const whole = (p) => p.map((v) => v / 100);

  // ---- what this browser keeps
  let kept = true, S = {past: [], gone: [], coming: []};
  try { const t = JSON.parse(root.localStorage.getItem(KEY)); if (t && Array.isArray(t.past) && Array.isArray(t.coming)) S = {gone: [], ...t}; } catch (e) { kept = false; }
  const save = () => { try { root.localStorage.setItem(KEY, JSON.stringify(S)); kept = true; } catch (e) { kept = false; } $('bm-kept').hidden = kept; };
  $('bm-kept').hidden = kept;

  function copy(text, note) {
    const ok = () => { note.textContent = 'Copied.'; }, no = () => { note.textContent = text; };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(ok, no); else no();
  }
  const link = () => root.location.href.split(/[?#]/)[0];

  // ---- the sliders: a draw first (Tests only), then which side
  function dial(box, a, b, draw, start, then) {
    let d = draw ? (start ? start[1] : 34) : 0, s = start && start[0] + start[2] ? Math.round(100 * start[2] / (start[0] + start[2])) : 50;
    box.innerHTML = `<div class="bm-odds">${[[a, 0], ...(draw ? [['Draw', 1]] : []), [b, 2]].map(([t, i]) => `<span><b data-n="${i}"></b>${esc(t)}</span>`).join('')}</div>
      <div class="bm-bar" aria-hidden="true"><i data-i="0"></i><i class="is-draw" data-i="1"></i><i class="is-b" data-i="2"></i></div>
      ${draw ? '<label class="bm-dial"><span>How likely is a draw?</span><input type="range" min="0" max="100" data-k="d"></label>' : ''}
      <label class="bm-dial"><span>${draw ? 'If somebody wins, who?' : 'Who wins? Slide towards them.'}</span><input type="range" min="0" max="100" data-k="s"><small><span>${esc(a)}</span><span>${esc(b)}</span></small></label>`;
    const show = () => {
      const p = C.split(s, d);
      p.forEach((v, i) => { const n = box.querySelector(`[data-n="${i}"]`); if (n) n.textContent = `${v}%`; box.querySelector(`[data-i="${i}"]`).style.flex = v; });
      box.querySelector('[data-k="s"]').setAttribute('aria-valuetext', `${a} ${p[0]}%, ${b} ${p[2]}%`);
      if (draw) box.querySelector('[data-k="d"]').setAttribute('aria-valuetext', `Draw ${p[1]}%`);
      if (then) then(p);
    };
    box.querySelectorAll('input').forEach((x) => { x.value = x.dataset.k === 'd' ? d : s; x.oninput = () => { if (x.dataset.k === 'd') d = +x.value; else s = +x.value; show(); }; });
    show();
    return () => C.split(s, d);
  }

  // ---- past matches
  const files = {}, need = (f) => files[f] || (files[f] = get(F.files[f]).catch((e) => { delete files[f]; throw e; }));
  let kind = 'any', now = null, read = null, asked = 0;
  const seen = (k) => new Set([...S.past.filter((x) => x.kind === k).map((x) => x.i), ...S.gone.filter((x) => x[0] === k).map((x) => x[1])]);
  function draw() {
    const left = Object.keys(F.counts).filter((k) => kind === 'any' || k === kind).map((k) => { const s = seen(k); return [k, [...Array(F.counts[k]).keys()].filter((i) => !s.has(i))]; }).filter((x) => x[1].length);
    if (!left.length) return null;
    const [k, rows] = left[Math.floor(Math.random() * left.length)];
    return [k, rows[Math.floor(Math.random() * rows.length)]];
  }
  const form = (s) => (s ? `<span class="bm-form" role="img" aria-label="${[...s].map((c) => ({W: 'won', L: 'lost', D: 'drew'}[c])).join(', ')}">${[...s].map((c) => `<i class="is-${c}">${c}</i>`).join('')}</span>` : '<span>None on file</span>');
  function before(q) {
    const t = q.comp === 'TEST';
    return `<dl class="bm-facts"><div><dt>${esc(q.a)}, last ten</dt><dd>${form(q.fa)}</dd></div><div><dt>${esc(q.b)}, last ten</dt><dd>${form(q.fb)}</dd></div>
      <div><dt>${esc(q.a)} in their last meetings</dt><dd>${form(q.ab)}</dd></div></dl><p class="tc-note">Latest on the right${t ? '' : ', against full members only'}. Form stops at the start of that quarter of the year, which is when our odds were fixed.</p>`;
  }
  function during(q) {
    const name = [q.a, q.b], test = q.comp === 'TEST', n = q.inns.length, cur = q.inns[n - 1], made = [0, 0];
    q.inns.forEach(([s, r]) => { made[s] += r; });
    const lead = made[cur[0]] - made[1 - cur[0]], over = test ? null : 50 * (q.comp === 'ODI') + 20 * (q.comp !== 'ODI');
    const line = ([s, r, w], i) => { const on = i === n - 1; return `<div${on ? ' class="is-on"' : ''}><dt>${esc(name[s])}${on ? ' <small>batting now</small>' : ''}</dt><dd>${w >= 10 ? r : `${r}/${w}`}${test && !on && w < 10 ? ' dec' : ''}</dd></div>`; };
    const need = 1 - lead, say = test ? (n === 4 ? `${name[cur[0]]} need ${need} more to win.` : n === 1 ? '' : lead === 0 ? 'Scores are level.' : `${name[cur[0]]} ${lead > 0 ? `lead by ${lead}` : `trail by ${-lead}`}.`)
      : n === 2 ? `${name[cur[0]]} need ${need} from ${over - q.overs} overs.` : `${q.overs} of ${over} overs bowled.`;
    return `<dl class="bm-card">${q.inns.map(line).join('')}</dl><p class="bm-say">${esc(say)}${test ? ` ${q.overs} overs have gone in the match. Five full days are about 450.` : ''}</p>`;
  }
  const place = (q) => { const h = [q.a, q.b].find((s) => s === q.land); return `${COMPS[q.comp]} at ${q.at}${q.land && !h ? `, ${q.land}` : ''}${h ? `. ${h} are at home` : ['TEST', 'ODI', 'T20I'].includes(q.comp) && q.land ? '. Neither side is at home' : ''}.`; };

  function deal(focus) {
    const it = draw(), turn = ++asked;
    now = null;
    $('bm-after').hidden = true;
    $('bm-result').textContent = ''; $('bm-after-body').innerHTML = '';
    if (!it) { $('bm-q').hidden = true; $('bm-wait').hidden = false; $('bm-wait').textContent = 'You’ve called every match of this kind. Pick another above.'; return; }
    need(it[0]).then((rows) => {
      if (turn !== asked) return;
      const q = rows[it[1]], test = q.comp === 'TEST';
      now = {kind: it[0], i: it[1], q};
      $('bm-wait').hidden = true; $('bm-q').hidden = false; $('bm-act').hidden = false;
      $('bm-title').textContent = `${q.a} v ${q.b}`;
      $('bm-place').textContent = place(q);
      $('bm-know').innerHTML = q.inns ? during(q) : before(q);
      read = dial($('bm-dial'), q.a, q.b, test);
      $('bm-dial').inert = false;
      if (focus) $('bm-title').focus({preventScroll: true});
    }).catch(() => { $('bm-wait').hidden = false; $('bm-wait').textContent = 'The matches didn’t load. Check your connection and pick a kind again.'; });
  }
  function reveal() {
    const m = now, p = whole(read());
    if (!m || m.busy) return;
    m.busy = true;
    $('bm-dial').inert = true; $('bm-lock').disabled = true;
    need(`${m.kind}-answers`).then((A) => {
      const [k, ours, date, text] = A[m.i], q = m.q, names = [q.a, 'Draw', q.b], test = q.comp === 'TEST', you = C.score(p, k), us = C.score(ours, k);
      S.past.push({kind: m.kind, i: m.i, p, k, ours});
      save();
      const said = text || (k === 1 ? 'Drawn' : `${names[k]} won`);
      $('bm-act').hidden = true;
      $('bm-after').hidden = false;
      const row = (who, v, s) => `<tr><th scope="row">${who}</th>${[0, 1, 2].filter((i) => test || i !== 1).map((i) => `<td${i === k ? ' class="is-k"' : ''}>${pc(v[i])}</td>`).join('')}<td>${one(s)}</td></tr>`;
      $('bm-result').textContent = `${said}.`;
      $('bm-after-body').innerHTML = `<p>${day(date)}. ${Math.abs(you - us) < .05 ? 'You and the model scored the same.' : you > us ? 'You beat the model on this one.' : 'The model beat you on this one.'}</p>
        <div class="bm-scroll"><table><thead><tr><th scope="col"></th>${names.filter((_, i) => test || i !== 1).map((t) => `<th scope="col">${esc(t)}</th>`).join('')}<th scope="col">Score</th></tr></thead><tbody>${row('You', p, you)}${row('The model', ours, us)}</tbody></table></div>`;
      $('bm-one-note').textContent = '';
      const f = C.favourite(p), about = q.inns ? `${q.a} v ${q.b}, part-way through` : `${q.a} v ${q.b}`;
      $('bm-one').onclick = () => copy(`Beat the Model: ${about}. ${f < 0 ? 'I couldn’t split them' : `I gave ${f === 1 ? 'a draw' : names[f]} ${pc(p[f])}`}. ${said}. Me ${one(you)}, the model ${one(us)}. ${link()}`, $('bm-one-note'));
      tally();
      $('bm-result').focus({preventScroll: true});
    }).catch(() => { m.busy = false; $('bm-dial').inert = false; $('bm-one-note').textContent = ''; $('bm-err').textContent = 'The result didn’t load. Your pick is still here: try again.'; })
      .finally(() => { $('bm-lock').disabled = false; });
    $('bm-err').textContent = '';
  }

  // ---- the score, and what it means
  let settled = [];
  function tally() {
    const all = [...S.past, ...settled], d = C.duel(all), c = C.confidence(all);
    $('bm-reset').hidden = !(S.past.length || S.gone.length);
    $('bm-share').hidden = !d.n;
    $('bm-nums').innerHTML = [[d.n ? one(d.you) : '–', 'your average score out of 100'], [d.n ? one(d.us) : '–', 'the model’s, on the same matches'], [d.n, `${d.n === 1 ? 'match' : 'matches'} called${settled.length ? `, ${settled.length} of them before they were played` : ''}`]]
      .map(([n, t]) => `<div><dt>${t}</dt><dd>${n}</dd></div>`).join('');
    const lead = d.lead && Math.abs(d.lead[0]), behind = d.lead && d.lead[0] < 0, ends = d.lead && (behind ? [-d.lead[2], -d.lead[1]] : d.lead.slice(1)), worse = behind ? 'ahead' : 'behind',
      gap = d.lead && `You’re ${one(lead)} ${behind ? 'behind' : 'ahead'} on average. The true gap is likely between ${ends[0] < 0 ? `${one(-ends[0])} ${worse}` : one(ends[0])} and ${one(ends[1])} ${behind ? 'behind' : 'ahead'}.`;
    $('bm-luck').innerHTML = {early: () => `<p>${d.n ? `<b>Too soon to say who’s better.</b> After ${C.NEED} matches we’ll tell you whether a lead is real or could be luck. ${C.NEED - d.n} to go.` : `Call a match to start. After ${C.NEED} we’ll tell you whether a lead is real or could be luck.`}</p>`,
      ahead: () => `<p><b>You’re really ahead of the model.</b> ${gap} Luck alone would rarely do this.</p>`,
      behind: () => `<p><b>The model is really ahead of you.</b> ${gap}</p>`,
      luck: () => `<p><b>${lead < .05 ? 'You’re level.' : `${d.lead[0] > 0 ? 'You’re' : 'The model is'} in front, but it could be luck.`}</b> ${gap} Small differences take hundreds of matches to show.</p>`}[d.verdict]();
    $('bm-sure').hidden = !c.n;
    if (c.n) {
      const best = [...c.bands].filter((b) => b.n >= 10).sort((x, y) => y.n - x.n)[0];
      const head = {early: `After ${C.NEED} picks with a favourite we’ll say whether you’re too sure or not sure enough.`, over: '<b>You’re too sure of yourself.</b>', under: '<b>You could be surer.</b> Your favourites win more often than you say.', fits: '<b>Your confidence fits what happens,</b> as far as we can tell so far.'}[c.verdict];
      $('bm-sure-say').innerHTML = `${head}${best ? ` When you said about ${pc(best.said)}, it happened ${pc(best.yes / best.n)} of the time. With ${best.n} picks, the true figure is likely between ${pc(best.range[0])} and ${pc(best.range[1])}.` : ''}`;
      $('bm-bands').innerHTML = c.bands.map((b) => `<tr><th scope="row">${pc(b.said)}</th><td>${b.yes} of ${b.n}</td><td class="bm-track-cell"><div class="bm-track" role="img" aria-label="Happened ${pc(b.yes / b.n)}, likely between ${pc(b.range[0])} and ${pc(b.range[1])}"><i style="left:${100 * b.range[0]}%;width:${100 * (b.range[1] - b.range[0])}%"></i><b style="left:${100 * b.yes / b.n}%"></b><u style="left:${100 * b.said}%"></u></div></td></tr>`).join('');
    }
    $('bm-share').onclick = () => {
      const b = [...c.bands].sort((x, y) => y.n - x.n)[0];
      copy(`Beat the Model: ${many(d.n, 'match', 'matches')} called. Me ${one(d.you)}, the model ${one(d.us)}.${b && b.n >= 10 ? ` When I said about ${pc(b.said)}, it happened ${pc(b.yes / b.n)} of the time.` : ''} ${link()}`, $('bm-share-note'));
    };
  }

  // ---- coming matches
  const T = {g: 'TEST', comp: 'IPL', a: '', b: '', where: '', date: '', edit: -1};
  let L, E, M, readNext = null, marks = [];
  const FULL = new Set(F.full), GROUPS = {TEST: 'Test', T20I: 'T20 international', LEAGUES: 'T20 league'};
  const options = (el, rows, on) => { el.innerHTML = rows.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join(''); if (rows.some((r) => r[0] === on)) el.value = on; };
  const firstOpen = () => { let d = E.first; for (let i = 0; i < 400 && !C.open(d, Date.now()); i++) d = C.next(d); return d; };
  const rivals = (list) => list.filter((k) => k !== T.a && (T.g !== 'T20I' || FULL.has(k) === FULL.has(T.a)));
  const same = (x) => x.date === T.date && x.g === T.g && [x.a, x.b].sort().join() === [T.a, T.b].sort().join();
  function pickNext(start) {
    const G = M.groups[T.g], list = Object.keys(G.sides).filter((k) => T.g !== 'LEAGUES' || k.startsWith(`${T.comp}|`)).sort((x, y) => side(x).localeCompare(side(y)));
    if (!list.includes(T.a)) T.a = ['India', 'IPL|Mumbai Indians'].find((k) => list.includes(k)) || list[0];
    if (!rivals(list).includes(T.b)) T.b = rivals(list).find((k) => /Australia|Chennai Super Kings/.test(k)) || rivals(list)[0];
    options($('bm-a'), list.map((k) => [k, side(k)]), T.a);
    options($('bm-b'), rivals(list).map((k) => [k, side(k)]), T.b);
    const top = (k) => Object.entries(G.sides[k].at).sort((x, y) => y[1] - x[1])[0][0];
    const w = T.g === 'LEAGUES' ? [...new Set([top(T.a), top(T.b)])].map((v) => [v, v]).concat([['', 'Somewhere else']]) : [[T.a, `${side(T.a)}’s home`], [T.b, `${side(T.b)}’s home`], ['', 'Neither side’s home']];
    if (!w.some((x) => x[0] === T.where)) T.where = w[0][0];
    options($('bm-where'), w, T.where);
    $('bm-comp-label').hidden = T.g !== 'LEAGUES';
    $('bm-group').querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x.dataset.k === T.g));
    $('bm-comp').value = T.comp;
    if (T.date < firstOpen()) T.date = firstOpen();
    Object.assign($('bm-date'), {min: firstOpen(), max: E.last, value: T.date});
    readNext = dial($('bm-next-dial'), side(T.a), side(T.b), T.g === 'TEST', start);
    $('bm-save').textContent = S.coming.some(same) ? 'Change my pick' : 'Save my pick';
  }
  function keep() {
    const date = $('bm-date').value, note = $('bm-save-note');
    if (!date || date < E.first || date > E.last) { note.textContent = `Pick a day from ${day(firstOpen())} to ${day(E.last)}.`; return; }
    if (!C.open(date, Date.now())) { note.textContent = 'That day has already begun somewhere in the world, so it’s locked. Pick a later one.'; return; }
    T.date = date;
    const x = {q: E.id, g: T.g, comp: T.comp, a: T.a, b: T.b, where: T.where, date, p: whole(readNext()), made: Date.now()};
    S.coming = [...S.coming.filter((y) => !same(y)), x].sort((y, z) => (y.date < z.date ? -1 : 1));
    save(); list();
    note.textContent = kept ? `Saved on this device. You can change it until ${day(date)} begins somewhere in the world.` : 'This browser won’t keep it: storage is switched off.';
    $('bm-save').textContent = 'Change my pick';
  }
  function list() {
    const at = Date.now(), rows = S.coming.map((x, i) => ({x, i, r: C.settle(x, marks, L.last, at)}));
    settled = rows.filter((o) => o.r.state === 'settled').map((o) => ({p: o.x.p, k: o.r.k, ours: o.r.ours}));
    $('bm-mine').hidden = !rows.length;
    const three = (x, p) => (x.g === 'TEST' ? [0, 1, 2] : [0, 2]).map((i) => `${i === 1 ? 'draw' : esc(side(i ? x.b : x.a))} ${pc(p[i])}`).join(', ');
    $('bm-mine-list').innerHTML = rows.map(({x, i, r}) => {
      const ours = r.ours || (x.q === E.id && M.groups[x.g].sides[x.a] && M.groups[x.g].sides[x.b] ? C.chances(x.g, M.groups[x.g], x.a, x.b, x.where) : null);
      const say = {open: 'Open. You can change it until that day begins somewhere in the world.', locked: 'Locked. It’ll be marked in the Monday refresh after the match.', void: 'No result on file, so it doesn’t count.', settled: ''}[r.state];
      const res = r.state === 'settled' ? `<b>${esc(r.result)}.</b> You ${one(C.score(x.p, r.k))}, the model ${one(C.score(r.ours, r.k))}.` : say;
      return `<li><div><b>${esc(side(x.a))} v ${esc(side(x.b))}</b> <small>${x.g === 'LEAGUES' ? COMPS[x.comp] : GROUPS[x.g]}, ${day(x.date)}</small><p>You: ${three(x, x.p)}.${ours ? `<br>The model: ${three(x, ours)}.` : ''}</p><p class="tc-note">${res}</p></div>${r.state === 'open' ? `<span><button type="button" class="bm-small" data-edit="${i}">Change</button><button type="button" class="bm-small" data-drop="${i}">Remove</button></span>` : ''}</li>`;
    }).join('');
    tally();
  }
  function fixtures() {
    const rows = F.fixtures.filter((f) => f[0] >= E.first && f[0] <= E.last && C.open(f[0], Date.now()) && M.groups.TEST.sides[f[1]] && M.groups.TEST.sides[f[2]]);
    $('bm-fix').hidden = !rows.length;
    $('bm-fix-list').innerHTML = rows.map((f, i) => `<button type="button" data-i="${i}"><b>${esc(f[1])} v ${esc(f[2])}</b><small>${day(f[0])}, ${esc(f[3])}</small></button>`).join('');
    $('bm-fix-list').onclick = (e) => {
      const b = e.target.closest('button'); if (!b) return;
      const f = rows[b.dataset.i];
      Object.assign(T, {g: 'TEST', a: f[1], b: f[2], where: f[1], date: f[0]});
      const had = S.coming.find(same);
      pickNext(had && had.p.map((v) => Math.round(100 * v)));
      $('bm-save-note').textContent = '';
      $('bm-make').scrollIntoView({block: 'nearest'}); $('bm-next-dial').querySelector('input').focus({preventScroll: true});
    };
  }

  // ---- start
  $('bm-kind').innerHTML = Object.entries(KINDS).map(([k, t]) => `<option value="${k}">${t}</option>`).join('');
  $('bm-kind').onchange = (e) => { kind = e.target.value; deal(false); };
  $('bm-lock').onclick = reveal;
  $('bm-know-it').onclick = () => { if (now && !now.busy) { S.gone.push([now.kind, now.i]); save(); tally(); deal(true); } };
  $('bm-another').onclick = () => deal(true);
  $('bm-reset').onclick = () => { $('bm-sure-reset').hidden = false; };
  $('bm-no').onclick = () => { $('bm-sure-reset').hidden = true; };
  $('bm-yes').onclick = () => { S.past = []; S.gone = []; save(); $('bm-sure-reset').hidden = true; tally(); deal(false); };
  tally();
  deal(false);

  get(F.ledger).then((D) => {
    L = D;
    const q = D.entries.filter((e) => e.kind === 'matches').sort((x, y) => (x.first < y.first ? -1 : 1));
    E = q.find((e) => C.open(e.last, Date.now())) || q[q.length - 1];
    const old = q.filter((e) => e.settled && S.coming.some((x) => x.q === e.id));
    return Promise.all([get(`${F.frozen}${E.id}.json`), ...old.map((e) => get(`${F.marked}${e.id}.json?v=${D.marked}`))]);
  }).then(([file, ...done]) => {
    M = file; marks = done.flatMap((d) => d.yes_no);
    $('bm-span').textContent = `Matches from ${day(E.first)} to ${day(E.last)}. Our odds were fixed on ${day(E.made)}.`;
    $('bm-group').innerHTML = Object.entries(GROUPS).map(([k, t]) => `<button type="button" data-k="${k}">${t}</button>`).join('');
    const reset = () => { $('bm-save-note').textContent = ''; pickNext(); };
    $('bm-group').onclick = (e) => { const b = e.target.closest('button'); if (b) { T.g = b.dataset.k; reset(); } };
    options($('bm-comp'), [...new Set(Object.keys(M.groups.LEAGUES.sides).map((k) => k.split('|')[0]))].map((c) => [c, COMPS[c]]).sort((x, y) => x[1].localeCompare(y[1])), T.comp);
    [['bm-comp', 'comp'], ['bm-a', 'a'], ['bm-b', 'b'], ['bm-where', 'where']].forEach(([id, k]) => { $(id).onchange = (e) => { T[k] = e.target.value; reset(); }; });
    $('bm-date').onchange = (e) => { T.date = e.target.value; $('bm-save').textContent = S.coming.some(same) ? 'Change my pick' : 'Save my pick'; $('bm-save-note').textContent = ''; };
    $('bm-save').onclick = keep;
    $('bm-mine-list').onclick = (e) => {
      const b = e.target.closest('button'); if (!b) return;
      const i = +(b.dataset.edit || b.dataset.drop), x = S.coming[i];
      if (!C.open(x.date, Date.now())) { list(); return; }
      if (b.dataset.drop) { S.coming.splice(i, 1); save(); list(); return; }
      Object.assign(T, {g: x.g, comp: x.comp, a: x.a, b: x.b, where: x.where, date: x.date});
      pickNext(x.p.map((v) => Math.round(100 * v)));
      $('bm-make').scrollIntoView({block: 'nearest'});
    };
    const live = C.open(E.last, Date.now());
    $('bm-make').hidden = !live;
    $('bm-coming-wait').hidden = live;
    if (live) { fixtures(); pickNext(); } else $('bm-coming-wait').textContent = 'This quarter is over. The next one opens in the week before it starts.';
    list();
  }).catch(() => { $('bm-coming-wait').textContent = 'The coming matches didn’t load. Please try again later.'; });
}(window));
