// The Ground Report page: the picker, charts and tables. The sums are in grounds-core.js.
(function () {
  'use strict';
  const C = window.GroundsCore, URLS = window.GROUNDS_DATA, $ = (id) => document.getElementById('gr-' + id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const fix = (v, d = 1) => { const s = Math.abs(v).toFixed(d); return (v < 0 && +s ? '−' : '') + s; }, plus = (v, d = 1) => (+Math.abs(v).toFixed(d) && v > 0 ? '+' : '') + fix(v, d);
  const num = (n) => n.toLocaleString('en'), pc = (t) => `${plus(t / 10)}%`, half = (t) => `±${fix(t / 10)}`, owns = (s) => s + (s.endsWith('s') ? '’' : '’s');
  const span = (y) => (y[0] === y[1] ? `${y[0]}` : `${y[0]}–${Math.floor(y[0] / 100) === Math.floor(y[1] / 100) ? String(y[1]).slice(2) : y[1]}`);
  const place = (g) => [g.town, g.country].filter((x, i, a) => x && a.indexOf(x) === i && !g.name.includes(x)).join(', ');
  const S = {fmt: 'T20', g: null, other: '', of: 'runs', by: 'runs', up: '', country: '', find: '', idea: 'home', ideaFmt: '', job: 'bat', fig: 'av', way: ''};
  let d, men, check;

  const get = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); });
  Promise.all([get(URLS.grounds), get(URLS.men), get(URLS.check)]).then(([a, b, c]) => { d = C.load(a); men = b; check = c; start(); }).catch((e) => {
    console.error(e);
    $('name').textContent = 'The figures could not be loaded';
    $('says').textContent = 'Reload the page to try again.';
  });

  function start() {
    if (!fromLink()) S.g = d.byId.get('chinnaswamy') || d.grounds[0];
    $('filters').elements.country.insertAdjacentHTML('beforeend', [...new Set(d.grounds.map((g) => g.country))].filter(Boolean).sort().map((c) => `<option>${esc(c)}</option>`).join(''));
    $('ideas').innerHTML = Object.entries(C.IDEAS).map(([k, v]) => `<button type="button" data-i="${k}" aria-pressed="${k === S.idea}">${v.name}</button>`).join('');
    wire(); changed(); proof(); all();
  }
  function fromLink() {
    const [id, fmt] = decodeURIComponent(location.hash.slice(1)).split('+'), g = d.byId.get(id);
    if (!g) return false;
    S.g = g;
    if (C.FORMATS[(fmt || '').toUpperCase()]) S.fmt = fmt.toUpperCase();
    if (!g.f[S.fmt]) S.fmt = most(g);
    return true;
  }
  const most = (g) => Object.keys(g.f).sort((a, b) => g.f[b].n - g.f[a].n)[0];

  function wire() {
    const press = (id, key, then) => $(id).addEventListener('click', (e) => { const b = e.target.closest(`[data-${key}]`); if (!b) return; $(id).querySelectorAll(`[data-${key}]`).forEach((x) => x.setAttribute('aria-pressed', x === b)); then(b.dataset[key]); });
    press('fmt', 'f', (f) => { S.fmt = f; all(); });
    press('of', 'm', (m) => { S.of = m; path(); });
    press('ideas', 'i', (i) => { S.idea = i; idea(); });
    press('job', 'j', (j) => { S.job = j; averages(); });
    press('by', 'b', (b) => { S.fig = b; averages(); });
    press('way', 'z', (z) => { S.way = z; averages(); });
    $('other').addEventListener('change', (e) => { S.other = e.target.value; path(); });
    const f = $('filters');
    f.addEventListener('submit', (e) => e.preventDefault());
    f.addEventListener('input', () => { for (const k of ['by', 'up', 'country', 'find']) S[k] = f.elements[k].value; table(); });
    document.getElementById('gr').addEventListener('click', (e) => { const b = e.target.closest('[data-g]'); if (b) { choose(d.grounds[+b.dataset.g], b.dataset.f); document.getElementById('ground').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'}); } });
    finder();
    window.addEventListener('hashchange', () => { if (fromLink()) all(); });
    let wide = innerWidth, wait;
    window.addEventListener('resize', () => { if (innerWidth === wide) return; wide = innerWidth; clearTimeout(wait); wait = setTimeout(() => { traits(); path(); idea(); }, 150); });
  }
  function choose(g, fmt) {
    S.g = g;
    if (fmt) S.fmt = fmt;
    if (!g.f[S.fmt]) S.fmt = most(g);
    history.replaceState(null, '', `#${g.id}+${S.fmt.toLowerCase()}`);
    all();
    $('live').textContent = `${g.name}, ${C.FORMATS[S.fmt]}.`;
  }
  function finder() {
    const q = $('q'), box = $('hits'); let hits = [], at = 0;
    const close = () => { box.hidden = true; q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); };
    const draw = () => {
      box.innerHTML = hits.length ? hits.map((g, i) => `<li role="option" id="gr-hit-${i}" data-i="${i}" aria-selected="${i === at}">${esc(g.name)}<small>${esc(place(g))}. ${Object.keys(g.f).map((f) => `${g.f[f].n} ${g.f[f].n === 1 ? C.ONE[f] : C.FORMATS[f]}`).join(', ')}</small></li>`).join('') : '<li aria-disabled="true">No ground by that name with five matches</li>';
      box.hidden = false; q.setAttribute('aria-expanded', 'true');
      if (hits.length) q.setAttribute('aria-activedescendant', `gr-hit-${at}`);
    };
    const take = (i) => { if (hits[i]) { choose(hits[i]); q.value = ''; hits = []; close(); } };
    q.addEventListener('input', () => { hits = C.search(d, q.value, S.fmt); at = 0; if (q.value.trim()) draw(); else close(); });
    q.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); take(at); } else if (e.key === 'Escape') close();
      else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && hits.length) { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length; draw(); }
    });
    box.addEventListener('mousedown', (e) => { const li = e.target.closest('[data-i]'); e.preventDefault(); if (li) take(+li.dataset.i); });
    q.addEventListener('blur', close);
  }

  function all() {
    $('fmt').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.f === S.fmt));
    ground(); table(); idea(); averages();
  }

  // ---- one ground ----
  function ground() {
    const g = S.g, f = g.f[S.fmt], M = d.meta, one = C.ONE[S.fmt];
    $('name').innerHTML = `${esc(g.name)}<small>${esc(place(g))}. ${f ? `${num(f.n)} ${C.FORMATS[S.fmt]}, ${span(f.y)}` : `Fewer than five ${C.FORMATS[S.fmt]}`}.</small>`;
    const rest = d.grounds.filter((x) => x !== g && x.f[S.fmt]).sort((a, b) => a.name.localeCompare(b.name));
    if (!rest.some((x) => x.id === S.other)) S.other = '';
    $('other').innerHTML = `<option value="">Nothing</option>${rest.map((x) => `<option value="${x.id}"${x.id === S.other ? ' selected' : ''}>${esc(x.name)}${place(x) ? `, ${esc(x.town || x.country)}` : ''}</option>`).join('')}`;
    if (!f) {
      $('hero').innerHTML = ''; $('traits').innerHTML = ''; $('path').innerHTML = ''; $('path-note').textContent = '';
      $('says').innerHTML = `Not enough ${C.FORMATS[S.fmt]} here to say. Try ${Object.keys(g.f).map((k) => C.FORMATS[k]).join(' or ')}.`;
      return;
    }
    const [v, h] = f.v.runs.now, rows = C.board(d, S.fmt), at = rows.findIndex((r) => r.g === g) + 1, now = f.y[1] >= M.recent;
    if (S.fmt === 'T20') $('hero').innerHTML = `<p class="gr-hero"><strong>${Math.round(C.par(M, v))}</strong><span>what an ordinary side makes batting first,<br>${Math.round(C.par(M, v - h))} to ${Math.round(C.par(M, v + h))}. On an ordinary ground: ${Math.round(C.par(M, 0))}.</span></p>`;
    else $('hero').innerHTML = `<p class="gr-hero"><strong>${fix(C.perOver(M, S.fmt, v), 1)}</strong><span>runs an over from ordinary sides,<br>${fix(C.perOver(M, S.fmt, v - h), 1)} to ${fix(C.perOver(M, S.fmt, v + h), 1)}. On an ordinary ground: ${fix(C.perOver(M, S.fmt, 0), 1)}.</span></p>`;
    const sure = Math.abs(v) > h, raw = f.raw - v, bits = [];
    bits.push(sure ? `Runs come <strong>${fix(Math.abs(v) / 10)}% ${v > 0 ? 'faster' : 'slower'}</strong> here than on an ordinary ${one} ground.` : `<strong>Not clearly fast or slow:</strong> the range takes in both.`);
    bits.push(`It’s number ${at} of ${rows.length} for scoring speed.`);
    if (Math.abs(raw) >= 30) bits.push(`The plain figures say ${pc(f.raw)}, but ${raw > 0 ? 'part of that is down to who played here, and to luck' : 'the players who came, and luck, held the scores down'}.`);
    if (!now) bits.push(`This is how it was in ${f.y[1]}, its last ${one} so far.`);
    $('says').innerHTML = bits.join(' ');
    traits(); path();
  }

  function traits() {
    const g = S.g, f = g.f[S.fmt]; if (!f) return;
    const all_ = d.grounds.filter((x) => x.f[S.fmt]), keys = Object.keys(f.v);
    $('traits').innerHTML = keys.map((k) => {
      const m = C.MEASURES[k], [v, h] = f.v[k].now, W = 300, H = 34, top = Math.max(...all_.map((x) => Math.abs(x.f[S.fmt].v[k].now[0])), Math.abs(v) + h) * 1.04, X = (t) => (W / 2 + (W / 2) * t / top).toFixed(1);
      return `<div class="gr-trait"><span><b>${m.name}</b><small>${m.note}</small></span><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${m.name}: ${pc(v)}, ${half(h)}. Every other ground is a line."><line class="mid" x1="${W / 2}" x2="${W / 2}" y1="0" y2="${H}"/>${all_.map((x) => { const q = X(x.f[S.fmt].v[k].now[0]); return `<line class="tick" x1="${q}" x2="${q}" y1="9" y2="25" vector-effect="non-scaling-stroke"/>`; }).join('')}<line x1="${X(v - h)}" x2="${X(v + h)}" y1="17" y2="17" stroke="var(--c1)" stroke-opacity=".45" stroke-width="5" vector-effect="non-scaling-stroke"/><line x1="${X(v)}" x2="${X(v)}" y1="4" y2="30" stroke="var(--c1)" stroke-width="5" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg><output>${pc(v)}<small>${half(h)}</small></output></div>`;
    }).join('') + '<p class="gr-ends"><span>Less</span><span>Ordinary</span><span>More</span></p>' +
      `<p class="tc-note">Each thin line is another ground.${S.fmt === 'TEST' ? ' Runs a wicket isn’t shown for Tests, because its forecasts failed.' : ' Help for spin isn’t shown, because outside Tests its forecasts failed.'}</p>`;
  }

  const nice = (w, about) => { const raw = w / about, p = 10 ** Math.floor(Math.log10(raw)); return [1, 2, 5, 10].map((k) => k * p).find((s) => s >= raw); };
  function ticks(lo, hi, about) { const s = nice(hi - lo || 1, about), out = []; for (let v = Math.ceil(lo / s - 1e-9) * s; v <= hi + s * 1e-6; v += s) out.push(+v.toFixed(6)); return out; }
  function tip(box, html, x, y, W) {
    let t = box.querySelector('.gr-tip');
    if (!t) { t = document.createElement('div'); t.className = 'gr-tip'; box.append(t); }
    t.hidden = !html; if (!html) return;
    t.innerHTML = html;
    t.style.left = `${Math.max(0, Math.min(W - t.offsetWidth, x + 14 + t.offsetWidth > W ? x - 14 - t.offsetWidth : x + 14))}px`; t.style.top = `${Math.max(0, y)}px`;
  }

  function path() {
    const box = $('path'), f = S.g.f[S.fmt]; if (!f) return;
    const o = S.other && d.byId.get(S.other), L = [{g: S.g, hue: '--c1'}, ...(o && o.f[S.fmt] ? [{g: o, hue: '--c2'}] : [])].map((l) => ({...l, pts: l.g.f[S.fmt].v[S.of].path.map(([v, h], i) => ({y: l.g.f[S.fmt].y[0] + i, v: v / 10, h: h / 10}))}));
    $('path-title').textContent = S.of === 'runs' ? 'Scoring speed, year by year' : 'Boundaries, year by year';
    $('path-note').textContent = `Against an ordinary ${C.ONE[S.fmt]} ground of the same year, with the same players. The band holds nine of every ten answers. In years without a match the line leans on the years around it, and on what the other formats saw.`;
    const W = box.clientWidth, small = W < 560, H = small ? 260 : 310, M = {t: 14, r: small ? 12 : 150, b: 28, l: 46}, P = L.flatMap((l) => l.pts);
    const x0 = Math.min(...P.map((p) => p.y)), x1 = Math.max(...P.map((p) => p.y)), lo = Math.min(-5, ...P.map((p) => p.v - p.h)), hi = Math.max(5, ...P.map((p) => p.v + p.h));
    const X = (y) => (x1 === x0 ? (M.l + W - M.r) / 2 : M.l + (W - M.l - M.r) * (y - x0) / (x1 - x0)), Y = (v) => H - M.b - (H - M.t - M.b) * (v - lo) / (hi - lo);
    let s = ticks(lo, hi, 5).map((v) => `<line class="${v ? 'g' : 'z'}" x1="${M.l}" x2="${W - M.r}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${M.l - 8}" y="${Y(v) + 4}" text-anchor="end">${plus(v, 0)}%</text>`).join('');
    s += (x1 === x0 ? [x0] : ticks(x0, x1, small ? 4 : 9).filter((v) => v === Math.round(v))).map((v) => `<text x="${X(v)}" y="${H - 6}" text-anchor="middle">${v}</text>`).join('');
    if (!small) s += `<text x="${W - M.r + 10}" y="${Y(0) + 4}">Ordinary</text>`;
    for (const l of L) s += `<path d="M${l.pts.map((p) => `${X(p.y).toFixed(1)},${Y(p.v + p.h).toFixed(1)}`).join('L')}L${[...l.pts].reverse().map((p) => `${X(p.y).toFixed(1)},${Y(p.v - p.h).toFixed(1)}`).join('L')}Z" fill="var(${l.hue})" fill-opacity=".13"/>`;
    const ends = L.map((l) => { const p = l.pts[l.pts.length - 1]; return {l, x: X(p.y), y: Y(p.v), at: Y(p.v), p}; });
    if (!small) {                                                          // names clear of each other and of "Ordinary"
      const zero = Y(0);
      for (const e of ends) if (Math.abs(e.at - zero) < 17) e.at = zero + (e.at <= zero ? -17 : 17);
      if (ends.length === 2 && Math.abs(ends[0].at - ends[1].at) < 17) { const [a, b] = ends[0].y <= ends[1].y ? ends : [ends[1], ends[0]]; if (b.at > zero) b.at = a.at + 17; else a.at = b.at - 17; }
    }
    for (const e of ends) {
      s += e.l.pts.length > 1 ? `<path d="M${e.l.pts.map((p) => `${X(p.y).toFixed(1)},${Y(p.v).toFixed(1)}`).join('L')}" fill="none" stroke="var(${e.l.hue})" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>` : '';
      s += `<circle cx="${e.x}" cy="${e.y}" r="5" fill="var(${e.l.hue})" stroke="var(--color-panel)" stroke-width="2"/>`;
      if (!small) s += `${e.x < W - M.r - 6 ? `<line x1="${e.x + 7}" y1="${e.y}" x2="${W - M.r + 6}" y2="${e.at}" stroke="var(--cds-chart-axis)"/>` : ''}<text class="is-name halo" x="${W - M.r + 10}" y="${e.at + 4}">${esc(e.l.g.name.length > 20 ? e.l.g.name.slice(0, 19).trim() + '…' : e.l.g.name)}</text>`;
    }
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="${L.map((l) => `${esc(l.g.name)}: ${l.pts[0].y} ${plus(l.pts[0].v)}%, ${l.pts[l.pts.length - 1].y} ${plus(l.pts[l.pts.length - 1].v)}%`).join('. ')}.">${s}<line class="z" id="gr-cross" y1="${M.t}" y2="${H - M.b}" visibility="hidden"/></svg>` +
      (small && L.length > 1 ? `<p class="gr-key">${L.map((l) => `<span><i style="background:var(${l.hue})"></i>${esc(l.g.name)}</span>`).join('')}</p>` : '');
    const cross = $('cross');
    box.onpointermove = (e) => {
      const y = Math.round(x0 + (e.clientX - box.getBoundingClientRect().left - M.l) / (W - M.l - M.r) * (x1 - x0));
      const now = L.map((l) => ({l, p: l.pts.find((p) => p.y === y)})).filter((r) => r.p);
      if (!now.length) return box.onpointerleave();
      cross.setAttribute('visibility', 'visible'); cross.setAttribute('x1', X(y)); cross.setAttribute('x2', X(y));
      tip(box, `<b>${y}</b>${now.map((r) => `<span><i style="background:var(${r.l.hue})"></i>${esc(r.l.g.name)} ${plus(r.p.v)}% ±${fix(r.p.h)}</span>`).join('')}`, X(y), 10, W);
    };
    box.onpointerleave = () => { cross.setAttribute('visibility', 'hidden'); tip(box, ''); };
  }

  // ---- every ground ----
  function table() {
    const f = $('filters').elements, third = S.fmt === 'TEST' ? 'spinw' : 'bat', orders = [['runs', 'Scoring speed'], ['fours', 'Boundaries'], [third, C.MEASURES[third].name], ['raw', 'Plain figure'], ['n', 'Matches']];
    if (!orders.some((o) => o[0] === S.by)) S.by = 'runs';
    f.by.innerHTML = orders.map(([k, v]) => `<option value="${k}"${k === S.by ? ' selected' : ''}>${v}</option>`).join('');
    const rows = C.board(d, S.fmt, {by: S.by, up: !!S.up, country: S.country, find: S.find}), track = S.by === 'fours' || S.by === third ? S.by : 'runs';
    $('title').textContent = {runs: S.up ? 'The slowest grounds' : 'The fastest-scoring grounds', fours: S.up ? 'Fewest boundaries' : 'Most boundaries', bat: S.up ? 'Wickets come cheapest' : 'Wickets cost most', spinw: S.up ? 'Least help for spin' : 'Most help for spin', raw: S.up ? 'Lowest plain figures' : 'Highest plain figures', n: S.up ? 'Least used grounds' : 'Most used grounds'}[S.by];
    $('note').textContent = `${C.FORMATS[S.fmt]}. Each figure is the ground against an ordinary one with the same players, the last time it was used. The plain figure is what the scorebook says, with nobody allowed for.`;
    const lo = Math.min(...rows.map((r) => r.v[track].now[0] - r.v[track].now[1]), 0), hi = Math.max(...rows.map((r) => r.v[track].now[0] + r.v[track].now[1]), 1), at = (v) => `${(100 * (v - lo) / (hi - lo)).toFixed(1)}%`;
    const cell = (r, k) => `<td class="tc-num${k === track ? ' gr-big' : ' gr-xs'}">${pc(r.v[k].now[0])}${k === track ? `<span>${half(r.v[k].now[1])}</span>` : ''}</td>`;
    $('heads').innerHTML = `<th scope="col" class="tc-num">#</th><th scope="col">Ground</th><th scope="col" class="tc-num gr-xs">Matches</th>${['runs', 'fours', third].map((k) => `<th scope="col" class="tc-num${k === track ? '' : ' gr-xs'}"${k === S.by ? ` aria-sort="${S.up ? 'ascending' : 'descending'}"` : ''}>${C.MEASURES[k].name}</th>`).join('')}<th scope="col" class="gr-range gr-xs">Range</th><th scope="col" class="tc-num">Plain figure</th>`;
    $('rows').innerHTML = rows.map((r) => { const [v, h] = r.v[track].now; return `<tr><td class="tc-num">${r.place}</td><td><button type="button" data-g="${r.g.i}">${esc(r.g.name)}</button><small>${esc(place(r.g))}${r.f.y[1] < d.meta.recent ? `, last used ${r.f.y[1]}` : ''}</small></td><td class="tc-num gr-xs">${r.f.n}</td>${cell(r, 'runs')}${cell(r, 'fours')}${cell(r, third)}` +
      `<td class="gr-range gr-xs"><div class="gr-track" title="Between ${pc(v - h)} and ${pc(v + h)}"><u style="left:${at(0)}"></u><i style="left:${at(v - h)};right:calc(100% - ${at(v + h)})"></i><b style="left:${at(v)}"></b></div></td><td class="tc-num">${pc(r.f.raw)}</td></tr>`; }).join('') || '<tr><td colspan="8" class="gr-wait">No ground fits these filters.</td></tr>';
  }

  function changed() {
    const c = C.changed(d), lo = Math.min(0, ...c.rows.map((r) => r.v - r.half)), hi = Math.max(0, ...c.rows.map((r) => r.v + r.half)), at = (v) => `${(100 * (v - lo) / (hi - lo)).toFixed(1)}%`;
    $('changed-note').textContent = `Scoring speed since ${d.meta.recent} against the years before ${d.meta.before}. Of ${c.of} grounds and formats with matches in both, only these ${c.rows.length} have moved by more than their range. Rising scores everywhere don’t count: this is the ground against the others.`;
    $('changed').innerHTML = c.rows.map((r) => `<tr><td><button type="button" data-g="${r.g.i}" data-f="${r.fmt}">${esc(r.g.name)}</button><small>${esc(place(r.g))}</small></td><td>${num(r.g.f[r.fmt].n)} ${C.FORMATS[r.fmt]}</td><td class="tc-num gr-big">${pc(r.v)}<span>${half(r.half)}</span></td><td class="gr-range gr-xs"><div class="gr-track"><u style="left:${at(0)}"></u><i style="left:${at(r.v - r.half)};right:calc(100% - ${at(r.v + r.half)})"></i><b style="left:${at(r.v)}"></b></div></td></tr>`).join('');
  }

  // ---- ideas on trial ----
  function idea() {
    const I = C.IDEAS[S.idea], fmt = C.lasting(d, S.idea, S.fmt) ? S.fmt : 'TEST', l = C.lasting(d, S.idea, fmt), ok = C.verdict(check, S.idea, fmt) === 'passed', box = $('cloud'), many = C.FORMATS[fmt];
    const W = box.clientWidth, H = Math.min(420, W), M = {t: 12, r: 12, b: 44, l: 48}, u = I.unit, big = Math.max(...l.pts.flatMap((p) => [Math.abs(p.a), Math.abs(p.b)])) * 1.06, X = (v) => M.l + (W - M.l - M.r) * (v + big) / (2 * big), Y = (v) => H - M.b - (H - M.t - M.b) * (v + big) / (2 * big), most_ = Math.max(...l.pts.map((p) => p.n));
    const T = ticks(-big, big, 5), size = (p) => 3.5 + 6.5 * Math.sqrt(p.n / most_), top = new Set(l.top);
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="${I.name} in ${many}: ${l.pts.length} grounds, older matches against newer. Correlation ${fix(l.r, 2)}.">` +
      T.map((v) => `<line class="${v ? 'g' : 'z'}" x1="${X(v)}" x2="${X(v)}" y1="${M.t}" y2="${H - M.b}"/><line class="${v ? 'g' : 'z'}" x1="${M.l}" x2="${W - M.r}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${X(v)}" y="${H - M.b + 17}" text-anchor="middle">${plus(v, 0)}${u}</text><text x="${M.l - 7}" y="${Y(v) + 4}" text-anchor="end">${plus(v, 0)}${u}</text>`).join('') +
      `<text x="${W - M.r}" y="${H - 6}" text-anchor="end">Older matches →</text><text x="${M.l + 6}" y="${M.t + 10}">↑ Newer matches</text>` +
      [...l.pts].sort((a, b) => top.has(a) - top.has(b) || b.n - a.n).map((p) => `<circle class="gr-dot${top.has(p) ? ' is-top' : ''}" data-p="${l.pts.indexOf(p)}" cx="${X(p.a).toFixed(1)}" cy="${Y(p.b).toFixed(1)}" r="${size(p).toFixed(1)}"/>`).join('') + `</svg><p class="gr-key"><span><i style="background:var(--c1)"></i>The ${l.k} ${I.high} in their older matches</span><span><i style="background:var(--c2)"></i>The rest</span></p>`;
    box.onpointermove = (e) => { const p = e.target.dataset && l.pts[e.target.dataset.p], r = box.getBoundingClientRect(); tip(box, p ? `<b>${esc(p.name)}</b>${p.town && !p.name.includes(p.town) ? `${esc(p.town)}. ` : ''}${p.n} ${many}<br>Older ${plus(p.a, 0)}${u}, newer ${plus(p.b, 0)}${u}` : '', e.clientX - r.left, e.clientY - r.top - 20, W); };
    box.onpointerleave = () => tip(box, '');
    const says = {
      runs: ['Fast grounds stay fast', 'This is the surest thing about a ground. A quick one goes on being quick, though never by quite as much as it first looked.'],
      fours: ['Boundaries belong to the ground', 'Of everything tried here, this lasts best: grounds where the ball often reached the rope go on that way.'],
      spinw: ok ? ['Spin’s Test grounds are real', 'Some Test pitches do favour spinners year after year. With few Tests at each, the ranges are wide.'] : [`In ${many}, spin’s grounds come and go`, 'Once you allow for who is bowling, where spinners took more wickets before says next to nothing about where they will take them next.'],
      late: ['Wear: perhaps, but not proved', 'Pitches do wear. What the matches can’t show is that some grounds wear more than others: there are too few long Tests at each to be sure.'],
      second: ['Second-innings reputations don’t last', 'Grounds known for getting harder, or easier, in the second innings didn’t stay that way.'],
      first: ['Bat-first grounds don’t last', `The side batting first has won ${Math.round(100 * d.meta.rates[fmt].batfirst)} in every 100 ${many}${fmt === 'TEST' ? ', counting a draw as half' : ''}. Where it did much better than that, it was mostly luck, and it didn’t last.`],
      home: ['Fortresses fall', `Home sides win ${Math.round(100 * d.meta.rates[fmt].athome)} in every 100 ${many}${fmt === 'TEST' ? ', counting a draw as half' : ''}, so home is worth something. But take out how good the home side was, and nothing shows one ground is worth more to it than another.`]}[S.idea];
    const U = u ? '%' : '';
    $('idea').innerHTML = `<span class="gr-stamp${ok ? ' is-yes' : ''}">${ok ? 'It lasts: passed the test' : 'No sign it lasts: failed the test'}</span><h3>${says[0]}</h3><p>${says[1]}</p>` +
      `<div class="gr-fall"><div><strong>${plus(l.then, 0)}${U}</strong><span>older matches</span></div><i aria-hidden="true">→</i><div><strong>${plus(l.since, 0)}${U}</strong><span>newer matches</span></div></div>` +
      `<p>That’s what became of the ${l.k} grounds that had been ${I.high}: ${esc(l.top.slice(0, 3).map((p) => (p.town && !p.name.includes(p.town) ? `${p.name} in ${p.town}` : p.name)).join(', '))} and ${l.k - 3} more. Figures are ${I.what}, against the average ground.</p>` +
      `<p class="tc-note">${many}, ${l.pts.length} grounds. From nothing (0) to a perfect match (1), old and new agree by ${fix(l.r, 2)}, and the range is ${fix(l.lo, 2)} to ${fix(l.hi, 2)}.${fmt !== S.fmt ? ' Only Tests last long enough to try this one.' : ''} The dots are plain averages with the players or sides allowed for. The pass or fail comes from the stricter forecasts below.</p>`;
  }

  // ---- averages ----
  function averages() {
    const ball = S.job === 'bowl', testOnly = S.fmt === 'TEST', by = testOnly ? 'rate' : S.fig, av = by === 'av', rows = C.men(men, S.fmt, S.job, by, !!S.way).slice(0, 12), all_ = C.men(men, S.fmt, S.job, by, false), min = d.meta.men[S.fmt][ball ? 1 : 0];
    const fig = av ? 'Average' : ball ? 'Economy rate' : 'Strike rate', bit = av ? 1 : ball ? .1 : 2, moved = all_.filter((r) => Math.abs(r.d) >= bit).length, dp = av ? 1 : ball ? 2 : 1;
    $('by').querySelectorAll('button').forEach((b) => { b.setAttribute('aria-pressed', b.dataset.b === by); b.disabled = testOnly && b.dataset.b === 'av'; if (b.dataset.b === 'rate') b.textContent = ball ? 'Economy' : 'Strike rate'; });
    $('men-title').textContent = `${fig}s the grounds have bent`;
    $('men-note').textContent = `${C.FORMATS[S.fmt]}. What each man’s ${fig.toLowerCase()} would have been on ordinary grounds. It seldom matters much: only ${moved} of ${all_.length} move by ${av ? 'a run' : ball ? 'a tenth of a run an over' : 'two runs per 100 balls'} or more.${testOnly ? ' Test averages aren’t here, because the forecasts of runs a wicket failed in Tests.' : ''}`;
    $('men-heads').innerHTML = `<th scope="col" class="tc-num">#</th><th scope="col">Player</th><th scope="col" class="tc-num gr-xs">Matches</th><th scope="col" class="tc-num">${fig}</th><th scope="col" class="tc-num">On ordinary grounds</th><th scope="col" class="tc-num gr-xs">Change</th><th scope="col" class="gr-xs">Most used ground</th>`;
    $('men').innerHTML = rows.map((r, i) => `<tr><td class="tc-num">${i + 1}</td><td><b>${esc(r.name)}</b></td><td class="tc-num gr-xs">${r.n}</td><td class="tc-num">${fix(r.was, dp)}</td><td class="tc-num gr-big">${fix(r.fair, dp)}<span>±${fix(r.half, dp)}</span></td><td class="tc-num gr-xs">${plus(r.d, dp)}</td><td class="gr-xs">${esc(r.ground)}, ${r.share}% of his balls</td></tr>`).join('') +
      '';
    $('men').insertAdjacentHTML('beforeend', `<tr><td colspan="7" class="gr-wait">Players with at least ${num(min[0])} balls${min[1] ? ` and ${min[1]} ${ball ? 'wickets' : 'dismissals'}` : ''} in these matches.</td></tr>`);
  }

  // ---- proof ----
  function proof() {
    const t = check.totals.T20.new, M = d.meta, f = (k) => fix(t[k][0], 1);
    $('total-says').textContent = `In ${num(t.n)} full first innings since 2022, the forecast missed by ${f('model')} runs on average. The ground’s plain average of past totals, the figure quoted before most matches, missed by ${f('plain')}. That’s worse than ignoring the ground, which missed by ${f('nothing')}. Who bowled how much is taken as known for all of them but the plain average.`;
    const rows = [['model', 'This page'], ['ground', 'The ground’s average, players allowed for'], ['country', 'The country’s average, players allowed for'], ['nothing', 'Players only, no ground'], ['plain', 'The ground’s plain average']];
    $('totals').innerHTML = `<thead><tr><th scope="col">Forecast</th>${Object.keys(C.FORMATS).reverse().map((g) => `<th scope="col" class="tc-num">${g === 'TEST' ? 'Runs a wicket, Tests' : `Total, ${C.FORMATS[g]}`}<small><br>${num(check.totals[g].new.n)} matches</small></th>`).join('')}</tr></thead><tbody>${rows.map(([k, name]) => `<tr><td>${name}</td>${Object.keys(C.FORMATS).reverse().map((g) => { const c = check.totals[g].new, best = Math.min(...rows.map((r) => c[r[0]][0])); return `<td class="tc-num${c[k][0] === best ? ' is-best' : ''}">${fix(c[k][0], g === 'T20' ? 1 : 2)}</td>`; }).join('')}</tr>`).join('')}<tr><td>Verdict</td>${Object.keys(C.FORMATS).reverse().map((g) => `<td class="tc-num">${check.totals[g].passed ? 'passed' : 'failed'}</td>`).join('')}</tr></tbody>`;
    const list = [['runs', 'Runs a ball'], ['fours', 'Boundaries a ball'], ['wickets', 'Wickets a ball'], ['bat', 'Runs a wicket'], ['spinw', 'Spin’s wickets against pace’s'], ['spinr', 'Spin’s runs against pace’s'], ['spin', 'Spin’s runs a wicket against pace’s'], ['neww', 'New ball’s wickets'], ['newr', 'New ball’s runs'], ['new', 'New ball’s runs a wicket'], ['latew', 'Wickets late in a Test'], ['later', 'Runs late in a Test'], ['late', 'Runs a wicket late in a Test'], ['secondw', 'Second innings’ wickets'], ['secondr', 'Second innings’ runs'], ['second', 'Second innings’ runs a wicket'], ['first', 'Batting first and winning'], ['home', 'Winning at home']];
    $('verdicts').innerHTML = `<thead><tr><th scope="col">What was forecast</th>${Object.keys(C.FORMATS).map((g) => `<th scope="col" class="tc-num">${C.FORMATS[g]}</th>`).join('')}</tr></thead><tbody>${list.map(([k, name]) => `<tr><td>${name}</td>${Object.keys(C.FORMATS).map((g) => { const c = check.leanings[`${k}.${g}`]; return `<td class="tc-num${c && c.passed ? ' is-best' : ''}">${c ? `${fix(c.new.model)}% <small>${c.passed ? 'passed' : 'failed'}</small>` : '·'}</td>`; }).join('')}</tr>`).join('')}</tbody>`;
  }
})();
