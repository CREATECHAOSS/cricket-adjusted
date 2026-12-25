// The globe page: buttons, search, the year slider, the card and the table. The sums are in globe-core.js and the drawing in
// globe-scene.js, which is loaded with three.js only if the browser has WebGL. Without it the page keeps everything but the globe.
(function () {
  'use strict';
  const C = window.GlobeCore, URLS = window.GLOBE_DATA, $ = (id) => document.getElementById('gl-' + id), still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const css = (c) => `rgb(${c.map((x) => Math.round(255 * x)).join(',')})`, count = (n, one, many = one + 's') => `${n.toLocaleString('en')} ${n === 1 ? one : many}`;
  const HOME = {lat: 16, lon: 66, zoom: 0};
  const TINT = {Australia: [1, 0.82, 0.25], England: [0.92, 0.95, 1], 'South Africa': [0.3, 0.85, 0.5], 'West Indies': [0.88, 0.32, 0.5], 'New Zealand': [0.62, 0.68, 0.76], India: [0.32, 0.62, 1], Pakistan: [0.2, 0.75, 0.62],
    'Sri Lanka': [0.5, 0.48, 1], Zimbabwe: [1, 0.42, 0.3], Bangladesh: [0.55, 0.88, 0.3], Ireland: [0.6, 1, 0.8], Afghanistan: [0.35, 0.85, 1], 'ICC World XI': [1, 1, 1]};
  let data, land, scene = null, legs, firsts, stats, first, last;
  const S = {by: 'vs', year: 0, g: null, timer: null, sort: 'vs', down: false};

  Promise.all([URLS.grounds, URLS.land].map((u) => fetch(u).then((r) => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); }))).then(start).catch((e) => {
    console.error(e);
    $('app').classList.add('is-flat'); $('count').textContent = ''; $('flat').hidden = false; $('flat').textContent = 'The grounds could not be loaded. Reload the page to try again.';
  });

  function start([d, l]) {
    data = d; land = l; legs = C.tours(d); firsts = C.firsts(d);
    first = +d.meta.first.slice(0, 4); last = +d.meta.last.slice(0, 4); S.year = last;
    const all = C.tally(d), most = Math.max(...all.map((s) => s.tests));
    d.count = all.map((s) => s.tests);
    Object.assign(C.METRICS.tests, {hi: most, ends: ['1', String(most)]});
    Object.assign($('slide'), {min: first, max: last, value: last});
    const lost = d.meta.missing.length, off = d.meta.tests - d.meta.placed;
    $('source').textContent = `Scorecards of ${d.meta.placed.toLocaleString('en')} men’s Tests, ${first} to ${last}: ESPNcricinfo to March 2024, Cricsheet after.` +
      (lost ? ` ${count(lost, 'Test')} since then ${lost === 1 ? 'is' : 'are'} missing from Cricsheet, so ${lost === 1 ? 'it isn’t' : 'they aren’t'} counted here.` : '') + (off ? ` ${count(off, 'Test')} at a ground not yet on the map ${off === 1 ? 'is' : 'are'} left out.` : '');
    $('by').innerHTML = Object.entries(C.METRICS).map(([k, m]) => `<button type="button" data-by="${k}">${m.label}</button>`).join('');
    wire(); show();
    const asked = d.grounds.findIndex((g) => g.id === location.hash.slice(1));
    if (asked >= 0) choose(asked, false);
    draw();
  }

  // ---- the globe, if there can be one ----
  function hasWebGL() {
    try {
      const gl = document.createElement('canvas').getContext('webgl2');
      if (gl) { const x = gl.getExtension('WEBGL_lose_context'); if (x) x.loseContext(); }
      return !!gl;
    } catch (e) { return false; }
  }
  function flat(why) { scene = null; $('app').classList.add('is-flat'); $('flat').hidden = false; $('flat').textContent = why; }
  async function draw() {
    if (!hasWebGL()) return flat('The 3D globe needs WebGL, which this browser has off or lacks. The table below has the same figures.');
    try {
      const load = URLS.load || ((u) => import(new URL(u, document.baseURI).href)), [THREE, maker] = await Promise.all([load(URLS.three), load(URLS.scene)]), canvas = $('canvas');
      scene = maker.createScene({THREE, core: C, canvas, data, land, still, onFrame: names});
      const fit = () => { const b = canvas.getBoundingClientRect(); if (b.width) scene && scene.resize(b.width, b.height, window.devicePixelRatio); };
      fit(); new ResizeObserver(fit).observe(canvas);
      let near = true;
      const run = () => scene && scene.run(near && !document.hidden);
      new IntersectionObserver((e) => { near = e[e.length - 1].isIntersecting; run(); }).observe(canvas);
      document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); run(); });
      canvas.addEventListener('webglcontextlost', () => { stop(); flat('The graphics card dropped the globe. Reload the page to get it back; the table below has the same figures.'); });
      hands(canvas);
      paint(true); scene.choose(S.g); scene.fly(S.g === null ? HOME : close(S.g));
    } catch (e) { console.error(e); flat('The 3D globe could not start. The table below has the same figures.'); }
  }
  function close(i) {                                      // the view of one ground: nearer when another stands beside it
    const g = data.grounds[i], beside = Math.min(...data.grounds.map((o, k) => (k === i ? 9 : C.angle([g.lat, g.lon], [o.lat, o.lon]))));
    return {lat: g.lat, lon: g.lon, zoom: beside < 0.004 ? 1 : beside < 0.02 ? 0.72 : 0.56};
  }
  const marks = () => (scene ? scene.marks() : []);
  const tags = [];
  const keyBox = () => { const k = $('key').getBoundingClientRect(), c = $('canvas').getBoundingClientRect(); return {x: k.left - c.left, y: k.top - c.top, w: k.width, h: k.height}; };   // the legend: no names under it
  let over = null;
  function names() {                                       // names beside the pillars, after every frame
    const box = $('canvas').getBoundingClientRect(), z = scene.view().zoom, most = Math.round((box.width < 700 ? 5 : 9) + 6 * z);
    const weight = (i) => (i === S.g ? 1e6 : i === over ? 1e5 : stats[i].tests), said = (i) => data.grounds[i].name;
    const list = C.labels(marks(), weight, (i) => said(i).length * 6.5 + 12, most, [box.width, box.height], [keyBox()]);
    while (tags.length < list.length) tags.push($('names').appendChild(document.createElement('span')));
    tags.forEach((t, k) => {
      const l = list[k];
      t.hidden = !l;
      if (!l) return;
      if (t.textContent !== said(l.i)) t.textContent = said(l.i);
      t.className = l.i === S.g || l.i === over ? 'is-main' : '';
      t.style.width = l.w + 'px'; t.style.transform = `translate(${l.x.toFixed(1)}px,${l.y.toFixed(1)}px)`;
    });
  }
  function paint(fresh) {                                  // pillars, lit countries and tours
    if (!scene) return;
    const on = new Set(stats.map((s, i) => (s.tests ? data.grounds[i].country : null)));
    scene.show(stats.map((s) => C.pillar(S.by, s)), land.countries.map((c) => on.has(c)));
    const colour = (t) => TINT[data.teams[t].name] || [1, 1, 1], list = [], teams = new Set();
    if (S.g !== null) {
      const g = data.grounds[S.g], from = C.visitors(data, S.g, S.year), top = from.length ? from[0].tests : 1;
      for (const v of from) if (data.teams[v.team].base) { teams.add(v.team); list.push({from: data.teams[v.team].base, to: [g.lat, g.lon], colour: colour(v.team), strength: 0.45 + 0.55 * v.tests / top, wide: 0.7 + 1.1 * v.tests / top, fresh}); }
    } else if ($('tour').checked) {
      for (let k = S.timer ? 2 : 0; k >= 0; k--) for (const a of legs[S.year - k] || []) { if (!k) teams.add(a.team); list.push({from: a.from, to: a.to, colour: colour(a.team), strength: 1 - k / 3, fresh: fresh && !k}); }
    }
    scene.setArcs(list);
    const said = [...teams].map((t) => `<span><i style="background:${css(colour(t))}"></i>${esc(data.teams[t].name)}</span>`).join('');
    $('tours').innerHTML = !said ? '' : `<span>${S.g !== null ? 'Sides that have come here:' : `On tour in ${S.year}:`}</span>${said}`;
  }

  // ---- the page round it ----
  function show(fresh = true) {
    stats = C.tally(data, S.year);
    const M = C.METRICS[S.by], n = stats.filter((s) => s.tests).length, tests = stats.reduce((a, s) => a + s.tests, 0), born = firsts[S.year] || [];
    $('by').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.by === S.by));
    $('year').textContent = S.year; $('slide').value = S.year; $('slide').setAttribute('aria-valuetext', `${S.year}: ${count(tests, 'Test')} at ${count(n, 'ground')}`);
    $('count').textContent = `${count(tests, 'Test')} at ${count(n, 'ground')}`;
    if (S.timer) { if (born.length) $('new').textContent = `${born.length > 1 ? 'First Tests' : 'First Test'} at ${born.map((i) => data.grounds[i].name).join(', ')}`; }
    else $('new').textContent = '';
    $('key').innerHTML = `<b>${M.label}</b><i style="background:linear-gradient(90deg,${[0, 0.17, 0.33, 0.5, 0.67, 0.83, 1].map((t) => css(M.paint(t))).join(',')})"></i><p><span>${M.ends[0]}</span><span>${M.ends[1]}</span></p>${S.by === 'tests' ? '' : `<p>Fewer than ${C.FEW} Tests</p>`}`;
    paint(fresh); card();
    if (!S.timer) { table(); ends(); }
  }
  function card() {
    const box = $('card');
    box.hidden = S.g === null;
    if (S.g === null) return;
    const g = data.grounds[S.g], s = stats[S.g], others = g.names.filter((n) => n !== g.name), away = Math.round(s.vs - 100), past = S.year < last;
    const row = (k, v) => `<dt>${k}</dt><dd>${v}</dd>`, res = [['won', s.won], ['lost', s.lost], ['drew', s.drawn], ['tied', s.tied]].filter((r) => r[1] || r[0] !== 'tied').map((r) => `${r[0]} ${r[1]}`).join(', ');
    const came = C.visitors(data, S.g, S.year).slice(0, 3).map((v) => `${esc(data.teams[v.team].name)} ${v.tests}`).join(', ');
    box.innerHTML = `<button type="button" class="gl-shut" aria-label="Close">×</button><h2>${esc(g.name)}</h2><p class="gl-dim">${esc(g.place)}, ${esc(g.country)}</p>` + (!s.tests ? `<p>No Test here by ${S.year}.</p>` :
      `<p><b>${count(s.tests, 'Test')}</b>, ${s.first === s.last ? s.first : `${s.first} to ${s.last}`}${past ? ` (up to ${S.year})` : ''}</p>` +
      (s.few ? `<p class="gl-warn">Too few Tests to judge the ground by.</p>` : '') +
      `<dl>${row('Runs per wicket', s.avg === null ? '–' : s.avg.toFixed(1))}${row('Against the time', s.vs === null ? '–' : away === 0 ? 'normal' : `${Math.abs(away)}% ${away > 0 ? 'more' : 'fewer'}`)}` +
      `${s.host ? row('Home side', res) : row('Home side', 'never played')}${s.host && s.host < s.tests ? row('Neutral', count(s.tests - s.host, 'Test')) : ''}${came ? row('Most visits', came) : ''}` +
      `${g.runs ? row(past ? 'Most runs, all time' : 'Most runs', `${esc(g.runs[0])}, ${g.runs[1].toLocaleString('en')}`) : ''}${g.wickets ? row(past ? 'Most wickets, all time' : 'Most wickets', `${esc(g.wickets[0])}, ${g.wickets[1]}`) : ''}</dl>` + bars() +
      (g.note ? `<p class="gl-dim">${esc(g.note)}.</p>` : '') + (others.length ? `<p class="gl-dim">Listed as: ${others.map(esc).join('; ')}.</p>` : ''));
    box.querySelector('.gl-shut').onclick = () => { choose(null); if (scene) $('canvas').focus({preventScroll: true}); else $('q').focus(); };
  }
  function bars() {                                        // runs against the time, decade by decade
    const D = C.decades(data, S.g, S.year);
    if (D.length < 3) return '';
    const W = 284, H = 86, w = Math.min(30, W / D.length), y = (v) => 36 - C.clamp(v - 100, -40, 40) * 0.75;
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Runs against the time by decade: ${D.map((d) => `${d.decade}s ${Math.round(d.vs)}`).join(', ')}">` + D.map((d, k) => {
      const a = Math.min(y(100), y(d.vs)), h = Math.max(1.5, Math.abs(y(d.vs) - y(100))), t = C.clamp((d.vs - 80) / 40, 0, 1);
      return `<g opacity="${d.tests < 5 ? 0.4 : 1}"><rect x="${(k * w + 2).toFixed(1)}" y="${a.toFixed(1)}" width="${(w - 4).toFixed(1)}" height="${h.toFixed(1)}" rx="1.5" fill="${css(C.METRICS.vs.paint(t))}"/>${D.length <= 9 || k % 2 === 0 ? `<text x="${(k * w + w / 2).toFixed(1)}" y="82" text-anchor="middle">${String(d.decade).slice(2)}s</text>` : ''}</g>`;
    }).join('') + `<line x1="0" x2="${W}" y1="36" y2="36" stroke="#5A6A88" stroke-dasharray="2 3"/></svg><p class="gl-dim">Runs against the time, by decade. Faint: fewer than 5 Tests.</p>`;
  }
  const COLS = [['name', 'Ground'], ['place', 'Place'], ['tests', 'Tests'], ['first', 'First'], ['last', 'Last'], ['vs', 'Against the time'], ['avg', 'Runs per wicket'], ['home', 'Home wins'], ['draws', 'Draws']];
  function table() {
    const text = S.sort === 'name' || S.sort === 'place', by = (i) => (S.sort === 'name' ? data.grounds[i].name : `${data.grounds[i].country} ${data.grounds[i].place}`);
    const list = text ? C.order(stats, 'tests').sort((a, b) => (S.down ? -1 : 1) * by(a).localeCompare(by(b))) : C.order(stats, S.sort, S.down);
    const n = (v, f) => (v === null ? '–' : f(v)), pc = (v) => Math.round(v) + '%';
    $('head').innerHTML = COLS.map(([k, t], j) => `<th scope="col" data-field="${k}"${j > 1 ? ' class="tc-num"' : ''}${S.sort === k ? ` aria-sort="${S.down ? 'descending' : 'ascending'}"` : ''}><button type="button">${t}</button></th>`).join('');
    $('rows').innerHTML = list.map((i) => {
      const g = data.grounds[i], s = stats[i];
      return `<tr class="${s.few ? 'is-few' : ''}${i === S.g ? ' is-on' : ''}" data-g="${i}"><td><button type="button">${esc(g.name)}</button><small class="gl-at">${esc(g.place)}, ${esc(g.country)}</small></td><td>${esc(g.place)}, ${esc(g.country)}</td><td class="tc-num">${s.tests}</td><td class="tc-num">${s.first}</td><td class="tc-num">${s.last}</td>` +
        `<td class="tc-num">${n(s.vs, Math.round)}</td><td class="tc-num">${n(s.avg, (v) => v.toFixed(1))}</td><td class="tc-num">${n(s.home, pc)}</td><td class="tc-num">${n(s.draws, pc)}</td></tr>`;
    }).join('');
    $('note').textContent = `${S.year < last ? `Tests up to ${S.year}. ` : ''}Against the time: 100 is normal, lower is harder for batters. Grounds with fewer than ${C.FEW} Tests are in grey and come last when sorted by a rate.`;
  }
  function ends() {
    $('ends').innerHTML = C.highlights(stats).map((h) => { const s = stats[h.i], v = h.metric === 'vs' ? `${Math.abs(Math.round(s.vs - 100))}% ${s.vs < 100 ? 'fewer' : 'more'} runs per wicket` : h.metric === 'home' ? `won ${s.won} of ${s.host}` : count(s.tests, 'Test');
      return `<button type="button" data-g="${h.i}" data-by="${h.metric}"><small>${h.say}</small>${esc(data.grounds[h.i].name)}<small>${v}</small></button>`; }).join('');
  }

  // ---- doing things ----
  function choose(i, move = true) {
    stop();
    S.g = i;
    if (i !== null && !stats[i].tests) S.year = last;      // asked for by name before its first Test: go to today
    history.replaceState(null, '', i === null ? location.pathname + location.search : '#' + data.grounds[i].id);
    show();
    $('rows').querySelectorAll('tr').forEach((r) => r.classList.toggle('is-on', +r.dataset.g === i));
    if (i !== null) $('live').textContent = `${data.grounds[i].name}, ${data.grounds[i].place}: ${count(stats[i].tests, 'Test')}`;
    if (scene) { scene.choose(i); if (i !== null) { scene.pulse(i); if (move) scene.fly(close(i)); } else if (scene.view().zoom > 0.3) scene.fly({zoom: 0.12}); }
  }
  function visit(i) { choose(i); const b = $('app').getBoundingClientRect(); if (b.bottom < 200 || b.top > innerHeight - 200) $('app').scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'}); }
  function stop() {
    if (!S.timer) return;
    clearInterval(S.timer); S.timer = null; $('play').textContent = 'Play';
    if (scene) scene.drift(0);
    show(false);
  }
  function play() {
    if (S.timer) return stop();
    if (S.g !== null) choose(null);
    if (S.year >= last) S.year = first - 1;
    $('play').textContent = 'Pause'; $('new').textContent = '';
    if (scene) { scene.fly({zoom: 0}); scene.drift(7); }
    const next = () => { S.year++; show(); if (scene) (firsts[S.year] || []).slice(0, 4).forEach((i) => scene.pulse(i)); if (S.year >= last) stop(); };
    S.timer = setInterval(next, still ? 500 : 270); next();
  }
  function hits() {
    const list = C.search(data, $('q').value);
    $('hits').hidden = !$('q').value.trim();
    $('hits').innerHTML = list.map((i) => `<li><button type="button" data-g="${i}">${esc(data.grounds[i].name)} <small>${esc(data.grounds[i].place)}, ${count(data.count[i], 'Test')}</small></button></li>`).join('') || '<li><small>No Test ground by that name.</small></li>';
    return list;
  }
  const found = (i) => { $('q').value = ''; $('hits').hidden = true; visit(i); };
  const step = (way) => { const on = C.order(stats, 'tests'), k = on.indexOf(S.g); choose(on[S.g === null ? 0 : (k + way + on.length) % on.length]); };

  function wire() {
    const hit = (e, sel) => e.target.closest(sel);
    $('by').onclick = (e) => { const b = hit(e, 'button'); if (b) { S.by = S.sort = b.dataset.by; S.down = S.by !== 'vs' && S.by !== 'avg'; show(false); } };
    $('q').oninput = hits; $('q').onfocus = () => $('q').value && hits();
    $('q').onkeydown = (e) => { if (e.key === 'Enter') { const l = hits(); if (l.length) found(l[0]); } else if (e.key === 'Escape') $('hits').hidden = true; else if (e.key === 'ArrowDown') { const b = $('hits').querySelector('button'); if (b) { b.focus(); e.preventDefault(); } } };
    $('hits').onkeydown = (e) => { const way = {ArrowDown: 1, ArrowUp: -1}[e.key], all = [...$('hits').querySelectorAll('button')]; if (way) { (all[all.indexOf(document.activeElement) + way] || $('q')).focus(); e.preventDefault(); } else if (e.key === 'Escape') { $('hits').hidden = true; $('q').focus(); } };
    $('hits').onclick = (e) => { const b = hit(e, '[data-g]'); if (b) found(+b.dataset.g); };
    document.addEventListener('pointerdown', (e) => { if (!e.target.closest('.gl-find')) $('hits').hidden = true; });
    $('slide').oninput = () => { const y = +$('slide').value; stop(); S.year = y; show(false); };
    $('play').onclick = play; $('tour').onchange = () => paint(true);
    $('in').onclick = () => scene && scene.zoom(0.12); $('out').onclick = () => scene && scene.zoom(-0.12);
    $('head').onclick = (e) => { const t = hit(e, 'th'); if (!t) return; const k = t.dataset.field; S.down = S.sort === k ? !S.down : !['name', 'place', 'vs', 'avg', 'first'].includes(k); S.sort = k; table(); $('head').querySelector(`[data-field="${k}"] button`).focus(); };
    $('rows').onclick = (e) => { const b = hit(e, 'button'); if (b) visit(+b.closest('tr').dataset.g); };
    $('ends').onclick = (e) => { const b = hit(e, 'button'); if (b) { S.by = b.dataset.by; visit(+b.dataset.g); } };
  }
  function hands(canvas) {                                 // mouse, touch and keys on the globe
    const held = new Map();
    let moved = 0, speed = [0, 0], when = 0;
    const at = (e) => { const b = canvas.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
    const under = (e) => C.pick(marks(), ...at(e), e.pointerType === 'touch' ? 28 : 14);
    canvas.addEventListener('pointerdown', (e) => {
      if (e.button) return;
      held.set(e.pointerId, at(e)); if (held.size === 1) { moved = 0; speed = [0, 0]; when = e.timeStamp; }
      if (canvas.setPointerCapture) canvas.setPointerCapture(e.pointerId);
      scene.drift(0); canvas.classList.add('is-held');
    });
    canvas.addEventListener('pointermove', (e) => {
      if (!scene) return;
      const was = held.get(e.pointerId), p = at(e);
      if (!was) { if (e.pointerType !== 'touch') { over = under(e); scene.hover(over); canvas.classList.toggle('is-over', over !== null); } return; }
      const dx = p[0] - was[0], dy = p[1] - was[1];
      if (held.size === 1) { moved += Math.hypot(dx, dy); if (moved > 5) { scene.turn(dx, dy); const dt = Math.max(1, e.timeStamp - when) / 1000; speed = [dx / dt, dy / dt].map((v, k) => 0.6 * v + 0.4 * speed[k]); } }
      else {
        const other = [...held].find(([id]) => id !== e.pointerId)[1], a = Math.hypot(was[0] - other[0], was[1] - other[1]), b = Math.hypot(p[0] - other[0], p[1] - other[1]);
        moved = 99; speed = [0, 0]; scene.turn(dx / 2, dy / 2); if (a > 10 && b > 10) scene.zoom(Math.log(b / a) * 0.3);
      }
      when = e.timeStamp; held.set(e.pointerId, p);
    });
    const up = (e) => {
      if (!held.delete(e.pointerId) || held.size) return;
      canvas.classList.remove('is-held');
      if (!scene || e.type === 'pointercancel') return;
      if (moved <= 5) { const i = under(e); if (i !== null) choose(i); }
      else if (e.timeStamp - when < 60) scene.throw(...speed);
    };
    canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up);
    canvas.addEventListener('pointerleave', () => { if (over !== null) { over = null; if (scene) scene.hover(null); } });
    // The wheel zooms once the globe has been clicked, or with Ctrl held; otherwise the page scrolls past it as usual.
    canvas.addEventListener('wheel', (e) => { if (scene && (e.ctrlKey || document.activeElement === canvas) && scene.zoom(-Math.sign(e.deltaY) * Math.min(0.06, Math.abs(e.deltaY) * (e.ctrlKey ? 0.006 : 0.0007)))) e.preventDefault(); }, {passive: false});
    canvas.addEventListener('keydown', (e) => {
      if (!scene || e.ctrlKey || e.metaKey || e.altKey) return;
      const turn = {ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60]}[e.key];
      if (turn) scene.turn(...turn);
      else if (e.key === '+' || e.key === '=') scene.zoom(0.08);
      else if (e.key === '-') scene.zoom(-0.08);
      else if (e.key === 'n' || e.key === 'N') step(1);
      else if (e.key === 'p' || e.key === 'P') step(-1);
      else if (e.key === 'Escape' && S.g !== null) choose(null);
      else return;
      e.preventDefault();
    });
  }
})();
