// The Last Over's page. assets/last-over-core.js has the rules, assets/stadium.mjs draws the ground, and Flat below stands in for it
// where 3D won't start or the reader asked for less movement. window.LAST_OVER_DATA has the addresses of data/last-over/chases.json and days.json.
(function () {
  'use strict';
  const L = LastOver, KEY = 'last-over', $ = (id) => document.getElementById(id), stage = $('lo-stage'), live = $('lo-live'), calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  function make(tag, props, ...kids) {
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') e.style.cssText = v; else if (k in e) e[k] = v; else e.setAttribute(k, v);
    }
    e.append(...kids.flat().filter((x) => x != null && x !== false));
    return e;
  }
  const button = (text, onclick, main) => make(`button.tc-btn${main ? '.tc-btn-primary' : ''}`, {type: 'button', onclick}, text);
  const many = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
  // {best: {match: {won, made, left}}, day: {no, taps}, record, sound, flat}. A browser that won't store anything still plays.
  const store = {
    get() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } },
    set(v) { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* private window */ } },
  };
  let D, byId, days, G = null;                       // G: the over being played
  const name = (i) => D.players[i][0], short = (t) => t.replace(/^(Royal Challengers) (Bangalore|Bengaluru)$/, '$2').replace(/^(Rising) Pune.*$/, 'Pune').replace('Punjab Kings', 'Punjab').replace('Kings XI Punjab', 'Punjab')
    .replace(/ (Super Kings|Indians|Knight Riders|Royals|Daredevils|Capitals|Chargers|Warriors|Titans|Super Giants|Lions|Tuskers Kerala)$/, '').replace('Sunrisers Hyderabad', 'Hyderabad');
  const place = (c) => `${c.ground}, ${c.date.slice(0, 4)}`, setting = (c) => `${c.stage ? `${c.stage === 'Final' ? 'IPL final' : c.stage}, ` : ''}${place(c)}`;

  // ---------- picking a chase ----------
  function card(c) {
    const best = (store.get().best || {})[c.id];
    return make('button.lo-pick', {type: 'button', onclick: () => play(c)}, best && make(`i${best.won === 2 ? '' : '.is-tried'}`, null, best.won === 2 ? '✓ Won' : best.won === 1 ? 'Tied' : `Best ${best.made}`),
      make('b', null, c.title || `${short(c.team)} need ${c.need} from ${c.balls}`), c.title && make('span', null, `${short(c.team)} need ${c.need} from ${c.balls}`),
      make('small', null, `${name(c.bat[0])} facing ${name(c.bowler)}`), make('small', null, setting(c)));
  }
  // The over everybody gets today. It is played once, and a half-played one waits.
  function daily() {
    const no = days.no(new Date()), {id, seed} = days.pick(no), all = store.get(), taps = all.day && all.day.no === no ? all.day.taps : [], c = byId[id], s = L.resume(c, D.players, seed, taps), r = all.record;
    const nums = r && make('dl.lo-nums', null, [['Played', r.played], ['Won', `${Math.round(100 * r.won / r.played)}%`], ['Wins in a row', r.last >= no - 1 ? r.run : 0], ['Most in a row', r.best]].map(([k, v]) => make('div', null, make('dt', null, k), make('dd', null, String(v)))));
    const text = s.done ? `${s.done === 'won' ? 'You won it' : s.done === 'tied' ? 'You tied it' : 'You lost it'}: ${many(s.made, 'run')} when you needed ${c.need}. Another at midnight.`
      : taps.length ? `You need ${s.need} from ${s.balls}.` : 'The same chase, the same fields and the same balls for everybody. You get one go. Mondays are kind and Sundays are not.';
    const note = make('p.tc-note', {role: 'status'});
    return make('section.tc-card.lo-day', {'aria-labelledby': 'lo-day-h'}, make('h2.lo-h', {id: 'lo-day-h'}, `Over of the day, number ${no}`), make('p.tc-p', null, text), s.done && make('ul.lo-balls', {'aria-label': 'Your over'}, s.log.map((o) => chip(L.label(o)))), nums,
      make('div.lo-row', null, s.done ? [button('Copy my result', () => copy(L.share(no, s, `${location.origin}${location.pathname}?day`), note, 'Copied. It says nothing about the match.'), true), button('Play it for practice', () => play(c, seed))] : button(taps.length ? 'Carry on' : 'Play today’s over', today, true)), note);
  }
  function today() { const no = days.no(new Date()), {id, seed} = days.pick(no); play(byId[id], seed, {day: no}); }
  function copy(text, note, said) { (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => { note.textContent = said; }, () => { note.style.whiteSpace = 'pre-wrap'; note.textContent = text; }); }
  function lobby() {
    if (G) G.close();
    G = null; $('lo-head').hidden = false;
    if (location.search) history.replaceState(null, '', location.pathname);
    const list = make('div.lo-picks'), more = button('Show more', () => { shown += 24; fill(); }), count = make('p.tc-note', {role: 'status'});
    let shown = 12;
    const plain = (t) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
    const fill = () => {
      const words = plain(input.value).split(/\s+/).filter(Boolean), l = D.chases.filter((c) => { const t = plain([c.team, c.field, c.ground, c.date, c.stage || '', c.title || '', name(c.bat[0]), name(c.bat[1]), name(c.bowler)].join(' ')); return words.every((w) => t.includes(w)); });
      list.replaceChildren(...l.slice(0, shown).map(card)); more.hidden = l.length <= shown;
      count.textContent = l.length ? '' : 'No last over like that. Try a team, a player, a ground or a year.';
    };
    const input = make('input.tc-search', {id: 'lo-q', type: 'search', placeholder: 'Team, player, ground or year', autocomplete: 'off', oninput: () => { shown = 12; fill(); }});
    const best = Object.values(store.get().best || {}), won = best.filter((b) => b.won === 2).length;
    fill();
    stage.replaceChildren(...[daily(), make('div.lo-row', null, button('Give me any last over', surprise), best.length > 0 && make('p.tc-note', null, `You’ve won ${won} of the ${many(best.length, 'chase')} you’ve tried.`)),
      make('h2.lo-h', null, 'Famous last overs'), make('div.lo-picks', null, D.famous.map((id) => card(byId[id]))),
      make('h2.lo-h', null, `All ${D.chases.length} chases that came to the last over`), make('label.lo-find', {htmlFor: 'lo-q'}, 'Find one', input), count, list, more].filter(Boolean));
  }
  function surprise() { const l = D.chases.filter((c) => c.need >= 7 && c.need <= 20 && !(store.get().best || {})[c.id]), from = l.length ? l : D.chases; play(from[Math.floor(Math.random() * from.length)]); }

  // ---------- the field from above: where the fielders are and where a clean shot goes ----------
  const NS = 'http://www.w3.org/2000/svg', svg = (tag, a, ...kids) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); e.append(...kids); return e; };
  const at = (a, x) => [Math.sin(a) * x, L.BAT + Math.cos(a) * x], f1 = (v) => v.toFixed(1);
  function wedge([from, to]) {
    const pts = [[0, L.BAT]];
    for (let i = 0; i <= 12; i++) { const a = from + (to - from) * i / 12; pts.push(at(a, L.toRope([Math.sin(a), Math.cos(a)], L.ROPE))); }
    return `M${pts.map((p) => p.map(f1).join(' ')).join('L')}Z`;
  }
  function Map_(choose) {
    const zones = {}, men = svg('g', {}), line = svg('g', {}), root = svg('svg', {viewBox: '-71 -71 142 142', 'aria-hidden': 'true'}, svg('circle', {r: 69, fill: '#3f8433', stroke: '#fff', 'stroke-width': 2.4}), svg('ellipse', {rx: 27.4, ry: 37, fill: 'none', stroke: '#fff', 'stroke-opacity': 0.4, 'stroke-dasharray': '3 3'}));
    for (const z in L.ZONES) { zones[z] = svg('path', {d: wedge(L.ZONES[z]), 'data-zone': z}); zones[z].addEventListener('click', () => choose(z)); root.append(zones[z]); }
    root.append(svg('rect', {x: -2, y: -11, width: 4, height: 22, fill: '#e2cd9c'}), line, men, svg('circle', {cx: 0, cy: L.BAT, r: 3, fill: '#fff', stroke: '#0b1430'}));
    const el = make('div.lo-map', null, root);
    return {
      el,
      field(s) { men.replaceChildren(...s.field.map((f) => svg('circle', {cx: f1(f[0]), cy: f1(f[1]), r: 3.4, fill: '#ffd34d', stroke: '#0b1430', 'stroke-width': 1}))); line.replaceChildren(); },
      aim(s, shot) {
        for (const z in zones) zones[z].classList.toggle('is-on', z === shot.zone);
        const a = s.aims[shot.zone][shot.air ? 'air' : 'ground'], p = at(a, shot.air ? 76 : 58);
        line.replaceChildren(svg('path', {d: shot.air ? `M0 ${L.BAT}Q${f1(p[0] / 2 + 9)} ${f1((p[1] + L.BAT) / 2 - 9)} ${p.map(f1).join(' ')}` : `M0 ${L.BAT}L${p.map(f1).join(' ')}`, fill: 'none', stroke: '#fff', 'stroke-width': 2, 'stroke-dasharray': shot.air ? '1 4' : '5 3', 'stroke-linecap': 'round'}));
      },
      // Where the ball went. Resolves when the dot gets there; at once if there is nothing to watch.
      path(o, seconds) {
        if (!o.path) return new Promise((ok) => setTimeout(ok, seconds * 700));
        const end = o.at || at(o.path.a, Math.min(o.path.x, 90)), dot = svg('circle', {r: 2.6, fill: '#fff', cx: 0, cy: L.BAT});
        line.replaceChildren(svg('path', {d: `M0 ${L.BAT}L${end.map(f1).join(' ')}`, stroke: '#ffb27a', 'stroke-width': 2.4}), dot);
        return new Promise((ok) => {
          const began = performance.now();
          const move = (now) => { const u = Math.min((now - began) / seconds / 1000, 1); dot.setAttribute('cx', f1(end[0] * u)); dot.setAttribute('cy', f1(L.BAT + (end[1] - L.BAT) * u)); if (u < 1 && el.isConnected) requestAnimationFrame(move); else ok(); };
          if (calm || !seconds) { dot.setAttribute('cx', f1(end[0])); dot.setAttribute('cy', f1(end[1])); setTimeout(ok, seconds * 700); } else requestAnimationFrame(move);
        });
      },
    };
  }
  // The same calls as the 3D ground (mount() in stadium.mjs), with nothing but a clock.
  function Flat(map) {
    let t = null, last = 0, done = null, waiting = false, gone = false;
    const tick = (now) => { if (gone || !waiting) return; t += Math.min((now - last) / 1000, 0.1); last = now; requestAnimationFrame(tick); };
    const hide = () => { if (waiting) { t = -1.2; last = performance.now(); } };
    document.addEventListener('visibilitychange', hide);
    return {
      set() {}, board() {}, win() {}, skip() {}, flat: true,
      bowlTo() { t = -1.2; waiting = true; last = performance.now(); requestAnimationFrame(tick); return new Promise((ok) => { done = ok; }); },
      clock: (stamp) => (t == null ? null : t + Math.min(Math.max((stamp - last) / 1000, 0), 0.1)),
      hit(o) { waiting = false; map.path(o, o.path ? 1.1 : 0.5).then(() => { t = null; if (!gone && done) done(); }); },
      close() { gone = true; document.removeEventListener('visibilitychange', hide); },
    };
  }

  // ---------- sound, made on the spot ----------
  let audio = null;
  function noise(seconds, freq, q, loud, swell) {
    if (!store.get().sound) return;
    try {
      audio = audio || new (window.AudioContext || window.webkitAudioContext)();
      audio.resume();
      const n = Math.floor(audio.sampleRate * seconds), b = audio.createBuffer(1, n, audio.sampleRate), d = b.getChannelData(0), src = audio.createBufferSource(), f = audio.createBiquadFilter(), g = audio.createGain(), now = audio.currentTime;
      for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
      f.type = 'bandpass'; f.frequency.value = freq; f.Q.value = q;
      g.gain.setValueAtTime(swell ? 0.0001 : loud, now);
      if (swell) g.gain.exponentialRampToValueAtTime(loud, now + swell);
      g.gain.exponentialRampToValueAtTime(0.0001, now + seconds);
      src.buffer = b; src.connect(f).connect(g).connect(audio.destination); src.start();
    } catch (e) { /* no sound here */ }
  }
  const crack = (o) => { if (o.path) { noise(0.09, o.timing === 'middled' ? 1500 : 700, 1.2, 0.9); noise(0.05, 260, 1, 0.7); } else if (o.how === 'bowled') noise(0.16, 420, 0.8, 0.8); };
  const roar = (o) => { if (o.bat >= 4) noise(o.bat === 6 ? 3.4 : 2.2, 900, 0.5, 0.4, 0.5); else if (o.how) noise(1.6, 420, 0.7, 0.3, 0.25); };

  // ---------- in words ----------
  const side = (a) => { a = (a + 2 * Math.PI) % (2 * Math.PI); return a < 1.1 || a > 5.2 ? 'behind the keeper' : a < 2.67 ? 'on the off side' : a < 3.61 ? 'straight' : 'on the leg side'; };
  const BY = {bowled: 'Bowled', lbw: 'Leg before', runout: 'Run out'};
  function words(o) {
    const when = o.timing === 'middled' ? 'Middled' : o.late == null ? '' : o.x < 0 ? 'Early' : 'Late';
    if (o.kind === 'wide') return ['Wide', 'One run, and he has to bowl it again.'];
    if (o.kind === 'runout') return ['OUT!', `Run out going for the ${o.bat ? (o.bat > 1 ? 'third' : 'second') : 'first'}.`];
    if (o.how === 'caught') return ['OUT!', o.by === L.KEEPER ? 'Edged, and the keeper has it.' : `${when}. Caught ${o.by < L.DEEP ? 'in the deep' : 'in the ring'} ${side(o.path.a)}.`];
    if (o.how) return ['OUT!', o.late == null ? `${BY[o.how]}, without a shot.` : `${BY[o.how]}. Too ${o.x < 0 ? 'early' : 'late'}.`];
    if (o.late == null) return ['No run', 'You let it go.'];
    if (o.timing === 'missed') return ['No run', `Missed. Too ${o.x < 0 ? 'early' : 'late'}.`];
    if (o.bat === 6) return ['SIX!', `${when}, into the crowd ${side(o.path.a)}.`];
    if (o.timing === 'edged') return [o.bat === 4 ? 'FOUR!' : o.bat ? many(o.bat, 'run') : 'No run', `Off the edge, ${side(o.path.a)}.`];
    if (o.bat === 4) return ['FOUR!', `${when}, ${side(o.path.a)}.`];
    return [o.bat ? many(o.bat, 'run') : 'No run', `${when}, ${o.ball.length === 'yorker' ? 'but it was a yorker' : o.air ? `dropping short ${side(o.path.a)}` : `fielded ${side(o.path.a)}`}.`];
  }
  const sentence = (big, small) => (big && small ? `${big}${/[!.]$/.test(big) ? '' : '.'} ${small}` : big || small || '');
  const chip = (text, title) => { const w = /W|run out/.test(text); return make(`li${w ? '.is-w' : /^4$/.test(text) ? '.is-4' : /^6$/.test(text) ? '.is-6' : ''}`, {title}, text.replace(' run out', 'W').replace(/^0$/, '•')); };

  // ---------- an over ----------
  // more: {day: its number, if this is the over of the day; dare: {made, won}, if a friend sent the link}
  function play(c, seed, {day, dare} = {}) {
    if (G) G.close();
    seed = seed == null ? Math.floor(Math.random() * 2 ** 31) : seed;
    $('lo-head').hidden = true;
    const saved = store.get().day, taps = day && saved && saved.no === day ? saved.taps : [];
    let s = L.resume(c, D.players, seed, taps), ball = null, shot = {zone: 'straight', air: false}, ground = null, state = 'opening', closed = false, raf = 0, flat = calm || !!store.get().flat;
    const need = make('h2.lo-need'), who = make('p.lo-who'), balls = make('ul.lo-balls', {'aria-label': 'This over'}), say = make('span'), sayBox = make('p.lo-say', null, say);
    const ok = make('i.lo-ok'), clean = make('i.lo-clean'), mark = make('i.lo-mark'), hint = make('small'), bar = make('div.lo-bar', {'aria-hidden': 'true'}, ok, clean, mark, hint);
    const map = Map_((z) => choose({zone: z})), tools = make('div.lo-tools'), box = make('div.lo-field', null, map.el, tools, sayBox, bar);
    const zones = [['leg', 'Leg'], ['straight', 'Straight'], ['off', 'Off']].map(([z, t]) => { const b = make('button', {type: 'button', onclick: () => choose({zone: z})}, t); b.zone = z; return b; });
    const airs = [[false, 'Along the ground'], [true, 'In the air']].map(([v, t]) => { const b = make('button', {type: 'button', onclick: () => choose({air: v})}, t); b.air = v; return b; });
    const go = button('Opening the ground…', () => { if (state === 'ready') face(); }, true);
    go.classList.add('lo-go'); go.disabled = true;
    const controls = make('div.lo-shots', null, make('div', {role: 'group', 'aria-label': 'Where to hit'}, zones), make('div', {role: 'group', 'aria-label': 'How to hit'}, airs), go);
    const tool = (t, fn) => { const b = make('button', {type: 'button', onclick: fn}, t); tools.append(b); return b; };
    const skip = tool('Skip', () => { if (state === 'watching') ground.skip(); }), sound = tool('', () => { const v = store.get(); v.sound = !v.sound; store.set(v); label(); noise(0.09, 1500, 1.2, 0.9); }), flip = tool('', () => { if (state !== 'ready') return; flat = !flat; const v = store.get(); v.flat = flat; store.set(v); open(); });
    tool('Leave', lobby);
    const label = () => { sound.textContent = store.get().sound ? 'Sound on' : 'Sound off'; flip.textContent = flat ? '3D' : 'Flat'; flip.title = flat ? 'Play in the 3D ground' : 'Play without 3D'; };
    const info = () => ({side: 1, team: short(c.team), score: `${s.runs}/${s.out}`, note: s.done === 'won' ? 'Target reached' : s.done ? (s.need === 1 ? 'Scores level' : `${s.need - 1} short`) : `Need ${s.need} from ${s.balls}`});

    const api = G = {
      close() { closed = true; cancelAnimationFrame(raf); removeEventListener('keydown', keys); if (ground) ground.close(); ground = null; },
    };
    const top = make('div.lo-top', null, need, who);
    stage.replaceChildren(...[day && make('p.tc-note', null, `Over of the day, number ${day}. One go, and it counts.`), dare && make('p.tc-note', null, `A friend ${dare.won ? 'won this one' : `made ${dare.made}`}. You get the same balls.`), top, box, controls, balls].filter(Boolean));
    label(); show(); choose({}); if (s.done) { lobby(); return api; } open();
    stage.scrollIntoView({block: 'start'});

    async function open() {
      state = 'opening'; go.disabled = true; go.textContent = 'Opening the ground…';
      if (ground) { ground.close(); ground = null; }
      if (!flat) {
        try {
          const u = Object.fromEntries(Object.entries(window.STADIUM).map(([k, v]) => [k, new URL(v, document.baseURI).href])), g = await (await import(u.module)).mount(box, u.three);
          if (closed) { g.close(); return; }
          ground = g;
        } catch (e) { console.warn(e); if (closed) return; flat = true; box.querySelectorAll('canvas').forEach((x) => x.remove()); tell('', '3D won’t start in this browser, so this is the flat version.'); }
      }
      if (flat) ground = Flat(map);
      box.classList.toggle('is-flat', flat);
      label(); ground.board(info()); ready();
    }
    box.addEventListener('groundlost', () => { if (closed || flat) return; flat = true; open(); });

    function show() {
      const m = s.men[s.on];
      need.textContent = s.done ? '' : `${short(c.team)} need ${s.need} from ${s.balls}`;
      who.replaceChildren(make('b', null, `${m.name} ${m.runs}`), make('span', null, ` (${m.balls}) facing `), make('b', null, s.bowler.name), make('span', null, `, ${s.bowler.spin ? 'spin' : 'pace'}. ${10 - s.out === 1 ? 'Last pair' : `${10 - s.out} wickets left`}.`));
      balls.replaceChildren(...s.log.map((o) => chip(L.label(o), `${o.who}: ${sentence(...words(o))}`)), ...Array.from({length: s.done ? 0 : s.balls}, () => make('li.is-to', {'aria-hidden': 'true'}, '')));
      map.field(s);
    }
    function choose(part) {
      Object.assign(shot, part);
      zones.forEach((b) => b.setAttribute('aria-pressed', String(b.zone === shot.zone))); airs.forEach((b) => b.setAttribute('aria-pressed', String(b.air === shot.air)));
      if (state !== 'watching' && state !== 'over') map.aim(s, shot);
      if (state === 'facing') target();
    }
    function tell(big, small) { const all = sentence(big, small); say.replaceChildren(big ? make('b', null, big) : '', all.slice(big.length)); sayBox.classList.toggle('is-big', !!big); live.textContent = all; }
    function ready() {
      state = 'ready'; ball = null;
      ground.set(s.field, 1); map.field(s); map.aim(s, shot);
      go.disabled = false; go.textContent = s.log.length ? 'Next ball' : 'Face the first ball';
      bar.classList.remove('is-live'); ok.style.width = clean.style.width = '0'; mark.style.left = '-9%'; hint.textContent = 'Pick your shot, then face the ball';
      skip.hidden = true; flip.hidden = false;
    }
    const RIGHT = 78;                          // where on the bar the right moment is, in %
    const span = () => ball.arrive - L.LEAD + L.LAG, spot = (t) => t / span() * RIGHT;
    function target() {
      if (ball.wide) { ok.style.width = clean.style.width = '0'; return; }
      const w = L.window(s, ball, shot), put = (e, a, b) => { e.style.left = `${spot(span() - a)}%`; e.style.width = `${spot(a + b)}%`; };
      put(ok, w, Math.min(w, 0.16)); put(clean, w * L.clean, Math.min(w, 0.16) * L.clean);
    }
    function face() {
      ball = L.bowl(s); state = 'facing'; tell('', '');
      go.textContent = 'Hit!'; hint.textContent = 'Here he comes…'; skip.hidden = flip.hidden = true;
      if (!matchMedia('(min-width:641px)').matches) box.scrollIntoView({block: 'nearest'});
      const done = ground.bowlTo({...ball, field: s.field}, {side: 1, ...info()});
      done.then(() => { if (!closed && state === 'watching') settle(); });
      cancelAnimationFrame(raf); raf = requestAnimationFrame(watch);
    }
    function watch(now) {
      if (closed || state !== 'facing') return;
      const t = ground.clock(now);
      if (t == null || t < 0) { mark.style.left = '-9%'; ok.style.width = clean.style.width = '0'; hint.textContent = 'Here he comes…'; } else {
        if (hint.textContent) { hint.textContent = ''; target(); }
        mark.style.left = `${Math.min(spot(t), 101)}%`;
        if (t > span() + 0.165) { decide(null, null); return; }
      }
      raf = requestAnimationFrame(watch);
    }
    let result = null;
    function decide(late, t) {
      state = 'watching';
      result = L.hit(s, ball, {...shot}, late);
      if (day) { taps.push([shot.zone, +shot.air, late]); const v = store.get(); v.day = {no: day, taps}; if (L.after(s, result).done) v.record = L.tally(v.record, day, L.after(s, result).done === 'won'); store.set(v); }        // before he sees it, so leaving doesn't help
      if (t != null) mark.style.left = `${Math.min(spot(t), 101)}%`;
      crack(result); if (result.bat < 4 && !result.how) hint.textContent = '';
      const next = L.after(s, result);         // the big screen changes when the ball is dead
      Object.assign(resultInfo, {score: `${next.runs}/${next.out}`, note: next.done === 'won' ? 'Target reached' : next.done ? (next.need === 1 ? 'Scores level' : `${next.need - 1} short`) : `Need ${next.need} from ${next.balls}`});
      ground.hit(result, t, {side: 1, team: short(c.team), ...resultInfo});
      go.disabled = true; go.textContent = late == null ? 'Left alone' : result.timing === 'middled' ? 'Middled!' : result.kind === 'wide' ? 'Wide' : result.x < 0 ? 'Early' : 'Late';
      skip.hidden = flat;
      setTimeout(() => { if (!closed) roar(result); }, flat ? 300 : 1000 * Math.min(result.t || 0.3, 3));
    }
    const resultInfo = {};
    function settle() {
      const o = result;
      s = L.after(s, o);
      tell(...words(o)); show();
      if (!flat) map.path(o, 0);
      ground.board(info());
      live.textContent = `${sentence(...words(o))} ${s.done ? '' : need.textContent}`;
      if (s.done) finish(); else {
        const keep = o;
        ready();
        if (keep.path) map.path(keep, 0).then(() => { if (!closed && state === 'ready') setTimeout(() => { if (!closed && state === 'ready') map.aim(s, shot); }, 900); });
        go.focus({preventScroll: true});
      }
    }
    function swing(e) {
      if (state !== 'facing') return;
      const stamp = e.timeStamp > 0 && Math.abs(e.timeStamp - performance.now()) < 500 ? e.timeStamp : performance.now(), t = ground.clock(stamp);
      if (t == null || t < 0) return;          // he hasn't let go of it yet
      decide(t - (ball.arrive - L.LEAD), t);
    }
    go.addEventListener('pointerdown', (e) => { if (state === 'facing') { e.preventDefault(); swing(e); } });
    box.addEventListener('pointerdown', (e) => { if (state === 'facing' && !e.target.closest('button,[data-zone]')) { e.preventDefault(); swing(e); } });
    function keys(e) {
      if (e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || state === 'over') return;
      const z = {ArrowLeft: 'leg', ArrowUp: 'straight', ArrowRight: 'off'}[e.key];
      if (z) { e.preventDefault(); choose({zone: z}); } else if (e.key === 'ArrowDown') { e.preventDefault(); if (!e.repeat) choose({air: !shot.air}); } else if (e.key === ' ' || e.key === 'Enter') {
        if (state === 'facing') { e.preventDefault(); if (!e.repeat) swing(e); } else if (state === 'ready' && !e.repeat && (e.target === document.body || e.target === go)) { e.preventDefault(); face(); } else if (e.target === go) e.preventDefault();
      }
    }
    addEventListener('keydown', keys);

    // ---------- how it ended ----------
    function finish() {
      state = 'over'; controls.hidden = true; bar.hidden = skip.hidden = flip.hidden = true;
      const won = s.done === 'won' ? 2 : s.done === 'tied' ? 1 : 0, real = c.won === 'yes' ? 2 : c.won === 'tie' ? 1 : 0, lost = s.out - c.out;
      const all = store.get(); all.best = all.best || {};
      const was = all.best[c.id], mine = {won, made: s.made, left: s.balls}, better = (a, b) => a.won - b.won || (a.won === 2 ? a.left - b.left : a.made - b.made);
      const record = !was || better(mine, was) > 0;
      if (record) { all.best[c.id] = mine; store.set(all); }
      if (won === 2) ground.win(1); else if (!won) ground.win(0);
      const realBalls = c.real.filter((r) => !/wd|nb/.test(r[2])).length, realLeft = c.balls - realBalls, theirs = {won: real, made: c.made, left: realLeft}, than = better(mine, theirs);
      const how = (m, out, balls) => `${m.won === 2 ? `Won${m.left ? ` with ${many(m.left, 'ball')} left` : ' off the last ball'}` : m.won ? 'Tied' : `Lost by ${many(c.need - 1 - m.made, 'run')}`}: ${many(m.made, 'run')} from ${many(balls, 'ball')}${out ? `, ${many(out, 'wicket')} down` : ''}.`;
      const verdict = won === 2 ? (real === 2 ? (than > 0 ? 'You won it, and quicker than they did.' : than < 0 ? 'You won it. They did it quicker.' : 'You won it, just as they did.') : real ? 'You won a match that was tied.' : 'You won a match they lost.')
        : won ? (real === 2 ? 'Tied. They won it.' : real ? 'Tied, just as it was.' : 'Tied. They lost it, so that’s better.') : real === 2 ? 'You lost one they won.' : real ? 'You lost. They tied it.' : than > 0 ? 'You lost it too, but got closer.' : 'You lost it, as they did.';
      const url = () => `${location.origin}${location.pathname}?m=${c.id}&s=${seed}&r=${s.made}`, note = make('p.tc-note', {role: 'status'});
      const share = () => copy(day ? L.share(day, s, `${location.origin}${location.pathname}?day`) : `${short(c.team)} needed ${c.need} from ${c.balls} against ${s.bowler.name}. I ${won === 2 ? 'won it' : won ? 'tied it' : `made ${s.made}`}. ${s.log.map(L.label).join(' ')}\nSame balls, your turn: ${url()}`, note, day ? 'Copied. It says nothing about the match.' : 'Copied. Whoever opens the link gets the same balls you did.');
      const faced = c.balls - s.balls, seen = [...new Set(c.real.map((r) => name(r[1])))];
      const end = make('section.lo-end', {tabIndex: -1, 'aria-label': 'How it ended'}, make('h2.lo-won', null, verdict),
        make('div.lo-two', null,
          make('section', null, make('h3', null, 'You'), make('p', null, how(mine, lost, faced)), balls),
          make('section', null, make('h3', null, `What really happened, ${c.date.slice(0, 4)}`), make('p', null, how(theirs, c.lost, realBalls)), make('ul.lo-balls', {'aria-label': 'The real over'}, c.real.map((r) => chip(r[2], `${name(r[0])}: ${r[2] === 'W' ? 'out' : r[2]}`))),
            make('p', null, `${seen.join(' and ')} to ${[...new Set(c.real.map((r) => name(r[0])))].join(', ')}. ${setting(c)}.`))),
        make('p.tc-note', null, record && was ? 'Your best at this one so far.' : was && !record ? `Your best here: ${was.won === 2 ? 'won' : was.won ? 'tied' : many(was.made, 'run')}${was.won === 2 && was.left ? ` with ${many(was.left, 'ball')} left` : ''}.` : ''),
        make('div.lo-row', null, day ? [button('Copy my result', share, true), button('Another last over', surprise), button('Back', lobby)] : [button('Play it again', () => play(c), true), button('Another last over', surprise), button('Copy a challenge', share), button('All the chases', lobby)]), note);
      top.hidden = true;
      controls.after(end);
      live.textContent = `${verdict} ${how(mine, lost, faced)}`;
      setTimeout(() => { if (!closed) { end.focus({preventScroll: true}); if (end.getBoundingClientRect().top > innerHeight - 160) end.scrollIntoView({block: 'nearest', behavior: calm ? 'auto' : 'smooth'}); } }, 900);
    }
    return api;
  }

  const read = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
  Promise.all([read(window.LAST_OVER_DATA.chases), read(window.LAST_OVER_DATA.days)]).then(([d, list]) => {
    D = d; days = L.Days(list); byId = Object.fromEntries(d.chases.map((c) => [c.id, c]));
    const q = new URLSearchParams(location.search), c = byId[q.get('m')], num = (k, most) => { const v = q.get(k); return v !== null && /^\d{1,10}$/.test(v) && +v <= most ? +v : null; }, made = num('r', c ? c.need + 5 : 0);
    if (c) play(c, num('s', 2 ** 31), {dare: made === null ? null : {made, won: made >= c.need}}); else if (q.has('day') && !(store.get().record && store.get().record.last >= days.no(new Date()))) today(); else lobby();
  }).catch((e) => { console.error(e); stage.replaceChildren(make('p.tc-note', null, 'The chases could not load. Check your connection and reload the page.')); });
})();
