// The Greatest Sides page: buttons, tables and charts. The sums are in sides-core.js.
(function () {
  'use strict';
  const C = window.SidesCore, URLS = window.SIDES_DATA, $ = (id) => document.getElementById('gs-' + id), MOST = 4, HUES = ['--c1', '--c2', '--c3', '--c4'];
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const pct = (p) => { const v = 100 * p; return v < 1 ? 'under 1%' : v > 99 ? 'over 99%' : `${Math.round(v)}%`; }, pc1 = (p) => `${(100 * p).toFixed(1)}%`;
  const num = (n) => n.toLocaleString('en');
  const MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  const date = (d) => `${+d.slice(8)} ${MONTHS[d.slice(5, 7) - 1]} ${d.slice(0, 4)}`, month = (d) => `${MONTHS[d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
  const span = (a, b) => (a.slice(0, 7) === b.slice(0, 7) ? month(a) : a.slice(0, 4) === b.slice(0, 4) ? `${MONTHS[a.slice(5, 7) - 1]}–${month(b)}` : `${month(a)} – ${month(b)}`);
  const lasted = (days) => { const m = Math.round(days / 30.44), y = Math.floor(m / 12), r = m % 12; return [y ? `${y} year${y > 1 ? 's' : ''}` : '', r ? `${r} month${r > 1 ? 's' : ''}` : ''].filter(Boolean).join(', '); };
  const S = {view: 'ODI', comp: 'IPL', men: [], on: null, list: 'peaks', ties: 'strong', a: '', b: '', k: 0, at: ''};
  const START = {ODI: ['West Indies', 'Australia', 'India'], IPL: ['Chennai Super Kings', 'Mumbai Indians', 'Royal Challengers Bangalore']};
  let odi, leagues, check, g;

  const get = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); });
  Promise.all([get(URLS.odi), get(URLS.leagues), get(URLS.check)]).then(([o, l, c]) => { odi = o; leagues = l; check = c; start(); }).catch((e) => {
    console.error(e);
    document.querySelectorAll('.gs-wait').forEach((n) => { n.textContent = 'The figures could not be loaded. Reload the page to try again.'; });
  });

  function start() {
    $('comp').innerHTML = Object.entries(C.LEAGUES).filter(([k]) => leagues.comps[k]).map(([k, v]) => `<option value="${k}">${v}</option>`).join('');
    const press = (box, key, then) => box.addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b || !(key in b.dataset)) return; box.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x === b)); then(b.dataset[key]); });
    press($('view'), 'v', (v) => { S.view = v; load(); });
    $('comp').addEventListener('change', (e) => { S.comp = e.target.value; load(); });
    press($('list'), 'l', (l) => { S.list = l; best(); });
    press($('ties'), 's', (s) => { S.ties = s; series(); });
    press($('where'), 'at', (at) => { S.at = at; meet(); });
    $('pick').addEventListener('click', (e) => {
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.on) S.on = b.dataset.on; else { S.men = S.men.filter((x) => x.t !== b.dataset.off); if (S.on === b.dataset.off) S.on = S.men.length ? S.men[0].t : null; }
      lines();
    });
    $('add').addEventListener('change', (e) => { add(e.target.value); });
    document.getElementById('gs').addEventListener('click', (e) => { const b = e.target.closest('[data-side]'); if (!b) return; add(b.dataset.side); document.getElementById('lines').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'}); });
    for (const k of ['a', 'b']) $(k).addEventListener('change', (e) => { S[k] = e.target.value; meet(); });
    $('when').addEventListener('input', (e) => { S.k = C.moments(g)[+e.target.value]; who(); });
    let wide = innerWidth, wait;
    window.addEventListener('resize', () => { if (innerWidth === wide) return; wide = innerWidth; clearTimeout(wait); wait = setTimeout(chart, 150); });
    home(); proof(); load();
  }

  function load() {
    const one = S.view === 'ODI';
    g = one ? odi : C.league(leagues, S.comp);
    $('which').hidden = one;
    document.querySelectorAll('.gs [data-only]').forEach((n) => { n.hidden = n.dataset.only !== S.view; });
    const known = C.sides(g), first = (START[one ? 'ODI' : S.comp] || C.peaks(g).map((p) => p.t)).filter((t, i, a) => known.includes(t) && a.indexOf(t) === i).slice(0, 3);
    S.men = first.map((t, i) => ({t, hue: HUES[i]})); S.on = first[0];
    if (S.list === 'reigns' && !one) { S.list = 'peaks'; $('list').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.l === 'peaks')); }
    const ms = C.moments(g);
    S.k = one ? (1986 - odi.from_) * 4 + 3 : ms.at(-1); S.a = S.b = ''; S.at = '';
    $('where').querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-pressed', !i));
    $('when').max = ms.length - 1; $('when').value = ms.indexOf(S.k);
    lines(); best(); who(); upsets(); series();
  }

  // ---- lines through history ----
  function add(t) {
    if (t && !S.men.some((x) => x.t === t)) {
      if (S.men.length === MOST) S.men.splice(S.men.findIndex((x) => x.t !== S.on), 1);
      S.men.push({t, hue: HUES.find((h) => !S.men.some((x) => x.hue === h))});
    }
    if (t) { S.on = t; $('live').textContent = `${t} added.`; }
    lines();
  }
  function lines() {
    $('pick').querySelectorAll('.gs-chip').forEach((n) => n.remove());
    $('pick').insertAdjacentHTML('afterbegin', S.men.map((x) => `<span class="gs-chip${x.t === S.on ? ' is-on' : ''}"><button type="button" data-on="${esc(x.t)}" aria-pressed="${x.t === S.on}"><i style="background:var(${x.hue})"></i>${esc(C.short(x.t))}</button><button type="button" data-off="${esc(x.t)}" aria-label="Remove ${esc(x.t)}">×</button></span>`).join(''));
    $('add').innerHTML = '<option value="">Add a side</option>' + C.sides(g).filter((t) => !S.men.some((x) => x.t === t)).map((t) => `<option>${esc(t)}</option>`).join('');
    $('lines-note').textContent = S.view === 'ODI' ? 'The chance of beating an average side from the world’s top eight of that day, on neutral ground.' : `The chance of beating an average side of that ${C.LEAGUES[S.comp]} season, on neutral ground.`;
    chart();
  }
  function chart() {
    const box = $('chart'), W = box.clientWidth, small = W < 560, H = small ? 300 : 400, one = S.view === 'ODI';
    const L = S.men.map((x) => ({...x, pts: C.line(g, x.t)})).filter((l) => l.pts.length);
    if (!L.length) { box.innerHTML = '<p class="gs-wait">Add a side to draw its line.</p>'; return; }
    const all = L.flatMap((l) => l.pts), on = L.find((l) => l.t === S.on) || L[0], M = {t: 14, r: small ? 12 : 150, b: 28, l: 40};
    let x0 = Math.min(...all.map((p) => p.x)), x1 = Math.max(...all.map((p) => p.x)); if (x0 === x1) { x0 -= .5; x1 += .5; }
    const seen = [...all.flatMap((p) => [p.p]), ...on.pts.flatMap((p) => [p.lo, p.hi]), .5], y0 = Math.max(0, Math.floor(10 * Math.min(...seen)) / 10), y1 = Math.min(1, Math.ceil(10 * Math.max(...seen)) / 10);
    const X = (v) => M.l + (v - x0) / (x1 - x0) * (W - M.l - M.r), Y = (v) => H - M.b - (v - y0) / (y1 - y0) * (H - M.t - M.b);
    const step = y1 - y0 > .55 ? .2 : .1, ys = []; for (let v = Math.ceil(y0 / step - 1e-9) * step; v <= y1 + 1e-9; v += step) ys.push(v);
    const xs = []; if (one) { const s = small ? 20 : 10; for (let v = Math.ceil(x0 / s) * s; v <= x1; v += s) xs.push([v, v]); } else { const s = Math.max(1, Math.ceil((x1 - x0) / (small ? 4 : 9))); for (let v = x0; v <= x1; v += s) xs.push([v, g.seasons[v]]); }
    const path = (ps, k = 'p') => ps.map((p, i) => `${i ? 'L' : 'M'}${X(p.x).toFixed(1)},${Y(p[k]).toFixed(1)}`).join('');
    const band = (ps) => (ps.length > 1 ? `<path d="${path(ps, 'hi')}${path([...ps].reverse(), 'lo').replace('M', 'L')}Z" style="fill:var(${on.hue})" opacity=".16"/>` : '');
    const ends = L.map((l) => ({l, y: Y(l.pts.at(-1).p)})).sort((a, b) => a.y - b.y); ends.forEach((e, i) => { if (i) e.y = Math.max(e.y, ends[i - 1].y + 15); });
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Strength through time: ${esc(L.map((l) => `${l.t} peaked at ${pct(Math.max(...l.pts.map((p) => p.p)))}`).join(', '))}">` +
      ys.map((v) => `<line class="${Math.abs(v - .5) < 1e-6 ? 'z' : 'g'}" x1="${M.l}" x2="${W - M.r}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${M.l - 7}" y="${Y(v) + 4}" text-anchor="end">${Math.round(100 * v)}%</text>`).join('') +
      xs.map(([v, t]) => `<text x="${X(v)}" y="${H - 8}" text-anchor="middle">${t}</text>`).join('') + C.pieces(on.pts).map(band).join('') +
      [...L.filter((l) => l !== on), on].map((l) => C.pieces(l.pts).map((ps) => (ps.length > 1 ? `<path d="${path(ps)}" fill="none" style="stroke:var(${l.hue})" stroke-width="${l === on ? 2.6 : 2}" stroke-linejoin="round"/>` : `<circle cx="${X(ps[0].x)}" cy="${Y(ps[0].p)}" r="4" style="fill:var(${l.hue})"/>`)).join('')).join('') +
      (small ? '' : ends.map(({l, y}) => `<circle cx="${W - M.r + 10}" cy="${y}" r="4" style="fill:var(${l.hue})"/><text class="is-name" x="${W - M.r + 19}" y="${y + 4}">${esc(name(l.t))}</text>`).join('')) + '<line class="z" id="gs-cross" y1="14" y2="' + (H - M.b) + '" visibility="hidden"/></svg><div class="gs-tip" hidden></div>';
    const svg = box.querySelector('svg'), tip = box.querySelector('.gs-tip'), cross = box.querySelector('#gs-cross'), at = [...new Set(all.map((p) => p.k))].sort((a, b) => a - b), xOf = (k) => (one ? odi.from_ + k / 4 : k);
    const show = (e) => {
      const px = (e.clientX - svg.getBoundingClientRect().left) * W / svg.clientWidth, k = at.reduce((b, v) => (Math.abs(X(xOf(v)) - px) < Math.abs(X(xOf(b)) - px) ? v : b));
      const x = X(xOf(k)), rows = L.map((l) => ({l, p: l.pts.find((q) => q.k === k)})).filter((r) => r.p).sort((a, b) => b.p.p - a.p.p);
      cross.setAttribute('x1', x); cross.setAttribute('x2', x); cross.setAttribute('visibility', 'visible');
      tip.hidden = false; tip.innerHTML = `<b>${esc(moment(k))}</b>` + rows.map(({l, p}) => `<span><i style="background:var(${l.hue})"></i>${esc(C.short(l.t))} ${pct(p.p)} (${pct(p.lo)}–${pct(p.hi)})</span>`).join('');
      tip.style.left = `${Math.max(0, Math.min(W - tip.offsetWidth, x + 14 + tip.offsetWidth > W ? x - 14 - tip.offsetWidth : x + 14))}px`; tip.style.top = '18px';
    };
    svg.addEventListener('pointermove', show); svg.addEventListener('pointerdown', show);
    svg.addEventListener('pointerleave', () => { tip.hidden = true; cross.setAttribute('visibility', 'hidden'); });
    $('range').textContent = `The shaded band is the 90% range for ${on.t}. Choose another side above to see its own.`;
  }
  const name = (t) => { const s = C.short(t); return s.length > 19 ? s.slice(0, 18).trim() + '…' : s; };
  const moment = (k) => (S.view === 'ODI' ? `${['January', 'April', 'July', 'October'][k % 4]} ${odi.from_ + Math.floor(k / 4)}` : g.seasons[k]);

  // ---- tables ----
  const side = (t) => `<button type="button" data-side="${esc(t)}">${esc(C.short(t))}</button>`;
  const track = (r, rows) => { const lo = Math.min(.48, ...rows.map((x) => x.lo)), hi = Math.max(.52, ...rows.map((x) => x.hi)), w = (p) => `${(100 * (p - lo) / (hi - lo)).toFixed(1)}%`; return `<td class="gs-range gs-xs"><div class="gs-track" title="Between ${pct(r.lo)} and ${pct(r.hi)}"><u style="left:${w(.5)}"></u><i style="left:${w(r.lo)};right:calc(100% - ${w(r.hi)})"></i><b style="left:${w(r.p)}"></b></div></td>`; };
  function best() {
    const one = S.view === 'ODI';
    if (S.list === 'reigns') {
      $('best-title').textContent = 'Longest reigns at the top';
      $('best-note').textContent = 'Unbroken spells as the highest-rated ODI side. “Clearly ahead” is how much of the spell its lead was bigger than the doubt.';
      $('best-head').innerHTML = '<th scope="col" class="tc-num">#</th><th scope="col">Side</th><th scope="col">From and to</th><th scope="col" class="tc-num">Lasted</th><th scope="col" class="tc-num">Clearly ahead</th>';
      $('best').innerHTML = odi.reigns.slice(0, 12).map((r, i) => `<tr><td class="tc-num">${i + 1}</td><td>${side(r.t)}</td><td>${month(r.a)} – ${r.now ? 'now' : month(r.b)}</td><td class="tc-num gs-big">${lasted(r.days)}</td><td class="tc-num">${r.sure ? `${Math.round(100 * r.sure)}%` : 'never'}</td></tr>`).join('');
      return;
    }
    const rows = C.peaks(g).slice(0, one ? 40 : 20);
    $('best-title').textContent = one ? 'The greatest peaks' : 'The strongest seasons';
    $('best-note').textContent = one ? 'Each side on its best day, against an average top-eight side of that time. Sides count from their 20th match.' : `Strength through one season, against an average side of that season. ${g.seasons.length > 1 ? 'The first season is left out, as nobody had a record yet.' : ''}`;
    $('best-head').innerHTML = `<th scope="col" class="tc-num">#</th><th scope="col">Side</th><th scope="col">${one ? 'Peak' : 'Season'}</th><th scope="col" class="tc-num" aria-sort="descending">Would win</th><th scope="col" class="gs-range gs-xs">Range</th><th scope="col" class="tc-num gs-xs">${one ? 'All ODIs won' : 'Won'}</th>`;
    $('best').innerHTML = rows.map((r, i) => `<tr><td class="tc-num">${i + 1}</td><td>${side(r.t)}</td><td>${one ? month(r.when) : esc(r.when)}</td><td class="tc-num gs-big">${pct(r.p)}<span>${pct(r.lo)}–${pct(r.hi)}</span></td>${track(r, rows)}<td class="tc-num gs-xs">${num(r.won)} of ${num(r.n)}</td></tr>`).join('');
  }
  function upsets() {
    const one = S.view === 'ODI', rows = one ? odi.upsets : g.upsets;
    $('upsets-note').textContent = one ? 'The chance is what the rating gave the winner before the match, from earlier matches only. ODIs from 1980 on.' : `The chance is what the rating gave the winner before the match, from earlier matches only.${+g.seasons[0].slice(0, 4) < 2011 ? ' From 2011 on.' : ''} League sides are close, so even the biggest shocks weren’t long shots.`;
    $('upsets').innerHTML = rows.map((r, i) => `<tr><td class="tc-num">${i + 1}</td><td><b>${esc(C.short(r.won))}</b> beat ${esc(C.short(r.lost))}<small>${esc(r.at)}${r.land && r.land !== r.at ? `, ${esc(C.short(r.land))}` : ''}</small></td><td class="tc-num">${date(r.d)}</td><td class="tc-num gs-big">${r.p < .1 ? pc1(r.p) : pct(r.p)}</td></tr>`).join('');
  }
  function series() {
    if (S.view !== 'ODI') return;
    const strong = S.ties === 'strong', c = (v) => pct(C.chance(odi.c, v));
    $('series-title').textContent = strong ? 'When two great sides met' : 'The series nobody saw coming';
    $('series-note').textContent = (strong ? 'Ranked by how strong the weaker of the two was when it began.' : 'Won by the most matches more than the odds said.') + ' Three or more finished matches between two sides in one country, tournaments included.';
    $('series-head').innerHTML = `<th scope="col" class="tc-num">#</th><th scope="col">Series</th><th scope="col" class="tc-num">Result</th>${strong ? '<th scope="col" class="tc-num">Strength at the start</th>' : '<th scope="col" class="tc-num">Expected wins</th>'}`;
    $('series').innerHTML = odi[S.ties].map((r, i) => {
      const flip = r.lost > r.won, w = flip ? {t: r.b, s: r.sb, n: r.lost} : {t: r.a, s: r.sa, n: r.won}, l = flip ? {t: r.a, s: r.sa, n: r.won} : {t: r.b, s: r.sb, n: r.lost}, n = r.won + r.lost + r.tied;
      return `<tr><td class="tc-num">${i + 1}</td><td><b>${esc(C.short(w.t))}</b> ${w.n > l.n ? 'beat' : 'drew with'} ${esc(C.short(l.t))}<small>In ${esc(land(r.land))}, ${span(r.d, r.e)}</small></td><td class="tc-num gs-big">${w.n}–${l.n}${r.tied ? `<span>${r.tied} tied</span>` : ''}</td><td class="tc-num">${strong ? `${c(w.s)} and ${c(l.s)}` : `${(flip ? n - r.exp : r.exp).toFixed(1)} of ${n}`}</td></tr>`;
    }).join('');
  }
  const land = (t) => (t === 'West Indies' || t.startsWith('United') || t === 'Netherlands' ? `the ${C.short(t)}` : t);
  function home() {
    const rows = Object.entries(odi.home).filter(([k]) => k !== 'common').map(([k, [v, e]]) => ({k, ...C.spread(odi.c, v, e)})).sort((a, b) => b.p - a.p), all = C.spread(odi.c, ...odi.home.common);
    $('home-note').textContent = `How often the home side would beat a side of its own strength. Everywhere together it is ${pct(all.p)}. The ranges overlap, so the order is loose.`;
    $('home').innerHTML = rows.map((r) => `<tr><td>${esc(C.short(r.k))}</td><td class="tc-num gs-big">${pct(r.p)}<span>${pct(r.lo)}–${pct(r.hi)}</span></td>${track(r, rows)}</tr>`).join('');
  }

  // ---- any two sides of the same time ----
  function who() {
    const here = C.present(g, S.k).map((x) => x.t);
    if (!here.includes(S.a)) S.a = here.find((t) => t !== S.b);
    if (!here.includes(S.b) || S.b === S.a) S.b = here.find((t) => t !== S.a);
    const opts = (on) => [...here].sort((a, b) => a.localeCompare(b)).map((t) => `<option value="${esc(t)}"${t === on ? ' selected' : ''}>${esc(C.short(t))}</option>`).join('');
    $('a').innerHTML = opts(S.a); $('b').innerHTML = opts(S.b);
    $('moment').textContent = moment(S.k); $('when').setAttribute('aria-valuetext', moment(S.k));
    meet();
  }
  function meet() {
    const at = S.at === 'a' ? S.a : S.at === 'b' ? S.b : '', r = C.meet(g, S.a, S.b, S.k, at), box = $('meet');
    $('where').querySelector('[data-at=a]').textContent = `${C.short(S.a)} at home`; $('where').querySelector('[data-at=b]').textContent = `${C.short(S.b)} at home`;
    if (!r) { box.innerHTML = '<p class="gs-wait">Choose two different sides.</p>'; return; }
    const w = r.p >= .5 ? {t: S.a, ...r} : {t: S.b, p: 1 - r.p, lo: 1 - r.hi, hi: 1 - r.lo};
    box.innerHTML = `<div class="gs-odds" role="img" aria-label="${esc(S.a)} ${pct(r.p)}, ${esc(S.b)} ${pct(1 - r.p)}"><i style="flex:${r.p};background:var(--c2)"></i><i style="flex:${1 - r.p};background:var(--c1)"></i></div>` +
      `<div class="gs-ends"><span><b>${pct(r.p)}</b>${esc(C.short(S.a))}</span><span><b>${pct(1 - r.p)}</b>${esc(C.short(S.b))}</span></div>` +
      `<p class="tc-p">${esc(w.t)} would win ${pct(w.p)} of matches (range ${pct(w.lo)}–${pct(w.hi)}), and a best-of-five series ${pct(C.most(w.p, 5))} of the time.</p>`;
  }

  // ---- the test ----
  function proof() {
    const N = {TEST: 'Tests', ODI: 'ODIs', T20I: 'T20Is', LEAGUES: 'T20 leagues'}, cell = (v, k) => `<td class="tc-num${v[k] === Math.min(v.home, v.elo, v.rating) ? ' is-best' : ''}">${Math.round(v[k])}</td>`;
    $('proof').innerHTML = '<thead><tr><th scope="col">Newest matches</th><th scope="col" class="tc-num">Home side only</th><th scope="col" class="tc-num">Elo</th><th scope="col" class="tc-num">This rating</th><th scope="col">Verdict</th></tr></thead><tbody>' +
      Object.entries(N).map(([k, n]) => { const v = check[k].last; return `<tr><th scope="row">${n}<small>${v.matches.toLocaleString('en')} matches, ${v.first}–${String(v.last).slice(2)}</small></th>${cell(v, 'home')}${cell(v, 'elo')}${cell(v, 'rating')}<td>${check[k].passed ? 'Passed' : 'Failed'}</td></tr>`; }).join('') + '</tbody>';
  }
})();
