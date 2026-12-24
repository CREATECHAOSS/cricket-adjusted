// The galaxy page: search, card, stops, teams, the journey through time, keyboard and the table. Rules: assets/galaxy-core.js. Drawing:
// assets/galaxy-scene.js, loaded with three.js only when the browser has WebGL; without it the table says the same things.
(async function () {
  'use strict';
  const C = window.GalaxyCore, $ = (id) => document.getElementById(id), SRC = window.GALAXY_DATA;
  const stage = $('gx-stage'), canvas = $('gx-sky'), names = $('gx-names'), ring = $('gx-ring'), card = $('gx-card'), note = $('gx-note'), slide = $('gx-slide');
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const el = (tag, cls, text, more = {}) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; for (const [k, v] of Object.entries(more)) e.setAttribute(k, v); return e; };
  const button = (cls, text, act, more) => { const b = el('button', cls, text, {type: 'button', ...more}); b.addEventListener('click', act); return b; };

  let g;
  try {
    const r = await fetch(SRC.players);
    if (!r.ok) throw new Error(r.status);
    g = C.load(await r.json());
  } catch (e) { off('The players could not be loaded. Reload the page to try again.'); return; }

  function off(why) { stage.classList.add('is-off'); $('gx-off').hidden = false; $('gx-off').textContent = why; }

  // ---------- the table ----------
  let scene = null;
  const list = {text: '', team: '', sort: 'total', dir: -1, shown: 100};
  const HEAD = [['Player', 'name'], ['Team'], ['Years', 'first'], ['Tests', 'tests', 1], ['Batting', 'bat', 1], ['Bowling', 'bowl', 1], ['Together', 'total', 1], ['Runs (average)', 'runs', 1], ['Wickets (average)', 'wkts', 1], ['More']];
  function drawTable() {
    const rows = C.rows(g, list), tr = el('tr');
    HEAD.forEach(([label, key, num]) => {
      const th = el('th', num ? 'tc-num' : '', label, {scope: 'col'});
      if (key) { th.dataset.field = key; th.tabIndex = 0; if (key === list.sort) th.setAttribute('aria-sort', list.dir > 0 ? 'ascending' : 'descending'); }
      tr.append(th);
    });
    $('gx-head').replaceChildren(tr);
    $('gx-body').replaceChildren(...rows.slice(0, list.shown).map((p) => {
      const row = el('tr'), name = el('td'), more = el('td'), to = C.playerLink(p);
      if (scene) name.append(button('tc-btn tc-btn-ghost', p.name, () => { stage.scrollIntoView({behavior: calm.matches ? 'auto' : 'smooth'}); select(p); canvas.focus({preventScroll: true}); }, {'aria-label': `Fly to ${p.name}`}));
      else name.textContent = p.name;
      if (p.lab) more.append(el('a', '', 'Player page', {href: to.href, 'aria-label': `${p.name}: player page`}));
      const num = (t) => el('td', 'tc-num', t), of = (n, avg) => (n ? C.count(n) + (avg == null ? '' : ` (${avg.toFixed(2)})`) : '0');
      row.append(name, el('td', '', p.teams.join(', ')), el('td', '', C.years(p)), num(p.tests), num(C.signed(p.bat)), num(C.signed(p.bowl)), num(C.signed(p.total)), num(of(p.runs, p.avg)), num(of(p.wkts, p.bowl_avg)), more);
      return row;
    }));
    $('gx-foot').textContent = rows.length ? `${C.count(rows.length)} players; showing ${C.count(Math.min(list.shown, rows.length))}. Batting, bowling and together are runs a Test compared with the rest of the match.` : `No one with ${g.meta.min_tests} or more Tests matches.`;
    $('gx-more').hidden = rows.length <= list.shown;
  }
  const controls = $('gx-controls');
  controls.elements.team.append(...g.teams.map((t) => new Option(t.name, t.name)));
  controls.addEventListener('submit', (e) => e.preventDefault());
  controls.addEventListener('input', () => { list.text = controls.elements.text.value; list.team = controls.elements.team.value; list.shown = 100; drawTable(); });
  $('gx-more').addEventListener('click', () => { list.shown += 100; drawTable(); });
  const sortBy = (e) => {
    const key = e.target.closest('th[data-field]')?.dataset.field;
    if (!key) return false;
    if (list.sort === key) list.dir = -list.dir; else { list.sort = key; list.dir = key === 'name' || key === 'first' ? 1 : -1; }
    list.shown = 100; drawTable();
    $('gx-head').querySelector(`[data-field="${key}"]`).focus();
    return true;
  };
  $('gx-head').addEventListener('click', sortBy);
  $('gx-head').addEventListener('keydown', (e) => { if ((e.key === 'Enter' || e.key === ' ') && sortBy(e)) e.preventDefault(); });

  // ---------- can it be drawn? ----------
  const NO_3D = 'This browser can’t draw the 3D sky. The table below has every player and the same figures.';
  const handlers = {frame, moved, lost() { scene = null; off(NO_3D); drawTable(); }};
  const view = {year: null, team: null, pick: null};
  let seen = [], cam = null, playing = false, want = null;                       // want: the year the camera is heading for
  try {
    const probe = document.createElement('canvas').getContext('webgl2');
    if (!probe) throw new Error('no WebGL');
    probe.getExtension('WEBGL_lose_context')?.loseContext();
    const T = await import(new URL(SRC.three, document.baseURI).href);
    scene = window.GalaxyScene.make(T, canvas, g, handlers);
  } catch (e) { handlers.lost(); return; }
  drawTable();
  slide.min = g.first; slide.max = g.last; slide.value = g.first;

  // ---------- every frame: names, axes and the ring, as page text over the canvas ----------
  const pool = [];
  function write(marks) {
    marks.forEach((m, i) => {
      const s = pool[i] || (pool[i] = names.appendChild(el('span')));
      if (s.textContent !== m.text) s.textContent = m.text;
      if (s.className !== m.cls) s.className = m.cls;
      s.style.transform = `translate(${m.x.toFixed(1)}px,${m.y.toFixed(1)}px)`; s.hidden = false;
    });
    for (let i = marks.length; i < pool.length; i++) pool[i].hidden = true;
  }
  // Where the controls are, so nothing is written behind them. Measured when one changes size, not on every frame.
  const solid = [...stage.querySelectorAll('.gx-top, .gx-dock, .gx-zoom, .gx-card')];
  let taken = null;
  function room() {
    const o = stage.getBoundingClientRect();
    return solid.map((e) => e.getBoundingClientRect()).filter((r) => r.width).map((r) => ({x: r.left - o.left - 6, y: r.top - o.top - 4, w: r.width + 12, h: r.height + 8}));
  }
  if ('ResizeObserver' in window) { const watch = new ResizeObserver(() => { taken = null; }); [stage, ...solid].forEach((e) => watch.observe(e)); }
  let hover = null;
  function frame(now, w, h) {
    cam = now; seen = C.onScreen(g.players, cam, w, h);
    if (!taken) taken = room();
    const words = C.axes(g, cam, w, h, taken), said = C.labels(seen, view, w, h, w < 700 ? 9 : 18, taken.concat(words.filter((a) => a.kind === 'axis').map((a) => a.box)));      // a year gives way to a name
    const marks = words.filter((a) => !said.some((l) => C.clash(l, a.box))).map((a) => ({text: a.text, cls: `is-${a.kind}`, x: a.box.x, y: a.box.y}));
    if (hover && !said.some((l) => l.p === hover)) { const s = seen.find((q) => q.p === hover); if (s) marks.push({text: hover.name, cls: 'is-pick', x: Math.min(s.x + 14, w - 150), y: s.y - 9}); }
    write(marks.concat(said.map((l) => ({text: l.p.name, cls: l.p === view.pick || l.p === hover ? 'is-pick' : 'is-name', x: l.x, y: l.y}))));
    const at = view.pick && seen.find((s) => s.p === view.pick);
    ring.hidden = !at;
    if (at) { ring.style.transform = `translate(${at.x.toFixed(1)}px,${at.y.toFixed(1)}px)`; ring.style.setProperty('--r', `${Math.min(at.r, 40) + 9}px`); }
  }

  // ---------- flying ----------
  const narrow = () => scene.size()[0] < 700, aspect = () => { const [w, h] = scene.size(); return w / h; };
  function flyTo(to, then) {
    want = null;
    if (calm.matches) { scene.put(to); scene.run(() => false); if (then) then(); return; }
    const path = C.flight(scene.read(), to);
    let t0 = null;
    scene.run((now) => {
      if (t0 == null) t0 = now;
      const t = (now - t0) / path.ms;
      scene.put(path.at(t));
      if (t < 1) return true;
      if (then) { then(); return true; }                                         // `then` may have set the next leg going
      return false;
    });
  }
  // The reader took the controls: stop flying, keep what is lit.
  function moved() { want = null; if (playing) stopPlaying(); scene?.run(null); }

  function say(...parts) { note.replaceChildren(...parts.map((p) => (Array.isArray(p) ? el('b', '', p[0]) : p))); }
  function idleNote() {
    if (view.team) {
      const t = g.teams.find((q) => q.name === view.team), line = C.constellation(g.players, view.team), last = line[line.length - 1];
      say([view.team], `: ${C.count(t.n)} players. The line joins the best of each decade, from `, [line[0].name], ' to ', [last.name], '.');
    } else say([`${C.count(g.players.length)} players`], `, ${g.first} to ${g.last}. Click a star, or fly through time.`);
  }
  function showYear(year) {
    const y = C.yearNote(g, year), out = $('gx-year');
    slide.value = y.year; slide.setAttribute('aria-valuetext', `${y.year}: ${y.text}`);
    out.hidden = false; $('gx-every').hidden = false;
    if (out.textContent === `${y.year}`) return;
    out.textContent = y.year;
    say([y.text], ...(y.best.length ? [`. ${C.count(y.playing)} of these players were in their Test careers. Furthest ahead: ${y.best.map((p) => p.name).join(', ')}.`] : ['.']));
  }
  function clearYear() {
    stopPlaying(); want = null; view.year = null;
    $('gx-year').hidden = true; $('gx-year').textContent = ''; $('gx-every').hidden = true;
  }

  // ---------- the journey ----------
  const go = $('gx-go'), PACE = 2.1;                                             // years a second
  let ticking = 0;
  function stopPlaying() { playing = false; clearInterval(ticking); go.textContent = 'Fly through time'; note.setAttribute('role', 'status'); }
  function atYear(year) { view.year = year; showYear(year); scene.show(view); scene.put(C.atYear(year, aspect())); }
  function play() {
    const from = view.year == null || view.year >= g.last ? g.first : view.year;
    closeCard(); playing = true; go.textContent = 'Pause'; note.removeAttribute('role');       // not read aloud every year
    if (calm.matches) {                                                          // no gliding: ten years at a time
      atYear(from);
      ticking = setInterval(() => { const next = Math.min(Math.floor(view.year / 10) * 10 + 10, g.last); atYear(next); if (next >= g.last) stopPlaying(); }, 3500);
      return;
    }
    view.year = from; scene.show(view); showYear(from);
    flyTo(C.atYear(from, aspect()), () => {
      let was = null;
      scene.run((now) => {
        if (!playing) return false;
        const dt = was == null ? 0 : Math.min(now - was, 100) / 1000;             // a hidden tab doesn't skip years
        was = now;
        atYear(Math.min(view.year + PACE * dt, g.last));
        if (view.year < g.last) return true;
        stopPlaying(); return false;
      });
    });
  }
  go.addEventListener('click', () => { if (playing) { stopPlaying(); scene.run(null); } else play(); });
  slide.addEventListener('input', () => {
    const to = +slide.value, fresh = view.year == null;
    closeCard(); stopPlaying();
    if (calm.matches) { atYear(to); return; }
    if (fresh) { view.year = to; scene.show(view); showYear(to); flyTo(C.atYear(to, aspect())); return; }
    if (want == null) {
      want = to;
      let was = null;
      scene.run((now) => {
        if (want == null) return false;
        const k = 1 - Math.exp(-(was == null ? 16 : Math.min(now - was, 100)) / 130), left = want - view.year;
        was = now;
        atYear(Math.abs(left) < 0.05 ? want : view.year + left * k);
        slide.value = want;                                                      // the thumb stays where it was put
        if (view.year !== want) return true;
        want = null; return false;
      });
    } else want = to;
  });
  $('gx-every').addEventListener('click', everyone);
  if ('IntersectionObserver' in window) new IntersectionObserver((e) => { if (playing && !e[e.length - 1].isIntersecting) { stopPlaying(); scene.run(null); } }).observe(stage);

  // ---------- one player ----------
  const stops = C.stops(g);
  function address(p) {
    const url = new URL(location.href);
    if (p) url.searchParams.set('star', p.slug); else url.searchParams.delete('star');
    history.replaceState(null, '', url);
    return url.href;
  }
  function closeCard() {
    if (!view.pick) return;
    view.pick = null; card.hidden = true; stage.classList.remove('has-card'); scene.lift(0); address(null); press(); scene.show(view);
  }
  function openCard(p, why) {
    const f = C.facts(g, p), dl = el('dl'), row = el('div', 'gx-row'), told = el('p', '', '', {role: 'status'});
    for (const [label, d] of [['Batting', f.bat], ['Bowling', f.bowl]]) {
      const box = el('div');
      box.append(el('dt', '', label), el('dd', 'is-value', d.value), el('dd', 'is-small', [d.career, d.place].filter(Boolean).join(' · ')));
      dl.append(box);
    }
    row.append(el('a', 'gx-btn', f.link.text, {href: f.link.href}), button('gx-btn', 'Copy link', async () => {
      const url = address(p);
      try { await navigator.clipboard.writeText(url); told.textContent = 'Link copied.'; } catch (e) { told.textContent = 'The link is in the address bar.'; }
    }));
    const parts = [el('h2', '', f.name), el('p', '', f.line)];
    if (why) parts.push(el('p', 'gx-why', why));
    parts.push(dl, el('p', '', 'Runs a Test compared with the rest of the match. 0 is average.'), row, told, button('gx-shut', '×', () => { closeCard(); canvas.focus({preventScroll: true}); }, {'aria-label': 'Close'}));
    parts[parts.length - 4].style.marginBottom = '12px';
    card.replaceChildren(...parts); card.hidden = false; stage.classList.add('has-card');
  }
  function select(p, why) {
    clearYear();
    view.pick = p;
    if (view.team && !p.teams.includes(view.team)) view.team = null;
    idleNote(); openCard(p, why); address(p); press(); scene.show(view);
    scene.lift(narrow() ? 0.2 : 0);
    flyTo(C.closeUp(g, p));
  }
  function everyone() { closeCard(); clearYear(); idleNote(); press(); scene.show(view); flyTo(C.overview(g, aspect())); }

  // ---------- buttons ----------
  const stopButtons = stops.map((s) => button('gx-btn', s.label, () => (s.p ? select(s.p, s.why) : everyone())));
  $('gx-stops').append(...stopButtons);
  const teamButtons = g.teams.map((t) => {
    const b = button('gx-btn', '', () => {
      view.team = view.team === t.name ? null : t.name;
      if (view.pick && view.team && !view.pick.teams.includes(view.team)) closeCard();
      press(); if (view.year == null) idleNote();
      scene.show(view);
    }, {'aria-pressed': 'false'});
    const dot = el('i'); dot.style.setProperty('--c', t.colour);
    b.append(dot, t.name);
    return b;
  });
  $('gx-teams').append(...teamButtons);
  function press() { teamButtons.forEach((b, i) => b.setAttribute('aria-pressed', String(g.teams[i].name === view.team))); }
  $('gx-in').addEventListener('click', () => { moved(); scene.zoom(0.7); });
  $('gx-out').addEventListener('click', () => { moved(); scene.zoom(1.4); });

  // ---------- pointer and keys on the sky ----------
  // The wheel zooms only once the sky has been clicked, so the page still scrolls past it.
  canvas.addEventListener('focus', () => { scene.controls.enableZoom = true; });
  canvas.addEventListener('blur', () => { scene.controls.enableZoom = false; });
  let down = null;
  const spot = (e) => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  canvas.addEventListener('pointerdown', (e) => {
    canvas.focus({preventScroll: true});
    down = down && e.pointerType === 'touch' && !e.isPrimary ? {id: null} : {id: e.pointerId, x: e.clientX, y: e.clientY};       // a second finger is a pinch
  });
  canvas.addEventListener('pointerup', (e) => {
    const d = down; if (!d || d.id !== e.pointerId) return;
    down = null;
    if (Math.hypot(e.clientX - d.x, e.clientY - d.y) > 7) return;
    const p = C.hit(seen, ...spot(e), e.pointerType === 'touch' ? 24 : 12, view);
    if (p) select(p); else closeCard();
  });
  canvas.addEventListener('pointercancel', () => { down = null; });
  let looking = 0;
  canvas.addEventListener('pointermove', (e) => {
    if (e.pointerType === 'touch' || e.buttons || looking) return;
    looking = requestAnimationFrame(() => {
      looking = 0;
      const p = C.hit(seen, ...spot(e), 10, view);
      if (p !== hover) { hover = p; canvas.classList.toggle('is-star', !!p); scene.draw(); }
    });
  });
  canvas.addEventListener('pointerleave', () => { if (hover) { hover = null; canvas.classList.remove('is-star'); scene.draw(); } });
  canvas.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const turn = {ArrowLeft: [-0.12, 0], ArrowRight: [0.12, 0], ArrowUp: [0, 0.1], ArrowDown: [0, -0.1]}[e.key], zoom = {'+': 0.8, '=': 0.8, '-': 1.25, _: 1.25}[e.key], by = {',': -1, '.': 1}[e.key];
    if (turn) { moved(); scene.turn(...turn); } else if (zoom) { moved(); scene.zoom(zoom); } else if (by) select(C.step(g, view.pick, by, view.team));
    else if (e.key === 'Escape') { if (view.pick) closeCard(); else everyone(); } else return;
    e.preventDefault();
  });
  card.addEventListener('keydown', (e) => { if (e.key === 'Escape') { closeCard(); canvas.focus({preventScroll: true}); } });

  // ---------- search ----------
  const q = $('gx-q'), hits = $('gx-hits');
  let found = [], on = -1;
  function shut() { hits.hidden = true; q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); }
  function mark(i) {
    on = i;
    [...hits.children].forEach((li, k) => li.setAttribute('aria-selected', String(k === i)));
    if (i < 0) { q.removeAttribute('aria-activedescendant'); return; }
    q.setAttribute('aria-activedescendant', hits.children[i].id); hits.children[i].scrollIntoView?.({block: 'nearest'});
  }
  function look() {
    found = C.search(g.players, q.value);
    if (!C.fold(q.value)) { shut(); return; }
    hits.replaceChildren(...(found.length ? found.map((p, i) => {
      const li = el('li', '', null, {role: 'option', id: `gx-hit-${i}`, 'aria-selected': 'false'});
      li.append(el('span', '', p.name), el('small', '', `${p.team}, ${C.years(p)}`));
      li.addEventListener('pointerdown', (e) => e.preventDefault());              // keeps the box focused until the click lands
      li.addEventListener('click', () => choose(p));
      return li;
    }) : [el('li', 'is-none', `No one with ${g.meta.min_tests} or more Tests matches.`, {role: 'option', 'aria-disabled': 'true', 'aria-selected': 'false'})]));
    hits.hidden = false; q.setAttribute('aria-expanded', 'true'); mark(found.length ? 0 : -1);
  }
  function choose(p) { q.value = ''; shut(); q.blur(); select(p); }
  q.addEventListener('input', look);
  q.addEventListener('focus', () => { if (q.value) look(); });
  q.addEventListener('blur', shut);
  q.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { if (found.length && !hits.hidden) mark((on + (e.key === 'ArrowDown' ? 1 : -1) + found.length) % found.length); }
    else if (e.key === 'Enter') { if (found[on] && !hits.hidden) choose(found[on]); }
    else if (e.key === 'Escape') { if (hits.hidden) q.value = ''; shut(); } else return;
    e.preventDefault();
  });

  // ---------- start ----------
  if ('ResizeObserver' in window) new ResizeObserver(() => { if (scene) scene.resize(); }).observe(stage); else addEventListener('resize', () => scene?.resize());
  idleNote(); press(); scene.show(view);
  const asked = g.slugs.get(new URLSearchParams(location.search).get('star') || '');
  scene.put(C.overview(g, aspect()));
  if (asked) select(asked);
})();
