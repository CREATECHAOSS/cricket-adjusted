// The Draft page: set-up, draft room, team sheets and the match. assets/draft-engine.js does the cricket; assets/draft-season-page.js
// adds season mode and borrows this file's match screen, pool table and scorecard.
(function () {
  'use strict';
  const $ = (s, el) => (el || document).querySelector(s);
  // make('button.tc-btn', {onclick, title}, child, ...): text children are always text, never HTML
  function make(tag, props, ...kids) {
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') e.style.cssText = v; else if (k in e && k !== 'list') e[k] = v; else e.setAttribute(k, v);
    }
    e.append(...kids.flat().filter((x) => x != null && x !== false));
    return e;
  }
  const stage = $('#df-stage'), live = $('#df-live');
  const say = (t) => { live.textContent = t; };
  const last = (q) => q.name;
  const overs = (balls) => `${Math.floor(balls / 6)}.${balls % 6}`;
  const pct = (x) => `${Math.round(100 * x)}%`;
  const keep = (key) => ({
    get() { try { return JSON.parse(localStorage.getItem(key)); } catch (e) { return null; } },
    set(v) { try { if (v) localStorage.setItem(key, JSON.stringify(v)); else localStorage.removeItem(key); return true; } catch (e) { return false; /* private window: play on without saving */ } },
  });
  const store = keep('draft');

  let DATA, E, byId, rng, S = null, timer = null, season = null;
  const LEVELS = {easy: 3.5, fair: 1.2, hard: 0};

  function step(name, inSeason, second) {
    clearTimeout(timer);
    $('#df-steps [data-step="draft"]').textContent = second || '2. Draft';
    $('#df-steps [data-step="sheets"]').textContent = inSeason ? '3. The season' : '3. Team sheets';
    document.querySelectorAll('#df-steps li').forEach((li) => { if (li.dataset.step === name) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current'); });
  }
  const show = (...kids) => stage.replaceChildren(...kids.flat().filter(Boolean));

  // ---------- ratings: 70 is a typical regular, 99 the best in the file ----------
  let rated;                                         // the same marks for a player whose form has changed him (career mode)
  function rate() {
    const scale = (score, regular) => {
      const l = DATA.players.filter(regular).map(score), m = l.reduce((a, b) => a + b, 0) / l.length, top = Math.max(...l);
      return (q) => Math.max(1, Math.min(99, Math.round(70 + 29 * (score(q) - m) / (top - m))));
    };
    const bat = scale(E.batScore, (q) => E.balls(q, 0) >= 1500), bowl = scale(E.bowlScore, (q) => q.bowlf && E.balls(q, 1) >= 1500);
    const none = E.teamWorth([]), marks = (q) => {
      const w = E.teamWorth([q]);
      q.rBat = bat(q); q.rBowl = q.bowlf ? bowl(q) : null; q.worth = w.bat + w.bowl - none.bat - none.bowl;
    }, done = new WeakSet();
    rated = (q) => { if (!done.has(q)) { done.add(q); marks(q); } return q; };
    for (const q of DATA.players) {
      marks(q);
      const both = q.bowlf && q.rBat >= 57 && q.pos <= 8;
      q.role = both ? 'All-rounder' : q.bowlf && (q.pos > 7 || q.rBowl > q.rBat) ? 'Bowler' : q.keep ? 'Keeper' : 'Batter';
    }
  }
  const chip = (v, title) => (v == null ? make('span.df-none', null, '–') : make('span.df-rate', {style: `--v:${Math.max(0, (v - 40) * 0.9)}`, title}, String(v)));
  const tells = (q, k) => (q.true[k] == null ? null : `True Talent: ${q.true[k] > 0 ? '+' : ''}${q.true[k].toFixed(1)} runs ${k ? 'saved ' : ''}per 100 balls, from ${E.balls(q, k).toLocaleString('en-GB')} balls`);

  // ---------- 1. set up ----------
  function setup() {
    step('setup');
    const saved = store.get(), pick = (name, legend, opts) => make('fieldset.df-choice', null, make('legend', null, legend),
      make('div.df-opts', null, opts.map(([v, title, note], i) => make('label.df-opt', null, make('input', {type: 'radio', name, value: v, checked: i === 0}), make('b', null, title), note))));
    const form = make('form.tc-card', {onsubmit(e) {
      e.preventDefault();
      const f = new FormData(form), friend = f.get('mode') === 'friend';
      if (f.get('mode') === 'season') { season.begin({name: (f.get('name') || '').trim() || 'Your XI', ground: f.get('ground'), pool: f.get('pool'), knocks: f.has('knocks')}); return; }
      begin({pool: f.get('pool'), rival: friend ? 'friend' : f.get('rival'), first: Math.floor(rng() * 2), xi: [[], []],
        names: [(f.get('name') || '').trim() || (friend ? 'Player 1' : 'Your XI'), friend ? (f.get('name2') || '').trim() || 'Player 2' : 'The Rivals']});
    }},
    make('h2.tc-h2', null, 'Set up your draft'),
    pick('mode', 'What are you playing for?', [['match', 'One match', 'Pick an XI against the computer, then settle it'], ['friend', 'A match with a friend', 'Take turns picking on this screen, then play it out'], ['season', 'A season', 'Pick a squad of 15 against seven computer teams, then play a league and play-offs']]),
    pick('pool', 'Who’s in the pool?', [['now', 'Playing now', `${DATA.players.filter((q) => q.last >= YEAR - 1).length} players seen since the start of ${YEAR - 1}`],
      ['all', 'All-time T20', `${DATA.players.length} players since 2008, retired ones too`], ['ipl', 'IPL only', 'Anyone who has played in the IPL, any year']]),
    make('div', {id: 'df-one'}, pick('rival', 'Who are you up against?', [['fair', 'A decent selector', 'Usually picks well, sometimes falls in love with a name'], ['hard', 'The analyst', 'Always takes the best value left'],
      ['easy', 'A fan', 'Picks with the heart']])),
    make('div.df-row', null, make('label', null, 'Your team’s name', make('input.tc-search', {name: 'name', maxLength: 24, placeholder: 'Your XI', autocomplete: 'off'})),
      make('label', {id: 'df-name2', hidden: true}, 'Your friend’s team', make('input.tc-search', {name: 'name2', maxLength: 24, placeholder: 'Player 2', autocomplete: 'off'})), season.fields()),
    make('div.df-row', null, make('button.tc-btn.tc-btn-primary', {type: 'submit'}, 'Start the draft'),
      saved && saved.xi && make('button.tc-btn', {type: 'button', onclick: () => resume(saved)}, 'Carry on with your last draft'),
      season.saved() && make('button.tc-btn', {type: 'button', onclick: () => season.resume()}, 'Carry on with your season')),
    season.saved() && make('p.tc-note', {id: 'df-replace', hidden: true}, 'Starting a new season replaces the one you have saved.'));
    form.addEventListener('change', () => {
      const f = new FormData(form), league = f.get('mode') === 'season', friend = f.get('mode') === 'friend', note = $('#df-replace', form);
      $('#df-one', form).hidden = league || friend;
      $('#df-season', form).hidden = !league;
      $('#df-name2', form).hidden = !friend;
      if (note) note.hidden = !league;
    });
    show(form);
  }
  let YEAR = 2026;
  function begin(o) { S = Object.assign({sort: 'worth', role: '', find: ''}, o); save(); draft(); }
  function save() { store.set({pool: S.pool, rival: S.rival, first: S.first, names: S.names, xi: S.xi.map((l) => l.map((q) => q.id))}); }
  function resume(v) {
    const xi = v.xi.map((l) => l.map((i) => byId.get(i)).filter(Boolean));
    if (xi[0].length + xi[1].length !== v.xi[0].length + v.xi[1].length) { store.set(null); setup(); return; }   // a player left the data
    S = Object.assign({sort: 'worth', role: '', find: ''}, v, {xi});
    if (xi[0].length === 11 && xi[1].length === 11) sheets(); else draft();
  }

  // ---------- 2. the draft ----------
  // Snake order: first, second, second, first, first, ...
  const turnAt = (n) => (Math.floor(n / 2) % 2 ? 1 - n % 2 : n % 2) ^ S.first;
  const count = () => S.xi[0].length + S.xi[1].length;
  const human = (side) => side === 0 || S.rival === 'friend';
  function pool() {
    const gone = new Set(S.xi.flat());
    return DATA.players.filter((q) => !gone.has(q) && (S.pool === 'all' || (S.pool === 'ipl' ? q.lg.includes(0) : q.last >= YEAR - 1)));
  }
  function take(side, q) {
    S.xi[side].push(q);
    S.latest = {side, q};
    save();
    say(`${S.names[side]} picked ${q.name}.`);
    if (count() === 22) sheets(); else draft();
  }
  function rivalPick() {
    const n = count();
    let wait = 0;                                   // picks the other side makes before this one comes round again
    while (n + 1 + wait < 22 && turnAt(n + 1 + wait) !== 1) wait++;
    take(1, E.pick(S.xi[1], pool(), wait, rng, LEVELS[S.rival]));
  }
  const xiList = (side) => squadList(S.names[side], S.xi[side], 11, side);
  function squadList(name, xi, size, side) {
    const n = E.needs(xi, size), want = [n.bowlers && `${n.bowlers} more who can bowl`, n.keeper && 'a keeper'].filter(Boolean);
    return make('section.df-xi', {'data-side': side}, make('h3', null, name),
      make('ol', null, Array.from({length: size}, (_, i) => (xi[i] ? make('li', null, make('span', null, xi[i].name), make('small', null, xi[i].role)) : make('li.is-empty', null, `Pick ${i + 1}`)))),
      make('p.df-need', null, xi.length === size ? 'Complete' : want.length ? `Still needs ${want.join(' and ')}` : 'Free choice from here'));
  }
  // The table of players to choose from, with its search and role filter. view: {sort, role, find}, kept by the caller;
  // o: {all() the pool, fits(q), mine() may he pick now, take(q), why, verb, price(q) for a last column, on(q) whether his button is pressed}. Returns its parts and fill(), which redraws the rows.
  function poolTable(view, o) {
    const body = make('tbody'), head = make('tr'), info = make('p.tc-note'), verb = o.verb || 'Pick';
    const cols = [['Player'], ['Role', '', 'df-hide'], ['Bat', 'rBat'], ['Bowl', 'rBowl'], ['Value', 'worth']];
    function fill() {
      const all = o.all(), find = view.find.trim().toLowerCase(), mine = o.mine();
      const rows = all.filter((q) => (!view.role || q.role === view.role || (view.role === 'Keeper' && q.keep)) && (!find || q.name.toLowerCase().includes(find)))
        .sort((a, b) => (b[view.sort] == null ? -99 : b[view.sort]) - (a[view.sort] == null ? -99 : a[view.sort]) || b.worth - a.worth);
      head.replaceChildren(...cols.map(([t, k, c]) => make(`th${k ? '.tc-num' : ''}${c ? '.' + c : ''}`, {scope: 'col', 'data-field': k || null, tabIndex: k ? 0 : -1, 'aria-sort': k && view.sort === k ? 'descending' : null,
        title: k === 'worth' ? 'Runs a match he adds to an average side, batting and bowling together' : null,
        onclick: k ? () => { view.sort = k; fill(); } : null, onkeydown: k ? (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); view.sort = k; fill(); } } : null}, t)), ...(o.price ? [make('th.tc-num', {scope: 'col', title: 'What his value usually fetches'}, 'Price')] : []), make('th', {scope: 'col'}, make('span.tc-vh', null, verb)));
      body.replaceChildren(...rows.slice(0, 80).map((q) => {
        const fits = o.fits(q), on = o.on && o.on(q);
        return make('tr', null,
          make('td.df-who', null, make('b', null, q.name), make('small', null, [q.style, q.keep && 'keeps wicket', q.last < YEAR - 1 && `last seen ${q.last}`].filter(Boolean).join(' · ') || DATA.meta.leagues[q.lg[0]])),
          make('td.df-hide', null, q.role), make('td.tc-num', null, chip(q.rBat, tells(q, 0))), make('td.tc-num', null, chip(q.rBowl, tells(q, 1))),
          make('td.tc-num', null, `${q.worth >= 0 ? '+' : '−'}${Math.abs(q.worth).toFixed(1)}`),
          o.price && make('td.tc-num', null, o.price(q)),
          make('td', null, make(`button.tc-btn.df-pick${on ? '.tc-btn-primary' : ''}`, {type: 'button', 'aria-pressed': o.on ? String(on) : null, 'data-key': o.on ? `mark-${q.id}` : null, disabled: !mine || !fits, title: fits ? null : o.why || 'You must leave room for five bowlers and a keeper', 'aria-label': `${verb} ${q.name}`, onclick: () => o.take(q)}, on ? 'Marked' : verb)));
      }));
      info.textContent = rows.length ? `${rows.length} available${rows.length > 80 ? ', best 80 shown: search for anyone else' : ''}. Value is runs a match he adds to an average side.` : 'Nobody matches. Try another role or name.';
    }
    const search = make('input.tc-search', {type: 'search', value: view.find, placeholder: 'e.g. Bumrah', oninput: (e) => { view.find = e.target.value; fill(); }});
    const role = make('select.dash-select', {onchange: (e) => { view.role = e.target.value; fill(); }}, [['', 'Everyone'], ['Batter', 'Batters'], ['Keeper', 'Keepers'], ['All-rounder', 'All-rounders'], ['Bowler', 'Bowlers']].map(([v, t]) => make('option', {value: v, selected: view.role === v}, t)));
    fill();
    return {fill, info, filters: [make('label', null, 'Find a player', search), make('label', null, 'Role', role)],
      table: make('div.tc-wrap.df-pool', {tabIndex: 0}, make('table.tc-table', null, make('caption.tc-vh', null, 'Players still available'), make('thead', null, head), body))};
  }
  function draft() {
    step('draft');
    const n = count(), side = turnAt(n), mine = human(side);
    const clock = make('div.df-clock', {'data-turn': side}, make('strong', null, mine ? (S.rival === 'friend' ? `${S.names[side]} to pick` : 'Your pick') : `${S.names[1]} are thinking…`),
      make('span', null, S.latest ? `${S.names[S.latest.side]} took ${S.latest.q.name}` : `${S.names[side]} won the toss and pick first`), make('span', null, `Round ${Math.floor(n / 2) + 1} of 11`));
    const t = poolTable(S, {all: pool, fits: (q) => E.allowed(S.xi[side], q), mine: () => mine, take: (q) => take(side, q)});
    show(clock, make('div.df-room', null, xiList(0),
      make('section.tc-card.df-mainpool', null, make('div.df-row', null, t.filters,
        mine && make('button.tc-btn', {type: 'button', onclick: () => take(side, E.pick(S.xi[side], pool(), 1, rng, 0))}, 'Pick for me'),
        make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: setup}, 'Start over')),
      t.table, t.info), xiList(1)));
    if (!mine) timer = setTimeout(rivalPick, 650);
  }

  // ---------- 3. team sheets ----------
  function sheets() {
    step('sheets');
    save();
    if (!S.order || S.order.some((l, i) => l.length !== 11 || l.some((q) => !S.xi[i].includes(q)))) S.order = S.xi.map(E.battingOrder);
    S.ground = S.ground || 0;
    const odds = make('div'), run = () => {
      const t = [0, 1].map((i) => E.side(S.order[i], true)), env = DATA.grounds[S.ground].env, won = [0, 0, 0], N = 1000, made = [0, 0];
      for (let j = 0; j < N; j++) {
        const f = j % 2, m = E.match(t[f], t[1 - f], env, rng);
        made[f] += m.innings[0].runs; made[1 - f] += m.innings[1].runs;
        won[m.winner === null ? 2 : m.winner ^ f]++;
      }
      const a = (won[0] + won[2] / 2) / N;
      odds.replaceChildren(oddsBar(a), make('p.tc-note', {style: 'margin-top:8px'},
        `Played ${N.toLocaleString('en-GB')} times at ${DATA.grounds[S.ground].name}, half batting first: ${S.names[0]} won ${won[0]}, ${S.names[1]} won ${won[1]}, ${won[2]} tied. Average scores ${Math.round(made[0] / N)} and ${Math.round(made[1] / N)}.`));
    };
    const sheet = (side) => {
      const l = S.order[side], plan = E.side(l, true).plan, n = {}, mine = human(side);
      plan.forEach((i) => { n[i] = (n[i] || 0) + 1; });
      const move = (i, d) => { [l[i], l[i + d]] = [l[i + d], l[i]]; sheets(); const b = document.querySelector(`[data-move="${side}-${i + d}-${d}"]`); if (b && !b.disabled) b.focus(); };
      return make('section.tc-card.df-xi', {'data-side': side}, make('h3', null, S.names[side]), make('ol.df-sheet', null, l.map((q, i) => make('li', null, make('small', null, String(i + 1)),
        make('span', null, q.name, q.keep ? ' †' : ''), make('small', null, n[i] ? `${n[i]} over${n[i] > 1 ? 's' : ''}` : ''),
        mine ? make('span.df-move', null, [-1, 1].map((d) => make('button', {type: 'button', 'data-move': `${side}-${i}-${d}`, disabled: !l[i + d], 'aria-label': `Move ${q.name} ${d < 0 ? 'up' : 'down'}`, onclick: () => move(i, d)}, d < 0 ? '↑' : '↓'))) : null))));
    };
    const ground = make('select.dash-select', {onchange: (e) => { S.ground = +e.target.value; run(); }}, DATA.grounds.map((g, i) => make('option', {value: i, selected: i === S.ground}, g.city ? `${g.name}, ${g.city}` : g.name)));
    const captain = make('input', {type: 'checkbox', checked: S.captain !== false, onchange: (e) => { S.captain = e.target.checked; }});
    const copied = make('span.tc-note', {role: 'status'});
    show(make('div.tc-card', null, make('h2.tc-h2', null, 'Who comes out on top?'), odds,
      make('div.df-row', null, make('label', null, 'Ground', ground), make('label', null, captain, 'I’ll choose my bowlers and who bats next'),
        make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: toss}, 'Toss the coin'),
        make('button.tc-btn', {type: 'button', onclick: () => {
          const url = `${location.origin}${location.pathname}#xi=${S.order.map((l) => l.map((q) => q.id).join('.')).join('~')}`;
          (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(() => { copied.textContent = 'Link copied. It opens these two teams.'; }, () => { copied.replaceChildren('Copy this link: ', make('a', {href: url}, 'these two teams')); });
        }}, 'Copy a link to these teams'), make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: () => { store.set(null); history.replaceState(null, '', location.pathname); S = null; setup(); }}, 'New draft'), copied)),
    make('div.df-two', null, sheet(0), sheet(1)), make('p.tc-note', null, '† can keep wicket. Overs shown are the plan; whoever captains can change it.'));
    run();
  }
  function oddsBar(a, names) {
    names = names || S.names;
    return make('div.df-odds', {role: 'img', 'aria-label': `${names[0]} ${pct(a)}, ${names[1]} ${pct(1 - a)}`}, make('i', {style: `width:${(100 * a).toFixed(1)}%`}, a > 0.12 ? `${names[0]} ${pct(a)}` : ''), make('i', null, a < 0.88 ? `${pct(1 - a)} ${names[1]}` : ''));
  }

  // ---------- 4. the match ----------
  // A season match: o = {names, order: [your XI, theirs], ground, captain, after(match) once it is over, which may return a line to
  // show under the result, and leave()}
  function playFor(o) { S = Object.assign({rival: 'fair'}, o); toss(); }
  function toss() {
    step('match', !!S.after);
    const w = Math.floor(rng() * 2);
    if (!human(w)) {
      const bat = rng() < 0.4;
      show(make('div.tc-card', null, make('p.df-win', null, `${S.names[1]} won the toss and will ${bat ? 'bat' : 'bowl'}`), make('div.df-row', null, make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: () => start(bat ? 1 : 0)}, 'Play'))));
      return;
    }
    show(make('div.tc-card', null, make('p.df-win', null, S.rival === 'friend' ? `${S.names[w]} won the toss` : 'You won the toss'), make('div.df-row', null,
      make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: () => start(w)}, 'Bat first'), make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: () => start(1 - w)}, 'Bowl first'))));
  }
  function start(first) {
    const g = DATA.grounds[S.ground];
    M = {first, env: E.day(g.env, rng), inn: [], n: 0, talk: [], over: [], odds: [[0, null]], auto: false, speed: 550, captain: S.captain !== false, waiting: null};
    M.inn.push(E.innings(S.order[first].slice(), S.order[1 - first].slice(), M.env, 0));
    M.odds[0][1] = chance();
    paint();
  }
  let M = null;
  const now = () => M.inn[M.n];
  const batting = () => (M.n ? 1 - M.first : M.first);
  // side 0's chance of winning from here
  function chance() {
    const inn = now(), p = E.winChance(inn, {bat: S.order[1 - batting()]}, 240, rng);
    return batting() === 0 ? p : 1 - p;
  }

  // Must the captain decide something before the next ball?
  function question() {
    const inn = now();
    if (!M.captain || inn.done) return null;
    if (inn.bowler == null && human(1 - batting()) && M.asked !== inn.balls) return 'bowler';
    return null;
  }
  const WORDS = {0: 'no run', 1: 'one', 2: 'two', 3: 'three', 4: 'FOUR', 6: 'SIX'};
  function describe(e, inn, batter) {
    const who = `${last(inn.bowlers[e.bowler])} to ${last(batter)}: `;
    if (e.kind === 'wide') return who + (e.runs > 1 ? `wide, ${e.runs} runs` : 'wide');
    if (e.kind === 'wicket') return `${who}OUT! ${last(batter)} goes for ${e.score}`;
    if (e.kind === 'runout') return `${who}RUN OUT! ${last(e.gone)} is short of his ground, gone for ${e.score}`;
    if (e.kind === 'bye') return `${who}${e.runs} extra${e.runs > 1 ? 's' : ''} off the pad or past the keeper`;
    return who + (e.kind === 'noball' ? 'no-ball, ' : '') + WORDS[e.bat];
  }
  function bowl(opts) {
    const inn = now(), batter = inn.bat[inn.striker], pair = [inn.bat[inn.striker], inn.bat[inn.partner]], scores = new Map(pair.map((q, i) => [q, inn.made[i ? inn.partner : inn.striker]]));
    if (inn.balls % 6 === 0 && inn.bowler == null) M.over = [];
    const e = E.ball(inn, rng, opts);
    if (e.kind === 'wicket') { e.gone = batter; e.score = scores.get(batter); }
    if (e.kind === 'runout') { e.gone = pair.find((q) => q === inn.bat[e.out]) || batter; e.score = scores.get(e.gone) + (e.gone === batter ? e.bat : 0); }
    M.over.push(e);
    const out = e.kind === 'wicket' || e.kind === 'runout';
    M.talk.unshift({at: `${e.over}.${e.ball}`, text: describe(e, inn, batter), cls: out ? 'is-w' : e.bat >= 4 ? 'is-big' : ''});
    if (e.end) {
      M.talk.unshift({at: '', text: `End of over ${e.over + 1}: ${S.names[batting()]} ${inn.runs}/${inn.wickets}`, cls: 'is-over'});
      M.odds.push([M.n * 120 + inn.balls, inn.done ? null : chance()]);
    }
    if (inn.done) close();
    return e;
  }
  function close() {
    M.auto = false;
    if (M.n === 0) {
      const a = M.inn[0];
      M.talk.unshift({at: '', text: `${S.names[M.first]} finish on ${a.runs}/${a.wickets}. ${S.names[1 - M.first]} need ${a.runs + 1} to win.`, cls: 'is-over'});
      M.between = true;
      return;
    }
    const w = E.winner(M.inn[0], M.inn[1]);
    M.result = w === null ? null : w === 0 ? M.first : 1 - M.first;
    M.over22 = true;
    M.odds.push([M.n * 120 + now().balls, M.result === null ? 0.5 : 1 - M.result]);
  }
  function chase() {
    const a = M.inn[0], b = 1 - M.first;
    M.between = false; M.n = 1; M.over = []; M.asked = null;
    M.inn.push(E.innings(S.order[b].slice(), a.bat.slice(), M.env, a.runs + 1));
    M.odds.push([120, chance()]);
    paint();
  }
  // Plays on until `until` says stop, the innings ends or the captain is needed.
  function play(until) {
    let e;
    do { if (question()) break; e = bowl(); } while (!now().done && !until(e));
    paint();
  }
  function tick() {
    if (!M || !M.auto || now().done || question()) { if (M) { paint(); } return; }
    bowl();
    paint();
  }

  function chooseBowler(i) {
    const inn = now();
    M.asked = inn.balls;
    inn.plan = inn.plan.slice();
    inn.plan[inn.balls / 6] = i;
    const keep = inn.bowler;
    inn.bowler = i;
    E.replan(inn);
    inn.bowler = keep;
    bowl({bowler: i});
    paint();
  }
  function nextMan(i) {                             // moves him to the top of those waiting, in every list of the innings
    const inn = now(), at = inn.next;
    for (const k of ['bat', 'faced', 'made', 'fours', 'sixes', 'out', 'batValue']) inn[k].splice(at, 0, inn[k].splice(i, 1)[0]);
    paint();
  }
  const figures = (inn, i) => `${overs(inn.bowled[i])}–${inn.conceded[i]}–${inn.took[i]}`;

  function askBowler(inn) {
    const ok = E.mayBowl(inn), plan = inn.plan[inn.balls / 6];
    ok.sort((a, b) => (b === plan) - (a === plan) || inn.bowlers[b].rBowl - inn.bowlers[a].rBowl);
    return make('div.df-ask', null, make('p', null, `Over ${inn.balls / 6 + 1}: who bowls${S.rival === 'friend' ? ` for ${S.names[1 - batting()]}` : ''}?`),
      make('div.df-row', null, ok.map((i) => make(`button.tc-btn${i === plan ? '.tc-btn-primary' : ''}`, {type: 'button', onclick: () => chooseBowler(i)}, inn.bowlers[i].name,
        make('small', {style: i === plan ? 'color:inherit' : null}, `${inn.bowlers[i].rBowl} · ${4 - inn.bowled[i] / 6} left${inn.bowled[i] ? ` · ${inn.conceded[i]}/${inn.took[i]}` : ''}`)))),
      make('div.df-row', null, make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: () => { M.captain = false; paint(); }}, 'Follow the plan for the rest of the match')));
  }
  function askNext(inn) {
    if (!M.captain || !human(batting()) || inn.done || inn.wickets >= 9) return null;
    const rest = inn.bat.map((q, i) => i).slice(inn.next);
    return rest.length < 2 ? null : make('label', null, 'Next batter in', make('select.dash-select', {onchange: (e) => nextMan(+e.target.value)}, rest.map((i) => make('option', {value: i, selected: i === inn.next}, inn.bat[i].name))));
  }

  function worm() {
    const W = 520, H = 150, L = 34, R = 8, T = 10, B = 20, x = (b) => L + (b / 240) * (W - L - R), y = (p) => T + (1 - p) * (H - T - B);
    const NS = 'http://www.w3.org/2000/svg', el = (n, a, t) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (t != null) e.textContent = t; return e; };
    const pts = M.odds.filter((o) => o[1] != null), svg = el('svg', {viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `${S.names[0]}’s chance of winning, now ${pct(pts[pts.length - 1][1])}`});
    [0, 0.5, 1].forEach((p) => { svg.append(el('line', {x1: L, x2: W - R, y1: y(p), y2: y(p), stroke: `var(--cds-chart-${p === 0.5 ? 'reference' : 'grid'})`, 'stroke-dasharray': p === 0.5 ? '4 4' : 'none'}), el('text', {x: L - 6, y: y(p) + 4, 'text-anchor': 'end'}, pct(p))); });
    svg.append(el('line', {x1: x(120), x2: x(120), y1: T, y2: H - B, stroke: 'var(--cds-chart-axis)'}), el('text', {x: x(60), y: H - 5, 'text-anchor': 'middle'}, 'First innings'), el('text', {x: x(180), y: H - 5, 'text-anchor': 'middle'}, 'Chase'));
    svg.append(el('path', {d: 'M' + pts.map((o) => `${x(o[0]).toFixed(1)},${y(o[1]).toFixed(1)}`).join('L'), fill: 'none', stroke: 'var(--a)', 'stroke-width': 2.5, 'stroke-linejoin': 'round'}));
    const e = pts[pts.length - 1];
    svg.append(el('circle', {cx: x(e[0]), cy: y(e[1]), r: 4.5, fill: 'var(--a)', stroke: 'var(--color-panel)', 'stroke-width': 2}));
    return make('div.df-chart', null, make('p.tc-note', null, `${S.names[0]}’s chance of winning`), svg);
  }
  function ballMark(e) {
    const out = e.kind === 'wicket' || e.kind === 'runout';
    const text = out ? 'W' : e.kind === 'wide' ? `${e.runs > 1 ? e.runs : ''}wd` : e.kind === 'noball' ? `${e.bat || ''}nb` : e.kind === 'bye' ? `${e.runs}b` : e.runs ? String(e.runs) : '•';
    return make(`span.df-b${out ? '.is-w' : e.bat === 6 ? '.is-6' : e.bat === 4 ? '.is-4' : ''}`, null, text);
  }

  function paint() {
    clearTimeout(timer);
    const inn = now(), side = batting(), ask = question(), g = DATA.grounds[S.ground];
    if (M.over22) { result(); return; }
    const left = 120 - inn.balls, need = inn.target - inn.runs;
    const bowler = inn.bowler != null ? inn.bowler : inn.lastBowler;
    const btn = (text, fn, cls) => make(`button.tc-btn${cls || ''}`, {type: 'button', onclick: fn}, text);
    const keepFocus = document.activeElement && stage.contains(document.activeElement) ? document.activeElement.textContent : null;
    const controls = M.between ? btn(`Start the chase`, chase, '.tc-btn-primary') : ask ? null : [
      btn('Next ball', () => { M.auto = false; play(() => true); }, '.tc-btn-primary'), btn('To the end of the over', () => { M.auto = false; play((e) => e.end); }),
      btn(M.auto ? 'Pause' : 'Play on', () => { M.auto = !M.auto; paint(); }),
      btn('Finish the innings', () => { M.auto = false; const c = M.captain; M.captain = false; play(() => false); M.captain = c; if (!M.over22) paint(); }),
      make('label', null, 'Speed', make('select.dash-select', {onchange: (e) => { M.speed = +e.target.value; paint(); }}, [[1100, 'Slow'], [550, 'Normal'], [120, 'Fast']].map(([v, t]) => make('option', {value: v, selected: M.speed === v}, t))))];
    const p = M.odds.filter((o) => o[1] != null).pop()[1];
    show(make('div.tc-card', null,
      make('div.df-score', null, make('div', null, make('p.df-side', null, `${S.names[side]} batting`), make('h2', null, `${inn.runs}/${inn.wickets}`)),
        make('div.df-eq', null, make('p.df-side', null, `${overs(inn.balls)} overs`), make('p', null, M.between ? 'Innings break' : inn.target ? `Need ${need} from ${left}` : `Run rate ${(inn.balls ? 6 * inn.runs / inn.balls : 0).toFixed(2)}`), make('p', null, g.city ? `${g.name}, ${g.city}` : g.name))),
      oddsBar(p),
      ask === 'bowler' && askBowler(inn), make('div.df-row', null, controls, !M.between && askNext(inn)),
      make('div.df-mid', null,
        make('div', null, make('div.df-balls', {'aria-label': 'This over'}, M.over.length ? M.over.map(ballMark) : make('span.tc-note', null, 'First ball coming up')),
          make('table.df-now', null, make('tbody', null, !inn.done && [inn.striker, inn.partner].sort((a, b) => a - b).map((i) => make('tr', null, make('td', null, inn.bat[i].name, i === inn.striker ? ' *' : ''), make('td', null, `${inn.made[i]} (${inn.faced[i]})`), make('td', null, `${inn.fours[i]}×4  ${inn.sixes[i]}×6`))),
            bowler != null && make('tr', null, make('td', null, inn.bowlers[bowler].name), make('td', null, figures(inn, bowler)), make('td', null, 'bowling')))), worm()),
        make('ol.df-talk', {tabIndex: 0, 'aria-label': 'Commentary'}, M.talk.slice(0, 150).map((t) => make(`li${t.cls ? '.' + t.cls : ''}`, null, make('span', null, t.at), make('span', null, t.text)))))));
    if (keepFocus) { const b = [...stage.querySelectorAll('button')].find((x) => x.textContent === keepFocus); if (b) b.focus({preventScroll: true}); }
    if (M.auto && !inn.done && !ask) timer = setTimeout(tick, M.speed);
  }

  // ---------- the scorecard ----------
  const card = (n) => scorecard(M.inn[n], S.names[n ? 1 - M.first : M.first]);
  function scorecard(inn, name) {
    const how = (i) => (inn.out[i] == null ? (i === inn.striker || i === inn.partner ? 'not out' : null) : inn.out[i] < 0 ? 'run out' : `out to ${inn.bowlers[inn.out[i]].name}`);
    const num = (...l) => l.map((x) => make('td.tc-num', null, String(x)));
    const th = (l) => make('thead', null, make('tr', null, l.map((t, i) => make(`th${i ? '.tc-num' : ''}`, {scope: 'col'}, t))));
    const used = inn.bowled.map((b, i) => i).filter((i) => inn.bowled[i] || inn.conceded[i]);
    const wait = inn.bat.filter((q, i) => how(i) == null);
    return make('section.tc-card.df-card', null, make('h3.tc-h3', null, `${name} ${inn.runs}/${inn.wickets} (${overs(inn.balls)})`),
      make('div.df-scroll', null, make('table.tc-table', null, th(['Batter', 'R', 'B', '4s', '6s', 'SR']), make('tbody', null, inn.bat.map((q, i) => (how(i) == null ? null : make('tr', null, make('td', null, q.name, make('small', null, how(i))), num(inn.made[i], inn.faced[i], inn.fours[i], inn.sixes[i], inn.faced[i] ? Math.round(100 * inn.made[i] / inn.faced[i]) : '–')))).filter(Boolean)))),
      make('p.tc-note', null, `Extras ${inn.extras}.${wait.length ? ` Did not bat: ${wait.map((q) => q.name).join(', ')}.` : ''}`),
      make('div.df-scroll', null, make('table.tc-table', null, th(['Bowler', 'O', 'R', 'W', 'Dots', 'Econ']), make('tbody', null, used.map((i) => make('tr', null, make('td', null, inn.bowlers[i].name), num(overs(inn.bowled[i]), inn.conceded[i], inn.took[i], inn.dots[i], inn.bowled[i] ? (6 * inn.conceded[i] / inn.bowled[i]).toFixed(1) : '–')))))));
  }
  function result() {
    const [a, b] = M.inn, w = M.result, inn2 = b, left = 120 - b.balls;
    const margin = w == null ? 'Match tied' : w === M.first ? `${S.names[w]} win by ${a.runs - b.runs} run${a.runs - b.runs === 1 ? '' : 's'}` : `${S.names[w]} win by ${10 - inn2.wickets} wicket${inn2.wickets === 9 ? '' : 's'}${left ? ` with ${left} ball${left === 1 ? '' : 's'} to spare` : ' off the last ball'}`;
    const value = new Map();
    [[a, 'bat', 'batValue'], [b, 'bat', 'batValue'], [a, 'bowlers', 'bowlValue'], [b, 'bowlers', 'bowlValue']].forEach(([inn, who, k]) => inn[who].forEach((q, i) => value.set(q, (value.get(q) || 0) + inn[k][i])));
    const [star, runs] = [...value].sort((x, y) => y[1] - x[1])[0];
    if (!M.counted) { M.counted = true; S.series = S.series || [0, 0, 0]; S.series[w == null ? 2 : w]++; say(margin); if (S.after) M.note = S.after({innings: [a, b], first: M.first}); }
    const n = S.series;
    show(make('div.tc-card', null, make('p.df-win', null, margin),
      make('p.tc-p', null, make('b', null, `Player of the match: ${star.name}`), `, worth ${runs.toFixed(0)} runs more than an average player facing and bowling the same balls.`),
      M.note && make('p.tc-p', null, M.note),
      n[0] + n[1] + n[2] > 1 && make('p.tc-note', null, `Series so far: ${S.names[0]} ${n[0]}, ${S.names[1]} ${n[1]}${n[2] ? `, ${n[2]} tied` : ''}.`),
      S.after ? make('div.df-row', null, make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: S.leave}, 'Back to the season')) :
      make('div.df-row', null, make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: toss}, 'Play again'), make('button.tc-btn', {type: 'button', onclick: sheets}, 'Back to team sheets'),
        make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: () => { store.set(null); history.replaceState(null, '', location.pathname); S = null; setup(); }}, 'New draft')), worm()),
    make('div.df-two', null, card(0), card(1)));
  }

  // ---------- start ----------
  // A shared link: #xi=<eleven ids>~<eleven ids>
  function shared() {
    const m = /^#xi=([^~]+)~([^~]+)$/.exec(decodeURIComponent(location.hash));
    if (!m) return null;
    const xi = [m[1], m[2]].map((l) => l.split('.').map((i) => byId.get(i)).filter(Boolean));
    const all = xi.flat();
    if (xi.some((l) => l.length !== 11 || E.needs(l).bowlers) || new Set(all).size !== 22) return null;
    return {pool: 'all', rival: 'fair', first: 0, names: ['Your XI', 'The Rivals'], xi, order: xi.map((l) => l.slice()), sort: 'worth', role: '', find: ''};
  }
  fetch(window.DRAFT_DATA).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).then((d) => {
    DATA = d; E = DraftEngine.Engine(d.tables); E.weigh(d.players); byId = new Map(d.players.map((q) => [q.id, q]));
    rng = DraftEngine.random((Date.now() ^ (Math.random() * 2 ** 31)) >>> 0);
    YEAR = +d.meta.last.slice(0, 4);
    rate();
    season = DraftSeasonPage({$, make, show, step, say, chip, squadList, poolTable, oddsBar, scorecard, playFor, setup, overs, store: keep('draft-season'), DATA, E, rng,
      rated, later: (f, ms) => { clearTimeout(timer); timer = setTimeout(f, ms); }});
    const link = shared();
    if (link) { S = link; sheets(); } else setup();
  }).catch((err) => {
    console.error(err);
    show(make('div.tc-card', null, make('p.tc-p', null, 'The player file didn’t load. Check your connection and try again.'), make('button.tc-btn', {type: 'button', onclick: () => location.reload()}, 'Try again')));
  });
})();
