// Cricket Twins: the picker, his twins, the two fingerprints side by side, the unusual, the young and the record of the tests.
// The sums are done in scripts/twins.py; `Twins` below holds the little that is worked out here, and is tested by scripts/test_twins.js.
(function (root) {
  'use strict';
  const ID = 0, NAME = 1, TEAM = 2, FIRST = 3, LAST = 4, HOW = 5, N = 6, A = 7, AVG = 8, Z = 9, SEEN = 10;
  const num = (n) => n.toLocaleString('en');
  const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const Twins = {
    // how rare a likeness this close is, out of all pairs of men
    rare(share) { const r = 1 - share; return r < .00015 ? '1 pair in 10,000 is this close' : r > .1 ? `${Math.round(100 * r)} pairs in 100 are this close` : `1 pair in ${num(+(1 / r).toPrecision(1 / r < 100 ? 2 : 1))} is this close`; },
    search(men, q) {
      const words = plain(q).split(/\s+/).filter(Boolean);
      if (!words.length) return [];
      return men.map((m, i) => [i, plain(m[NAME])]).filter(([, n]) => words.every((w) => n.split(/[\s-]+/).some((x) => x.startsWith(w)))).sort((a, b) => men[b[0]][A] - men[a[0]][A]).slice(0, 8).map(([i]) => i);
    },
    // the traits where both stand well away from the usual on the same side, and the one where they differ most
    compare(traits, a, b, card) {
      const row = traits.map((t, k) => ({t, a: a[Z][k] / 100, b: b[Z][k] / 100, known: a[SEEN][k] === '1' && b[SEEN][k] === '1'})).filter((r) => r.known && (!card || !r.t[0].startsWith('ball ')));
      const both = row.filter((r) => r.a * r.b > 0 && Math.min(Math.abs(r.a), Math.abs(r.b)) > .6).sort((x, y) => Math.min(Math.abs(y.a), Math.abs(y.b)) - Math.min(Math.abs(x.a), Math.abs(x.b))).slice(0, 3);
      const apart = row.slice().sort((x, y) => Math.abs(y.a - y.b) - Math.abs(x.a - x.b))[0];
      return {both, apart: apart && Math.abs(apart.a - apart.b) > .7 ? apart : null};
    },
    says: (t, v) => `${t[1].toLowerCase()}: ${v > 0 ? t[3] : t[2]}`,
    extremes(traits, m) { return traits.map((t, k) => [t, m[Z][k] / 100, m[SEEN][k] === '1']).filter((r) => r[2] && !r[0][0].startsWith('ball ')).sort((x, y) => Math.abs(y[1]) - Math.abs(x[1])).slice(0, 3); },
    at: (v) => 50 + 50 * Math.max(-3, Math.min(3, v)) / 3,
    line(m) { return `${m[TEAM]}, ${m[FIRST] === m[LAST] ? m[FIRST] : `${m[FIRST]}–${m[LAST]}`}`; },
    record: (m, job) => `${num(m[A])} ${job === 'bat' ? 'runs' : 'wickets'} at ${m[AVG].toFixed(1)}`,
    parse(hash) { const [g, id] = decodeURIComponent(hash.replace(/^#/, '')).split('/'); return /^(test|odi)-(bat|bowl)$/.test(g) ? {fmt: g.split('-')[0], job: g.split('-')[1], id} : null; },
  };
  if (typeof module !== 'undefined') { module.exports = Twins; return; }

  const URLS = root.TWINS_DATA, $ = (id) => document.getElementById('tw-' + id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const START = {'test-bat': 'Rahul Dravid', 'test-bowl': 'Glenn McGrath', 'odi-bat': 'Virat Kohli', 'odi-bowl': 'Muthiah Muralidaran'};
  const S = {fmt: 'test', job: 'bat', man: 0, twin: 0, list: 'card'}, got = {};
  let d, ready = false, look;                                        // look: search again for what has been typed
  const get = (k) => (got[k] = got[k] || fetch(URLS[k]).then((r) => { if (!r.ok) throw new Error(`${k}: ${r.status}`); return r.json(); }));
  const fail = (e) => { console.error(e); $('name').textContent = 'The figures could not be loaded'; $('line').textContent = 'Reload the page to try again.'; };

  function open(id) {
    const g = `${S.fmt}-${S.job}`;
    ready = false; look();
    return get(g).then((x) => {
      if (g !== `${S.fmt}-${S.job}`) return;
      d = x;
      const was = d.men.findIndex((m) => m[ID] === id);
      choose(was >= 0 ? was : d.men.findIndex((m) => m[NAME] === START[g]), was >= 0);
      odd(); young();
      ready = true; look();                                            // a name typed before this list had loaded
    }).catch(fail);
  }
  function choose(i, keep) {
    S.man = i; S.list = 'card'; S.twin = d.twins.card[i].length ? d.twins.card[i][0][0] : -1;
    if (keep) history.replaceState(null, '', `#${S.fmt}-${S.job}/${d.men[i][ID]}`);
    draw();
  }
  function draw() {
    const m = d.men[S.man];
    $('man').dataset.man = m[ID];
    document.querySelectorAll('#tw-fmt [data-f]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.f === S.fmt));
    document.querySelectorAll('#tw-job [data-j]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.j === S.job));
    $('name').textContent = m[NAME];
    $('line').textContent = `${Twins.line(m)}. ${m[N]} ${S.fmt === 'test' ? 'Tests' : 'ODIs'} between full members, ${Twins.record(m, S.job)}.`;
    const list = (k, title, note) => {
      const rows = (d.twins[k] || [])[S.man];
      if (!rows || !rows.length) return '';
      return `<h3 class="tc-h3">${title}</h3><p class="tc-note">${note}</p>` + rows.slice(0, k === 'card' ? 6 : 4).map(([j, s]) => { const t = d.men[j]; return `<button type="button" class="tw-twin" data-k="${k}" data-t="${j}" aria-pressed="${j === S.twin && k === S.list}"><span>${esc(t[NAME])}<small>${esc(Twins.line(t))}</small></span><em>${Twins.rare(s)}</em></button>`; }).join('');
    };
    $('lists').innerHTML = list('card', 'Twins in any era', 'From scorecards.') + list('ball', 'Twins since 2001', 'From every ball.');
    pair();
  }
  function pair() {
    const m = d.men[S.man], t = d.men[S.twin];
    if (!t) return;
    $('key').innerHTML = `<span>${esc(m[NAME])}</span><span>${esc(t[NAME])}</span>`;
    const c = Twins.compare(d.traits, m, t, S.list === 'card');
    $('same').textContent = `${c.both.length ? `Both stand out for ${c.both.map((r) => Twins.says(r.t, r.a)).join('; ')}.` : 'Neither stands far from the usual on the same side of anything.'}${c.apart ? ` They differ most on ${c.apart.t[1].toLowerCase()}.` : ''}`;
    const row = (k) => { const x = d.traits[k], dot = (p) => `<i style="left:${Twins.at(p[Z][k] / 100).toFixed(1)}%"${p[SEEN][k] === '1' ? '' : ' class="is-thin"'}></i>`; return `<div class="tw-trait"><span>${esc(x[1])}</span><div><div class="tw-track" role="img" aria-label="${esc(m[NAME])} ${word(m[Z][k], x)}, ${esc(t[NAME])} ${word(t[Z][k], x)}">${dot(m)}${dot(t)}</div><div class="tw-ends"><span>${x[2]}</span><span>${x[3]}</span></div></div></div>`; };
    const ball = d.traits.map((x, k) => k).filter((k) => d.traits[k][0].startsWith('ball ')), card = d.traits.map((x, k) => k).filter((k) => !ball.includes(k));
    $('traits').innerHTML = card.map(row).join('') + (S.list === 'ball' ? `<h3 class="tc-h3" style="margin-top:14px">Ball by ball</h3>${ball.map(row).join('')}` : '') + '<p class="tc-note" style="margin-top:8px">The middle line is the usual man in his own time.</p>';
  }
  const word = (z, x) => (Math.abs(z) < 35 ? 'about usual' : `${Math.abs(z) > 120 ? 'much ' : ''}${z > 0 ? x[3] : x[2]}`);
  function odd() {
    $('odd-title').textContent = `Nobody is like them: ${S.fmt === 'test' ? 'Test' : 'ODI'} ${S.job === 'bat' ? 'batters' : 'bowlers'}`;
    $('odd').innerHTML = d.odd.map((i) => { const m = d.men[i]; return `<li><button type="button" class="tw-link" data-m="${i}">${esc(m[NAME])}</button> <small>${esc(Twins.line(m))}</small><br>${Twins.extremes(d.traits, m).map(([t, v]) => esc(Twins.says(t, v))).join(' · ')}</li>`; }).join('');
  }
  function young() {
    const what = S.fmt === 'test' ? 'Tests' : 'ODIs';
    $('young').innerHTML = d.young.length ? d.young.map((y) => `<li>${y.man >= 0 ? `<button type="button" class="tw-link" data-m="${y.man}"><b>${esc(y.name)}</b></button>` : `<b>${esc(y.name)}</b>`} <small>${esc(y.team)}, ${y.age}. ${y.n} ${what}, ${num(y.a)} ${S.job === 'bat' ? 'runs' : 'wickets'} at ${y.avg.toFixed(1)}</small><p>${y.like.map(([j, s, n]) => `<button type="button" class="tw-link" data-m="${j}">${esc(d.men[j][NAME])}</button> <small>after ${n} ${n === 1 ? what.slice(0, -1) : what} · ${Twins.rare(s).replace(/ (is|are) this close/, '').replace('1 pair in', '1 in').replace(' pairs in', ' in')}</small>`).join('<br>')}</p></li>`).join('') : '<li>Nobody under 27 has played enough yet.</li>';
  }
  const LABEL = {'test-bat': 'Test batting', 'test-bowl': 'Test bowling', 'odi-bat': 'ODI batting', 'odi-bowl': 'ODI bowling'};
  function proof(p) {
    const f = (v) => v[0].toFixed(2), g = Object.entries(p.groups), pass = (x) => (x ? 'Passed' : '<b>Failed</b>');
    $('like').innerHTML = '<thead><tr><th scope="col">Gap in the matches left out</th><th scope="col" class="tc-num">Twin</th><th scope="col" class="tc-num">Plain twin</th><th scope="col" class="tc-num">Anybody</th></tr></thead><tbody>' +
      g.flatMap(([k, v]) => [['card', 'scorecards'], ['ball', 'every ball']].map(([l, n]) => `<tr><th scope="row">${LABEL[k]} <small>${n}, ${v[l].men} men · ${pass(v[l].passed)}</small></th><td class="tc-num">${f(v[l].twin)}</td><td class="tc-num">${f(v[l].plain)}</td><td class="tc-num">${f(v[l].anyone)}</td></tr>`)).join('') + '</tbody>';
    const own = g.map(([, v]) => v.card.finds_himself);
    $('self').textContent = `A second check: we hid each man among all the others and asked which of them his odd matches looked most like. From scorecards alone he was in the ten nearest ${Math.round(100 * Math.min(...own.map((o) => o.top10)))} to ${Math.round(100 * Math.max(...own.map((o) => o.top10)))} times in 100, where guessing would manage about ${Math.round(100 * Math.min(...own.map((o) => o.chance10)))} to ${Math.round(100 * Math.max(...own.map((o) => o.chance10)))}.`;
    const miss = (v, j) => (j === 'bat' ? num(Math.round(v)) : v.toFixed(1));
    $('next').innerHTML = '<thead><tr><th scope="col">Typical miss over eight years</th><th scope="col" class="tc-num">Usual for his age</th><th scope="col" class="tc-num">Career Forecasts</th><th scope="col" class="tc-num">With his twins</th></tr></thead><tbody>' +
      Object.entries(p.next).map(([k, v]) => { const j = k.split('-')[1]; return `<tr><th scope="row">${LABEL[k]} <small>${j === 'bat' ? 'runs' : 'wickets'}, ${v.forecasts} forecasts · ${pass(v.passed)}</small></th><td class="tc-num">${miss(v.miss.usual, j)}</td><td class="tc-num">${miss(v.miss.model, j)}</td><td class="tc-num">${miss(v.miss['model moved by twins'], j)}</td></tr>`; }).join('') + '</tbody>';
  }
  function finder() {
    const q = $('q'), box = $('hits'); let hits = [], at = 0;
    const close = () => { box.hidden = true; q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); };
    const show = () => {
      box.innerHTML = hits.length ? hits.map((i, n) => `<li role="option" id="tw-hit-${n}" data-i="${n}" aria-selected="${n === at}">${esc(d.men[i][NAME])}<small>${esc(Twins.line(d.men[i]))}</small></li>`).join('') : `<li>Nobody here by that name. He may not have ${S.job === 'bat' ? 'batted' : 'bowled'} enough in ${S.fmt === 'test' ? 'Tests' : 'ODIs'}.</li>`;
      box.hidden = false; q.setAttribute('aria-expanded', 'true');
      if (hits.length) q.setAttribute('aria-activedescendant', `tw-hit-${at}`);
    };
    const take = (n) => { if (hits[n] === undefined) return; choose(hits[n], true); $('live').textContent = d.men[S.man][NAME]; q.value = ''; hits = []; close(); };
    look = () => { hits = ready ? Twins.search(d.men, q.value) : []; at = 0; if (ready && q.value.trim()) show(); else close(); };
    q.addEventListener('input', look);
    q.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); take(at); } else if (e.key === 'Escape') close();
      else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && hits.length) { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length; show(); }
    });
    box.addEventListener('pointerdown', (e) => { const li = e.target.closest('[data-i]'); if (li) { e.preventDefault(); take(+li.dataset.i); } });
    q.addEventListener('blur', close);
  }
  $('fmt').addEventListener('click', (e) => { const b = e.target.closest('[data-f]'); if (b && b.dataset.f !== S.fmt) { const id = d && d.men[S.man][ID]; S.fmt = b.dataset.f; open(id); } });
  $('job').addEventListener('click', (e) => { const b = e.target.closest('[data-j]'); if (b && b.dataset.j !== S.job) { const id = d && d.men[S.man][ID]; S.job = b.dataset.j; open(id); } });
  $('lists').addEventListener('click', (e) => { const b = e.target.closest('[data-t]'); if (b) { S.twin = +b.dataset.t; S.list = b.dataset.k; $('lists').querySelectorAll('[data-t]').forEach((x) => x.setAttribute('aria-pressed', x === b)); pair(); } });
  for (const k of ['odd', 'young']) $(k).addEventListener('click', (e) => { const b = e.target.closest('[data-m]'); if (b) { choose(+b.dataset.m, true); $('man').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'}); } });
  const go = () => { const h = Twins.parse(location.hash); if (h) Object.assign(S, {fmt: h.fmt, job: h.job}); return open(h && h.id); };
  window.addEventListener('hashchange', go);
  finder(); go(); get('page').then(proof).catch(fail);
}(typeof window === 'undefined' ? this : window));
