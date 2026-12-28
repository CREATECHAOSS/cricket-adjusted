// The Match Winners page: buttons, tables and charts. The sums are in wins-core.js.
(function () {
  'use strict';
  const C = window.WinsCore, URLS = window.WINS_DATA, $ = (id) => document.getElementById('wn-' + id), MOST = 4, STEP = 50;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const fix = (v, d = 1) => { const s = Math.abs(v).toFixed(d); return (v < 0 && +s ? '−' : '') + s; }, range = (o) => `${fix(o.wins)} ±${fix(o.half)}`;
  const th = (n) => n + (n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th'), num = (n) => n.toLocaleString('en');
  const years = (o) => (o.first === o.last ? `${o.first}` : `${o.first}–${Math.floor(o.first / 100) === Math.floor(o.last / 100) ? String(o.last).slice(2) : o.last}`);
  const S = {view: 'TEST', w: 1, list: 'careers', by: 'wins', team: '', role: '', era: '', find: '', shown: STEP, men: [], on: null, along: 'n', craft: 'bat', flat: false};
  const owns = (s) => s + (s.endsWith('s') ? '’' : '’s');
  const HUES = ['--c1', '--c2', '--c3', '--c4'];
  let g, check;

  const get = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); });
  Promise.all([get(URLS.players), get(URLS.years), get(URLS.check)]).then(([p, y, c]) => { g = C.addYears(C.load(unpack(p)), unpack(y)); check = c; start(); }).catch((e) => {
    console.error(e);
    document.querySelectorAll('.wn-wait').forEach((n) => { n.textContent = 'The figures could not be loaded. Reload the page to try again.'; });
  });

  function start() {
    $('list').innerHTML = Object.entries(C.LISTS).map(([k, v]) => `<button type="button" data-l="${k}" aria-pressed="${k === S.list}">${v}</button>`).join('');
    $('filters').elements.team.insertAdjacentHTML('beforeend', [...new Set(g.men.flatMap((m) => m.teams))].sort().map((t) => `<option>${esc(t)}</option>`).join(''));
    const T = g.meta.formats.TEST, cap = (x) => `${Math.round(100 * x)}%`;
    $('price').textContent = `${fix(T.by_pitch[20], 2)} of a win in a Test where wickets cost 20 runs each, ${fix(T.by_pitch[30], 2)} where they cost 30 and ${fix(T.by_pitch[45], 2)} where they cost 45`;
    $('eleven').textContent = `${cap(T.stand_ins)} of Tests, ${cap(g.meta.formats.ODI.stand_ins)} of ODIs and ${cap(g.meta.formats.T20I.stand_ins)} of T20Is`;
    if (!fromLink()) { S.men = ['muthiah-muralidaran', 'donald-bradman', 'sachin-tendulkar'].map((s) => ({m: g.slugs.get(s)})).filter((x) => x.m); paintHues(); S.on = S.men[0]; }
    wire(); proof(); all();
  }
  function fromLink() {
    const men = decodeURIComponent(location.hash.slice(1)).split('+').map((s) => g.slugs.get(s)).filter(Boolean).slice(0, MOST);
    if (!men.length) return false;
    S.men = men.map((m) => ({m})); paintHues(); S.on = S.men[0];
    if (!C.career(S.on.m, S.view)) S.view = 'ALL';
    return true;
  }
  // A player keeps his colour for as long as he is on the chart.
  function paintHues() { for (const x of S.men) if (!x.hue) x.hue = HUES.find((h) => !S.men.some((y) => y.hue === h)); }

  function wire() {
    const press = (box, key, then) => box.addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b || !(key in b.dataset)) return; box.querySelectorAll(`[data-${key}]`).forEach((x) => x.setAttribute('aria-pressed', x === b)); then(b.dataset[key]); });
    press($('view'), 'v', (v) => { S.view = v; S.shown = STEP; all(); });
    press($('worth'), 'w', (w) => { S.w = +w; all(); });
    press($('list'), 'l', (l) => { S.list = l; S.shown = STEP; table(); });
    press($('along'), 'x', (x) => { S.along = x; curves(); });
    press($('craft'), 'c', (c) => { S.craft = c; under(); });
    press($('way'), 'z', (z) => { S.flat = !!z; under(); });
    const f = $('filters');
    f.addEventListener('submit', (e) => e.preventDefault());
    f.addEventListener('input', () => { for (const k of ['by', 'team', 'role', 'era', 'find']) S[k] = f.elements[k].value; S.shown = STEP; table(); });
    $('more').addEventListener('click', () => { S.shown += STEP; table(); });
    document.getElementById('wn').addEventListener('click', (e) => { const b = e.target.closest('[data-man]'); if (b) { choose(g.men[+b.dataset.man]); document.getElementById('without').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'}); } });
    $('pick').addEventListener('click', (e) => {
      const b = e.target.closest('button'); if (!b) return;
      const x = S.men.find((y) => String(y.m.i) === (b.dataset.on || b.dataset.off));
      if (b.dataset.on) S.on = x; else { S.men = S.men.filter((y) => y !== x); if (S.on === x) S.on = S.men[0] || null; }
      people();
    });
    finder();
    window.addEventListener('hashchange', () => { if (fromLink()) all(); });
    let wide = innerWidth, wait;
    window.addEventListener('resize', () => { if (innerWidth === wide) return; wide = innerWidth; clearTimeout(wait); wait = setTimeout(() => { curves(); perYear(); scatter(); }, 150); });
  }

  function choose(m) {
    S.picked = true;
    let x = S.men.find((y) => y.m === m);
    if (!x) {
      if (S.men.length === MOST) S.men.splice(S.men.findIndex((y) => y !== S.on), 1);
      x = {m}; S.men.push(x); paintHues();
    }
    S.on = x;
    if (!C.career(m, S.view)) { S.view = 'ALL'; all(); } else people();
    $('live').textContent = `${m.name} added.`;
  }

  function finder() {
    const q = $('q'), box = $('hits'); let hits = [], at = 0;
    const close = () => { box.hidden = true; q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); };
    const draw = () => {
      box.innerHTML = hits.length ? hits.map((m, i) => `<li role="option" id="wn-hit-${i}" data-i="${i}" aria-selected="${i === at}">${esc(m.name)}<small>${esc(m.teams.join(', '))}, ${years(C.career(m, 'ALL'))}</small></li>`).join('') : '<li aria-disabled="true">Nobody by that name with 10 matches</li>';
      box.hidden = false; q.setAttribute('aria-expanded', 'true');
      if (hits.length) q.setAttribute('aria-activedescendant', `wn-hit-${at}`);
    };
    const take = (i) => { if (hits[i]) { choose(hits[i]); q.value = ''; hits = []; close(); } };
    q.addEventListener('input', () => { hits = C.search(g, q.value, 'ALL'); at = 0; if (q.value.trim()) draw(); else close(); });
    q.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); take(at); } else if (e.key === 'Escape') close();
      else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && hits.length) { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length; draw(); }
    });
    box.addEventListener('mousedown', (e) => { const li = e.target.closest('[data-i]'); e.preventDefault(); if (li) take(+li.dataset.i); });
    q.addEventListener('blur', close);
  }

  function all() {
    $('view').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.v === S.view));
    $('worth').hidden = S.view !== 'ALL';
    table(); people(); kinds(); under();
  }
  function people() {
    chips(); curves(); without(); perYear();
    const link = S.men.length ? '#' + [S.on, ...S.men.filter((x) => x !== S.on)].map((x) => x.m.slug).join('+') : ' ';
    if (S.picked || location.hash) history.replaceState(null, '', link === ' ' ? location.pathname : link);
  }

  // ---- the table ----
  function table() {
    const [from, to] = S.era ? S.era.split('-').map(Number) : [0, 0], by = S.list === 'careers' ? S.by : 'wins', rate = by === 'rate', lost = S.list === 'defeats';
    const least = rate ? C.ENOUGH[S.view] : 0, rows = C.board(g, {list: S.list, view: S.view, w: S.w, by, least, team: S.team, role: S.role, from, to, find: S.find}), show = rows.slice(0, S.shown);
    $('filters').elements.by.disabled = S.list !== 'careers';
    const one = C.ONE[S.view], many = S.view === 'ALL' ? 'matches' : C.LABEL[S.view], heavy = S.view === 'ALL' && S.w > 1 ? ` A Test win counts as ${S.w}.` : '';
    $('title').textContent = {careers: rate ? `Most wins per 100 ${many}` : 'Most matches won', years: 'Best single years', peaks: 'Best five years in a row', defeats: 'Most won for a losing side'}[S.list];
    $('note').textContent = ({careers: `Matches his side won because it had him and not a stand-in. Only matches between the twelve full members count, so totals run below his full record. ${rate ? `At least ${least} ${many}.` : ''}`, years: 'One calendar year at a time. The very best years are part skill and part luck.',
      peaks: 'Each player’s best run of five calendar years.', defeats: 'What he added in the matches his side lost anyway. It wasn’t enough to save them, but it brought them closer.'}[S.list] + heavy + (S.era && S.list !== 'years' ? ' Players are listed under the middle of their years.' : '')).trim();
    const val = (r) => (lost ? r.lost : rate ? r.rate : r.wins), half = (r) => (lost ? 0 : rate ? r.rateHalf : r.half);
    const lo = Math.min(0, ...show.map((r) => val(r) - half(r))), hi = Math.max(.1, ...show.map((r) => val(r) + half(r))), pc = (v) => `${(100 * (v - lo) / (hi - lo)).toFixed(2)}%`;
    $('head').innerHTML = `<th scope="col" class="tc-num">#</th><th scope="col">Player</th><th scope="col" class="tc-num wn-xs">${S.view === 'ALL' ? 'Matches' : many}</th><th scope="col" class="tc-num wn-xs">Batting</th><th scope="col" class="tc-num wn-xs">Bowling</th>` +
      `<th scope="col" class="tc-num" aria-sort="descending">${lost ? 'In defeats' : rate ? 'Per 100' : 'Wins'}</th>${lost ? '<th scope="col" class="tc-num">All wins</th>' : `<th scope="col" class="wn-range wn-xs">Range</th><th scope="col" class="tc-num">${rate ? 'Wins' : 'Per 100'}</th>`}`;
    $('rows').innerHTML = show.map((r) => `<tr><td class="tc-num">${r.place}</td><td><button type="button" data-man="${r.m.i}">${esc(r.m.name)}</button><small>${esc(r.m.teams.join(', '))}, ${years(r)}</small></td><td class="tc-num wn-xs">${r.n}</td>` +
      `<td class="tc-num wn-xs">${fix(r.bat)}</td><td class="tc-num wn-xs">${fix(r.bowl)}</td><td class="tc-num wn-big">${fix(val(r))}${lost ? '' : `<span>±${fix(half(r))}</span>`}</td>` +
      (lost ? `<td class="tc-num">${fix(r.wins)}</td>` : `<td class="wn-range wn-xs"><div class="wn-track" title="Between ${fix(val(r) - half(r))} and ${fix(val(r) + half(r))}"><u style="left:${pc(0)}"></u><i style="left:${pc(val(r) - half(r))};right:calc(100% - ${pc(val(r) + half(r))})"></i><b style="left:${pc(val(r))}"></b></div></td><td class="tc-num">${fix(rate ? r.wins : r.rate)}</td>`) + '</tr>').join('') ||
      `<tr><td colspan="8" class="wn-wait">${S.find ? `Nobody by that name in this list. Players need at least ${least || 10} ${many === one ? 'matches' : many}.` : 'Nobody fits these filters.'}</td></tr>`;
    $('more').hidden = rows.length <= S.shown;
    $('more').textContent = `Show more (${num(rows.length - show.length)} left)`;
  }

  // ---- the chosen players ----
  function chips() {
    $('pick').querySelectorAll('.wn-chip').forEach((n) => n.remove());
    $('pick').insertAdjacentHTML('afterbegin', S.men.map((x) => {
      const c = C.career(x.m, S.view, S.w);
      return `<span class="wn-chip${x === S.on ? ' is-on' : ''}${c ? '' : ' is-out'}"><button type="button" data-on="${x.m.i}" aria-pressed="${x === S.on}"><i style="background:var(${x.hue})"></i>${esc(x.m.name)}${c ? ` <span>${fix(c.wins)}</span>` : ` (no ${C.LABEL[S.view]})`}</button><button type="button" data-off="${x.m.i}" aria-label="Remove ${esc(x.m.name)}">×</button></span>`;
    }).join(''));
  }

  const nice = (span, about) => { const raw = span / about, p = 10 ** Math.floor(Math.log10(raw)); return [1, 2, 5, 10].map((k) => k * p).find((s) => s >= raw); };
  function ticks(lo, hi, about) { const s = nice(hi - lo || 1, about), out = []; for (let v = Math.ceil(lo / s - 1e-9) * s; v <= hi + s * 1e-6; v += s) out.push(+v.toFixed(6)); return out; }
  const label = (v) => (Math.abs(v - Math.round(v)) < 1e-6 ? fix(v, 0) : fix(v, 1));
  function tip(box, html, x, y, W) {
    let t = box.querySelector('.wn-tip');
    if (!t) { t = document.createElement('div'); t.className = 'wn-tip'; box.append(t); }
    t.hidden = !html; if (!html) return;
    t.innerHTML = html;
    t.style.left = `${Math.max(0, Math.min(W - t.offsetWidth, x + 14 + t.offsetWidth > W ? x - 14 - t.offsetWidth : x + 14))}px`; t.style.top = `${Math.max(0, y)}px`;
  }

  function curves() {
    const box = $('curves'), W = box.clientWidth, small = W < 560, H = small ? 300 : 380, year = S.along === 'year';
    const L = S.men.map((x) => ({x, pts: C.curve(g, x.m, S.view, S.w)})).filter((l) => l.pts.length);
    if (!L.length) { box.innerHTML = `<p class="wn-wait">${S.men.length ? `None of these players has 10 ${C.LABEL[S.view]}.` : 'Add a player to draw his career.'}</p>`; return; }
    const M = {t: 14, r: small ? 38 : 168, b: 40, l: 34}, at = (p) => (year ? p.year : p.n), pts = L.flatMap((l) => l.pts);
    const x0 = year ? Math.min(...pts.map(at)) : 0, x1 = Math.max(...pts.map(at)), y0 = Math.min(0, ...pts.map((p) => p.wins)), y1 = Math.max(.5, ...pts.map((p) => p.wins)) * 1.05;
    const X = (v) => M.l + (W - M.l - M.r) * (v - x0) / (x1 - x0 || 1), Y = (v) => H - M.b - (H - M.t - M.b) * (v - y0) / (y1 - y0);
    let s = ticks(y0, y1, 5).map((v) => `<line class="${v ? 'g' : 'z'}" x1="${M.l}" x2="${W - M.r}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${M.l - 8}" y="${Y(v) + 4}" text-anchor="end">${label(v)}</text>`).join('') +
      ticks(x0, x1, small ? 4 : 8).filter((v) => !year || v === Math.round(v)).map((v) => `<text x="${X(v)}" y="${H - M.b + 18}" text-anchor="middle">${year ? v : num(v)}</text>`).join('') +
      `<text x="${W - M.r}" y="${H - 4}" text-anchor="end">${year ? 'Year' : S.view === 'ALL' ? 'Matches played' : `${C.LABEL[S.view]} played`}</text>`;
    for (const l of L) s += `<path d="M${l.pts.map((p) => `${X(at(p)).toFixed(1)},${Y(p.wins).toFixed(1)}`).join('L')}" fill="none" stroke="var(${l.x.hue})" stroke-width="${l.x === S.on ? 3 : 2}" stroke-linejoin="round" stroke-linecap="round"/>`;
    const ends = L.map((l) => { const p = l.pts[l.pts.length - 1]; return {l, p, x: X(at(p)), y: Y(p.wins), at: Y(p.wins)}; }).sort((a, b) => a.y - b.y), side = small ? [] : ends.filter((e) => e.x > W - M.r - 90);
    for (let k = 0; k < 40; k++) for (let i = 1; i < side.length; i++) { const gap = 32 - (side[i].at - side[i - 1].at); if (gap > 0) { side[i].at += gap / 2; side[i - 1].at -= gap / 2; } }
    for (const e of ends) {
      s += `<circle cx="${e.x}" cy="${e.y}" r="5" fill="var(${e.l.x.hue})" stroke="var(--color-panel)" stroke-width="2"/>`;
      if (small) s += `<text class="is-name halo" x="${e.x + 9}" y="${e.y + 4}">${fix(e.p.wins)}</text>`;
      else if (!side.includes(e)) s += `<text class="is-name halo" x="${e.x + 10}" y="${e.y + 1}">${esc(e.l.x.m.name)}</text><text class="halo" x="${e.x + 10}" y="${e.y + 15}">${fix(e.p.wins)} ±${fix(e.p.half)}</text>`;
      else s += `<line x1="${e.x + 7}" y1="${e.y}" x2="${W - M.r + 10}" y2="${e.at}" stroke="var(--cds-chart-axis)"/><text class="is-name halo" x="${W - M.r + 14}" y="${e.at}">${esc(e.l.x.m.name)}</text><text x="${W - M.r + 14}" y="${e.at + 14}">${fix(e.p.wins)} ±${fix(e.p.half)}</text>`;
    }
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Running total of wins. ${esc(L.map((l) => `${l.x.m.name} ends on ${fix(l.pts[l.pts.length - 1].wins)}`).join(', '))}.">${s}<line class="z" id="wn-cross" y1="${M.t}" y2="${H - M.b}" visibility="hidden"/></svg>`;
    const cross = $('cross');
    box.onpointermove = (e) => {
      const px = e.clientX - box.getBoundingClientRect().left, v = x0 + (px - M.l) / (W - M.l - M.r) * (x1 - x0), snap = year ? Math.round(v) : v;
      if (px < M.l - 10 || px > W - M.r + 10) return box.onpointerleave();
      const now = L.map((l) => ({l, p: l.pts.filter((p) => at(p) <= snap + 1e-9).pop(), over: at(l.pts[l.pts.length - 1]) < snap})).filter((r) => r.p && !(r.over && year && r.p.year < snap - 2));
      cross.setAttribute('visibility', 'visible'); cross.setAttribute('x1', X(snap)); cross.setAttribute('x2', X(snap));
      tip(box, now.length ? `<b>${year ? `End of ${snap}` : `After ${Math.round(v)} matches`}</b>${now.map((r) => `<span><i style="background:var(${r.l.x.hue})"></i>${esc(r.l.x.m.name)} ${fix(r.p.wins)} ±${fix(r.p.half)}</span>`).join('')}` : '', X(snap), 10, W);
    };
    box.onpointerleave = () => { cross.setAttribute('visibility', 'hidden'); tip(box, ''); };
  }

  function without() {
    const box = $('man');
    if (!S.on) { box.innerHTML = '<p class="wn-wait">Pick a player in the table or the chart above.</p>'; return; }
    const m = S.on.m, c = C.career(m, S.view, S.w);
    if (!c) { box.innerHTML = `<h3 class="wn-name" data-slug="${m.slug}">${esc(m.name)}</h3><p class="wn-says">He has fewer than 10 ${C.LABEL[S.view]}. Choose “All three” to see the rest of his career.</p>`; return; }
    const rows = C.board(g, {list: 'careers', view: S.view, w: S.w}), r = rows.find((x) => x.m === m), side = m.teams[0], sure = c.wins - c.half > 0 ? '' : c.wins + c.half < 0 ? '' : ' The range includes zero, so he may have been no better than a stand-in.';
    box.innerHTML = `<h3 class="wn-name" data-slug="${m.slug}">${esc(m.name)}<small>${esc(m.teams.join(', '))}, ${years(c)}. ${th(r.place)} of ${num(rows.length)} ${S.view === 'ALL' ? 'players' : `in ${C.LABEL[S.view]}`}.</small></h3>` +
      `<p class="wn-says">Against an ordinary stand-in he was worth <b>${range(c)} wins</b> in ${num(c.n)} matches: ${fix(c.bat)} with the bat and ${fix(c.bowl)} with the ball.${sure}</p>` +
      `<div class="wn-out">${C.FORMATS.filter((f) => (S.view === 'ALL' || f === S.view) && m.f[f]).map((f) => {
        const o = C.without(m, f), diff = Math.abs(o.own), bar = [['won', o.kept, 'won anyway'], ['his', o.gone, 'won because of him'], ['drew', o.drew, 'drawn or tied'], ['lost', o.lost, 'lost']];
        return `<section><h4>${num(o.n)} ${C.LABEL[f]}: won ${o.won}, ${f === 'TEST' ? 'drew' : 'tied'} ${o.drew}, lost ${o.lost}</h4><div class="wn-strip" role="img" aria-label="${bar.filter((b) => b[1] > 0).map((b) => `${fix(b[1])} ${b[2]}`).join(', ')}">${bar.filter((b) => b[1] > 0).map((b) => `<i class="${b[0]}" style="flex:${b[1].toFixed(2)}"></i>`).join('')}</div>` +
          `<p>${diff < .05 ? `With ${esc(owns(side))} next man instead, about the same.` : `With ${esc(owns(side))} next man instead: about ${fix(diff)} ${o.own > 0 ? 'fewer' : 'more'} ${diff >= .95 && diff < 1.05 ? 'win' : 'wins'}, give or take ${fix(o.half)}.`}</p></section>`;
      }).join('')}</div><p class="wn-key"><span><i style="background:var(--c2)"></i>Won anyway</span><span><i style="background:var(--c1)"></i>Won because of him</span><span><i style="background:color-mix(in srgb,var(--c2) 35%,var(--color-panel))"></i>${S.view === 'TEST' ? 'Drawn' : S.view === 'ALL' ? 'Drawn or tied' : 'Tied'}</span><span><i style="background:var(--cds-chart-muted)"></i>Lost</span></p>`;
  }

  function perYear() {
    const box = $('years'), ys = S.on ? C.seasons(g, S.on.m, S.view, S.w) : [];
    $('years-title').textContent = S.on ? `${S.on.m.name}, year by year` : 'Year by year';
    if (!ys.length) { box.innerHTML = ''; return; }
    const W = box.clientWidth, H = 270, M = {t: 12, r: 6, b: 26, l: 34}, a = ys[0].first, z = ys[ys.length - 1].first, slots = z - a + 1, w = (W - M.l - M.r) / slots, bar = Math.min(24, Math.max(3, w - 2));
    const lo = Math.min(0, ...ys.map((y) => y.wins - y.half)), hi = Math.max(.3, ...ys.map((y) => y.wins + y.half)), Y = (v) => H - M.b - (H - M.t - M.b) * (v - lo) / (hi - lo), X = (y) => M.l + (y - a + .5) * w, every = Math.ceil(slots / Math.max(2, Math.floor((W - M.l) / 58)));
    let s = ticks(lo, hi, 4).map((v) => `<line class="${v ? 'g' : 'z'}" x1="${M.l}" x2="${W - M.r}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${M.l - 8}" y="${Y(v) + 4}" text-anchor="end">${label(v)}</text>`).join('');
    for (let y = a; y <= z; y += every) s += `<text x="${X(y)}" y="${H - 8}" text-anchor="middle">${y}</text>`;
    for (const y of ys) {
      const x = X(y.first), up = y.wins >= 0, h = Math.abs(Y(y.wins) - Y(0)), r = Math.min(4, bar / 2, h), e = Y(y.wins), d = up ? 1 : -1;
      s += `<path d="M${x - bar / 2},${Y(0)}V${e + d * r}Q${x - bar / 2},${e} ${x - bar / 2 + r},${e}H${x + bar / 2 - r}Q${x + bar / 2},${e} ${x + bar / 2},${e + d * r}V${Y(0)}Z" fill="${up ? `var(${S.on.hue})` : 'var(--cds-chart-muted)'}"/><line x1="${x}" x2="${x}" y1="${Y(y.wins + y.half)}" y2="${Y(y.wins - y.half)}" stroke="var(--color-fg-muted)" stroke-width="1" opacity=".6"/>`;
    }
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Wins in each calendar year. His best was ${(() => { const b = [...ys].sort((p, q) => q.wins - p.wins)[0]; return `${b.first}, with ${fix(b.wins)}`; })()}.">${s}</svg>`;
    box.onpointermove = (e) => {
      const px = e.clientX - box.getBoundingClientRect().left, y = ys.find((q) => q.first === a + Math.floor((px - M.l) / w));
      tip(box, y ? `<b>${y.first}: ${range(y)}</b><span>${y.n} ${y.n === 1 ? 'match' : 'matches'}, ${y.won} won</span><span>Bat ${fix(y.bat)}, ball ${fix(y.bowl)}</span>` : '', px, 6, W);
    };
    box.onpointerleave = () => tip(box, '');
  }

  // ---- all-rounders ----
  const ANY = () => (S.view === 'ALL' ? 'TEST' : S.view);
  let K;
  function kinds() {
    const f = ANY(), many = C.LABEL[f], least = C.ENOUGH[f]; K = C.kinds(g, f);
    const first = K.means[0], ar = K.means.find((k) => k.kind === 'all-rounder'), next = first === ar ? K.means[1] : first, se = (k) => { const v = K.men.filter((r) => r.kind === k.kind); return v.reduce((s, r) => s + (r.rate - k.mean) ** 2, 0) / v.length / v.length; };
    const gap = ar.mean - next.mean, noise = 1.645 * Math.sqrt(se(ar) + se(next)), both = K.both.slice(0, 3).map((r) => `${esc(r.m.name)} (${fix(r.x.bat)} and ${fix(r.x.bowl)})`);
    $('kinds-title').textContent = 'Are all-rounders worth more?';
    $('kinds-says').innerHTML = `<b>${gap > noise ? `In ${many}, yes.` : gap > 0 ? `In ${many}, not clearly.` : `In ${many}, no.`}</b> Per 100 matches the average all-rounder brings ${fix(ar.mean)} wins and the average ${next.kind} ${fix(next.mean)}${Math.abs(gap) <= noise ? ', too close to separate' : ''}. Doing two jobs fairly well is worth about as much as doing one job well. ` +
      `Being clearly better than a stand-in at both is rare. The best at it, by wins with bat and with ball: ${both.slice(0, 2).join(', ')} and ${both[2]}.${S.view === 'ALL' ? ' This part uses Tests only.' : ''}`;
    $('kinds').innerHTML = K.means.map((k) => `<div${k === ar ? ' class="is-on"' : ''}><b>${{'all-rounder': 'All-rounders', batter: 'Batters', bowler: 'Bowlers', keeper: 'Keepers'}[k.kind]}</b><strong>${fix(k.mean)}</strong>wins per 100 ${many}. ${k.n} players with ${least} or more. Best: ${esc(k.best.m.name)}, ${fix(k.best.rate)}.</div>`).join('');
    scatter();
  }
  function scatter() {
    if (!K) return;
    const box = $('scatter'), W = box.clientWidth, small = W < 560, H = small ? 380 : 500, M = {t: 26, r: 14, b: 44, l: 38}, men = K.men;
    const span = (k) => { const v = men.map((r) => r[k]); return [Math.min(...v) - .4, Math.max(...v) + .5]; }, [x0, x1] = span('bat'), [y0, y1] = span('bowl'), X = (v) => M.l + (W - M.l - M.r) * (v - x0) / (x1 - x0), Y = (v) => H - M.b - (H - M.t - M.b) * (v - y0) / (y1 - y0);
    let s = ticks(y0, y1, 6).map((v) => `<line class="${v ? 'g' : 'z'}" x1="${M.l}" x2="${W - M.r}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${M.l - 8}" y="${Y(v) + 4}" text-anchor="end">${label(v)}</text>`).join('') +
      ticks(x0, x1, small ? 5 : 9).map((v) => `<line class="${v ? 'g' : 'z'}" y1="${M.t}" y2="${H - M.b}" x1="${X(v)}" x2="${X(v)}"/><text x="${X(v)}" y="${H - M.b + 17}" text-anchor="middle">${label(v)}</text>`).join('') +
      `<text x="${M.l}" y="12">↑ Wins with the ball, per 100 ${C.LABEL[ANY()]}</text><text x="${W - M.r}" y="${H - 6}" text-anchor="end">Wins with the bat, per 100 →</text>`;
    const dots = men.map((r) => ({r, x: X(r.bat), y: Y(r.bowl), ar: r.kind === 'all-rounder'}));
    for (const d of [...dots].sort((a, b) => a.ar - b.ar)) s += `<circle cx="${d.x.toFixed(1)}" cy="${d.y.toFixed(1)}" r="${d.ar ? 5 : 4}" fill="${d.ar ? 'var(--c1)' : 'var(--cds-chart-reference)'}" ${d.ar ? 'stroke="var(--color-panel)" stroke-width="1.5"' : 'opacity=".45"'}/>`;
    const want = [...new Set([...K.both.slice(0, small ? 4 : 8), ...[...men].sort((a, b) => b.bat - a.bat).slice(0, 3), ...[...men].sort((a, b) => b.bowl - a.bowl).slice(0, 3), ...men.filter((r) => r.kind === 'all-rounder').sort((a, b) => b.rate - a.rate).slice(0, small ? 4 : 10)])], put = [];
    for (const r of want) {
      const d = dots.find((q) => q.r === r), w = r.m.name.length * 6.4, spots = [[9, 4, 'start'], [-9, 4, 'end'], [0, -10, 'middle'], [0, 19, 'middle']];
      for (const [dx, dy, anchor] of spots) {
        const x = d.x + dx, y = d.y + dy, l = anchor === 'start' ? x : anchor === 'end' ? x - w : x - w / 2, b = [l, y - 11, l + w, y + 3];
        if (b[0] < M.l || b[2] > W || b[1] < M.t || put.some((p) => b[0] < p[2] && p[0] < b[2] && b[1] < p[3] && p[1] < b[3]) || dots.some((q) => q.ar && q !== d && q.x > b[0] - 4 && q.x < b[2] + 4 && q.y > b[1] - 4 && q.y < b[3] + 4)) continue;
        put.push(b); s += `<text class="is-name halo" x="${x}" y="${y}" text-anchor="${anchor}">${esc(r.m.name)}</text>`; break;
      }
    }
    box.innerHTML = `<p class="wn-key"><span><i style="background:var(--c1);border-radius:50%"></i>All-rounders</span><span><i style="background:var(--cds-chart-reference);border-radius:50%"></i>Everyone else</span></p><svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Each player by wins with the bat and wins with the ball per 100 matches. The figures are in the table above.">${s}<circle id="wn-ring" r="8" fill="none" stroke="var(--color-fg)" stroke-width="2" visibility="hidden"/></svg>`;
    const svg = box.querySelector('svg'), ring = $('ring'); let near = null;
    svg.onpointermove = (e) => {
      const b = svg.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top; near = null; let best = 24 ** 2;
      for (const d of dots) { const q = (d.x - x) ** 2 + (d.y - y) ** 2; if (q < best) { best = q; near = d; } }
      svg.style.cursor = near ? 'pointer' : ''; ring.setAttribute('visibility', near ? 'visible' : 'hidden');
      if (near) { ring.setAttribute('cx', near.x); ring.setAttribute('cy', near.y); }
      tip(box, near ? `<b>${esc(near.r.m.name)}</b><span>${years(near.r.x)}, ${near.r.n} matches</span><span>Bat ${fix(near.r.bat)}, ball ${fix(near.r.bowl)} per 100</span><span>Together ${fix(near.r.rate)} ±${fix(near.r.half)}</span>` : '', near ? near.x : 0, near ? near.y - 20 : 0, W);
    };
    svg.onpointerleave = () => { near = null; ring.setAttribute('visibility', 'hidden'); tip(box, ''); };
    svg.onclick = () => { if (near) choose(near.r.m); };
  }

  // ---- averages ----
  function under() {
    const f = ANY(), bat = S.craft === 'bat', a = C.AVERAGE[S.craft], u = C.underrated(g, f, S.craft, 15, S.flat), many = C.LABEL[f];
    $('under-title').textContent = S.flat ? 'Flattered by their average' : 'Better than their average';
    $('under-note').textContent = `${S.flat ? 'A top-third average, but far fewer wins than that suggests.' : 'In the top third by wins, but well down the list of averages.'} Why the two differ: ${bat ? (f === 'TEST' ? 'pitches, opponents and the era' : 'speed of scoring, opponents and the era') : (f === 'TEST' ? 'pitches, opponents and the era' : 'runs given away per over, opponents and the era')}. ${num(u.of)} players with ${a.least[f]} or more ${bat ? 'outs' : 'wickets'} in ${many}.${S.view === 'ALL' ? ' This part uses Tests only.' : ''}`;
    $('under-head').innerHTML = `<th scope="col">Player</th><th scope="col" class="tc-num">${bat ? 'Batting' : 'Bowling'} average</th><th scope="col" class="tc-num">Wins per 100</th>`;
    $('under').innerHTML = u.rows.map((r) => `<tr><td><button type="button" data-man="${r.m.i}">${esc(r.m.name)}</button><small>${esc(r.m.teams.join(', '))}, ${years(r)}</small></td><td class="tc-num">${r.average.toFixed(1)}<small>${th(r.byAverage)}</small></td><td class="tc-num wn-big">${fix(r.rate)}<span>${th(r.byWins)}</span></td></tr>`).join('');
  }

  // ---- the checks, from data/wins/check.json ----
  function proof() {
    const {TEST: T, ODI: O, T20I: I, leagues: L} = check, off = (x) => `${fix(x.adds.off)} against ${fix(x.adds.coin)}`, drop = (x) => `${fix(x.missing.drop)} in ${x === T ? 'Tests' : x === O ? 'ODIs' : 'T20Is'} (${fix(x.missing.lo)} to ${fix(x.missing.hi)})`;
    $('proof').innerHTML = `<div><h3>The players add up to the side</h3><p>Add the wins of everyone who played for a side in a year and compare it with how often the side really won. Nothing forces the two to agree. The usual miss in a year, against the miss if you call every match a coin toss: Tests ${off(T)} wins, ODIs ${off(O)}, T20Is ${off(I)}.</p></div>` +
      `<div><h3>Last year’s wins say something about this year</h3><p>In years never used to build it, last year’s player wins beat last year’s results and last year’s averages in ODIs and T20Is. In Tests they did worse at first, over ${T.last.matches} matches. One second look, planned before running it and covering ${num(T.second.matches)} Tests from 1905–84 and 2024–26, put them ahead of both, but only just ahead of results.</p></div>` +
      `<div><h3>When he’s missing, results drop</h3><p>If the number is right, a side should lose that much when he sits out. Against what was promised, where 1 is exact, the drop was ${drop(T)}, ${drop(O)} and ${drop(I)}. So Tests and ODIs may be a little generous to stars.</p></div>`;
    const cols = [['Tests', T.last], ['Tests, 2nd look', T.second], ['ODIs', O.last], ['T20Is', I.last], ['T20 leagues', L.last]];
    const rows = [['Who’s at home', 'coin'], ['Last year’s results', 'results'], ['Last year’s averages', 'averages'], ['Last year’s player wins', 'wins'], ['Every past result', 'elo']];
    $('guess').innerHTML = `<thead><tr><th scope="col">Guess made from</th>${cols.map((c) => `<th scope="col" class="tc-num">${c[0]}<small>${num(c[1].matches)}</small></th>`).join('')}</tr></thead><tbody>${rows.map(([name, k]) => `<tr><td>${k === 'wins' ? `<b>${name}</b>` : name}</td>${cols.map((c) => `<td class="tc-num${k === 'wins' ? ' is-best' : ''}">${Math.round(c[1][k])}</td>`).join('')}</tr>`).join('')}</tbody>`;
    $('guess-says').innerHTML = `<b>T20 leagues failed.</b> Over ${num(L.last.matches)} league matches, last year’s player wins guessed no better than a coin, and neither did anything else that used one year. Squads change too much. So there is no IPL table here. <b>A rating built from every past result beats player wins everywhere.</b> It knows which side is strong, though not who made it so. And in the ${O.last.matches} newest ODIs, simply backing the home side beat every guess made from one year.`;
  }
})();
