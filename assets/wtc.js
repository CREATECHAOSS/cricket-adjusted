/* The Road to the Final page: draws data/wtc/live.json (scripts/wtc.py), and plays the championship out again when the reader sets results,
   with the same code that made the published chances (assets/wtc-core.js). */
(function (root) {
  'use strict';
  const RESULT = [1, .5, 0], PLAYS = 30000;
  const pct = (v) => (v < .0005 ? 'none' : v < .01 ? 'under 1%' : v > .995 ? (v >= 1 ? 'certain' : 'over 99%') : `${Math.round(100 * v)}%`);
  /** A change in chance, in points of a percent: words for it and which way it went. */
  const change = (a, b) => { const d = Math.round(100 * b) - Math.round(100 * a); return d ? [`${d > 0 ? '+' : '−'}${Math.abs(d)}`, d > 0 ? 'wt-up' : 'wt-down'] : ['–', '']; };
  const nth = (n) => `${n}${{ 1: 'st', 2: 'nd', 3: 'rd' }[n] || 'th'}`;

  /** The series still to be finished, each with how much one Test in it moves the chances (averaged over its Tests), biggest first. */
  function series(D, W) {
    const S = {};
    for (const t of D.tests) {
      const x = D.C.tests[t.k], key = `${x.h}|${x.a}`, s = S[key] = S[key] || { h: x.h, a: x.a, tests: [], matters: 0, go: [0, 1, 2].map(() => D.C.sides.map(() => 0)), p: [0, 0, 0] };
      s.tests.push(t); s.matters += W.matters(D.say.final, t);
      t.p.forEach((p, g) => { s.p[g] += p; if (t.go[g]) t.go[g].forEach((v, i) => { s.go[g][i] += v; }); });
    }
    for (const s of Object.values(S)) { const n = s.tests.length; s.matters /= n; s.p = s.p.map((v) => v / n); s.go = s.go.map((g) => g.map((v) => v / n)); }
    return Object.values(S).sort((x, y) => y.matters - x.matters);
  }
  /** The two sides a series moves the most: [side, chance if the home side wins one, if it is drawn, if the visitors do]. */
  const moved = (s) => s.go[0].map((v, i) => [i, s.go[0][i], s.go[1][i], s.go[2][i]]).sort((x, y) => Math.abs(y[1] - y[3]) - Math.abs(x[1] - x[3])).slice(0, 2).filter((m) => Math.abs(m[1] - m[3]) >= .02);
  if (typeof module !== 'undefined') { module.exports = { pct, change, nth, series, moved }; return; }

  const $ = (id) => document.getElementById(id), W = root.WTC, SHORT = { 'South Africa': 'S Africa', 'New Zealand': 'N Zealand' };
  const day = (s, o) => new Date(`${s}T12:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', ...(o || { day: 'numeric', month: 'long' }) });
  const INK = { 'South Africa': 'var(--series-1)', 'New Zealand': 'var(--series-2)', Australia: 'var(--series-3)', India: 'var(--series-4)' };

  function race(D) {
    const N = D.C.sides, last = D.tests.length === 0;
    $('wt-rows').innerHTML = D.table.map((t, k) => `<tr${k === 1 ? ' class="is-cut"' : ''}><th scope="row">${t.side}</th><td class="is-n wt-hide">${t.won}, ${t.drawn}, ${t.lost}${t.docked ? `<small>docked ${t.docked}</small>` : ''}</td>`
      + `<td class="is-n">${t.pct.toFixed(1)}%</td><td class="is-n">${[...new Set(D.range[t.i].map(Math.round))].join(' to ')}%</td><td class="wt-gap"><span class="wt-bar">${pct(D.say.final[t.i])}${D.say.final[t.i] >= .0005 ? `<i style="width:${(100 * D.say.final[t.i]).toFixed(1)}%"></i>` : ''}</span></td><td class="is-n">${pct(D.say.title[t.i])}</td></tr>`).join('');
    $('wt-pairs').textContent = last ? '' : `The likeliest finals: ${D.pairs.filter((p) => p[2] >= .02).slice(0, 4).map(([a, b, p]) => `${N[a]} and ${N[b]}, ${pct(p)}`).join('; ')}.`;
  }

  function key(D) {
    const N = D.C.sides, S = series(D, W), top = S[0].matters;
    $('wt-key-list').innerHTML = S.map((s) => {
      const n = s.tests.length, m = moved(s);
      return `<li><div><b>${N[s.h]} v ${N[s.a]}</b><small>${n === 1 ? 'One Test left' : `${n} Tests left. This is for one of them`}</small><i style="width:${Math.max(2, 100 * s.matters / top).toFixed(1)}%"></i></div><div>`
        + (m.length ? m.map(([i, w, d, l]) => `<p><b>${N[i]}</b> ${pct(w)} if ${N[s.h]} win, ${pct(d)} if it’s drawn, ${pct(l)} if ${N[s.a]} win</p>`).join('') : '<p>Hardly matters to who reaches the final.</p>') + '</div></li>';
    }).join('');
  }

  function what(D) {
    const N = D.C.sides, set = {}, res = () => D.C.tests.map((t, k) => (set[k] !== undefined ? set[k] : t.res)), groups = [];
    for (const t of D.tests) { const x = D.C.tests[t.k], g = groups.find((v) => v.h === x.h && v.a === x.a); if (g) g.t.push(t); else groups.push({ h: x.h, a: x.a, t: [t] }); }
    $('wt-tests').innerHTML = groups.map((g) => `<div class="wt-series"><h3>${N[g.h]} v ${N[g.a]}</h3>${g.t.map((t) => {
      const m = D.more[t.k], names = [`${N[g.h]} win`, 'Draw', `${N[g.a]} win`];
      return `<div class="wt-test"><span>${nth(m.n)} Test<small>${m.month ? `${day(m.date, { month: 'long', year: 'numeric' })}, day not set` : `${day(m.date)}${m.venue ? `, ${m.venue.split(', ').pop()}` : ''}`}</small></span>`
        + `<span class="wt-pick" role="group" aria-label="${N[g.h]} v ${N[g.a]}, ${nth(m.n)} Test">${names.map((w, i) => `<button type="button" data-k="${t.k}" data-r="${RESULT[i]}" aria-pressed="false" aria-label="${w}">${i === 1 ? w : SHORT[N[i ? g.a : g.h]] || N[i ? g.a : g.h]}<small>${pct(t.p[i])}</small></button>`).join('')}</span></div>`;
    }).join('')}</div>`).join('');
    const draw = () => {
      const any = Object.keys(set).length, G = any ? W.play(D.C, PLAYS, 2027, set) : D.say, T = W.table(D.C, res());
      $('wt-now').innerHTML = T.filter((t) => D.say.final[t.i] >= .0005 || G.final[t.i] >= .0005).map((t) => { const [w, c] = change(D.say.final[t.i], G.final[t.i]); return `<tr><th scope="row">${t.side}</th><td class="is-n">${t.pct.toFixed(1)}%</td><td class="is-n"><b>${pct(G.final[t.i])}</b></td><td class="is-n ${c}">${w}</td></tr>`; }).join('');
      $('wt-reset').disabled = !any;
    };
    const press = () => $('wt-tests').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(set[b.dataset.k] === +b.dataset.r)));
    $('wt-tests').onclick = (e) => { const b = e.target.closest('button'); if (!b) return; if (set[b.dataset.k] === +b.dataset.r) delete set[b.dataset.k]; else set[b.dataset.k] = +b.dataset.r; press(); requestAnimationFrame(() => setTimeout(draw)); };
    $('wt-reset').onclick = () => { Object.keys(set).forEach((k) => delete set[k]); press(); draw(); };
    draw();
  }

  function story(D) {
    const N = D.C.sides, S = D.story, n = S.length, wide = root.innerWidth > 640, w = wide ? 900 : 380, h = wide ? 400 : 330, R = wide ? 116 : 78, L = 50;
    const X = (k) => L + (w - L - R) * k / Math.max(1, n - 1), Y = (v) => h - 34 - (h - 52) * v, now = S[n - 1][1];
    const on = N.map((s, i) => i).filter((i) => INK[N[i]]).sort((a, b) => now[b] - now[a]), rest = N.map((s, i) => i).filter((i) => !INK[N[i]] && S.some((m) => m[1][i] >= .05));
    const line = (i) => `M${S.map((m, k) => `${X(k).toFixed(1)} ${Y(m[1][i]).toFixed(1)}`).join('L')}`, ys = [];
    on.forEach((i) => { let y = Y(now[i]) + 5; while (ys.some((q) => Math.abs(q - y) < 17)) y += 2; ys.push(y); });
    const step = wide ? 3 : 6;
    $('wt-chart').innerHTML = `<svg class="wt-svg" viewBox="0 0 ${w} ${h}" role="img" aria-label="Chance of the final by month. Now: ${on.map((i) => `${N[i]} ${pct(now[i])}`).join(', ')}">`
      + [0, .5, 1].map((v) => `<path d="M${L} ${Y(v)}H${w - R}" stroke="var(--cds-chart-grid)"/><text x="${L - 7}" y="${Y(v) + 4}" text-anchor="end">${100 * v}%</text>`).join('')
      + S.map((m, k) => (k % step === 0 && k < n - 1 ? `<text x="${X(k)}" y="${h - 10}" text-anchor="${k ? 'middle' : 'start'}">${day(m[0], { month: 'short', year: '2-digit' })}</text>` : '')).join('')
      + rest.map((i) => `<path d="${line(i)}" fill="none" stroke="var(--cds-chart-muted)" stroke-width="1.5"/>`).join('')
      + on.slice().reverse().map((i) => `<path d="${line(i)}" fill="none" stroke="${INK[N[i]]}" stroke-width="2.5" stroke-linejoin="round"/>`).join('')
      + on.map((i, j) => `<circle cx="${X(n - 1)}" cy="${Y(now[i])}" r="4" fill="${INK[N[i]]}"/><text class="is-name" x="${X(n - 1) + 10}" y="${ys[j]}">${wide ? N[i] : SHORT[N[i]] || N[i]}</text>`).join('')
      + `<path id="wt-at" d="" stroke="var(--cds-chart-reference)" stroke-dasharray="3 4"/></svg>`;
    const svg = $('wt-chart').firstChild, read = (k) => {
      const m = S[k][1], o = N.map((s, i) => i).filter((i) => m[i] >= .02).sort((a, b) => m[b] - m[a]);
      $('wt-at').setAttribute('d', `M${X(k)} ${Y(0)}V${Y(1)}`);
      $('wt-read').textContent = `${day(S[k][0], { day: 'numeric', month: 'long', year: 'numeric' })}: ${o.map((i) => `${N[i]} ${pct(m[i])}`).join(', ')}.${rest.length ? ` The thin lines are ${rest.map((i) => N[i]).join(', ').replace(/, ([^,]*)$/, ' and $1')}.` : ''}`;
    };
    svg.onpointermove = svg.onpointerdown = (e) => { const b = svg.getBoundingClientRect(); read(Math.max(0, Math.min(n - 1, Math.round(((e.clientX - b.left) * w / b.width - L) / (w - L - R) * (n - 1))))); };
    read(n - 1);
  }

  fetch(root.WTC_DATA).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((D) => {
    race(D); $('wt-race').hidden = false;
    if (D.tests.length) { key(D); what(D); $('wt-key').hidden = $('wt-if').hidden = false; }
    story(D); $('wt-story').hidden = false;
    $('wt-wait').hidden = true;
    let was = root.innerWidth > 640;
    root.addEventListener('resize', () => { if (root.innerWidth > 640 !== was) { was = !was; story(D); } });
  }).catch(() => { $('wt-wait').textContent = 'The table didn’t load. Please try again.'; });
}(typeof window !== 'undefined' ? window : globalThis));
