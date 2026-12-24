// The Skyline page: chooses the match, runs the clock and answers taps and keys. skyline-plan.js says what stands where,
// skyline-scene.js draws it. three.js loads only here, and without it (or WebGL) the over-by-over table is the page.
(function () {
  'use strict';
  const P = SkylinePlan, PLAYS = 400, RISE = 5.5, SPREAD = 16, RATE = 7, SPEEDS = [1, 2, 4], ODDS_DRAW = 2.2, FIRE = 6.6;
  const $ = (id) => document.getElementById(`sk-${id}`), canvas = $('canvas'), stage = $('stage');
  function make(tag, props, ...kids) {                             // text children are always text, never HTML
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') e.style.cssText = v; else if (k in e) e[k] = v; else e.setAttribute(k, v);
    }
    e.append(...kids.flat().filter((x) => x != null && x !== false));
    return e;
  }
  const day = (iso) => new Date(`${iso}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
  const pct = (p) => (p <= 0 ? '0%' : p >= 1 ? '100%' : p < 0.01 ? 'under 1%' : p > 0.99 ? 'over 99%' : `${Math.round(100 * p)}%`);
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), headline = (m) => `${m.sides[0]} v ${m.sides[1]}`;
  const still = window.matchMedia ? matchMedia('(prefers-reduced-motion: reduce)') : {matches: false};
  const load = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); });

  let DATA, E, R, scene = null, S = null, asked = 0, speed = 0, follow = true;
  const files = {};

  // ---------- opening a match ----------
  async function open(m, n) {
    const mine = ++asked;
    $('wait').hidden = false; $('wait').textContent = 'Loading the match…';
    if (S && S.playing) rest(Math.round(S.now));
    try { files[m.year] = files[m.year] || await load(SKYLINE_DATA.seasons[m.year]); } catch (err) {
      console.error(err);
      if (mine === asked) { $('wait').textContent = 'The match didn’t load. Check your connection, then choose it again.'; $('match').value = ''; }
      return;
    }
    if (mine !== asked) return;
    if (S) S.closed = true;
    const game = R.open(m, files[m.year][m.id]), plan = P.plan(game), all = plan.balls.length;
    S = {m, game, plan, all, now: all, beat: plan.time, mode: 'rest', playing: false, sel: -1, odds: null, until: 0, fire: -1};
    document.title = `${headline(m)}, ${day(m.date)}: Skyline`;
    $('scrub').max = all;
    table(); choices(m); top();
    $('wait').hidden = !!scene;
    if (!scene) { $('wait').textContent = 'The 3D city can’t be shown in this browser. The overs are below.'; return; }
    $('top').hidden = $('low').hidden = false;
    canvas.setAttribute('aria-label', `${headline(m)} as a city. ${plan.result}.`);
    scene.load(plan); scene.setFire(false);
    size();
    if (plan.balls[n]) { rest(n + 1); select(plan.balls[n]); lookAt(n + 1, 0); work(); } else if (still.matches) { rest(all); scene.aim(P.hero(aspect()), 0); work(); } else {
      const v = P.hero(aspect());                                  // rise in match order while the camera settles
      S.mode = 'rise'; S.rose = 0; S.now = 0;
      scene.aim({at: [v.at[0] * 0.86, v.at[1] * 0.62, v.at[2] * 1.5], look: [-8, 6, 0]}, 0);
      scene.aim(v, 0.75);
      shown(0);
    }
    wake();
  }
  const aspect = () => stage.clientWidth / Math.max(1, stage.clientHeight) || 1.6;
  const lookAt = (now, hurry) => scene.aim(now >= S.all ? P.hero(aspect()) : P.follow(S.plan, now, aspect()), hurry);

  // ---------- the clock ----------
  let raf = 0, last = 0, clock = 0, seen = true, slow = 0, frames = 0;
  function wake() { if (!raf && scene && S && seen && !document.hidden) raf = requestAnimationFrame(tick); }
  function sleep() { if (raf) cancelAnimationFrame(raf); raf = 0; last = 0; }
  function tick(t) {
    raf = 0;
    const real = last ? (t - last) / 1000 : 0.016, dt = Math.min(0.05, real);
    last = t; clock += dt;
    let busy = false;
    if (S.mode === 'rise') {
      busy = true; S.rose += dt / RISE;
      const k = Math.min(1, S.rose);
      S.now = (k * k * (3 - 2 * k)) * (S.all + SPREAD);
      shown(Math.min(S.all, Math.floor(S.now)));
      if (k === 1) { rest(S.all); work(); }
    } else if (S.playing) {
      busy = true; S.beat += dt * RATE * SPEEDS[speed];
      S.now = P.ballAt(S.plan, S.beat);
      if (S.beat >= S.plan.time) finish(); else {
        if (follow && !still.matches) lookAt(S.now, 1.6);
        const b = S.plan.balls[Math.ceil(S.now) - 1];
        if (b && b.n !== S.said) { S.said = b.n; shown(b.n + 1); }
      }
    }
    if (S.strands && S.until < 1) { S.until = still.matches ? 1 : Math.min(1, S.until + dt / ODDS_DRAW); busy = true; }
    if (S.fire >= 0) { S.fire += dt; busy = true; if (S.fire > FIRE) { S.fire = -1; scene.setFire(false); } }
    scene.set({now: S.now, spread: S.mode === 'rise' ? SPREAD : still.matches ? 0.001 : 1, flash: S.playing || S.mode === 'rise' ? 1 : 0, pick: S.sel, until: Math.min(S.now, S.until * S.all), time: clock, fire: Math.max(0, S.fire)});
    if (scene.move(dt)) busy = true;
    scene.draw();
    if (busy && real < 0.5 && !S.working) {                        // half a second of slow frames: draw less
      slow = slow * 0.95 + real * 0.05;
      if (++frames > 40 && slow > 0.048) { frames = 0; slow = 0; scene.lighter(); }
    }
    if (busy) wake(); else last = 0;
  }
  function rest(now) {                                             // stand still after `now` balls
    S.mode = 'rest'; S.playing = false; S.now = now;
    S.beat = now >= S.all ? S.plan.time : P.beatAt(S.plan, now);
    shown(now); button(); wake();
  }
  function finish() {
    rest(S.all);
    $('live').textContent = `${S.plan.result}.`;
    if (follow) lookAt(S.all, 0.9);
    if (!still.matches && !S.m.tie) { S.fire = 0; scene.setFire(true, S.m.won); }
  }
  function play() {
    if (S.playing) { rest(Math.round(S.now)); return; }
    if (S.mode === 'rise' || S.now >= S.all) { S.now = 0; S.beat = 0; if (!S.strands) work(); }
    scene.setFire(false);
    Object.assign(S, {mode: 'play', playing: true, sel: -1, said: -1, fire: -1});
    address(); button(); wake();
  }
  function go(n, quiet) {                                          // to just after ball n, by scrubber or key
    n = clamp(n, 0, S.all);
    if (!S.strands) work();
    rest(n);
    select(quiet ? null : S.plan.balls[n - 1]);
    if (follow) lookAt(n, still.matches ? 0 : 3);
    wake();
  }

  // ---------- what is written over the city ----------
  function button() { $('play').textContent = S.playing ? 'Pause' : S.now > 0 && S.now < S.all ? 'Carry on' : 'Play'; }
  function top() {
    const {m, plan} = S, rows = m.sides.flatMap((t, k) => [make('i', {style: `background:${plan.lights[k]}`}), make('span', null, t), make('b'), make('small')]);
    S.rows = [0, 1].map((k) => rows.slice(4 * k + 2, 4 * k + 4));
    S.under = make('p', {style: 'margin:6px 0 0;font-size:12.5px;color:#c9c5d6'});
    $('top').replaceChildren(make('h2', null, m.stage ? `${m.stage}, ${day(m.date)}` : day(m.date)), make('div.sk-side', null, rows), S.under);
    shown(S.all);
  }
  function shown(n) {                                              // the words and the slider, after n balls
    const {plan, all} = S, two = P.scores(plan, n), b = plan.balls[n - 1];
    S.rows.forEach(([a, c], k) => { a.textContent = two[k] ? P.score(two[k]) : ''; c.textContent = chance(k, n); });
    S.under.textContent = n >= all ? `${plan.result}. ${S.m.ground}` : S.m.ground;
    $('scrub').value = n;
    $('scrub').setAttribute('aria-valuetext', b ? `${P.name(b)}. ${P.score(b.score)}` : 'Before the first ball');
    if (S.sel < 0) $('ball').textContent = S.mode === 'rise' ? '' : S.mode === 'play' && b ? `${P.name(b)}.` : n >= all ? 'Tap a building to see its ball.' : b ? `${P.name(b)}.` : 'Before the first ball.';
  }
  function chance(k, n) {
    if (!S.odds || n >= S.all) return '';
    let p = S.odds[0];
    S.stops.forEach((s, i) => { if (s.after <= n) p = S.odds[i]; });
    return `${pct(k ? 1 - p : p)} to win`;
  }
  function select(b) {
    S.sel = b ? b.n : -1;
    if (b) {
      const text = `${P.name(b)}. ${S.m.sides[b.inn]} ${P.score(b.score)}.`;
      $('ball').replaceChildren(`${text} `, make('a', {href: `../replay/#m=${S.m.id}&b=${b.n}`}, 'Change this ball'));
      $('live').textContent = text;
    } else shown(Math.round(S.now));
    address(); wake();
  }
  const link = () => `#m=${S.m.id}${S.sel >= 0 ? `&b=${S.sel}` : ''}`;
  const address = () => history.replaceState(null, '', location.pathname + link());

  function table() {
    const {m, plan} = S, rows = Math.max(...plan.overs.map((l) => l.length)), num = (t) => make('td.tc-num', null, t);
    $('table').replaceChildren(make('table.tc-table', null, make('caption.tc-vh', null, `${headline(m)}, over by over`),
      make('thead', null, make('tr', null, make('th', {scope: 'col'}, 'Over'), m.sides.map((t) => [make('th', {scope: 'col'}, t), make('th.tc-num', {scope: 'col'}, 'Score')]).flat())),
      make('tbody', null, Array.from({length: rows}, (_, o) => make('tr', null, make('th', {scope: 'row'}, String(o + 1)),
        plan.overs.flatMap((l) => (l[o] ? [make('td', null, l[o].balls.map(P.mark).join(' ')), num(P.score(l[o].score))] : [make('td', null, ''), num('')])))))));
  }

  // ---------- the ribbon: odds from the replay engine, a few milliseconds at a time ----------
  function work() {
    const s = S;
    if (s.strands || s.working) return;
    s.working = true;
    const stops = P.stops(s.plan), rng = DraftEngine.random(+s.m.id || 1), odds = [];
    (function next() {
      if (s.closed) return;
      if (document.hidden) { setTimeout(next, 500); return; }
      const end = performance.now() + 10;
      while (odds.length < stops.length && performance.now() < end) {
        const {after} = stops[odds.length], n = Math.max(0, after - 1);
        odds.push(R.odds(s.game, n, after ? R.after(s.game, n, null) : E.copy(s.game.balls[0].before), PLAYS, rng).first);
      }
      if (odds.length < stops.length) { setTimeout(next, 8); return; }
      Object.assign(s, {working: false, stops, odds, strands: true, until: 0});
      scene.setRibbon(P.ribbon(stops, odds, 10));
      if (s.sel < 0) shown(Math.min(s.all, Math.ceil(s.now))); else s.rows.forEach(([, c], k) => { c.textContent = chance(k, Math.round(s.now)); });
      wake();
    })();
  }

  // ---------- a picture to keep ----------
  function save() {
    const {m, plan} = S, c = scene.picture(2160), pen = c.getContext('2d'), {width: w, height: h} = c, u = Math.min(w, h * 1.5) / 100, n = Math.round(S.now), two = P.scores(plan, n);
    const shade = pen.createLinearGradient(0, 0, 0, 24 * u), sans = 'Inter, system-ui, sans-serif';
    shade.addColorStop(0, 'rgba(11,10,20,.8)'); shade.addColorStop(1, 'rgba(11,10,20,0)');
    pen.fillStyle = shade; pen.fillRect(0, 0, w, 24 * u);
    pen.textBaseline = 'alphabetic';
    const write = (text, x, y, size, colour, weight, align) => { pen.font = `${weight || 400} ${size * u}px ${sans}`; pen.fillStyle = colour; pen.textAlign = align || 'left'; pen.fillText(text, x, y); };
    m.sides.forEach((t, k) => {
      const y = (5.4 + 4.1 * k) * u;
      pen.fillStyle = plan.lights[k]; pen.fillRect(3 * u, y - 2.1 * u, 0.7 * u, 2.4 * u);
      write(`${t}${two[k] ? `  ${P.score(two[k])}` : ''}`, 4.8 * u, y, 2.9, '#fff', 600);
    });
    write([n >= S.all ? plan.result : '', m.stage, day(m.date)].filter(Boolean).join(' · '), 3 * u, 13.4 * u, 1.75, '#d8d4e2');
    write('Every ball is a building · Cricket, adjusted', w - 3 * u, h - 2.6 * u, 1.55, '#d8d4e2', 400, 'right');
    const name = `skyline-${m.date}-${m.sides.map((t) => t.toLowerCase().replace(/\W+/g, '-')).join('-v-')}.png`;
    c.toBlob((blob) => {
      if (!blob) { note('The picture couldn’t be made.'); return; }
      const a = make('a', {href: URL.createObjectURL(blob), download: name});
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      note('Picture saved.');
    }, 'image/png');
  }
  let quiet = 0;
  function note(...text) {
    $('note').replaceChildren(...text); $('note').hidden = false;
    clearTimeout(quiet); quiet = setTimeout(() => { $('note').hidden = true; }, 12000);
  }

  // ---------- choosing ----------
  const to = (m) => { const h = `#m=${m.id}`; if (location.hash === h) open(m); else location.hash = h; };
  function choices(m) {
    const seasons = [...new Set(DATA.matches.map((x) => x.year))].reverse(), team = $('team').value;
    if (!$('year').options.length) $('year').append(...seasons.map((y) => make('option', {value: y}, String(y))));
    $('year').value = m.year;
    list(m.sides.includes(team) ? team : '', m);
    [...$('picks').children].forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.id === m.id)));
  }
  function list(team, m) {
    const l = DATA.matches.filter((x) => x.year === +$('year').value), teams = [...new Set(l.flatMap((x) => x.sides))].sort();
    if (!teams.includes(team)) team = '';
    $('team').replaceChildren(make('option', {value: ''}, 'All teams'), ...teams.map((t) => make('option', {value: t}, t)));
    $('team').value = team;
    $('match').replaceChildren(make('option', {value: ''}, 'Choose…'), ...l.filter((x) => !team || x.sides.includes(team)).map((x) => make('option', {value: x.id}, `${new Date(`${x.date}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'short', timeZone: 'UTC'})}: ${headline(x)}${x.stage ? ` (${x.stage})` : ''}`)));
    $('match').value = m ? m.id : '';
  }
  const find = (id) => DATA.matches.find((x) => x.id === id);
  function arrive() {
    const q = new URLSearchParams(location.hash.slice(1)), b = q.get('b');
    open(find(q.get('m')) || find(P.FAMOUS[0][0]) || DATA.matches[DATA.matches.length - 1], b && /^\d+$/.test(b) ? +b : -1);
  }
  function wire() {
    $('picks').append(...P.FAMOUS.filter(([id]) => find(id)).map(([id, why]) => make('button.tc-btn', {type: 'button', 'data-id': id, onclick: () => { to(find(id)); stage.scrollIntoView({block: 'nearest'}); }}, why)));
    $('year').onchange = () => list($('team').value);
    $('team').onchange = () => list($('team').value);
    $('match').onchange = () => { const m = find($('match').value); if (m) to(m); };
    $('any').onclick = () => { to(DATA.matches[Math.floor(Math.random() * DATA.matches.length)]); stage.scrollIntoView({block: 'nearest'}); };
    $('link').onclick = () => {
      const url = location.href.split('#')[0] + link();
      (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(() => note('Link copied.'), () => note('Copy this link: ', make('a', {href: url}, url)));
    };
    window.addEventListener('hashchange', arrive);
  }

  // ---------- the city's own controls ----------
  function following(on) { follow = on; $('follow').setAttribute('aria-pressed', String(on)); }
  const grab = () => { following(false); scene.release(); };       // the view was taken by hand
  function whole() { following(false); scene.aim(P.hero(aspect()), still.matches ? 0 : 2.2); wake(); }
  function size() { scene.resize(Math.max(1, stage.clientWidth), Math.max(1, stage.clientHeight)); wake(); }
  const KEYS = {
    ' ': () => play(), ArrowLeft: () => go(Math.ceil(S.now) - 1), ArrowRight: () => go(Math.floor(S.now) + 1), Home: () => go(0), End: () => go(S.all), PageDown: () => leap(1), PageUp: () => leap(-1),
    a: () => turn(-0.12, 0, 1), d: () => turn(0.12, 0, 1), w: () => turn(0, -0.08, 1), s: () => turn(0, 0.08, 1), '+': () => turn(0, 0, 0.88), '=': () => turn(0, 0, 0.88), '-': () => turn(0, 0, 1.14), 0: () => whole(),
  };
  const turn = (...l) => { following(false); scene.turn(...l); wake(); };
  function leap(way) {                                             // to the end of the next over, or of the one before
    const ends = S.plan.balls.filter((b, i) => { const c = S.plan.balls[i + 1]; return !c || c.over !== b.over || c.inn !== b.inn; }).map((b) => b.n + 1);
    go(way > 0 ? ends.find((n) => n > S.now) || S.all : ends.filter((n) => n < S.now).pop() || 0);
  }
  function handle() {
    $('play').onclick = play;
    $('scrub').oninput = () => go(+$('scrub').value, true);
    $('speed').onclick = () => { speed = (speed + 1) % SPEEDS.length; $('speed').textContent = `${SPEEDS[speed]}×`; $('speed').setAttribute('aria-label', `Speed: ${SPEEDS[speed]} times`); };
    $('follow').onclick = () => { following(!follow); if (follow) { lookAt(S.now, still.matches ? 0 : 2.2); wake(); } };
    $('whole').onclick = whole;
    $('save').onclick = save;
    $('full').hidden = !stage.requestFullscreen;
    $('full').onclick = () => (document.fullscreenElement ? document.exitFullscreen() : stage.requestFullscreen().catch(() => note('Full screen isn’t available here.')));
    document.addEventListener('fullscreenchange', () => { $('full').textContent = document.fullscreenElement ? 'Leave full screen' : 'Full screen'; });
    canvas.addEventListener('keydown', (e) => {
      const act = !e.ctrlKey && !e.metaKey && !e.altKey && KEYS[e.key.length === 1 ? e.key.toLowerCase() : e.key];
      if (act) { e.preventDefault(); act(); }
    });
    let down = null;
    canvas.addEventListener('pointerdown', (e) => { scene.controls.enableZoom = true; if (down) { grab(); down = null; } else down = {x: e.clientX, y: e.clientY, id: e.pointerId}; }, true);
    canvas.addEventListener('pointermove', (e) => { if (down && !down.far && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 7) { down.far = true; grab(); } });
    canvas.addEventListener('wheel', () => { if (scene.controls.enableZoom) grab(); }, {passive: true});
    canvas.addEventListener('pointercancel', () => { down = null; });
    canvas.addEventListener('pointerup', (e) => {
      const d = down;
      down = null;
      if (!d || d.id !== e.pointerId || d.far || S.mode === 'rise') return;
      if (S.playing) rest(Math.round(S.now));
      select(scene.pickAt(e.clientX, e.clientY, Math.round(S.now), e.pointerType === 'touch' ? 0.35 : 0.05));
    });
    // The wheel scrolls the page until the city has been clicked, and again once the pointer leaves.
    canvas.addEventListener('pointerleave', () => { if (!document.fullscreenElement) scene.controls.enableZoom = false; });
    document.addEventListener('visibilitychange', () => (document.hidden ? sleep() : wake()));
    if (window.IntersectionObserver) new IntersectionObserver((l) => { seen = l[l.length - 1].isIntersecting; if (seen) wake(); else sleep(); }).observe(stage);
    if (window.ResizeObserver) new ResizeObserver(() => { if (S && !S.closed) { size(); if (S.sel < 0 && follow && !S.playing && S.now >= S.all) scene.aim(P.hero(aspect()), 0); } }).observe(stage); else window.addEventListener('resize', size);
  }
  function plain(err) {                                            // no WebGL: the table is the page
    console.warn('Skyline: no 3D here.', err);
    sleep(); scene = null;
    if (S) S.closed = true;
    $('top').hidden = $('low').hidden = canvas.hidden = true;
    $('wait').hidden = false; $('wait').textContent = 'The 3D city can’t be shown in this browser. The overs are below.';
    stage.style.cssText = 'height:auto;min-height:120px';
    $('overs').open = true;
  }

  Promise.all([load(SKYLINE_DATA.matches), Promise.all([import(SKYLINE_DATA.three), import(SKYLINE_DATA.scene)]).catch((err) => err)]).then(([d, code]) => {
    DATA = d; E = DraftEngine.Engine(d.tables); R = ReplayEngine.Replay(E, d);
    try {
      if (!Array.isArray(code)) throw code;
      scene = code[1].createScene(code[0], P, canvas, {onChange: wake, onLost: () => plain('context lost')});
      handle();
    } catch (err) { plain(err); }
    wire(); arrive();
  }).catch((err) => {
    console.error(err);
    $('wait').replaceChildren('The match data didn’t load. Check your connection and reload the page.');
  });
})();
