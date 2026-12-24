// The Change One Ball page: pick a match, a ball and a new ending. assets/replay-engine.js does the cricket.
(function () {
  'use strict';
  const PLAYS = 2000, {KIND, CHANGES} = ReplayEngine;
  // make('button.tc-btn', {onclick, title}, child, ...): text children are always text, never HTML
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
  const stage = document.getElementById('co-stage'), live = document.getElementById('co-live');
  const show = (...kids) => stage.replaceChildren(...kids.flat().filter(Boolean));
  const overs = (balls) => `${Math.floor(balls / 6)}.${balls % 6}`, many = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
  const pct = (p) => (p <= 0 ? '0%' : p >= 1 ? '100%' : p < 0.01 ? 'under 1%' : p > 0.99 ? 'over 99%' : `${Math.round(100 * p)}%`);
  const day = (iso) => new Date(`${iso}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
  const score = ([runs, wickets]) => (wickets >= 10 ? `${runs}` : `${runs}/${wickets}`);

  let DATA, E, R, S = null, asked = 0;
  const files = {};

  const resultOf = (m) => (m.tie ? `Tied; ${m.sides[m.won]} won the super over` : `${m.sides[m.won]} won by ${m.by[0] ? many(m.by[0], 'run') : many(m.by[1], 'wicket')}`);
  const headline = (m) => `${m.sides[0]} v ${m.sides[1]}`;

  // ---------- choosing a match ----------
  const gameButton = (m) => make('button.co-game', {type: 'button', onclick: () => open(m)}, make('b', null, headline(m)),
    `${score(m.totals[0])} v ${score(m.totals[1])}. ${resultOf(m)}`, make('small', null, `${m.stage ? `${m.stage}, ` : ''}${day(m.date)}`));
  function choose() {
    S = null;
    history.replaceState(null, '', location.pathname);
    const swing = (a, b) => b.swing - a.swing, finals = DATA.matches.filter((m) => m.stage === 'Final').sort(swing).slice(0, 3);
    const famous = finals.concat(DATA.matches.filter((m) => !finals.includes(m)).sort(swing).slice(0, 6));
    const seasons = [...new Set(DATA.matches.map((m) => m.year))].reverse(), list = make('div.co-picks'), note = make('p.tc-note');
    const year = make('select.dash-select', {onchange: () => { teams(); fill(); }}, seasons.map((y) => make('option', {value: y}, String(y))));
    const team = make('select.dash-select', {onchange: () => fill()});
    const inYear = () => DATA.matches.filter((m) => m.year === +year.value);
    function teams() {
      const was = team.value, l = [...new Set(inYear().flatMap((m) => m.sides))].sort();
      team.replaceChildren(make('option', {value: ''}, 'All teams'), ...l.map((t) => make('option', {value: t, selected: t === was}, t)));
    }
    function fill() {
      const l = inYear().filter((m) => !team.value || m.sides.includes(team.value)).reverse();
      list.replaceChildren(...l.map(gameButton));
      note.textContent = `${l.length === 1 ? '1 match' : `${l.length} matches`}, latest first.`;
    }
    teams(); fill();
    show(make('section.tc-card', null, make('h2.tc-h2', null, 'Matches that turned on one ball'), make('div.co-picks', null, famous.map(gameButton))),
      make('section.tc-card', null, make('h2.tc-h2', null, 'Every match'), make('div.co-row', null, make('label', null, 'Season', year), make('label', null, 'Team', team)), note, list));
  }

  async function open(m, n, change) {
    const mine = ++asked;
    show(make('p.tc-note', null, 'Loading the match…'));
    try {
      files[m.year] = files[m.year] || await load(window.REPLAY_DATA.seasons[m.year]);
    } catch (err) { console.error(err); if (mine === asked) broken(() => open(m, n, change)); return; }
    if (mine !== asked) return;
    const game = R.open(m, files[m.year][m.id]);
    S = {m, game, n: game.balls[n] ? n : m.key, change: null, base: {}, seed: (Math.random() * 2 ** 31) >>> 0};
    S.tab = game.balls[S.n].inn;
    draw();
    if (CHANGES.includes(change)) alter(change);
    (stage.querySelector('h2') || stage).scrollIntoView({block: 'start'});
  }

  // ---------- one match ----------
  const isOut = (b) => b.out > 0;
  function mark(b) {
    if (isOut(b)) return 'W';
    if (b.kind === KIND.WIDE) return `${b.extra > 1 ? b.extra : ''}wd`;
    if (b.kind === KIND.NOBALL) return `${b.bat + b.extra > 1 ? b.bat + b.extra : ''}nb`;
    return b.kind === KIND.BYE ? `${b.extra}b` : b.bat ? String(b.bat) : '•';
  }
  const WORDS = {0: 'no run', 1: 'a single', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', W: 'a wicket', wd: 'a wide'};
  function inWords(b) {
    if (isOut(b)) return b.kind === KIND.WICKET || b.kind === KIND.WIDE_OUT ? 'a wicket' : 'a run-out';
    if (b.kind === KIND.WIDE) return b.extra > 1 ? `${b.extra} wides` : 'a wide';
    if (b.kind === KIND.NOBALL) return b.bat ? `a no-ball and ${WORDS[b.bat] || b.bat}` : 'a no-ball';
    return b.kind === KIND.BYE ? many(b.extra, 'extra') : WORDS[b.bat] || many(b.bat, 'run');
  }
  const sameAs = (b) => (b.kind === KIND.WICKET ? 'W' : b.kind === KIND.WIDE && b.extra === 1 ? 'wd' : b.kind === KIND.RUN ? String(b.bat) : null);

  function odds(m, first, label) {
    return make('div.co-bar', null, make('span', null, label), make('div.co-odds', {role: 'img', 'aria-label': `${label}: ${m.sides[0]} ${pct(first)}, ${m.sides[1]} ${pct(1 - first)}`},
      make(`i${first ? '' : '.is-empty'}`, {style: `width:${(100 * first).toFixed(1)}%`}, first > 0.12 ? pct(first) : ''), make(`i${first < 1 ? '' : '.is-empty'}`, null, first < 0.88 ? pct(1 - first) : '')));
  }
  function draw() {
    const {m, game} = S, b = game.balls[S.n], x = b.before, left = 120 - x.balls;
    const tab = (k) => make(`button.tc-btn${S.tab === k ? '.tc-btn-primary' : ''}`, {type: 'button', 'aria-pressed': String(S.tab === k), onclick: () => { S.tab = k; draw(); }}, `${m.sides[k]} innings`);
    const rows = [];
    game.balls.forEach((q) => { if (q.inn === S.tab) (rows[q.over] = rows[q.over] || []).push(q); });
    const list = make('div.co-overs', {tabIndex: 0, role: 'group', 'aria-label': 'Balls'}, rows.map((l, o) => make('div.co-over', null, make('span', null, String(o + 1)), make('div', null, l.map((q) =>
      make(`button.co-ball${isOut(q) ? '.is-w' : q.bat === 6 ? '.is-6' : q.bat === 4 ? '.is-4' : ''}`, {type: 'button', 'data-n': q.n, 'aria-pressed': String(q.n === S.n), 'aria-label': `Over ${o + 1}, ball ${q.ball}: ${inWords(q)}`,
        onclick: () => { S.n = q.n; S.change = null; draw(); const e = stage.querySelector(`[data-n="${q.n}"]`); if (e) e.focus({preventScroll: true}); }}, mark(q)))))));
    const top = stage.querySelector('.co-overs') && S.shown === S.tab ? stage.querySelector('.co-overs').scrollTop : null;
    if (S.ground && S.ground.panel) S.ground.panel.close();
    const ground = S.ground = make('div'), same = sameAs(b), out = make('div', {id: 'co-out', style: 'display:flex;flex-direction:column;gap:18px'});
    show(make('section.tc-card', null, make('div.co-row', {style: 'justify-content:space-between'}, make('h2.co-title', null, headline(m)), make('button.tc-btn', {type: 'button', onclick: choose}, 'Another match')),
      make('p.tc-note', null, [m.stage, day(m.date), m.ground].filter(Boolean).join(' · ')),
      make('div.co-sides', null, m.sides.map((t, k) => make('p', null, make('span', null, t), make('b', null, `${score(m.totals[k])} (${overs(m.totals[k][2])})`)))), make('p.tc-p', null, `${resultOf(m)}.`)),
    make('section.tc-card', null, make('h3.tc-h3', null, 'Pick a ball'), make('div.co-row', null, tab(0), tab(1)), list),
    make('section.tc-card', null, make('p.co-real', null, `Over ${b.over + 1}, ball ${b.ball}: ${x.bowlers[x.bowler].name} to ${x.bat[x.striker].name}. It was `, make('b', null, inWords(b)), '.',
      make('small', null, `${m.sides[b.inn]} were ${x.runs}/${x.wickets}${x.target ? `, needing ${x.target - x.runs} from ${many(left, 'ball')}` : ` with ${many(left, 'ball')} to come`}.`)),
    window.STADIUM && make('div.co-row', null, make('button.tc-btn', {type: 'button', onclick: () => watch(ground, [thisBall(null)])}, 'Watch it in 3D')), ground,
    make('fieldset.co-to', null, make('legend', null, 'Make it'), CHANGES.map((c) => make(`button.tc-btn${S.change === c ? '.tc-btn-primary' : ''}`, {type: 'button', 'data-to': c, disabled: c === same, 'aria-pressed': String(S.change === c),
      title: c === same ? 'That’s what happened' : null, onclick: () => alter(c)}, {0: 'Dot', W: 'Wicket', wd: 'Wide'}[c] || c)))), out);
    const box = stage.querySelector('.co-overs'), on = box.querySelector('[aria-pressed=true]');
    if (top != null) box.scrollTop = top; else if (on) box.scrollTop = on.closest('.co-over').offsetTop - box.offsetTop - 120;
    S.shown = S.tab;
  }
  function alter(change) {
    S.change = change;
    draw();
    const now = S, out = document.getElementById('co-out'), key = stage.querySelector(`[data-to="${change}"]`);
    if (key) key.focus({preventScroll: true});
    out.replaceChildren(make('p.tc-note', null, 'Playing it 2,000 times…'));
    setTimeout(() => { if (S === now && S.change === change && out.isConnected) answer(out); }, 30);         // let the line above show first
  }
  function answer(out) {
    const {m, game, n, change} = S, b = game.balls[n], play = (c) => R.odds(game, n, R.after(game, n, c), PLAYS, DraftEngine.random(S.seed + n));
    const was = S.base[n] = S.base[n] || play(null), is = play(change);
    const k = b.inn, team = m.sides[k], a = k ? 1 - was.first : was.first, z = k ? 1 - is.first : is.first, d = Math.round(100 * z) - Math.round(100 * a);
    const text = is.tie === 1 ? 'The match ends in a tie' : Math.abs(d) < 2 ? `Hardly any difference for ${team}` : `${team} go from ${pct(a)} to ${pct(z)}`, t = is.totals[k];
    history.replaceState(null, '', `${location.pathname}#m=${m.id}&b=${n}&to=${change}`);
    live.textContent = text;
    const once = make('div', {style: 'display:flex;flex-direction:column;gap:18px'}), copied = make('span.tc-note', {role: 'status'});
    out.replaceChildren(make('section.tc-card', null, make('h3.co-win', null, text), odds(m, was.first, `As it happened, after ${inWords(b)}`), odds(m, is.first, `With ${WORDS[change]} instead`),
      make('p.tc-p', null, `Left is ${m.sides[0]}, right is ${m.sides[1]}. `, t[0] === t[2] ? `${team} finish on ${t[1]}.` : `${team} would finish on about ${t[1]}, usually between ${t[0]} and ${t[2]}. They really made ${m.totals[k][0]}.`,
        is.tie === 1 ? ' A tie counts as half a win each.' : is.tie >= 0.05 ? ` ${pct(is.tie)} of the plays end in a tie, counted as half a win each.` : ''),
      make('div.co-row', null, make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: () => playOnce(once)}, 'Play it out once'),
        make('button.tc-btn', {type: 'button', onclick: () => {
          const url = location.href;
          (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(() => { copied.textContent = 'Link copied.'; }, () => { copied.replaceChildren('Copy this link: ', make('a', {href: url}, 'this ball')); });
        }}, 'Copy a link to this'), copied)), once);
  }

  // ---------- the 3D ground (assets/stadium-panel.js) ----------
  // list: [{e, info}], shown one after the other. The last ball of a match is followed by fireworks for the winner.
  function watch(box, list, winner) {
    if (box.panel) { box.panel.close(); box.panel = null; }
    let over = false;
    const p = box.panel = window.StadiumPanel({closed: () => { over = true; box.panel = null; box.replaceChildren(); }}), gone = () => over || !box.isConnected;
    box.replaceChildren(p.el);
    p.el.scrollIntoView({block: 'nearest'});
    p.open().then(async (ok) => {
      if (gone()) { p.close(); return; }
      if (!ok) { box.panel = null; box.replaceChildren(make('p.tc-note', {role: 'status'}, 'The 3D stadium didn’t open in this browser.')); return; }
      for (const x of list) {
        p.board(x.before || x.info);
        await p.play(x.e, x.info, 1.15);
        await new Promise((next) => setTimeout(next, 1100));
        if (gone()) { p.close(); return; }
      }
      if (winner != null) p.win(winner);
      live.textContent = 'The balls have all been shown.';
    });
  }
  const event = (b) => ({kind: b.kind === KIND.WICKET || b.kind === KIND.WIDE_OUT ? 'wicket' : isOut(b) ? 'runout' : b.kind === KIND.WIDE ? 'wide' : b.kind === KIND.NOBALL ? 'noball' : b.kind === KIND.BYE ? 'bye' : 'run', bat: b.bat, runs: b.bat + b.extra});
  const changed = (c) => (c === 'W' ? {kind: 'wicket', bat: 0, runs: 0} : c === 'wd' ? {kind: 'wide', bat: 0, runs: 1} : {kind: 'run', bat: +c, runs: +c});
  // What the big screen says about innings `inn` of side k.
  const screen = (inn, k) => ({side: k, team: S.m.sides[k], score: `${inn.runs}/${inn.wickets}`, note: !inn.target ? `${overs(inn.balls)} overs` : inn.runs >= inn.target ? 'Target reached' : inn.balls >= 120 || inn.wickets >= 10 ? (inn.target - inn.runs === 1 ? 'Scores level' : `Fell ${inn.target - inn.runs - 1} short`) : `Need ${inn.target - inn.runs} from ${120 - inn.balls}`});
  function thisBall(change) {
    const {game, n} = S, b = game.balls[n], x = b.before;
    return {e: change == null ? event(b) : changed(change), before: screen(x, b.inn), info: {...screen(R.after(game, n, change), b.inn), bowler: x.bowlers[x.bowler].id, text: `${x.bowlers[x.bowler].name} to ${x.bat[x.striker].name}: ${change == null ? inWords(b) : WORDS[change]}`}};
  }

  // ---------- one version of what might have been ----------
  function playOnce(box) {
    const {m, game, n, change} = S, start = R.after(game, n, change), talk = [], reel = [thisBall(change)], rng = DraftEngine.random((Math.random() * 2 ** 31) >>> 0);
    // Names come from the innings after the ball, by place in the order: nobody's place changes while it plays.
    const r = R.rest(game, n, start, rng, (inn, e) => {
      const out = e.kind === 'wicket' || e.kind === 'runout', batter = inn.bat[e.striker].name;
      const what = e.kind === 'wicket' ? `OUT for ${inn.made[e.out]}` : e.kind === 'runout' ? `run out: ${inn.bat[e.out].name} goes for ${inn.made[e.out]}` : e.kind === 'wide' ? (e.runs > 1 ? `${e.runs} wides` : 'wide') : e.kind === 'bye' ? many(e.runs, 'extra')
        : `${e.kind === 'noball' ? 'no-ball, ' : ''}${WORDS[e.bat]}`;
      talk.push([`${e.over}.${e.ball}`, `${inn.bowlers[e.bowler].name} to ${batter}: ${what}`, out ? 'is-w' : e.bat >= 4 ? 'is-big' : '']);
      // The film: every wicket and boundary, and the ball that ends an innings.
      if (out || e.bat >= 4 || inn.done) reel.push({e: {kind: e.kind, bat: e.bat, runs: e.runs}, info: {...screen(inn, inn.target ? 1 : 0), bowler: inn.bowlers[e.bowler].id, text: `${e.over}.${e.ball}  ${inn.bowlers[e.bowler].name} to ${batter}: ${what}`}});
      if (e.end || inn.done) talk.push(['', `${m.sides[inn.target ? 1 : 0]} ${inn.runs}/${inn.wickets} after ${overs(inn.balls)}`, '']);
    });
    const [a, b] = r.innings, left = 120 - b.balls, film = make('div');
    if (box.film && box.film.panel) box.film.panel.close();
    box.film = film;
    const text = r.winner === null ? 'This time it’s a tie' : r.winner === 0 ? `This time ${m.sides[0]} win by ${many(a.runs - b.runs, 'run')}` : `This time ${m.sides[1]} win by ${many(10 - b.wickets, 'wicket')}${left ? ` with ${many(left, 'ball')} to spare` : ''}`;
    live.textContent = text;
    box.replaceChildren(make('section.tc-card', null, make('h3.co-win', null, text), make('p.tc-note', null, 'One of the 2,000 or so ways it could go. Press again for another.'),
      window.STADIUM && make('div.co-row', null, make('button.tc-btn', {type: 'button', onclick: () => watch(film, reel, r.winner)}, 'Watch the highlights in 3D')), film,
      talk.length ? make('ol.co-talk', {tabIndex: 0, 'aria-label': 'Ball by ball after your change'}, talk.map(([at, t, c]) => make(`li${c ? '.' + c : ''}`, null, make('span', null, at), make('span', null, t)))) : make('p.tc-p', null, 'Your ball ended the match.')),
    make('div.co-two', null, card(m, a, 0), card(m, b, 1)));
  }
  function card(m, inn, k) {
    const how = (i) => (inn.out[i] == null ? (i < inn.next ? 'not out' : null) : inn.out[i] < 0 ? 'run out' : `out to ${inn.bowlers[inn.out[i]].name}`);
    const num = (...l) => l.map((x) => make('td.tc-num', null, String(x))), th = (l) => make('thead', null, make('tr', null, l.map((t, i) => make(`th${i ? '.tc-num' : ''}`, {scope: 'col'}, t))));
    return make('section.tc-card', null, make('h3.tc-h3', null, `${m.sides[k]} ${inn.runs}/${inn.wickets} (${overs(inn.balls)})`),
      make('div.co-scroll', null, make('table.tc-table', null, th(['Batter', 'R', 'B', '4s', '6s']), make('tbody', null, inn.bat.map((q, i) => how(i) && make('tr', null, make('td', null, q.name, make('small', {style: 'display:block'}, how(i))), num(inn.made[i], inn.faced[i], inn.fours[i], inn.sixes[i]))).filter(Boolean)))),
      make('p.tc-note', null, `Extras ${inn.extras}.`),
      make('div.co-scroll', null, make('table.tc-table', null, th(['Bowler', 'O', 'R', 'W']), make('tbody', null, inn.bowlers.map((q, i) => (inn.bowled[i] || inn.conceded[i]) && make('tr', null, make('td', null, q.name), num(overs(inn.bowled[i]), inn.conceded[i], inn.took[i]))).filter(Boolean)))));
  }

  // ---------- start ----------
  const load = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); });
  function broken(again) {
    show(make('div.tc-card', null, make('p.tc-p', null, 'The match data didn’t load. Check your connection and try again.'), make('div.co-row', null, make('button.tc-btn', {type: 'button', onclick: again}, 'Try again'))));
  }
  load(window.REPLAY_DATA.matches).then((d) => {
    DATA = d; E = DraftEngine.Engine(d.tables); R = ReplayEngine.Replay(E, d);
    const q = new URLSearchParams(location.hash.slice(1)), m = d.matches.find((x) => x.id === q.get('m'));
    if (m) open(m, q.has('b') ? +q.get('b') : m.key, q.get('to')); else choose();
  }).catch((err) => { console.error(err); broken(() => location.reload()); });
})();
