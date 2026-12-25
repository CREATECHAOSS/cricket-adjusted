// The Timeless Test page: choose two elevens, see who wins how often, then play one match. assets/timeless-core.js does the cricket.
(function () {
  'use strict';
  const {random, TIE, FAMOUS, dayOf, seedOf} = TimelessCore, PLAYS = 1000, SCAN = [0, 0.1, 0.2, 0.3, 0.4, 0.5], EACH = 300;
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
  const stage = document.getElementById('tt-stage'), live = document.getElementById('tt-live');
  const many = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`, overs = (inn, i) => `${Math.floor(inn.balls[i] / 6)}${inn.balls[i] % 6 ? `.${inn.balls[i] % 6}` : ''}`;
  const seed = () => (Math.random() * 2 ** 31) >>> 0, day = (iso) => new Date(`${iso}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
  const button = (text, onclick, main, more) => make(`button.tc-btn${main ? '.tc-btn-primary' : ''}`, {type: 'button', onclick, ...more}, text);
  let T, S, run = 0, ground3d = null;
  const closeGround = () => { if (ground3d) { ground3d.close(); ground3d = null; } };

  // ---------- elevens ----------
  const teamOf = (name) => T.teams.indexOf(name);
  function realSide(g, k) { return {title: `${T.name(g.teams[k])}, ${g.year}`, xi: T.E.battingOrder(g.xi[k].map((i) => ({...T.players[i], pos: T.players[i].place}))).map((q) => T.players[q.id])}; }
  function famous([team, date, title]) { const g = T.games.find((x) => x.date === date && x.teams.includes(teamOf(team))); return {...realSide(g, g.teams.indexOf(teamOf(team))), title}; }
  const inOrder = (xi) => xi.slice().sort((a, b) => a.place - b.place);
  const bestSide = (team) => ({title: team === null ? 'The best ever' : `The best of ${T.name(team)}`, xi: inOrder(T.best({team}))});
  const other = (k) => S.sides[1 - k];
  // What a side is called in a sentence: "West Indies", or "West Indies, 1984" against another West Indies.
  const plain = (k) => S.sides[k].title.replace(/ \(changed\)$/, ''), short = (k) => plain(k).split(',')[0];
  const label = (k) => (short(0) !== short(1) ? short(k) : plain(0) !== plain(1) ? plain(k) : `${plain(k)} (${k ? 'second' : 'first'} side)`);
  const link = () => history.replaceState(null, '', `#${T.pack(S.sides.map((s) => s.xi), S)}`);

  function changed() { S.titles = S.sides.map((s) => s.title); link(); setup(); }
  function choose(k, value) {
    const [kind, x] = value.split(':');
    S.open[k] = kind === 'real';
    if (kind === 'famous') S.sides[k] = famous(FAMOUS[+x]); else if (kind === 'best') S.sides[k] = bestSide(x === '' ? null : +x);
    S.picked[k] = value;
    changed();
    const e = document.getElementById(`tt-pick${k}`); if (e) e.focus({preventScroll: true});
  }
  const countries = () => { const n = {}; T.games.forEach((g) => g.teams.forEach((t) => { n[t] = (n[t] || 0) + 1; })); return Object.keys(n).map(Number).filter((t) => n[t] >= 100).sort((a, b) => n[b] - n[a]); };
  function picker(k) {
    const at = S.picked[k], opt = (v, t) => make('option', {value: v, selected: v === at}, t);
    return make('label.tt-pick', null, 'Choose a side', make('select.dash-select', {id: `tt-pick${k}`, onchange: (e) => choose(k, e.target.value)},
      at === 'own' && opt('own', 'Your own eleven'), make('optgroup', {label: 'Famous sides'}, FAMOUS.map((f, i) => opt(`famous:${i}`, f[2]))),
      make('optgroup', {label: 'Best ever (20 Tests or more)'}, opt('best:', 'The world'), countries().map((t) => opt(`best:${t}`, T.name(t)))), make('optgroup', {label: 'From a real Test'}, opt('real', 'Find a Test…'))));
  }
  function realTest(k) {
    const box = make('div.tt-real'), years = (t) => [...new Set(T.games.filter((g) => g.teams.includes(t) && g.xi[g.teams.indexOf(t)]).map((g) => g.year))].reverse();
    const all = [...new Set(T.games.flatMap((g) => g.teams))].sort((a, b) => T.name(a).localeCompare(T.name(b)));
    const team = make('select.dash-select', {onchange: () => fillYears()}, all.map((t) => make('option', {value: t, selected: t === S.team[k]}, T.name(t))));
    const year = make('select.dash-select', {onchange: () => fillGames()}), game = make('select.dash-select');
    function fillYears() { S.team[k] = +team.value; year.replaceChildren(...years(+team.value).map((y) => make('option', {value: y}, String(y)))); fillGames(); }
    function fillGames() {
      const t = +team.value;
      game.replaceChildren(...T.games.filter((g) => g.year === +year.value && g.teams.includes(t) && g.xi[g.teams.indexOf(t)]).map((g) => make('option', {value: g.i}, `v ${T.name(g.teams[1 - g.teams.indexOf(t)])}, ${g.ground}, ${day(g.date).replace(/ \d+$/, '')}`)));
    }
    fillYears();
    box.append(make('div.tt-row', null, make('label', null, 'Team', team), make('label', null, 'Year', year)), make('label.tt-pick', null, 'Test', game),
      make('div', null, button('Use this eleven', () => { const g = T.games[+game.value]; S.sides[k] = realSide(g, g.teams.indexOf(+team.value)); S.open[k] = false; S.picked[k] = 'own'; changed(); }, true)));
    return box;
  }
  function man(q, k, i) {
    const li = make('li'), years = q.first === q.last ? q.first : `${q.first}–${q.last}`;
    const swap = button('Swap', () => finder(), false, {'aria-label': `Swap ${q.name}`, 'aria-expanded': 'false'});
    swap.classList.add('tt-swap');
    function finder() {
      const old = li.querySelector('.tt-find');
      swap.setAttribute('aria-expanded', String(!old));
      if (old) { old.remove(); return; }
      const list = make('div', {style: 'display:grid;gap:6px'}), input = make('input', {type: 'search', placeholder: 'Any Test cricketer', 'aria-label': `Who plays instead of ${q.name}?`, autocomplete: 'off', oninput: () => fill()});
      const fill = () => {
        const found = T.find(input.value).filter((x) => !S.sides[k].xi.includes(x));
        list.replaceChildren(...(found.length ? found.map((x) => make('button', {type: 'button', onclick: () => take(x)}, x.name, make('small', null, `${x.team}, ${x.first}–${x.last}`))) : input.value.trim() ? [make('p.tc-note', null, 'Nobody by that name who isn’t already in the side.')] : []));
      };
      const take = (x) => {
        const s = S.sides[k], xi = s.xi.slice(); xi[i] = x;
        S.sides[k] = {title: / \(changed\)$/.test(s.title) || s.title === 'Your eleven' ? s.title : `${s.title} (changed)`, xi: inOrder(xi)}; S.picked[k] = 'own';
        changed(); live.textContent = `${x.name} plays instead of ${q.name}.`;
        const e = document.getElementById(`tt-pick${k}`); if (e) e.focus({preventScroll: true});
      };
      li.append(make('div.tt-find', null, input, list)); input.focus();
    }
    li.append(make('div.tt-man', null, make('span', null, q.name, make('small', null, `${S.sides[k].xi.every((x) => x.team === q.team) ? '' : `${q.team}, `}${years}`)), make('b', null, String(q.rBat)), make('b', null, q.rBowl === null ? '–' : String(q.rBowl)), swap));
    return li;
  }
  function sideCard(k) {
    const s = S.sides[k];
    return make('section.tc-card.tt-side', {'aria-label': label(k)}, make('h2.tt-name', null, s.title), picker(k), S.open[k] && realTest(k),
      make('div', null, make('div.tt-man.tt-cols', null, make('span', null, 'Batting order'), make('b', null, 'Bat'), make('b', null, 'Bowl'), make('span')), make('ol.tt-xi', null, s.xi.map((q, i) => man(q, k, i)))));
  }

  // ---------- who wins ----------
  const answer = make('section.tc-card', {'aria-label': 'Who wins'});
  function odds(a, n) {
    const p = a / n, x = Math.round(100 * p), l = `${x}%`, r = `${100 - x}%`;
    return make('div.tt-odds', {role: 'img', 'aria-label': `${label(0)} ${l}, ${label(1)} ${r}`}, make(`i${p ? '' : '.is-empty'}`, {style: `width:${(100 * p).toFixed(1)}%`}, p > 0.1 ? l : ''), make(`i${p < 1 ? '' : '.is-empty'}`, null, p < 0.9 ? r : ''));
  }
  function headline(a, n) {
    const p = a / n, k = p >= 0.5 ? 0 : 1, x = Math.round(100 * Math.max(p, 1 - p));
    return x <= 52 ? 'Nothing between them' : `${label(k)} win ${x} times in 100`;
  }
  // Plays in slices, so the page never freezes. each(match) as they finish; then when all are done.
  function plays(n, opt, each, then) {
    const mine = run, rng = random(seedOf(`${T.pack(S.sides.map((s) => s.xi), S)} ${opt.rise}`));
    let i = 0;
    (function slice() {
      if (mine !== run) return;
      const stop = performance.now() + 14;
      while (i < n && performance.now() < stop) each(T.match(S.sides.map((s) => s.xi), {...opt, first: i % 2}, rng), ++i);
      if (i < n) setTimeout(slice, 0); else then();
    })();
  }
  const options = (rise) => ({rise: rise === undefined ? S.rise : rise, level: S.decade ? T.decades.find(([d]) => d === S.decade)[1] : T.modern});
  function ask() {
    run++;
    const bad = S.sides.map((s, k) => (T.wrong(s.xi) ? `${label(k)}: ${T.wrong(s.xi)}.` : null)).filter(Boolean);
    if (bad.length) { answer.replaceChildren(make('h2.tt-win', null, 'They can’t play yet'), ...bad.map((b) => make('p.tc-p', null, b))); return; }
    let won = 0, done = 0, spent = 0;
    const first = [[0, 0], [0, 0]], head = make('h2.tt-win', null, 'Playing…'), bar = make('div'), note = make('p.tc-note', null, ' '), rise = make('p.tc-p');
    const poster = window.Poster.poster(matchPoster); poster.open.disabled = true;
    answer.replaceChildren(head, bar, note, rise, make('div.tt-row', null, button('Play one Test', () => begin(), true), button('Enter the Timeless Cup', () => cup()), button('Copy a link to this match-up', copy, false, {id: 'tt-copy'}), poster.open), poster.box);
    const mid = (s) => s.xi.reduce((t, q) => t + q.mid / 11, 0), gap = mid(S.sides[0]) - mid(S.sides[1]);
    plays(PLAYS, options(), (m, i) => {
      done += 1; spent += m.spent; won += m.result === TIE ? 0.5 : m.result === 0 ? 1 : 0;
      const inn = m.innings[0]; first[inn.team][0] += inn.runs; first[inn.team][1]++;
      if (i % 50 === 0) { head.textContent = headline(won, done); bar.replaceChildren(odds(won, done)); }
    }, () => {
      S.odds = won; poster.open.disabled = false; head.textContent = headline(won, done); bar.replaceChildren(odds(won, done)); live.textContent = headline(won, done);
      note.textContent = `From ${PLAYS.toLocaleString('en-GB')} Tests. Batting first, ${label(0)} make ${Math.round(first[0][0] / first[0][1])} on average and ${label(1)} ${Math.round(first[1][0] / first[1][1])}. A match lasts about ${Math.round(spent / done / TimelessCore.DAY)} days.`;
      if (Math.abs(gap) >= 12) level(rise, gap);
    });
  }
  // How far would the standard have to have risen for the two to be level?
  function level(box, gap) {
    const old = gap < 0 ? 0 : 1, p = [];
    box.textContent = 'Working out how much the standard would have to have risen…';
    (function next(j) {
      if (j === SCAN.length) {
        // a straight line through the log-odds of all the levels tried, which is steadier than the two nearest to even
        const y = p.map((x) => Math.log((x * EACH + 1) / (EACH - x * EACH + 1))), n = SCAN.length, mx = SCAN.reduce((a, b) => a + b, 0) / n, my = y.reduce((a, b) => a + b, 0) / n;
        const slope = SCAN.reduce((t, x, k) => t + (x - mx) * (y[k] - my), 0) / SCAN.reduce((t, x) => t + (x - mx) ** 2, 0), even = slope < 0 ? mx - my / slope : my > 0 ? 1 : 0, x = 5 * Math.round(20 * even);
        if (x <= 0) box.textContent = `${label(1 - old)} have the edge even if cricketers never got better.`;
        else if (x > 50) box.textContent = `Even if cricketers had got 50% better every hundred years, ${label(old)} would win more often.`;
        else box.replaceChildren('They’d be level if cricketers had got ', make('b', null, `about ${x}% better`), ' every hundred years. Nobody knows how much they really did.');
        return;
      }
      let w = 0;
      plays(EACH, options(SCAN[j]), (m) => { w += m.result === TIE ? 0.5 : m.result === old ? 1 : 0; }, () => { p.push(w / EACH); next(j + 1); });
    })(0);
  }
  async function copy() {
    let ok = true;
    try { await navigator.clipboard.writeText(location.href); } catch (err) { ok = false; }
    live.textContent = ok ? 'Link copied.' : 'Copy the address of this page.';
    const b = document.getElementById('tt-copy'); if (b) b.textContent = ok ? 'Link copied' : 'Copy the address above';
  }

  // ---------- posters ----------
  const life = (q) => (q.first === q.last ? String(q.first) : `${q.first}–${q.last}`), old = (s) => s.xi.reduce((t, q) => t + q.mid / 11, 0) < 1960;
  const matchPoster = () => ({kicker: 'THE TIMELESS TEST', title: `${label(0)} v ${label(1)}`, line: `${headline(S.odds, PLAYS)}.`, old: S.sides.every(old),
    sides: S.sides.map((s, k) => ({name: plain(k), share: `${k ? 100 - Math.round(100 * S.odds / PLAYS) : Math.round(100 * S.odds / PLAYS)}%`, rows: s.xi.map((q) => ({name: q.name, note: `${q.team}, ${life(q)}`}))}))});
  const cupPoster = (k, s) => ({kicker: 'THE TIMELESS CUP', title: `${cupName(s)} win the cup`, line: `Beat ${k.rounds.map((r) => { const i = r.sides.indexOf(s); return cupName(r.sides[i ^ 1]); }).join('; ')}.`, old: old(s), cols: ['Bat', 'Bowl'],
    sides: [{rows: s.xi.map((q) => ({name: q.name, note: `${q.team}, ${life(q)}`, a: q.rBat, b: q.rBowl}))}]});

  // ---------- setting up ----------
  function settings() {
    const told = make('span'), say = () => { told.textContent = S.rise ? `${Math.round(100 * S.rise)}% better every hundred years` : 'Not at all'; };
    say();
    const range = make('input', {type: 'range', min: 0, max: 50, step: 5, value: Math.round(100 * S.rise), oninput: (e) => { S.rise = e.target.value / 100; say(); range.setAttribute('aria-valuetext', told.textContent); }, onchange: () => { link(); ask(); }});
    return make('section.tc-card', null, make('h2.tc-h3', null, 'Make it fair, your way'), make('div.tt-set', null,
      make('div', null, make('label', null, 'How much better have cricketers got? ', make('b', null, told), range), make('p.tc-note', null, 'Scorecards can’t tell us, so it’s your call.')),
      make('div', null, make('label', null, 'Pitches', make('select.dash-select', {style: 'display:block;width:100%;margin-top:6px', onchange: (e) => { S.decade = +e.target.value; link(); ask(); }},
        make('option', {value: 0, selected: !S.decade}, `Today’s: ${Math.round(T.modern)} runs a wicket`), T.decades.filter(([d]) => d < 2000).map(([d, r]) => make('option', {value: d, selected: S.decade === d}, `The ${d}s: ${Math.round(r)} runs a wicket`)))),
      make('p.tc-note', null, 'Harder pitches make shorter matches.'))));
  }
  function setup() {
    closeGround();
    const y = window.scrollY;
    stage.replaceChildren(answer, make('div.tt-two', null, sideCard(0), sideCard(1)), settings());
    window.scrollTo(0, y);
    ask();
  }

  // ---------- one match ----------
  const names = (m) => m.innings.map((n, i) => `${label(n.team)}${m.innings.slice(0, i).some((x) => x.team === n.team) ? ' (second innings)' : ''}`);
  const total = (inn) => (inn.wickets === 10 ? `${inn.runs}` : `${inn.runs}/${inn.wickets}`);
  const resultText = (m) => (m.result === TIE ? 'A tie!' : `${label(m.result)} win by ${m.margin.innings ? `an innings and ${many(m.margin.runs, 'run')}` : m.margin.runs ? many(m.margin.runs, 'run') : many(m.margin.wickets, 'wicket')}`);
  function begin() {
    run++;
    const rng = random(seed()), first = rng() < 0.5 ? 0 : 1;
    S.game = {m: T.start(S.sides.map((s) => s.xi), {...options(), first}, rng), rng, talk: [], film: []};
    tell(`${label(first)} win the toss and bat.`, true);
    draw(true);
  }
  const when = (m) => { const o = m.spent % TimelessCore.DAY; return `Day ${dayOf(m)}, ${o < 30 ? 'morning' : o < 60 ? 'afternoon' : 'evening'}`; };
  function tell(text, big) { const g = S.game; g.talk.unshift([when(g.m), text, big]); }
  const screen = (m, inn) => { const by = T.E.lead(m); return {side: inn.team, team: label(inn.team).slice(0, 22), score: `${inn.runs}/${inn.wickets}`, note: m.innings.length === 1 ? `${inn.over} overs` : by === 0 ? 'Scores level' : by > 0 ? `Lead by ${by}` : m.innings.length === 4 ? `Need ${1 - by}` : `Trail by ${-by}`}; };
  function oneBall() {
    const g = S.game, m = g.m, inn = T.E.live(m), n = m.innings.length, before = screen(m, inn), s = inn.striker, was = inn.made[s];
    const e = T.ball(m, g.rng), bat = inn.bat[s], bowler = inn.bowlers[e.bowler], now = inn.made[s];
    for (const x of [100, 200, 300, 400]) if (was < x && now >= x) tell(`${bat.name} reaches ${x}.`, true);
    if (e.out !== null) {
      const b = inn.bat[e.out], c = e.kind === 'wicket' ? `${b.name} out for ${inn.made[e.out]}, to ${bowler.name}` : `${b.name} run out for ${inn.made[e.out]}`;
      tell(`${c}. ${label(inn.team)} ${total(inn)}.`);
      if (e.kind === 'wicket' && inn.took[e.bowler] === 5) tell(`Five wickets for ${bowler.name}.`, true);
    }
    if (e.out !== null || m.result !== null) {
      g.film.push({e, before, info: {...screen(m, inn), bowler: bowler.id, spin: !!bowler.spin, text: e.out !== null ? `${inn.bat[e.out].name} ${e.kind === 'runout' ? 'run out' : `b ${bowler.name}`} ${inn.made[e.out]}` : `${bat.name} wins it off ${bowler.name}`}});
      if (g.film.length > 4) g.film.shift();
    }
    if (inn.done) {
      tell(`${label(inn.team)} ${inn.wickets === 10 ? 'all out for' : 'finish on'} ${total(inn)}.`, true);
      if (m.result !== null) tell(`${resultText(m)}.`, true); else if (m.followOn && m.innings.length === 3 && n === 2) tell(`${label(inn.team)} are made to follow on.`, true);
    }
    return e;
  }
  function go(until) {
    const g = S.game, n = g.m.innings.length, w = T.E.live(g.m).wickets, o = g.m.spent;
    do oneBall(); while (g.m.result === null && !until(g.m, {n, w, o}));
    live.textContent = g.talk[0][1];
    draw();
  }
  const newInnings = (m, x) => m.innings.length > x.n;
  const STEPS = [['Next wicket', (m, x) => newInnings(m, x) || T.E.live(m).wickets > x.w], ['Next session', (m, x) => newInnings(m, x) || m.spent >= (Math.floor(x.o / 30) + 1) * 30], ['Next innings', newInnings], ['To the end', () => false]];
  function draw(fresh) {
    closeGround();
    const {m, talk, film} = S.game, inn = T.E.live(m), title = names(m), over = m.result !== null, lead = T.E.lead(m), at = (i) => `${inn.bat[i].name} ${inn.made[i]}*`, box = make('div'), last = inn.bowler === null ? inn.lastBowler : inn.bowler;
    const state = m.innings.length === 1 ? `${inn.over} overs` : lead > 0 ? `lead by ${lead}` : lead === 0 ? 'scores level' : m.innings.length === 4 ? `need ${1 - lead} to win` : `trail by ${-lead}`;
    const was = document.activeElement && document.activeElement.dataset.step;
    stage.replaceChildren(
      make('section.tt-board', {'aria-label': 'Scoreboard'}, over ? make('h2.tt-now', null, resultText(m)) : make('h2.tt-now', null, make('span', null, label(inn.team)), make('span', null, total(inn))),
        over ? make('p', null, `It took ${many(dayOf({spent: m.spent - 1}), 'day')} and ${m.spent} overs.`) : make('p', null, make('b', null, `${at(inn.striker)}, ${at(inn.partner)}`), ` · ${when(m)} · ${state}`),
        !over && last !== null && make('p', null, `${inn.bowlers[last].name} ${inn.took[last]}/${inn.conceded[last]}`),
        m.innings.slice(0, over ? undefined : -1).map((n, i) => make('p', null, `${title[i]}: `, make('b', null, total(n))))),
      make('div.tt-row', null, over ? [button('Play another', begin, true, {'data-step': 'again'}), window.STADIUM && button('Watch the last wickets in 3D', () => watch(box, film, m.result === TIE ? null : m.result))]
        : STEPS.map(([t, f], i) => button(t, () => go(f), i === 0, {'data-step': t})), button('Back to the elevens', () => { S.game = null; setup(); stage.scrollIntoView({block: 'start'}); })),
      box, make('section.tc-card', null, make('h3.tc-h3', null, over ? 'The story' : 'The story so far'), make('ol.tt-talk', {tabIndex: 0, 'aria-label': 'What has happened, latest first'}, talk.slice(0, 80).map(([t, x, big]) => make(`li${big ? '.is-big' : ''}`, null, make('span', null, t), make('span', null, x))))),
      ...m.innings.map((n, i) => card(n, title[i])).reverse());
    if (fresh) stage.scrollIntoView({block: 'start'});
    const f = was && (stage.querySelector(`[data-step="${was}"]`) || stage.querySelector('[data-step]')); if (f) f.focus({preventScroll: true});
  }
  function watch(box, list, winner) {
    closeGround();
    let shut = false;
    const p = ground3d = window.StadiumPanel({closed: () => { shut = true; if (ground3d === p) ground3d = null; box.replaceChildren(); }}), gone = () => shut || ground3d !== p || !box.isConnected;
    box.replaceChildren(p.el); p.el.scrollIntoView({block: 'nearest'});
    p.open().then(async (ok) => {
      if (gone()) { p.close(); return; }
      if (!ok) { if (ground3d === p) ground3d = null; box.replaceChildren(make('p.tc-note', {role: 'status'}, 'The 3D stadium didn’t open in this browser.')); return; }
      if (!await p.reel(list, winner) && gone()) p.close();
    });
  }
  function card(inn, title) {
    const how = (i) => (inn.out[i] === null ? (i < inn.next ? 'not out' : null) : inn.out[i] < 0 ? 'run out' : `out to ${inn.bowlers[inn.out[i]].name}`);
    const num = (...l) => l.map((x) => make('td.tc-num', null, String(x))), head = (l) => make('thead', null, make('tr', null, l.map((t, i) => make(`th${i ? '.tc-num' : ''}`, {scope: 'col'}, t))));
    return make('section.tc-card.tt-card', null, make('h3.tc-h3', null, `${title}: ${total(inn)}`), make('div.tt-two', null,
      make('div.tt-scroll', null, make('table.tc-table', null, head(['Batter', 'R', 'B', '4s', '6s']), make('tbody', null, inn.bat.map((q, i) => how(i) && make('tr', null, make('td', null, q.name, make('small', null, how(i))), num(inn.made[i], inn.faced[i], inn.fours[i], inn.sixes[i]))))), make('p.tc-note', null, `${many(inn.extras, 'extra')} in ${inn.over} overs.`)),
      make('div.tt-scroll', null, make('table.tc-table', null, head(['Bowler', 'O', 'M', 'R', 'W']), make('tbody', null, inn.bowlers.map((q, i) => ({q, i})).filter(({i}) => inn.balls[i] || inn.conceded[i]).sort((a, b) => inn.balls[b.i] - inn.balls[a.i]).map(({q, i}) => make('tr', null, make('td', null, q.name), num(overs(inn, i), inn.maidens[i], inn.conceded[i], inn.took[i]))))))));
  }

  // ---------- the cup: the first eleven on the page and fifteen famous sides ----------
  const ROUNDS = ['Round of sixteen', 'Quarter-finals', 'Semi-finals', 'The final'], CUPS = 200;
  function cup() {
    run++; closeGround();
    const rng = random(seed()), mine = S.sides[0], rest = FAMOUS.map(famous).filter((s) => s.title !== mine.title), all = [{...mine, you: true}, ...rest].slice(0, 16);
    for (let i = all.length - 1; i > 0; i--) { const j = Math.floor(rng() * (i + 1)); [all[i], all[j]] = [all[j], all[i]]; }
    S.cup = {all, rng, rounds: [], in: all, odds: null};
    drawCup(true);
    chances();
  }
  // How often each side wins the cup from this draw.
  function chances() {
    const mine = run, k = S.cup, xis = k.all.map((s) => s.xi), won = xis.map(() => 0), rng = random(seed());
    let n = 0;
    (function slice() {
      if (mine !== run || S.cup !== k) return;
      const stop = performance.now() + 14;
      while (n < CUPS && performance.now() < stop) { won[T.champion(xis, options(), rng)]++; n++; }
      if (n < CUPS) { setTimeout(slice, 0); return; }
      k.odds = won.map((w) => w / CUPS);
      if (!k.rounds.length) drawCup();
    })();
  }
  // A famous side with a man changed is yours: the real one may be in the cup too
  const cupName = (s) => (/ \(changed\)$/.test(s.title) ? 'Your eleven' : s.title);
  function gameLine(g, a, b) {
    const m = g.m, sum = (t) => m.innings.filter((n) => n.team === t).map((n) => total(n)).join(' and '), by = m.margin, how = by.innings ? `by an innings and ${many(by.runs, 'run')}` : `by ${by.runs ? many(by.runs, 'run') : many(by.wickets, 'wicket')}`;
    const top = m.innings.flatMap((n) => n.made.map((r, i) => ({r, q: n.bat[i], not: n.out[i] === null}))).sort((x, y) => y.r - x.r)[0];
    const side = (s, t) => make(`p.tt-tie-side${m.result === t ? '.is-won' : ''}${s.you ? '.is-you' : ''}`, null, make('b', null, cupName(s)), make('span', null, sum(t)));
    return make('li.tt-tie', null, side(a, 0), side(b, 1), make('small', null, `${cupName(m.result ? b : a)} win ${how}. Top score: ${top.q.name} ${top.r}${top.not ? '*' : ''}.`));
  }
  function nextRound() {
    const k = S.cup, now = k.in, games = T.round(now.map((s) => s.xi), options(), k.rng);
    k.rounds.push({games, sides: now}); k.in = games.map((g) => now[g.won]);
    const you = k.in.some((s) => s.you), was = now.some((s) => s.you), left = k.in.length;
    live.textContent = left === 1 ? `${cupName(k.in[0])} win the cup.` : was ? (you ? 'Your side go through.' : 'Your side are out.') : `${ROUNDS[k.rounds.length - 1]} played.`;
    drawCup();
  }
  function drawCup(fresh) {
    const k = S.cup, n = k.rounds.length, left = k.in.length, you = k.all.find((s) => s.you), alive = k.in.includes(you), out = k.rounds.findIndex((r, i) => r.sides.includes(you) && !(k.rounds[i + 1] ? k.rounds[i + 1].sides : k.in).includes(you));
    const head = left === 1 ? (alive ? `${cupName(you)} win the Timeless Cup` : `${cupName(k.in[0])} win the Timeless Cup`) : n === 0 ? 'The Timeless Cup' : alive ? `${cupName(you)} are through` : `${cupName(you)} are out`;
    const note = left === 1 ? (alive ? 'Four Tests, four wins.' : `${cupName(you)} went out in the ${ROUNDS[out].toLowerCase().replace('the ', '')}.`) : n === 0 ? `${cupName(you)} and fifteen famous sides. Lose once and you’re out.` : `Next: ${ROUNDS[n].toLowerCase()}.`;
    const best = k.odds && n === 0 ? k.all.map((s, i) => ({s, p: k.odds[i]})).sort((a, b) => b.p - a.p) : null, pc = (p) => (p ? `${Math.max(1, Math.round(100 * p))}%` : 'under 1%');
    const poster = left === 1 && window.Poster.poster(() => cupPoster(k, k.in[0]), 'Make a poster of the winners');
    stage.replaceChildren(make('section.tt-board', {'aria-label': 'The Timeless Cup'}, left === 1 && window.TrophyBox ? window.TrophyBox(cupName(k.in[0])) : '', make('h2.tt-now', null, head), make('p', null, note),
        n === 0 ? make('p', null, best ? `From this draw, ${best[0].s === you ? 'you are favourites' : `${cupName(best[0].s)} are favourites`} at ${pc(best[0].p)}.${best[0].s === you ? '' : ` You have ${pc(best.find((x) => x.s === you).p)}.`}` : 'Working out who the favourites are…') : ''),
      make('div.tt-row', null, left > 1 ? button(n === 3 ? 'Play the final' : `Play the ${ROUNDS[n].toLowerCase()}`, nextRound, true, {'data-step': 'round'}) : button('Play another cup', cup, true, {'data-step': 'round'}), left === 1 ? poster.open : '', button('Back to the elevens', () => { S.cup = null; setup(); stage.scrollIntoView({block: 'start'}); })),
      left === 1 ? poster.box : '',
      left === 1 ? '' : make('section.tc-card', null, make('h3.tc-h3', null, `${ROUNDS[n]}: the draw`), make('ol.tt-draw', null, Array.from({length: left / 2}, (x, i) => make('li', null, ...[k.in[2 * i], k.in[2 * i + 1]].flatMap((s, j) => [j ? make('span', null, ' v ') : null, make(`b${s.you ? '.is-you' : ''}`, null, cupName(s))]))))),
      ...k.rounds.map((r, i) => make('section.tc-card', null, make('h3.tc-h3', null, ROUNDS[i]), make('ol.tt-ties', null, r.games.map((g, j) => gameLine(g, r.sides[2 * j], r.sides[2 * j + 1]))))).reverse());
    if (fresh) stage.scrollIntoView({block: 'start'});
    const f = stage.querySelector('[data-step]'); if (f && !fresh) f.focus({preventScroll: true});
  }

  // ---------- start ----------
  const load = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); });
  function fromLink() {
    const p = location.hash.length > 1 ? T.unpack(decodeURIComponent(location.hash.slice(1))) : null;
    S = {sides: [famous(FAMOUS[0]), famous(FAMOUS[1])], picked: ['famous:0', 'famous:1'], open: [false, false], team: [teamOf('Australia'), teamOf('England')], rise: 0, decade: 0, game: null};
    if (!p) return;
    S.rise = p.rise; S.decade = p.decade;
    const same = (a, b) => a.length === b.length && a.every((q) => b.includes(q)), known = [...FAMOUS.map((f, i) => [`famous:${i}`, () => famous(f)]), ['best:', () => bestSide(null)], ...countries().map((t) => [`best:${t}`, () => bestSide(t)])];
    S.sides = p.xi.map((xi, k) => { for (const [v, f] of known) { const s = f(); if (same(s.xi, xi)) { S.picked[k] = v; return s; } } S.picked[k] = 'own'; const g = T.games.find((x) => x.xi.some((l) => l && same(l.map((i) => T.players[i]), xi))); return g ? realSide(g, g.xi.findIndex((l) => l && same(l.map((i) => T.players[i]), xi))) : {title: 'Your eleven', xi}; });
  }
  Promise.all([load(window.TIMELESS_DATA.players), load(window.TIMELESS_DATA.tables)]).then(([p, t]) => {
    T = TimelessCore.Timeless(p, t);
    try { fromLink(); } catch (err) { console.error(err); history.replaceState(null, '', location.pathname); fromLink(); }
    setup();
    window.addEventListener('hashchange', () => { fromLink(); setup(); });
  }).catch((err) => {
    console.error(err);
    stage.replaceChildren(make('div.tc-card', null, make('p.tc-p', null, 'The players didn’t load. Check your connection and try again.'), make('div.tt-row', null, button('Try again', () => location.reload()))));
  });
})();
