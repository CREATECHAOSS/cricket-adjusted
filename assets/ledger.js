/* The Ledger page: what we forecast, what happened, and how the two compare. The marks are made by scripts/ledger.py; the only sums done here are the
   chances for two sides you pick, from the frozen strengths, exactly as ledger_model.py does them (test_ledger.py compares the two). */
(function (root) {
  'use strict';
  const GROUPS = {TEST: 'Tests', T20I: 'T20 internationals', LEAGUES: 'T20 leagues'};
  const COMPS = {IPL: 'IPL', BBL: 'Big Bash League', PSL: 'Pakistan Super League', CPL: 'Caribbean Premier League', SAT: 'SA20', ILT: 'ILT20', MLC: 'Major League Cricket', NTB: 'T20 Blast', BPL: 'Bangladesh Premier League', LPL: 'Lanka Premier League', SMA: 'Syed Mushtaq Ali Trophy'};
  const NOW = {'Royal Challengers Bangalore': 'Royal Challengers Bengaluru'};        // the files keep a side's first name
  const expit = (x) => 1 / (1 + Math.exp(-x));
  /** Both chances for a against b, ours and the simple guess: [win, draw, lose] each. at: {land, ground}. */
  function chances(name, G, a, b, at) {
    const x = G.sides[a], y = G.sides[b], land = at.land || '', league = name === 'LEAGUES', test = name === 'TEST';
    const home = league ? (x.at[at.ground] || 0) - (y.at[at.ground] || 0) : (land === a) - (land === b), elo = x.r - y.r + G.elo_home * home;
    const edge = (G.home[league ? a.split('|')[0] : name] || 0) + (G.land[land] || 0);
    const odds = (c, d) => {
      if (!test) { const p = expit(c[0] * d); return [p, 0, 1 - p]; }
      const e = Math.exp(Math.min(3, Math.max(-3, c[1] + G.draw * c[2] + (G.draw_land[land] || 0) * c[3]))), p = expit(c[0] * d - e), q = expit(-c[0] * d - e);
      return [p, Math.max(1 - p - q, 1e-9), q];
    };
    return test ? [odds(G.scale, elo), odds(G.guess, home)] : [odds(G.scale, x.s - y.s + home * edge), odds(G.guess, elo)];
  }
  /** Percentages that add up to 100. */
  function percents(p) {
    const f = p.map((v) => Math.floor(100 * v)), order = p.map((v, i) => [100 * v - f[i], i]).sort((x, y) => y[0] - x[0]);
    for (let k = 100 - f.reduce((x, y) => x + y, 0), i = 0; k > 0; k--, i++) f[order[i][1]]++;
    return f;
  }
  const pct = (v) => { const n = 100 * v; return n < 1 ? 'under 1%' : n > 99 ? 'over 99%' : `${Math.round(n)}%`; };
  const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const find = (rows, q) => { const w = plain(q).split(/\s+/).filter(Boolean); return rows.filter((r) => w.every((k) => plain(r.find).includes(k))); };
  /** The quarter to show: the one today is in, or else the next to start, or the last. */
  const current = (entries, today) => { const m = entries.filter((e) => e.kind === 'matches').sort((x, y) => (x.first < y.first ? -1 : 1)); return m.find((e) => e.last >= today) || m[m.length - 1]; };
  const name = (s) => { const t = s.slice(s.indexOf('|') + 1); return NOW[t] || t; };
  if (typeof module !== 'undefined') { module.exports = {chances, percents, pct, find, current, name, COMPS, GROUPS}; return; }

  const $ = (id) => document.getElementById(id), F = root.LEDGER, num = (x) => Math.round(x).toLocaleString('en-GB');
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const day = (s) => new Date(`${s}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
  const get = (f) => fetch(f).then((r) => { if (!r.ok) throw new Error(f); return r.json(); });
  const full = (id, n) => F.names[id] || n, many = (n, one, more) => `${num(n)} ${n === 1 ? one : more}`;
  const span = (q) => `${{1: 'January to March', 2: 'April to June', 3: 'July to September', 4: 'October to December'}[q[5]]} ${q.slice(0, 4)}`;
  const press = (box, items, on, then) => {
    box.innerHTML = items.map(([k, t]) => `<button type="button" data-k="${k}" aria-pressed="${k === on}">${esc(t)}</button>`).join('');
    box.onclick = (e) => { const b = e.target.closest('button'); if (!b) return; box.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x === b)); then(b.dataset.k); };
  };
  const options = (el, rows, on) => { el.innerHTML = rows.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join(''); if (rows.some((r) => r[0] === on)) el.value = on; };

  function score(D) {
    const E = D.entries, held = E.reduce((n, e) => n + (e.held || 0), 0), ranges = E.reduce((n, e) => n + (e.ranges || 0), 0);
    $('lg-nums').innerHTML = [[num(D.settled), D.settled ? 'forecasts marked' : 'forecasts marked. The first will be the matches of January 2027, as they’re played'],
      [D.settled ? pct(D.closer / D.settled) : '–', D.settled ? 'of the time we were closer than the simple guess' : 'how often we beat the simple guess. Even is 50%'],
      [ranges ? pct(held / ranges) : '–', ranges ? 'of our ranges held. It should be 80%' : 'how often our ranges held. It should be 80%']].map(([n, t]) => `<div><dt>${t}</dt><dd>${n}</dd></div>`).join('');
    const rows = E.filter((e) => e.settled);
    $('lg-table').hidden = !rows.length;
    if (!rows.length) return;
    const pace = {six_pp: ['sixes', 2], six_mid: ['sixes', 2], six_death: ['sixes', 2], rr_mid: ['runs an over', 2]};
    const of = {runs: 'runs', wkts: 'wickets', test: 'Test runs', odi: 'ODI runs', t20i: 'T20I runs'};
    const line = (e) => [e.chance && `<td>What happened had a typical chance of ${pct(e.chance[0])}</td><td>${pct(e.chance[1])}</td>`,
      ...Object.entries(e.miss || {}).map(([k, v]) => pace[k] ? `<td>Out by ${v[0].toFixed(2)} ${pace[k][0]}</td><td>${v[1].toFixed(2)}</td>` : `<td>Out by ${v[0].toFixed(k === 'wkts' ? 1 : 0)} ${of[k]} a man</td><td>${v[1].toFixed(k === 'wkts' ? 1 : 0)}</td>`)].filter(Boolean)
      .map((t, i) => `<tr><th scope="row">${i ? '' : `${esc(e.title)}${e.quarter ? ` <small>${span(e.quarter)}</small>` : ''}`}</th><td class="is-n">${i ? '' : num(e.settled)}</td>${t}</tr>`).join('');
    $('lg-table').innerHTML = `<table><thead><tr><th scope="col">Forecast</th><th scope="col" class="is-n">Marked</th><th scope="col">Ours</th><th scope="col">Simple guess</th></tr></thead><tbody>${rows.map(line).join('')}</tbody></table><p class="tc-note" style="margin-top:10px">A higher chance for what happened is better, and so is being out by less.</p>`;
  }

  function misses(D) {
    const kinds = [['yes', 'Results', D.misses], ['range', 'Ranges', D.ranges]].filter((k) => k[2].length), title = Object.fromEntries(D.entries.map((e) => [e.id, e.title]));
    $('lg-miss').hidden = !kinds.length;
    if (!kinds.length) return;
    let kind = kinds[0][0], shown = 8;
    const draw = () => {
      const rows = kinds.find((k) => k[0] === kind)[2];
      $('lg-miss-list').innerHTML = rows.slice(0, shown).map((r) => (kind === 'yes'
        ? `<li><span>${esc(r.what)}: <b>${esc(r.result)}</b></span><small>${esc(title[r.id])}, ${day(r.when)}. The simple guess gave it ${pct(r.guess)}.</small><em>${pct(r.said)}<small>we gave it</small></em></li>`
        : `<li><span>${esc(r.what)}: we said ${num(r.low)} to ${num(r.high)}</span><small>${esc(title[r.id])}, to ${day(r.when)}</small><em>${num(r.real)}<small>${r.of === 'wkts' ? 'wickets' : r.of.startsWith('six') ? 'sixes' : r.of.startsWith('rr') ? 'an over' : 'runs'}</small></em></li>`)).join('');
      $('lg-miss-more').hidden = rows.length <= shown;
    };
    press($('lg-miss-kind'), kinds, kind, (k) => { kind = k; shown = 8; draw(); });
    $('lg-miss-kind').hidden = kinds.length < 2;
    $('lg-miss-more').onclick = () => { shown += 16; draw(); };
    draw();
  }

  function calibration(D) {
    const real = D.bins.reduce((n, b) => n + b[1], 0), own = real >= 200, bins = own ? D.bins.filter((b) => b[1] >= 5).map((b) => [b[2], b[3] / b[1], b[1]]) : F.practice;
    const X = (v) => 46 + 380 * v, Y = (v) => 392 - 380 * v, most = Math.max(...bins.map((b) => b[2]));
    const near = bins.reduce((x, y) => (Math.abs(y[0] - .75) < Math.abs(x[0] - .75) ? y : x));
    $('lg-chart').innerHTML = `<svg class="lg-svg" viewBox="0 0 452 440" role="img" aria-label="${esc(bins.map((b) => `said ${pct(b[0])}, happened ${pct(b[1])}`).join('; '))}">`
      + [0, .25, .5, .75, 1].map((v) => `<path d="M${X(0)} ${Y(v)}H${X(1)}M${X(v)} ${Y(0)}V${Y(1)}" stroke="var(--cds-chart-grid)"/><text x="${X(v)}" y="410" text-anchor="middle">${100 * v}%</text>${v ? `<text x="38" y="${Y(v) + 4}" text-anchor="end">${100 * v}%</text>` : ''}`).join('')
      + `<path d="M${X(0)} ${Y(0)}L${X(1)} ${Y(1)}" stroke="var(--cds-chart-reference)" stroke-width="1.5" stroke-dasharray="4 5"/>`
      + bins.map((b) => `<circle cx="${X(b[0]).toFixed(1)}" cy="${Y(b[1]).toFixed(1)}" r="${(4 + 6 * Math.sqrt(b[2] / most)).toFixed(1)}" fill="${own ? 'var(--accent)' : 'var(--color-panel)'}" stroke="var(--accent)" stroke-width="2.5"/>`).join('')
      + `<text x="${X(.5)}" y="434" text-anchor="middle">The chance we gave</text><text x="${X(0) + 8}" y="${Y(1) + 16}">How often it happened</text></svg>`;
    $('lg-cal-words').innerHTML = own ? `<p>Dots on the dashed line are honest forecasts. Where we said about ${pct(near[0])}, it happened ${pct(near[1])} of the time.</p><p class="tc-note">From ${num(real)} chances in matches and tournaments that have been marked. Bigger dots have more behind them, and the small ones move about by luck.</p>`
      : `<p><b>This is practice, not the ledger.</b> ${real ? `Only ${many(real, 'chance has', 'chances have')} been marked, too few to draw. ` : 'Nothing has been marked yet. '}Until 200 have, here is the same method played back over ${num(F.practiced)} matches from 2021 to 2026, each forecast from earlier matches only.</p><p>Dots on the dashed line are honest forecasts. Where it would have said about ${pct(near[0])}, it happened ${pct(near[1])} of the time.</p><p>The real test is what comes next. When we get enough of it, this chart will switch over by itself.</p>`;
  }

  function match(e, M) {
    const S = {g: 'T20I', comp: 'IPL', a: '', b: '', where: ''};
    $('lg-match-head').textContent = `Pick any two sides: ${span(e.quarter)}`;
    $('lg-match-say').textContent = `These chances were fixed on ${day(e.made)}, from matches up to ${day(e.upto)}. If the two sides meet from ${day(e.first)} to ${day(e.last)}, this is what gets marked.`;
    const sides = () => Object.keys(M.groups[S.g].sides).filter((k) => S.g !== 'LEAGUES' || k.startsWith(`${S.comp}|`)).sort((x, y) => name(x).localeCompare(name(y)));
    const places = () => {
      if (S.g !== 'LEAGUES') return [[S.a, `${S.a}’s home`], [S.b, `${S.b}’s home`], ['', 'Neither side’s home']];
      const top = (k) => Object.entries(M.groups.LEAGUES.sides[k].at).sort((x, y) => y[1] - x[1])[0][0], out = [[top(S.a), top(S.a)]];
      if (top(S.b) !== top(S.a)) out.push([top(S.b), top(S.b)]);
      return [...out, ['', 'Somewhere neither has played']];
    };
    const draw = (set) => {
      const list = sides(), G = M.groups[S.g];
      if (!list.includes(S.a)) S.a = [`India`, 'IPL|Mumbai Indians'].find((k) => list.includes(k)) || list[0];
      if (!list.includes(S.b) || S.b === S.a) S.b = ['Australia', 'IPL|Chennai Super Kings', 'England'].find((k) => list.includes(k) && k !== S.a) || list.find((k) => k !== S.a);
      if (set) { options($('lg-a'), list.map((k) => [k, name(k)]), S.a); options($('lg-b'), list.filter((k) => k !== S.a).map((k) => [k, name(k)]), S.b); }
      const w = places();
      if (set || !w.some((x) => x[0] === S.where)) { S.where = w[0][0]; options($('lg-where'), w, S.where); }
      $('lg-comp-label').hidden = S.g !== 'LEAGUES';
      const [us, them] = chances(S.g, G, S.a, S.b, {land: S.where, ground: S.where}), n = percents(us), g = percents(them), test = S.g === 'TEST';
      $('lg-odds').innerHTML = [[name(S.a), 0], ...(test ? [['Draw', 1]] : []), [name(S.b), 2]].map(([t, i]) => `<span><b>${n[i]}%</b>${esc(t)}<br><small class="tc-note">simple guess ${g[i]}%</small></span>`).join('');
      $('lg-bar').innerHTML = [['', 0], ['is-draw', 1], ['is-b', 2]].filter((x) => n[x[1]]).map(([c, i]) => `<i class="${c}" style="flex:${n[i]}"></i>`).join('');
      $('lg-group-note').textContent = {TEST: 'On trial. The simple guess knows only who is at home.', T20I: 'On trial. When a full member (one of the twelve countries that play Tests) meets a smaller nation, expect these to be too timid. The simple guess goes by past results alone.', LEAGUES: 'T20 leagues are hard to call: this method was right 57 times in 100. The simple guess goes by past results alone.'}[S.g];
    };
    press($('lg-group'), Object.entries(GROUPS), S.g, (k) => { S.g = k; draw(true); });
    const comps = [...new Set(Object.keys(M.groups.LEAGUES.sides).map((k) => k.split('|')[0]))].sort((x, y) => COMPS[x].localeCompare(COMPS[y]));
    options($('lg-comp'), comps.map((c) => [c, COMPS[c]]), S.comp);
    [['lg-comp', 'comp', true], ['lg-a', 'a', true], ['lg-b', 'b', true], ['lg-where', 'where', false]].forEach(([id, k, set]) => { $(id).onchange = (x) => { S[k] = x.target.value; draw(set); }; });
    draw(true);
    $('lg-match').hidden = false;
  }

  function men(e, M) {
    const S = {what: 'runs', shown: 12}, rows = Object.fromEntries(Object.entries(M.men).map(([k, v]) => [k, v.map((r) => ({r, find: `${r[1]} ${full(r[0], r[1])}`}))]));
    $('lg-men-head').textContent = `Runs and wickets: ${span(e.quarter)}`;
    const draw = () => {
      const all = find(rows[S.what], $('lg-q').value), low = (r) => (r[2] === r[4] ? num(r[2]) : `${num(r[2])} to ${num(r[4])}`);
      $('lg-men-rows').innerHTML = all.slice(0, S.shown).map(({r}) => `<tr><th scope="row">${esc(full(r[0], r[1]))}</th><td class="is-n">${low(r)}</td><td class="is-n">${num(r[3])}</td><td class="is-n">${num(r[5])}</td></tr>`).join('');
      $('lg-men-count').textContent = all.length ? `${many(all.length, 'man', 'men')}, in Tests, ODIs, T20 internationals between full members and 11 T20 leagues together. The simple guess is a quarter of what he made in the last year.` : 'Nobody by that name. A man needs 8 matches in the last year, and at least 100 runs or 8 wickets.';
      $('lg-men-more').hidden = all.length <= S.shown;
    };
    press($('lg-what'), [['runs', 'Runs'], ['wkts', 'Wickets']], 'runs', (k) => { S.what = k; S.shown = 12; draw(); });
    $('lg-q').oninput = () => { S.shown = 12; draw(); };
    $('lg-men-more').onclick = () => { S.shown += 40; draw(); };
    draw();
    $('lg-men').hidden = false;
  }

  function all(D) {
    const when = (e) => (e.waiting && !e.settled ? 'Its day has come: waiting to be run' : e.settles ? `Settles ${e.settles}` : e.kind === 'matches' ? `Settles match by match, ${day(e.first)} to ${day(e.last)}` : `Settles two weeks after ${day(e.last)}`);
    const proof = (e) => (e.commit ? `https://github.com/${F.repo}/commit/${e.commit}` : `https://github.com/${F.repo}/commits/main/data/ledger/frozen/${e.id}.json`);
    const left = (e) => (e.unknown || e.void ? `<li><b>Left out so far:</b> ${[e.void && `${num(e.void)} tied or without a result`, e.unknown && `${num(e.unknown)} with a side or a man we can’t match to the forecast`].filter(Boolean).join(', ')}.</li>` : '');
    $('lg-all').innerHTML = [...D.entries].reverse().map((e) => `<article class="lg-one" id="${esc(e.id)}"><div><h3>${e.page ? `<a href="../${e.page}">${esc(e.title)}</a>` : esc(e.title)}${e.quarter ? `, ${span(e.quarter)}` : ''}</h3><p>${esc(e.says)}</p>
      <details><summary>How it’s marked</summary><ul class="lg-facts"><li><b>The rule:</b> ${esc(e.rule)}</li><li><b>The simple guess:</b> ${esc(e.guess)}</li>${e.note ? `<li><b>Good to know:</b> ${esc(e.note)}</li>` : ''}${left(e)}<li>Matches up to ${day(e.upto)} were used. <a href="${proof(e)}">Proof of the date</a>, and <a href="https://github.com/${F.repo}/blob/main/data/ledger/frozen/${e.id}.json">the frozen file</a>.</li></ul></details></div>
      <div class="lg-when"><b>${e.settled ? `${num(e.settled)} marked` : 'Not settled yet'}</b>Made ${day(e.made)}<br>${when(e)}</div></article>`).join('');
  }

  get(F.ledger).then((D) => {
    score(D); misses(D); calibration(D); all(D);
    ['lg-score', 'lg-cal', 'lg-every'].forEach((k) => { $(k).hidden = false; });
    const e = current(D.entries, new Date().toISOString().slice(0, 10)), m = D.entries.find((x) => x.id === `${e.quarter}-men`);
    return Promise.all([get(`${F.frozen}${e.id}.json`).then((M) => match(e, M)), m && get(`${F.frozen}${m.id}.json`).then((M) => men(m, M))]);
  }).then(() => {
    $('lg-wait').hidden = true;
    if (root.location.hash) { const x = $(root.location.hash.slice(1)); if (x) x.scrollIntoView(); }
  }).catch(() => { $('lg-wait').textContent = 'The forecasts didn’t load. Please try again.'; });
}(typeof window !== 'undefined' ? window : globalThis));
