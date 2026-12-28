// The World Cup 2027 page: tables, one tournament at a press, and swaps. The tournaments are played in worldcup-core.js.
(function () {
  'use strict';
  const WC = window.WC, URLS = window.WORLD_CUP_DATA, $ = (id) => document.getElementById('wc-' + id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const SHORT = {'United States of America': 'USA', 'United Arab Emirates': 'UAE'}, nm = (t) => esc(SHORT[t] || t), owns = (t) => nm(t) + (nm(t).endsWith('s') ? '’' : '’s');
  const pc = (v) => (v >= .995 ? (v === 1 ? '100%' : '99%') : v >= .095 ? `${Math.round(100 * v)}%` : v >= .001 ? `${(100 * v).toFixed(1)}%` : v > 0 ? '<0.1%' : '–');
  const list = (a) => (a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`);
  let D, past, check, moves = [], year = '2023', busy = false;

  const get = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); });
  Promise.all([get(URLS.cup), get(URLS.past), get(URLS.check)]).then((a) => { [D, past, check] = a; start(); }).catch((e) => { console.error(e); $('rows').innerHTML = '<tr><td>The figures could not be loaded. Reload the page to try again.</td></tr>'; });

  function start() {
    chances(); years(); proof();
    $('which').innerHTML = '<option value="now">2027</option>' + Object.keys(past).reverse().map((y) => `<option value="${y}">${y}, as it looked the day before</option>`).join('');
    $('play').addEventListener('click', () => one(Math.floor(Math.random() * 4294967296)));
    $('which').addEventListener('change', () => { $('play').textContent = $('which').value === 'now' ? 'Play the World Cup' : `Play ${$('which').value} again`; $('one').innerHTML = ''; });
    $('years').addEventListener('click', (e) => { const r = e.target.closest('[data-y]'); if (r) { year = r.dataset.y; years(); } });
    const f = $('swap').elements;
    f.side.innerHTML = ranked().filter((t) => D.odds[t][1] > .4).map((t) => `<option value="${esc(t)}">${nm(t)}</option>`).join('');
    f.side.value = ranked()[0];
    f.side.addEventListener('change', names);
    $('swap').addEventListener('submit', (e) => { e.preventDefault(); if (busy || !f.out.value || !f.in.value) return; moves.push({t: f.side.value, out: +f.out.value, in: +f.in.value}); names(); moved(); });
    $('undo').addEventListener('click', () => { if (busy) return; moves = []; names(); moved(); });
    names();
  }
  const ranked = () => Object.keys(D.odds).sort((a, b) => D.odds[b][5] - D.odds[a][5] || D.odds[b][3] - D.odds[a][3] || D.odds[b][1] - D.odds[a][1]);

  // ---------- the chances ----------
  function chances() {
    const all = ranked(), top = all.filter((t) => D.odds[t][5] >= .001), rest = all.filter((t) => !top.includes(t)), [a, b] = top;
    const max = Math.max(...top.map((t) => Math.max(D.odds[t][5], D.ranges[t][2][1])));
    const group = (t) => { const i = D.cup.groups.findIndex((g) => g.includes(t)); return i < 0 ? `Must qualify: ${pc(D.odds[t][1])}` : `Group ${'AB'[i]}`; };
    const ahead = (t) => { const s = D.cup.sides, best = all.reduce((x, y) => (s[y].s > s[x].s ? y : x)); return best !== t && s[t].home === true ? ` On form alone ${nm(best)} are the best side here. ${nm(t)} go in front because they play at home.` : ''; };
    $('lead').innerHTML = `${owns(a)} chance is ${pc(D.odds[a][5])}, and ${owns(b)} is ${pc(D.odds[b][5])}: even the favourites lose it about three times in four.${ahead(a)}`;
    $('rows').innerHTML = top.map((t) => { const o = D.odds[t], [lo, hi] = D.ranges[t][2], x = (v) => (100 * v / max).toFixed(1);
      return `<tr><td><b>${nm(t)}</b><small>${group(t)}</small></td><td class="tc-num wc-xs">${pc(o[2])}</td><td class="tc-num">${pc(o[3])}</td><td class="tc-num wc-xs">${pc(o[4])}</td><td class="wc-title"><div class="wc-bar"><b>${pc(o[5])}</b><div class="wc-track" title="${pc(lo)} to ${pc(hi)}"><i style="width:${x(o[5])}%"></i><u style="left:${x(lo)}%;width:${x(hi - lo)}%"></u></div></div><small>${lo ? pc(lo) : '0%'} to ${pc(hi)}</small></td></tr>`; }).join('');
    $('rest').innerHTML = `The others win it less than once in a thousand. Their chance of reaching the two groups: ${rest.filter((t) => D.odds[t][1] < 1).sort((x, y) => D.odds[y][1] - D.odds[x][1]).map((t) => `${nm(t)} ${pc(D.odds[t][1])}`).join(', ')}.`;
  }

  // ---------- one tournament ----------
  function how(g, r) {                                    // a margin put the way a scorecard would; who batted first is a coin
    const w = g.m > 0 ? g.a : g.b, l = g.m > 0 ? g.b : g.a, runs = Math.max(1, Math.round(Math.abs(g.m) * 260)), k = Math.min(10, Math.max(1, Math.round(runs / 15)));
    return {w, l, by: r() < .5 ? `by ${runs} run${runs > 1 ? 's' : ''}` : `by ${k} wicket${k > 1 ? 's' : ''}`};
  }
  function standing(title, rows, through) {
    return `<div><h4>${title}</h4><table><thead><tr><th scope="col">Side</th><th scope="col">Won</th><th scope="col">Points</th></tr></thead><tbody>${rows.map((q, i) => `<tr class="${through.includes(q.k) ? 'is-through' : ''}${through.length < rows.length && i === through.filter((k) => rows.some((z) => z.k === k)).length - 1 ? ' is-last' : ''}"><td>${nm(q.k)}</td><td>${q.w}</td><td>${q.p}</td></tr>`).join('')}</tbody></table></div>`;
  }
  function one(seed) {
    const which = $('which').value, now = which === 'now', cup = now ? changed() : past[which].cup, r = WC.rng(seed), o = WC.play(cup, r), before = now ? D.odds : null;
    const at = (s) => o.log.filter((g) => g.stage === s).map((g) => how(g, r)), semis = at('semi-final'), final = at('final')[0], quarters = at('quarter-final');
    const tie = (q, c) => `<div class="wc-tie${c || ''}"><b>${nm(q.w)}</b><span>${nm(q.l)}</span><small>${q.by}</small></div>`, next = Object.keys(o.reach).filter((k) => o.reach[k] >= (quarters.length || o.tables.super ? 3 : 4));
    const c = now ? before[o.winner][5] : past[which].odds.eve[o.winner][2], semi = Object.keys(o.reach).filter((k) => o.reach[k] >= 4);
    const say = `${nm(o.winner)} win the ${now ? 2027 : which} World Cup`;
    $('one').innerHTML = `<p class="wc-won">${say}<small>They beat ${nm(o.loser)} ${final.by} in the final. ${c >= .001 ? `It happens in about ${c > .3 ? `${Math.round(10 * c)} runs in 10` : `one run in ${Math.round(1 / c)}`}.` : 'It happens less than once in a thousand runs.'}${now ? '' : ` In real life it was ${nm(past[which].won)}.`}</small></p>
      <div class="wc-tree">${quarters.length ? `<div><h4>Quarter-finals</h4>${quarters.map((q) => tie(q)).join('')}</div>` : ''}<div><h4>Semi-finals</h4>${semis.map((q) => tie(q)).join('')}</div><div><h4>Final</h4>${tie(final, ' is-final')}</div></div>
      <div class="wc-tabs">${o.tables.super ? standing(now ? 'Super 7' : `Super ${o.tables.super.length === 6 ? 'Six' : 'Eight'}`, o.tables.super, semi) : ''}${o.tables.group.map((t, i) => standing(o.tables.group.length > 1 ? `Group ${'ABCD'[i]}` : 'The table', t, next)).join('')}${now ? standing('Windhoek, for the last place', o.tables['super series'], [o.tables['super series'][0].k]) : ''}</div>${now ? `<p class="tc-note">The Qualifier was won by ${nm(o.qualifier.four[0])}. Margins are rough, and who batted first is a coin toss.</p>` : ''}`;
    $('live').textContent = $('one').textContent ? say.replace(/&amp;/g, '&') + '.' : '';
  }

  // ---------- swaps ----------
  // Each man: [name, chance of a place, runs a match against an even share, ODIs, the same in log odds]. The first eleven are the likely side.
  function sideNow(t) { const e = D.men[t].slice(0, 11).map((_, i) => i); for (const m of moves) if (m.t === t) e[e.indexOf(m.out)] = m.in; return e; }
  function changed() {
    const sides = {...D.cup.sides};
    for (const m of moves) { const r = D.men[m.t]; sides[m.t] = {...sides[m.t], s: sides[m.t].s + r[Math.min(...first(m))][1] * (r[m.in][4] - r[m.out][4])}; }
    return {...D.cup, sides};
  }
  // The place a swap fills: the man of the likely eleven it goes back to, through any earlier swaps.
  function first(m) { let at = m.out; for (let i = moves.indexOf(m) - 1; i >= 0; i--) if (moves[i].t === m.t && moves[i].in === at) at = moves[i].out; return [at]; }
  function names() {
    const f = $('swap').elements, t = f.side.value, rows = D.men[t], e = sideNow(t), sign = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(1)}`;
    const opt = (i) => `<option value="${i}">${esc(rows[i][0])} (${sign(rows[i][2])}, ${rows[i][3]} ODI${rows[i][3] === 1 ? '' : 's'})</option>`;
    f.out.innerHTML = e.map(opt).join(''); f.in.innerHTML = rows.map((_, i) => i).filter((i) => !e.includes(i)).map(opt).join('');
  }
  function many(cup, n, done) {                           // in slices, so a phone doesn't freeze
    const r = WC.rng(27), c = {}; for (const k in cup.sides) c[k] = [0, 0, 0];
    let i = 0;
    (function slice() {
      for (const stop = Math.min(n, i + 400); i < stop; i++) { const q = WC.play(cup, r).reach; for (const k in q) for (let j = 4; j <= q[k]; j++) c[k][j - 4]++; }
      if (i < n) setTimeout(slice, 0); else { for (const k in c) c[k] = c[k].map((v) => v / n); done(c); }
    })();
  }
  let base = null;
  function moved() {
    $('undo').hidden = !moves.length;
    if (!moves.length) { $('moved').innerHTML = ''; return; }
    busy = true; $('do').disabled = true; $('moved').innerHTML = '<p class="tc-note">Playing 10,000 World Cups…</p>';
    const then = () => many(changed(), 10000, (now) => {
      busy = false; $('do').disabled = false;
      const hit = [...new Set(moves.map((m) => m.t))], show = [...new Set([...hit, ...ranked().slice(0, 6)])], d = (a, b) => { const v = 100 * (b - a); return Math.abs(v) < .05 ? 'no change' : `${v > 0 ? '+' : '−'}${Math.abs(v).toFixed(1)}`; };
      $('moved').innerHTML = `<ul class="wc-moves">${moves.map((m) => `<li>${nm(m.t)}: ${esc(D.men[m.t][m.in][0])} for ${esc(D.men[m.t][m.out][0])}</li>`).join('')}</ul>
        <div class="tc-wrap"><table class="tc-table"><thead><tr><th scope="col">Side</th><th scope="col" class="tc-num">Winners before</th><th scope="col" class="tc-num">After</th><th scope="col" class="tc-num">Change, in points</th></tr></thead><tbody>${show.map((t) => `<tr${hit.includes(t) ? ' class="is-on"' : ''}><td><b>${nm(t)}</b></td><td class="tc-num">${(100 * base[t][2]).toFixed(1)}%</td><td class="tc-num">${(100 * now[t][2]).toFixed(1)}%</td><td class="tc-num">${d(base[t][2], now[t][2])}</td></tr>`).join('')}</tbody></table></div>
        <p class="tc-note">Both columns come from the same 10,000 lucky and unlucky breaks, so they can differ a little from the table at the top. The change counts now when you play a World Cup above.</p>`;
      $('live').textContent = hit.map((t) => `${SHORT[t] || t}: ${(100 * base[t][2]).toFixed(1)}% before, ${(100 * now[t][2]).toFixed(1)}% after.`).join(' ');
    });
    if (base) then(); else many(D.cup, 10000, (b) => { base = b; then(); });
  }

  // ---------- past World Cups ----------
  function years() {
    const ys = Object.keys(past), first = (y) => Object.entries(past[y].odds.eve).sort((a, b) => b[1][2] - a[1][2]), right = ys.filter((y) => first(y)[0][0] === past[y].won);
    const mean = (k) => Math.exp(ys.reduce((s, y) => s + Math.log(past[y].odds[k][past[y].won][2]), 0) / ys.length), even = Math.exp(ys.reduce((s, y) => s - Math.log(Object.keys(past[y].odds.eve).length), 0) / ys.length);
    $('past-note').innerHTML = `Using only what was known then, the favourites won ${right.length} of ${ys.length}: ${list(right)}. The typical winner had been given ${pc(mean('eve'))}, against ${pc(even)} if every side were equal. The plain results rating gave the winners ${pc(mean('elo'))}, so nothing here says this page picks champions better than a simpler sum. Pick a year for the rest.`;
    $('years').innerHTML = ys.slice().reverse().map((y) => { const p = past[y], f = first(y)[0]; return `<tr data-y="${y}"${y === year ? ' class="is-on"' : ''}><td><button type="button" aria-pressed="${y === year}">${y}</button></td><td>${nm(f[0])}<small>${pc(f[1][2])}</small></td><td>${nm(p.won)}</td><td class="tc-num">${pc(p.odds.eve[p.won][2])}</td><td class="tc-num wc-xs">${pc(p.odds.nine[p.won][2])}</td></tr>`; }).join('');
    const p = past[year], o = first(year), max = o[0][1][2], got = (t) => (t === p.won ? 'won' : t === p.lost ? 'lost the final' : p.semis.includes(t) ? 'semi-final' : '');
    $('year-title').textContent = `${year}, the day before`;
    $('year').innerHTML = o.slice(0, 8).map(([t, v]) => `<div class="${t === p.won ? 'is-won' : ''}"><span>${nm(t)}</span><i style="width:${(100 * v[2] / max).toFixed(1)}%"></i><span>${pc(v[2])}</span></div>`).join('');
    const place = ['', 'the favourites', 'second favourites', 'third favourites', 'fourth favourites', 'fifth favourites', 'sixth favourites'][p.place] || `${p.place}th in the list`;
    $('year-note').innerHTML = `${nm(p.won)}, ${place}, beat ${nm(p.lost)} in the final. ${list(p.semis.map(nm))} went out in the semi-finals${o.slice(0, 3).some(([t]) => !got(t)) ? `, and ${list(o.slice(0, 3).filter(([t]) => !got(t)).map(([t]) => nm(t)))} didn’t get that far` : ''}.${p.seen ? ' This World Cup was among the matches used to build the forecast, so it’s a fair picture but not a test.' : ''}`;
  }

  // ---------- the test ----------
  function proof() {
    const a = check.ahead, right = (k) => `${(100 * a.right[k]).toFixed(1)}%`;
    $('proof').innerHTML = `It passed. ${a.n.toLocaleString('en')} ODIs from 2007 to 2026 were each forecast 6 to 12 months before, from what was known then. The side it favoured won ${right('all')} of the time, against ${right('elo')} for the plain results rating. That is a small gain. Counting how sure each forecast was, it beat that rating in ${a.vs_elo[3] > .999 ? 'more than 99.9%' : `${(100 * a.vs_elo[3]).toFixed(1)}%`} of the reshuffles of the seasons, and in both halves of the period. Knowing the players helped as well.`;
    $('honest').innerHTML = a.bins.map(([lo, hi, n, said, won]) => `<tr><td>${100 * lo}% to ${100 * hi}% of the time</td><td class="tc-num">${n}</td><td class="tc-num">${Math.round(100 * said)}%</td><td class="tc-num">${Math.round(100 * won)}%</td></tr>`).join('');
  }
})();
