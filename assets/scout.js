// The Scout: a man's chance January by January, today's newcomers, past lists beside what happened, and the record of the test.
// The sums are done in scripts/scout.py; `Scout` holds the little that is worked out here, and is tested by scripts/test_scout.js.
(function (root) {
  'use strict';
  const Y = 0, AGE = 1, INTS = 2, P = 3, LO = 4, HI = 5, STAR = 6, NEXT = 7, WAS = 8, LAST = 30, YOUNG = 24;     // a row of data/scout/scout.json
  const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const Scout = {
    search(d, q) {
      const words = plain(q).split(/\s+/).filter(Boolean);
      if (!words.length) return [];
      return d.all.filter((m) => words.every((w) => m.key.split(/[\s-]+/).some((x) => x.startsWith(w)))).sort((a, b) => b.weight - a.weight).slice(0, 8);
    },
    load(d) {
      d.all = Object.entries(d.men).map(([id, m]) => ({id, name: m[0], team: m[1], rows: m[2], key: plain(m[0]), weight: Math.max(...m[2].map((r) => (r[NEXT] || 0) + r[INTS]))}));
      d.all.push(...d.unknown.map(([id, name, team, ints, by]) => ({id, name, team, ints, by, rows: [], key: plain(name), weight: ints})));
      d.byId = new Map(d.all.map((m) => [m.id, m]));
      return d;
    },
    today(d, group, age) {
      const row = (m, r) => ({m, p: r[P], lo: r[LO], hi: r[HI], age: r[AGE], ints: r[INTS], star: r[STAR]});
      const out = group === 'blank' ? d.all.filter((m) => m.by).map((m) => { const [p, lo, hi] = m.by[d.ages.indexOf(age)]; return {m, p, lo, hi, ints: m.ints, star: 0}; })
        : d.today.map((id) => d.byId.get(id)).map((m) => row(m, m.rows[m.rows.length - 1])).filter((r) => (r.age < YOUNG) === (group === 'young'));
      return out.sort((a, b) => b.p - a.p || b.ints - a.ints);
    },
    past(d, y) { return d.all.flatMap((m) => m.rows.filter((r) => r[Y] === y && r[AGE] < YOUNG).map((r) => ({m, r}))).sort((a, b) => b.r[P] - a.r[P]); },
    // the worst on each side, a man once
    misses(d, high) {
      const seen = new Set();
      return d.all.flatMap((m) => m.rows.filter((r) => r[Y] >= 2013 && r[Y] <= d.marked && r[AGE] < YOUNG && (r[NEXT] < LAST) === high).map((r) => ({m, r})))
        .sort((a, b) => (high ? b.r[P] - a.r[P] : a.r[P] - b.r[P])).filter((x) => !seen.has(x.m.id) && seen.add(x.m.id)).slice(0, 8);
    },
    age: (v) => Math.floor(v),
    then(d, r) {
      const n = `${r[NEXT]} international${r[NEXT] === 1 ? '' : 's'}`;
      if (r[Y] > d.marked) return `He has played ${n} since.`;
      return `He played ${n} in the next five years${r[WAS] === 1 ? ' and became a star' : r[NEXT] >= LAST ? ', so he lasted' : ''}.`;
    },
    ended(d, r) {
      const n = `${r[NEXT]} international${r[NEXT] === 1 ? '' : 's'}`;
      if (r[Y] > d.marked) return `${n} so far`;
      return r[WAS] === 1 ? `<b>A star:</b> ${n}` : r[NEXT] >= LAST ? `<b>Lasted:</b> ${n}` : `${n} in five years`;
    },
  };
  if (typeof module !== 'undefined') { module.exports = Scout; return; }

  const $ = (id) => document.getElementById('sc-' + id), esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const S = {man: null, group: 'young', age: 23, year: 2015, all: false, pastAll: false}, SHOW = 12;
  let d, look = () => {};
  fetch(root.SCOUT_DATA).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((x) => { d = Scout.load(x); start(); }).catch((e) => {
    console.error(e);
    $('name').textContent = 'The figures could not be loaded';
    $('line').textContent = 'Reload the page to try again.';
  });

  const pct = (v) => (v < 1 ? 'under 1%' : `${v}%`);
  const bar = (p, lo, hi) => `<div class="sc-bar" role="img" aria-label="${pct(p)}, range ${lo} to ${hi}"><i style="left:${lo}%;width:${Math.max(1, hi - lo)}%"></i><b style="left:${p}%"></b></div>`;
  const line = (m, small, p, lo, hi, end) => `<li><span><button type="button" class="sc-link" data-m="${esc(m.id)}">${esc(m.name)}</button> <small>${small}</small></span>${bar(p, lo, hi)}<span class="sc-num">${pct(p)}</span><span class="sc-end">${end}</span></li>`;
  const caps = (n) => `${n} international${n === 1 ? '' : 's'}`;

  function start() {
    $('age').innerHTML = d.ages.map((a) => `<option value="${a}"${a === S.age ? ' selected' : ''}>${a}</option>`).join('');
    $('year').innerHTML = Array.from({length: Math.floor(d.now) - 1995 + 1}, (_, i) => Math.floor(d.now) - i).map((y) => `<option${y === S.year ? ' selected' : ''}>${y}</option>`).join('');
    wire(); finder();
    if (!fromLink()) choose(d.all.find((m) => m.name === 'KL Rahul') || d.all[0]);
    today(); past(); misses(); proof(); look();
  }
  function fromLink() { const m = d.byId.get(decodeURIComponent(location.hash.slice(1))); if (m) choose(m); return !!m; }
  function wire() {
    $('group').addEventListener('click', (e) => { const b = e.target.closest('[data-g]'); if (!b) return; S.group = b.dataset.g; S.all = false; $('group').querySelectorAll('[data-g]').forEach((x) => x.setAttribute('aria-pressed', x === b)); today(); });
    $('age').addEventListener('change', (e) => { S.age = +e.target.value; today(); if (S.man.by) man(); });
    $('year').addEventListener('change', (e) => { S.year = +e.target.value; S.pastAll = false; past(); });
    $('more').addEventListener('click', () => { S.all = true; today(); });
    $('past-more').addEventListener('click', () => { S.pastAll = true; past(); });
    for (const k of ['today', 'past', 'high', 'low']) $(k).addEventListener('click', (e) => { const b = e.target.closest('[data-m]'); if (b) { choose(d.byId.get(b.dataset.m), true); $('man').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'}); } });
    window.addEventListener('hashchange', fromLink);
  }
  function choose(m, keep) { S.man = m; $('man').dataset.man = m.id; if (keep) history.replaceState(null, '', `#${m.id}`); man(); $('live').textContent = m.name; }
  function man() {
    const m = S.man;
    $('name').textContent = m.name;
    if (m.by) {
      const [p, lo, hi] = m.by[d.ages.indexOf(S.age)];
      $('line').textContent = `${m.team}. ${caps(m.ints)}. His age isn’t on file. If he’s ${S.age}, his chance of lasting is ${pct(p)} (${lo} to ${hi}).`;
      $('chart').innerHTML = chart(d.ages.map((a, i) => [a, m.by[i]]), S.age, 'His age now');
      $('under').textContent = 'His chance at each age he might be. Lasting means 30 more internationals in five years.';
      return;
    }
    const r = m.rows[m.rows.length - 1], first = m.rows[0], now = r[Y] === d.now;
    $('line').innerHTML = now ? `${esc(m.team)}, ${Scout.age(r[AGE])}. ${caps(r[INTS])}. Chance of lasting: <b>${pct(r[P])}</b> (${r[LO]} to ${r[HI]}).${r[STAR] ? ` Of becoming a star: ${pct(r[STAR][0])} (${r[STAR][1]} to ${r[STAR][2]}).` : ''}`
      : `${esc(m.team)}. In January ${first[Y]} he was ${Scout.age(first[AGE])} with ${caps(first[INTS])}, and the forecast gave him <b>${pct(first[P])}</b>. ${Scout.then(d, first)}`;
    $('chart').innerHTML = chart(m.rows.map((q) => [q[Y] === d.now ? 'Now' : q[Y], [q[P], q[LO], q[HI]]]), null, 'Chance of lasting each January');
    $('under').textContent = `He’s followed for the three years after his first Test or ODI.${first[Y] < 2013 ? ' Years before 2013 helped build the forecast.' : ''}`;
  }
  function chart(pts, mark, title) {
    const W = innerWidth < 760 ? 330 : 600, H = 190, x = (i) => (pts.length < 2 ? W / 2 : 60 + (W - 110) * i / (pts.length - 1)), y = (v) => 160 - 1.3 * v, few = pts.length < 8;
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${title}: ${pts.map(([k, v]) => `${k} ${v[0]}%`).join(', ')}">${[0, 50, 100].map((v) => `<path d="M44 ${y(v)}H${W - 10}" stroke="var(--color-border-line)"/><text x="38" y="${y(v) + 4}" text-anchor="end">${v}%</text>`).join('')}` +
      (pts.length > 1 ? `<path d="M${pts.map((p, i) => `${x(i).toFixed(1)} ${y(p[1][0]).toFixed(1)}`).join('L')}" fill="none" stroke="var(--c1)" stroke-width="2.5"/>` : '') +
      pts.map(([k, v], i) => `<path d="M${x(i).toFixed(1)} ${y(v[1]).toFixed(1)}V${y(v[2]).toFixed(1)}" stroke="var(--c1)" stroke-width="5" stroke-linecap="round" opacity=".3"/><circle cx="${x(i).toFixed(1)}" cy="${y(v[0]).toFixed(1)}" r="${k === mark || few ? 6 : 3.5}" fill="var(--c1)"/>${few || k === mark ? `<text class="is-big" x="${(x(i) + 11).toFixed(1)}" y="${(y(v[0]) + (pts[i + 1] && pts[i + 1][1][0] > v[0] + 3 && v[0] > 12 ? 19 : -8)).toFixed(1)}">${v[0]}%</text>` : ''}${few || i % (W < 400 ? 8 : 4) === 0 ? `<text x="${x(i).toFixed(1)}" y="182" text-anchor="middle">${k}</text>` : ''}`).join('') + '</svg>';
  }
  function today() {
    const rows = Scout.today(d, S.group, S.age), blank = S.group === 'blank';
    $('age-box').hidden = !blank;
    $('today-note').textContent = blank ? `${rows.length} men whose birth dates aren’t in our files. Pick an age: his chance falls as he gets older.` : S.group === 'young' ? `Chance of 30 more internationals in five years. Only ${rows.length} men capped in Tests or ODIs in the last three years are known to be under 24. More are under “Age not on file”.` : 'Late starters. Chance of 30 more internationals in five years, and of becoming a star.';
    $('today').innerHTML = rows.slice(0, S.all ? 999 : SHOW).map((r) => line(r.m, `${esc(r.m.team)}${r.age ? `, ${Scout.age(r.age)}` : ''}`, r.p, r.lo, r.hi, r.star ? `star: ${pct(r.star[0])} (${r.star[1]} to ${r.star[2]})` : caps(r.ints))).join('');
    $('more').hidden = S.all || rows.length <= SHOW;
    $('more').textContent = `Show all ${rows.length}`;
  }
  function past() {
    const rows = Scout.past(d, S.year), over = S.year <= d.marked, made = rows.filter((x) => x.r[NEXT] >= LAST).length;
    $('past-note').textContent = `${rows.length} men under 24. ${over ? `The chances add up to ${Math.round(rows.reduce((t, x) => t + x.r[P], 0) / 100)} who’d last, and ${made} did.` : 'Their five years aren’t over yet.'}${S.year < 2013 ? ' This year helped build the forecast, so it isn’t a fair test.' : ''}`;
    $('past').innerHTML = rows.slice(0, S.pastAll ? 999 : SHOW).map(({m, r}) => line(m, `${esc(m.team)}, ${Scout.age(r[AGE])}`, r[P], r[LO], r[HI], Scout.ended(d, r))).join('');
    $('past-more').hidden = S.pastAll || rows.length <= SHOW;
    $('past-more').textContent = `Show all ${rows.length}`;
  }
  function misses() {
    for (const k of ['high', 'low']) $(k).innerHTML = Scout.misses(d, k === 'high').map(({m, r}) => `<li><span><button type="button" class="sc-link" data-m="${esc(m.id)}">${esc(m.name)}</button> <small>${esc(m.team)}, January ${r[Y]}. ${Scout.ended(d, r)}</small></span><span class="sc-num">${pct(r[P])}</span></li>`).join('');
  }
  function proof() {
    const f = (v) => Math.round(100 * v), name = {young: 'Under 24', late: '24 and over'}, what = {est: 'who lasted', star: 'who became a star'};
    $('test').innerHTML = '<thead><tr><th scope="col">2013 to 2022</th><th scope="col" class="tc-num">Forecast</th><th scope="col" class="tc-num">Matches so far</th><th scope="col" class="tc-num">Record so far</th><th scope="col" class="tc-num">Youngest first</th></tr></thead><tbody>' +
      d.test.filter((t) => name[t.group] && what[t.target]).map((t) => `<tr><th scope="row">${name[t.group]}: ${what[t.target]} <small>${t.made} of ${t.men} men · ${t.passed ? 'Passed' : '<b>Failed</b>'}</small></th>${['model', 'matches so far', 'record so far', 'youngest'].map((k) => `<td class="tc-num">${f(t.auc[k])}</td>`).join('')}</tr>`).join('') + '</tbody>';
  }
  function finder() {
    const q = $('q'), box = $('hits'); let hits = [], at = 0;
    const close = () => { box.hidden = true; q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); };
    const show = () => {
      box.innerHTML = hits.length ? hits.map((m, n) => `<li role="option" id="sc-hit-${n}" data-i="${n}" aria-selected="${n === at}">${esc(m.name)}<small>${esc(m.team)}${m.rows.length ? `, capped by ${Math.floor(m.rows[0][Y])}` : ''}</small></li>`).join('') : '<li>Nobody here by that name. The page starts with men capped in 1992, in Tests or ODIs for a full member.</li>';
      box.hidden = false; q.setAttribute('aria-expanded', 'true');
      if (hits.length) q.setAttribute('aria-activedescendant', `sc-hit-${at}`);
    };
    const take = (n) => { if (!hits[n]) return; choose(hits[n], true); q.value = ''; hits = []; close(); };
    look = () => { hits = Scout.search(d, q.value); at = 0; if (q.value.trim()) show(); else close(); };
    q.addEventListener('input', () => look());
    q.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); take(at); } else if (e.key === 'Escape') close();
      else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && hits.length) { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length; show(); }
    });
    box.addEventListener('pointerdown', (e) => { const li = e.target.closest('[data-i]'); if (li) { e.preventDefault(); take(+li.dataset.i); } });
    q.addEventListener('blur', close);
  }
}(typeof window === 'undefined' ? this : window));
