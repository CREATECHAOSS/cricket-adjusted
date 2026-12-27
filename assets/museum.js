// The Long Room's page: walking, looking, the card, the plan and the tour. The floor plan and the steps are in museum-core.js, the shapes in
// museum-build.js and the drawing in museum-scene.js, which load with three.js only if the browser has WebGL. The words come from the list of rooms
// further down the page, which build.py writes from data/museum/museum.json and which is all there is without WebGL.
(function () {
  'use strict';
  const C = window.MuseumCore, URLS = window.MUSEUM_DATA, $ = (id) => document.getElementById('mu-' + id), still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const make = (tag, text, more) => { const e = Object.assign(document.createElement(tag), more); if (text !== undefined) e.textContent = text; return e; }, many = (n, one) => `${n.toLocaleString('en')} ${one}${n === 1 ? '' : 's'}`;
  const app = $('app'), stage = $('stage'), canvas = $('canvas'), card = $('card'), load = URLS.load || ((u) => import(new URL(u, document.baseURI).href));
  let plan, walls, scene = null, view, aspect = 1.6, walk = null, chosen = null, here = null, tour = null, id = 0, last = 0, live = true, strip = [], spin = 0, slowly = [];
  const keys = new Set();

  // ---------- without the 3D rooms ----------
  function hasWebGL() {
    try { const gl = document.createElement('canvas').getContext('webgl2'); if (gl) { const x = gl.getExtension('WEBGL_lose_context'); if (x) x.loseContext(); } return !!gl; } catch (e) { return false; }
  }
  const spot = (hash) => { const h = decodeURIComponent(hash.slice(1)); return h && (document.getElementById(`x-${h}`) || document.getElementById(`room-${h}`)); };
  function flat(why) { stopTour(); cancelAnimationFrame(id); scene = null; app.classList.remove('is-on'); app.classList.add('is-flat'); $('flat').textContent = why; for (const d of document.querySelectorAll('.mu-room')) d.open = true; const to = spot(location.hash); if (to) to.scrollIntoView(); }
  if (!hasWebGL()) return flat('The rooms need WebGL, which this browser has off or lacks. Everything in them is listed below.');
  if (still) {                                             // the reader asked for less movement: 3D only if they want it, and then without gliding
    flat('Your device asks for less movement, so the rooms are listed below. ');
    const b = make('button', 'Open the 3D rooms', {type: 'button', className: 'mu-main'});
    b.addEventListener('click', start, {once: true}); $('flat').append(b);
  } else start();

  async function start() {
    app.classList.remove('is-flat'); app.classList.add('is-on');
    try {
      const get = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); });
      const [museum, w, THREE, maker, drawer] = await Promise.all([get(URLS.museum), get(URLS.walls), load(URLS.three), load(URLS.build), load(URLS.scene)]);
      walls = w; plan = C.plan(museum);
      const phone = Math.min(innerWidth, innerHeight) < 620 || matchMedia('(pointer: coarse)').matches;
      let shared = null;                                   // the shapes, light and reflections of the rooms made in Blender
      const image = (u) => new Promise((yes, no) => { const i = new Image(); i.onload = () => yes(i); i.onerror = () => no(new Error(u)); i.src = u; });
      const fetchRoom = (key, ask) => { const f = (URLS.rooms || {})[key]; if (ask) return !!f; shared = shared || get(URLS.shared); return Promise.all([get(f.data), shared, image(f.light), image(f.env)]).then(([data, all, light, env]) => ({data, shared: all, light, env})); };
      scene = drawer.createScene({THREE, core: C, maker, canvas, plan, walls, phone, fetchRoom});
      const fit = () => { const b = canvas.getBoundingClientRect(); if (!b.width || !scene) return; aspect = b.width / b.height; scene.resize(b.width, b.height, devicePixelRatio); ask(); drawPlan(); };
      const asked = C.find(plan, decodeURIComponent(location.hash.slice(1)));
      fit(); view = asked ? (asked.e ? C.viewOf(plan, asked.e, aspect) : C.entry(plan, asked.space, aspect)) : C.entry(plan, plan.spaces[0], aspect);
      new ResizeObserver(fit).observe(canvas);
      let near = true; const run = () => { live = near && !document.hidden; if (live) ask(); };
      new IntersectionObserver((e) => { near = e[e.length - 1].isIntersecting; run(); }).observe(canvas);
      document.addEventListener('visibilitychange', run);
      canvas.addEventListener('webglcontextlost', () => flat('The graphics card dropped the rooms. Reload the page to get them back. Everything in them is listed below.'));
      await scene.load(plan.spaces.indexOf(C.at(plan, view.z)));
      hands(); buttons();
      scene.draw(view); arrive(asked && asked.e); app.classList.add('is-ready');
      if (asked) app.scrollIntoView({block: 'start'});
      addEventListener('hashchange', () => { const to = C.find(plan, decodeURIComponent(location.hash.slice(1))); if (to) go(to.space, to.e); });
      open();
    } catch (e) { console.error(e); flat('The 3D rooms could not open. Everything in them is listed below.'); }
  }
  // Rooms are built one at a time while nothing moves, the nearest first, so the doors open on finished rooms
  function open() {
    const i = scene ? nextRoom() : -1;
    if (i < 0) return;
    scene.load(i).then(() => setTimeout(() => { if (!scene) return; if (!walk && !keys.size && live) { scene.raise(i); ask(); } open(); }, 90));
  }
  function nextRoom() { const at = plan.spaces.indexOf(C.at(plan, view.z)); let best = -1; plan.spaces.forEach((s, i) => { if (!scene.ready(i) && (best < 0 || far(i, at) < far(best, at))) best = i; }); return best; }
  const far = (i, at) => (i >= at ? i - at : 2 * (at - i));

  // ---------- frames ----------
  const ask = () => { if (scene && live && !id) id = requestAnimationFrame(tick); };
  function tick(time) {
    id = 0;
    if (!scene || !live) return;
    const dt = last ? Math.min(0.12, (time - last) / 1000) : 0.016;
    let busy = false;
    if (walk) { const t = walk.t + dt * 1000 / walk.path.ms, to = walk.path.at(Math.min(1, t)); if (entered(to)) { walk.t = t; view = to; } busy = true; if (walk.t >= 1) { const done = walk.done; walk = null; done(); } }
    else if (keys.size) { step(dt); busy = true; }
    else if (Math.abs(spin) > 0.02) { view = {...view, yaw: view.yaw + spin * dt}; spin *= Math.exp(-dt * 5); busy = true; }
    else spin = 0;
    scene.draw(view);
    if (last && busy) pace((time - last));
    last = busy ? time : 0;
    say(); tags();
    if (busy) ask();
  }
  // A visitor waits in the doorway if the next room's files are still on their way
  function entered(v) { const i = plan.spaces.indexOf(C.at(plan, v.z)); if (scene.ready(i) || scene.raise(i)) return true; scene.load(i); return false; }
  // A slow graphics card loses the reflections first, then some sharpness
  function pace(ms) {
    slowly.push(ms); if (slowly.length < 40) return;
    const mean = slowly.sort((a, b) => a - b)[20]; slowly = [];
    if (mean < 34) return;
    if (scene.slow()) scene.plain(); else { const b = canvas.getBoundingClientRect(); scene.resize(b.width, b.height, Math.max(0.75, devicePixelRatio * 0.6)); }
  }

  // ---------- going somewhere ----------
  function go(space, e, then) {
    const to = e ? C.viewOf(plan, e, aspect) : C.entry(plan, space, aspect), path = C.walk(plan, view, to), after = () => { view = to; arrive(e); if (then) then(); };
    spin = 0; keys.clear(); shut(false);
    const there = plan.spaces.indexOf(space), land = () => { if (!scene) return; scene.raise(there); after(); ask(); requestAnimationFrame(() => stage.classList.remove('is-far')); };
    if (still) { walk = null; if (scene.ready(there)) land(); else scene.load(there).then(land); return; }
    if (!path.far) { walk = {path, t: 0, done: after}; ask(); return; }
    walk = null; stage.classList.add('is-far');                                  // a long way off: the lights go down, and come up there
    Promise.all([scene.load(there), new Promise((ok) => setTimeout(ok, 320))]).then(land);
  }
  function arrive(e) {
    if (e) show(e); say(true);
    const hash = e ? `#${e.id}` : here && here.kind !== 'yard' ? `#${here.id}` : '';
    if (location.hash !== hash) history.replaceState(null, '', hash || location.pathname + location.search);
  }
  function step(dt) {                                      // arrow keys or WASD
    const on = (...k) => k.some((x) => keys.has(x)), ahead = (on('arrowup', 'w') ? 1 : 0) - (on('arrowdown', 's') ? 1 : 0), side = (on('d') ? 1 : 0) - (on('a') ? 1 : 0), turn = (on('arrowright', 'e') ? 1 : 0) - (on('arrowleft', 'q') ? 1 : 0), v = 3.6 * dt * (keys.has('shift') ? 2 : 1);
    const yaw = view.yaw + turn * 1.7 * dt, dx = (Math.sin(yaw) * ahead + Math.cos(yaw) * side) * v, dz = (-Math.cos(yaw) * ahead + Math.sin(yaw) * side) * v, next = C.step(plan, view, {x: view.x + dx, z: view.z + dz}), to = entered(next) ? next : {};
    view = {...view, ...to, yaw, y: C.EYE, pitch: view.pitch * Math.exp(-dt * (ahead || side ? 1.2 : 0))};
    if ((ahead || side) && chosen) shut();
  }
  const space = () => C.at(plan, view.z), beside = (d) => plan.spaces[C.clamp(plan.spaces.indexOf(space()) + d, 0, plan.spaces.length - 1)];
  // The rooms, if the page has scrolled past them
  function inSight() { const r = stage.getBoundingClientRect(); if (r.top < -40 || r.top > innerHeight * 0.36 || r.top + Math.min(r.height, 420) > innerHeight) app.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'}); }
  function nextThing(d) {
    inSight();
    const list = plan.exhibits, s = space(); let i = chosen && chosen.id ? list.indexOf(chosen) + d : list.findIndex((e) => e.room === s) + (d < 0 ? -1 : 0);
    if (i < 0) { const n = plan.spaces.indexOf(s); i = d > 0 ? list.findIndex((e) => plan.spaces.indexOf(e.room) >= n) : 0; }
    const e = list[C.clamp(i, 0, list.length - 1)]; go(e.room, e);
  }

  // ---------- what the page says ----------
  function say(force) {                                    // which room this is
    const s = space();
    if (s !== here || force) {
      here = s;
      const r = s.data, words = s.kind === 'yard' ? ['', 'The front door', ''] : s.kind === 'room' ? [`Room ${s.n + 1} of ${plan.rooms.length}`, r.years, `${many(r.tests, 'Test')}, ${many(r.sides, 'side')}, ${many(r.debuts, 'new player')}`] : s.kind === 'dark' ? ['A gap', s.gap.title, s.gap.label] : ['The hall', 'The unbroken', $('hall').textContent];
      ['no', 'years', 'sum'].forEach((k, i) => { $(k).textContent = words[i]; }); $('live').textContent = words.filter(Boolean).join('. ');
      stage.classList.toggle('is-door', s.kind === 'yard'); stage.classList.toggle('is-long', s.kind === 'dark' || s.kind === 'hall');
      $('back').disabled = s.kind === 'yard'; $('on').textContent = s.kind === 'yard' ? 'Walk in' : s.kind === 'hall' ? 'Start again' : s.kind === 'dark' ? 'Go on' : beside(1).kind === 'hall' ? 'To the hall' : 'Next room';
      for (const b of $('plan').children) { const mine = b.dataset.go === s.id; b.classList.toggle('is-here', mine); if (mine) { b.setAttribute('aria-current', 'location'); const p = $('plan'); if (p.scrollWidth > p.clientWidth) p.scrollLeft = b.offsetLeft - p.clientWidth / 2 + b.offsetWidth / 2; } else b.removeAttribute('aria-current'); }
    }
    $('you').style.transform = `translateX(${C.spot(strip, view.z).toFixed(1)}px)`;
  }
  function drawPlan() {
    const p = $('plan'), wide = p.clientWidth; if (!wide || !plan) return;
    strip = C.strip(plan, wide);
    if (p.children.length !== strip.length) { p.replaceChildren(...strip.map(({space: s}) => { const b = make('button', undefined, {type: 'button', className: `mu-bit is-${s.kind}`}); b.dataset.go = s.id; const name = s.kind === 'room' ? String(s.start) : s.kind === 'hall' ? 'Hall' : ''; b.append(make('span', name)); b.setAttribute('aria-label', s.kind === 'room' ? `Room ${s.n + 1}, ${s.title}` : s.kind === 'hall' ? 'The hall of records' : `Gap, ${s.title} without a Test`); b.addEventListener('click', () => { stopTour(); go(s, null); }); return b; })); here = null; }
    strip.forEach((o, i) => { const b = p.children[i]; b.style.width = `${o.w.toFixed(1)}px`; b.style.setProperty('--h', o.h); });
  }
  function fill(nodes) { const x = make('button', '×', {type: 'button', className: 'mu-shut'}); x.setAttribute('aria-label', 'Close'); x.addEventListener('click', () => { stopTour(); shut(); ask(); }); card.replaceChildren(x, ...nodes); card.scrollTop = 0; card.hidden = false; app.classList.add('has-card'); lean(); $('live').textContent = [...card.querySelectorAll('h2, .mu-label')].map((e) => e.textContent).join('. '); }
  const lean = () => { const wide = getComputedStyle(card).position === 'absolute'; scene.slide(wide && !card.hidden ? Math.round(card.offsetWidth / 2) : 0); };
  function shut(clean = true) { chosen = null; card.hidden = true; app.classList.remove('has-card'); scene.choose(null); scene.slide(0); if (clean) arrive(null); }
  function show(e) {                                       // an exhibit: its entry in the list below, on the card
    chosen = e; scene.choose(e.foot ? e : null);
    const from = document.getElementById(`x-${e.id}`), nodes = [make('h2', e.data.title)];
    if (from) for (const n of from.children) if (!/^(H4|BUTTON)$/.test(n.tagName)) nodes.push(n.cloneNode(true));
    const next = make('button', 'Next thing', {type: 'button', className: 'mu-next'}); next.addEventListener('click', () => { stopTour(); nextThing(1); }); nodes.push(next); fill(nodes);
  }
  function showMark(hit) {                                 // a star or a stud
    const room = walls.rooms[hit.room.n]; chosen = {mark: hit.mark}; scene.choose(hit.mark);
    if (hit.kind === 'star') {
      const [name, year, tests, side, runs, wickets, slug] = room.players[hit.i], nodes = [make('h2', name), make('p', `First Test in ${year}, for ${walls.teams[side]}. ${many(tests, 'Test')} in all, with ${many(runs, 'run')} and ${many(wickets, 'wicket')}.`, {className: 'mu-label'})];
      if (slug) nodes.push(link(`../galaxy/?star=${slug}`, `${name} in The Galaxy`)); fill(nodes);
    } else { const [date, a, b, , place, result] = room.tests[hit.i]; fill([make('h2', `${walls.teams[a]} v ${walls.teams[b]}`), make('p', `${place}, ${day(date)}. ${result}.`, {className: 'mu-label'})]); }
    ask();
  }
  const link = (href, text) => { const p = make('p', undefined, {className: 'mu-link'}); p.append(make('a', text, {href})); return p; };
  const day = (d) => new Date(`${d}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});

  // Names over the things in this room
  const names = [];
  function tags() {
    const w = canvas.clientWidth, h = canvas.clientHeight, v = scene.lens.matrixWorldInverse.elements, m = scene.lens.projectionMatrix.elements, s = space(), taken = [], list = [];
    const at = (...p) => { const q = [0, 1, 2].map((i) => v[i] * p[0] + v[4 + i] * p[1] + v[8 + i] * p[2] + v[12 + i]); return q[2] > -1.2 ? null : [((m[0] * q[0] + m[8] * q[2]) / -q[2] + 1) / 2 * w, (1 - (m[5] * q[1] + m[9] * q[2]) / -q[2]) / 2 * h, -q[2]]; };   // where a point is on the screen
    if (!walk && !tour) for (const e of s.exhibits) {
      if (chosen === e || e.kind === 'column') continue;              // the columns carry their own
      const y = e.kind === 'floor' ? 0.1 : e.foot || e.kind === 'balls' ? Math.min(e.y + e.t / 2 + 0.05, 3.9) : e.kind === 'board' ? s.h > 6 ? 6.2 : 5.5 : 4.9, on = at(e.x, y, e.z);
      if (!on) continue;
      if (e.kind === 'board') { const a = at(-2.1, C.DOOR.h + 0.4, e.z), b = at(2.1, C.DOOR.h + 1.7, e.z); if (a && b) taken.push([Math.min(a[0], b[0]), b[1], Math.max(a[0], b[0]), a[1]]); }   // no names over the scoreboard
      list.push({e, x: on[0], y: on[1], d: on[2]});
    }
    list.sort((a, b) => a.d - b.d); let n = 0;
    const edge = app.classList.contains('has-card') && getComputedStyle(card).position === 'absolute' ? w - card.offsetWidth - 20 : w;
    for (const t of list) {
      const wide = t.e.data.title.length * 7 + 18, box = [t.x - wide / 2, t.y - 26, t.x + wide / 2, t.y]; if (box[0] < 4 || box[2] > edge - 4 || box[1] < 4 || box[3] > h - 90 || taken.some((o) => o[0] < box[2] && o[2] > box[0] && o[1] < box[3] && o[3] > box[1])) continue;
      taken.push(box);
      if (!names[n]) { const b = make('button', '', {type: 'button', tabIndex: -1}); b.addEventListener('click', () => { stopTour(); inSight(); go(b.e.room, b.e); }); names.push($('tags').appendChild(b)); }
      const b = names[n++]; b.hidden = false; b.e = t.e; if (b.textContent !== t.e.data.title) b.textContent = t.e.data.title; b.style.transform = `translate(${t.x.toFixed(1)}px,${t.y.toFixed(1)}px) translate(-50%,-100%)`;
    }
    for (; n < names.length; n++) names[n].hidden = true;
  }

  // ---------- the tour ----------
  function stopTour() { if (!tour) return; clearTimeout(tour.timer); tour = null; $('tour').textContent = 'Guided tour'; $('tour').setAttribute('aria-pressed', 'false'); if (scene) ask(); }
  function startTour() {
    const stops = C.tour(plan), s = space(), from = s.kind === 'hall' && !chosen ? 0 : Math.max(0, stops.findIndex((q) => (chosen && chosen.id ? q.e === chosen : q.space === s && !q.e)));
    tour = {stops, i: from - (from === 0 && s.kind !== 'yard' ? 1 : 0), timer: 0}; $('tour').textContent = 'Stop the tour'; $('tour').setAttribute('aria-pressed', 'true'); onward();
  }
  function onward() {
    if (!tour) return;
    const stop = tour.stops[++tour.i];
    if (!stop) return stopTour();
    go(stop.space, stop.e, () => { if (!tour) return; const words = stop.e ? stop.e.data.label.split(' ').length : stop.space.kind === 'dark' ? 16 : 4; tour.timer = setTimeout(function wait() { if (!live) { if (tour) tour.timer = setTimeout(wait, 800); return; } onward(); }, 1700 + words * 210); });
  }

  // ---------- hands ----------
  function hands() {
    let held = null;
    const ray = (ev) => { const b = canvas.getBoundingClientRect(), slide = app.classList.contains('has-card') && getComputedStyle(card).position === 'absolute' ? card.offsetWidth / 2 : 0; return C.ray(view, 2 * (ev.clientX - b.left + slide) / b.width - 1, 1 - 2 * (ev.clientY - b.top) / b.height, b.width / b.height); };
    canvas.addEventListener('pointerdown', (ev) => { if (ev.button) return; canvas.setPointerCapture(ev.pointerId); held = {x: ev.clientX, y: ev.clientY, x0: ev.clientX, y0: ev.clientY, t: performance.now(), v: 0, moved: false}; spin = 0; });
    canvas.addEventListener('pointermove', (ev) => {
      if (!held) { if (ev.pointerType !== 'touch' && !walk) hover(C.pick(plan, ray(ev), scene.marks), ev); return; }
      const dx = ev.clientX - held.x, dy = ev.clientY - held.y;
      if (!held.moved && Math.hypot(ev.clientX - held.x0, ev.clientY - held.y0) < 7) return;
      if (!held.moved) { held.moved = true; stopTour(); walk = null; canvas.classList.add('is-held'); hint(null); }
      const k = 2 * Math.atan(Math.tan(C.fov(aspect) * Math.PI / 360) * aspect) / canvas.clientWidth, now = performance.now();
      view = {...view, yaw: view.yaw - dx * k * 1.15, pitch: C.clamp(view.pitch + dy * k * 1.15, -1, 1.1)}; held.v = -dx * k * 1000 / Math.max(8, now - (held.at || now - 16)); Object.assign(held, {x: ev.clientX, y: ev.clientY, at: now}); ask();
    });
    const up = (ev) => {
      if (!held) return; const h = held; held = null; canvas.classList.remove('is-held');
      if (h.moved) { if (!still && performance.now() - (h.at || 0) < 60) { spin = C.clamp(h.v, -2.4, 2.4); ask(); } return; }
      if (ev.type !== 'pointerup' || performance.now() - h.t > 700) return;
      const hit = C.pick(plan, ray(ev), scene.marks); if (!hit) return; stopTour();
      inSight(); if (hit.kind === 'exhibit') { if (chosen === hit.e) return; go(hit.e.room, hit.e); } else if (hit.kind === 'go') go(hit.space, null);
      else if (hit.kind === 'star' || hit.kind === 'stud') { walk = null; showMark(hit); }
      else stroll(hit);
    };
    canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up);
    canvas.addEventListener('pointerleave', () => hint(null));
    const move = new Set(['arrowup', 'arrowdown', 'arrowleft', 'arrowright', 'w', 'a', 's', 'd', 'q', 'e', 'shift']);
    canvas.addEventListener('keydown', (ev) => {
      if (ev.ctrlKey || ev.metaKey || ev.altKey) return; const k = ev.key.toLowerCase();
      if (move.has(k)) { if (k !== 'shift') { stopTour(); walk = null; ev.preventDefault(); } keys.add(k); if (still) { step(0.25); keys.delete(k); } ask(); }
      else if (k === 'n' || k === 'p') { stopTour(); nextThing(k === 'n' ? 1 : -1); } else if (k === 'escape' && chosen) { stopTour(); shut(); ask(); }
      else if (k === 'enter' && !chosen) nextThing(1);
    });
    canvas.addEventListener('keyup', (ev) => { keys.delete(ev.key.toLowerCase()); if (!keys.size) say(); });
    canvas.addEventListener('blur', () => keys.clear());
  }
  function stroll(hit) {                                   // a spot on the floor
    let to = {x: hit.x, z: hit.z}; const d = Math.hypot(to.x - view.x, to.z - view.z);
    for (let k = 1; k > 0 && !C.open(plan, to.x, to.z); k -= 0.05) to = {x: view.x + (hit.x - view.x) * k, z: view.z + (hit.z - view.z) * k};
    if (d < 0.6 || !C.open(plan, to.x, to.z)) return;
    const end = {...to, y: C.EYE, yaw: d > 1.5 ? C.turnTo(view.yaw, C.heading(to.x - view.x, to.z - view.z)) : view.yaw, pitch: 0.04}; shut(false);
    if (still) { view = end; arrive(null); ask(); } else { walk = {path: C.walk(plan, view, end), t: 0, done: () => arrive(null)}; ask(); }
  }
  let over = '';
  function hover(hit, ev) {
    canvas.classList.toggle('is-over', !!hit && hit.kind !== 'floor'); if (!hit || (hit.kind !== 'star' && hit.kind !== 'stud')) return hint(null);
    const room = walls.rooms[hit.room.n], r = hit.kind === 'star' ? room.players[hit.i] : room.tests[hit.i]; hint(hit.kind === 'star' ? `${r[0]}, ${many(r[2], 'Test')}` : `${walls.teams[r[1]]} v ${walls.teams[r[2]]}, ${r[0].slice(0, 4)}`, ev);
  }
  function hint(words, ev) { const h = $('hint'); if (!words) { if (over) { h.hidden = true; over = ''; } return; } if (words !== over) { h.textContent = over = words; h.hidden = false; } const b = canvas.getBoundingClientRect(); h.style.transform = `translate(${C.clamp(ev.clientX - b.left, 90, b.width - 90)}px,${ev.clientY - b.top - 14}px) translate(-50%,-100%)`; }
  function buttons() {
    const on = () => { stopTour(); inSight(); go(space().kind === 'hall' ? plan.spaces[0] : beside(1), null); }; $('on').addEventListener('click', on); $('enter').addEventListener('click', on); $('back').addEventListener('click', () => { stopTour(); inSight(); const s = space(); go(s.kind !== 'yard' && s.z0 - view.z > 5 ? s : beside(-1), null); });
    $('tour').addEventListener('click', () => { if (tour) return stopTour(); inSight(); startTour(); });
    document.addEventListener('click', (ev) => { const b = ev.target.closest('[data-see]'), to = b && scene && C.find(plan, b.dataset.see); if (!to) return; stopTour(); app.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'}); go(to.space, to.e); });
    const full = $('full'); if (document.fullscreenEnabled && app.requestFullscreen) { full.hidden = false; full.addEventListener('click', () => (document.fullscreenElement ? document.exitFullscreen() : app.requestFullscreen())); document.addEventListener('fullscreenchange', () => { full.textContent = document.fullscreenElement ? 'Leave full screen' : 'Full screen'; }); }
  }
  // For scripts/look.py: where the visitor is, and whether everything in sight is ready
  window.MUSEUM = {state: () => (scene ? {at: here && here.id, moving: !!walk || stage.classList.contains('is-far'), ready: plan.spaces.every((_, i) => scene.ready(i)), frames: scene.frames()} : null), jump: (to) => { const t = C.find(plan, to); stopTour(); shut(false); view = t.e ? C.viewOf(plan, t.e, aspect) : C.entry(plan, t.space, aspect); walk = null; arrive(t.e); ask(); }};
})();
