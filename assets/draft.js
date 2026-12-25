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
  const keep = (key, box = () => localStorage) => ({
    get() { try { return JSON.parse(box().getItem(key)); } catch (e) { return null; } },
    set(v) { try { if (v) box().setItem(key, JSON.stringify(v)); else box().removeItem(key); return true; } catch (e) { return false; /* private window: play on without saving */ } },
  });
  const store = keep('draft'), netStore = keep('draft-online'), tabStore = keep('draft-online', () => sessionStorage);

  let DATA, E, byId, rng, S = null, timer = null, season = null;
  const LEVELS = {easy: 3.5, fair: 1.2, hard: 0};

  function step(name, inSeason, second) {
    clearTimeout(timer);
    if (G && name !== 'match') { const g = G; G = null; g.close(); }
    $('#df-steps [data-step="draft"]').textContent = second || '2. Draft';
    $('#df-steps [data-step="sheets"]').textContent = inSeason ? '3. The season' : '3. Team sheets';
    document.querySelectorAll('#df-steps li').forEach((li) => { if (li.dataset.step === name) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current'); });
  }
  const owns = (name) => `${name}’${/s$/i.test(name) ? '' : 's'}`;      // "Punjab Kings’ chance"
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
    for (const q of DATA.players.concat(DATA.real ? DATA.real.players : [])) {
      marks(q);
      const both = q.bowlf && q.rBat >= 57 && q.pos <= 8;
      q.role = both ? 'All-rounder' : q.bowlf && (q.pos > 7 || q.rBowl > q.rBat) ? 'Bowler' : q.keep ? 'Keeper' : 'Batter';
    }
  }
  const chip = (v, title) => (v == null ? make('span.df-none', null, '–') : make('span.df-rate', {style: `--v:${Math.max(0, (v - 40) * 0.9)}`, title}, String(v)));
  // A youngster nobody has seen play has a range, q.span, in place of a figure (career mode).
  const span = (l) => make('span.df-span', {title: 'Nobody knows yet: it is somewhere in here'}, ...(l[0] === l[1] ? [String(l[0])] : [`${l[0]}–`, make('wbr'), String(l[1])]));
  const mark = (q, k) => (q.span && q.span[k] ? span(q.span[k]) : chip(k ? q.rBowl : q.rBat, tells(q, k)));
  const tag = (q) => (q.isNew ? make('i.df-new', null, 'New') : null);
  const tells = (q, k) => (q.true[k] == null ? null : `True Talent: ${q.true[k] > 0 ? '+' : ''}${q.true[k].toFixed(1)} runs ${k ? 'saved ' : ''}per 100 balls, from ${E.balls(q, k).toLocaleString('en-GB')} balls`);

  // ---------- 1. set up ----------
  function setup() {
    hangUp();
    step('setup');
    const saved = store.get(), away = unfinished(), pick = (name, legend, opts) => make('fieldset.df-choice', null, make('legend', null, legend),
      make('div.df-opts', null, opts.map(([v, title, note], i) => make('label.df-opt', null, make('input', {type: 'radio', name, value: v, checked: i === 0}), make('b', null, title), note))));
    const form = make('form.tc-card', {onsubmit(e) {
      e.preventDefault();
      const f = new FormData(form), friend = f.get('mode') === 'friend';
      if (friend && f.get('where') === 'online') { host({pool: f.get('pool'), name: (f.get('name') || '').trim() || 'Player 1'}); return; }
      if (f.get('mode') === 'ipl') { season.begin({club: f.get('club'), knocks: f.has('knocks')}); return; }
      if (f.get('mode') === 'season' || f.get('mode') === 'auction') { season.begin({auction: f.get('mode') === 'auction', name: (f.get('name') || '').trim() || 'Your XI', ground: f.get('ground'), pool: f.get('pool'), knocks: f.has('knocks'), blood: f.has('blood')}); return; }
      begin({pool: f.get('pool'), rival: friend ? 'friend' : f.get('rival'), first: Math.floor(rng() * 2), xi: [[], []],
        names: [(f.get('name') || '').trim() || (friend ? 'Player 1' : 'Your XI'), friend ? (f.get('name2') || '').trim() || 'Player 2' : 'The Rivals']});
    }},
    make('h2.tc-h2', null, 'Set up your draft'),
    pick('mode', 'What are you playing for?', [['match', 'One match', 'Pick an XI against the computer, then settle it'], ['friend', 'A match with a friend', 'Take turns picking, then play it out: on this screen or each on your own'], ['season', 'A season', 'Pick a squad of 15 against seven computer teams, then play a league and play-offs'],
      ['auction', 'An auction, then a season', 'Build the squad with $10.0m against seven rival bidders, one hammer at a time'],
      ...(DATA.real ? [['ipl', `Run a real IPL club`, `Take one of the ten clubs, with its actual ${DATA.real.season} squad, through a season`]] : [])]),
    season.clubs(),
    make('div', {id: 'df-pool'}, pick('pool', 'Who’s in the pool?', [['now', 'Playing now', `${DATA.players.filter((q) => q.last >= YEAR - 1).length.toLocaleString('en')} players seen since the start of ${YEAR - 1}`],
      ['all', 'All-time T20', `${DATA.players.length.toLocaleString('en')} players since 2008, retired ones too`], ['ipl', 'IPL only', 'Anyone who has played in the IPL, any year']])),
    make('div', {id: 'df-where', hidden: true}, pick('where', 'Where is your friend?', [['online', 'On another device', 'You get a link to send. Both of you need to be online at the same time'], ['here', 'Right here', 'Pass this screen back and forth']])),
    make('div', {id: 'df-one'}, pick('rival', 'Who are you up against?', [['fair', 'A decent selector', 'Usually picks well, sometimes falls in love with a name'], ['hard', 'The analyst', 'Always takes the best value left'],
      ['easy', 'A fan', 'Picks with the heart']])),
    make('div.df-row', null, make('label', {id: 'df-name'}, 'Your team’s name', make('input.tc-search', {name: 'name', maxLength: 24, placeholder: 'Your XI', autocomplete: 'off'})),
      make('label', {id: 'df-name2', hidden: true}, 'Your friend’s team', make('input.tc-search', {name: 'name2', maxLength: 24, placeholder: 'Player 2', autocomplete: 'off'})), season.fields()),
    make('div.df-row', null, make('button.tc-btn.tc-btn-primary', {type: 'submit'}, 'Start the draft'),
      saved && saved.xi && make('button.tc-btn', {type: 'button', onclick: () => resume(saved)}, 'Carry on with your last draft'),
      away && make('button.tc-btn', {type: 'button', onclick: async () => { if (await elsewhere(away)) say('That match is open in another tab.'); else connect(away); }}, 'Carry on with your online match'),
      season.saved() && make('button.tc-btn', {type: 'button', onclick: () => season.resume()}, 'Carry on with your season')),
    season.saved() && make('p.tc-note', {id: 'df-replace', hidden: true}, 'Starting a new season replaces the one you have saved.'));
    form.addEventListener('change', () => {
      const f = new FormData(form), ipl = f.get('mode') === 'ipl', bids = f.get('mode') === 'auction', league = ipl || bids || f.get('mode') === 'season', friend = f.get('mode') === 'friend', note = $('#df-replace', form);
      $('#df-one', form).hidden = league || friend;
      $('#df-season', form).hidden = !league;
      $('#df-where', form).hidden = !friend;
      if (DATA.real) $('#df-club', form).hidden = !ipl;
      for (const id of ['#df-pool', '#df-name', '#df-ground', '#df-blood']) $(id, form).hidden = ipl;
      $('#df-name2', form).hidden = !friend || f.get('where') === 'online';
      $('[type=submit]', form).textContent = ipl ? 'Start the season' : bids ? 'Open the auction' : 'Start the draft';
      if (note) note.hidden = !league;
    });
    show(form);
    const want = {'#auction': '[value=auction]', '#ipl': '[value=ipl]'}[location.hash];
    if (want && $(want, form)) { $(want, form).checked = true; form.dispatchEvent(new Event('change')); }
  }
  let YEAR = 2026;
  function begin(o) { S = Object.assign({sort: 'worth', role: '', find: ''}, o); save(); draft(); }
  function save() { if (!NET) store.set({pool: S.pool, rival: S.rival, first: S.first, names: S.names, xi: S.xi.map((l) => l.map((q) => q.id))}); }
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
  const human = (side) => (NET ? side === NET.side : side === 0 || S.rival === 'friend');
  const twoHere = () => S.rival === 'friend' && !NET;      // two people on this one screen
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
  const choose = (side, q) => (NET ? NET.act({t: 'pick', id: q.id, n: count()}) : take(side, q));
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
          make('td.df-who', null, make('b', null, q.name), tag(q), make('small', null, [q.style, q.keep && 'keeps wicket', q.young ? 'made up' : q.last < YEAR - 1 && `last seen ${q.last}`].filter(Boolean).join(' · ') || DATA.meta.leagues[q.lg[0]])),
          make('td.df-hide', null, q.role), make('td.tc-num', null, mark(q, 0)), make('td.tc-num', null, mark(q, 1)),
          make('td.tc-num', null, `${q.worth >= 0 ? '+' : '−'}${Math.abs(q.worth).toFixed(1)}`),
          o.price && make('td.tc-num', null, o.price(q)),
          make('td', null, make(`button.tc-btn.df-pick${on ? '.tc-btn-primary' : ''}`, {type: 'button', 'aria-pressed': o.on ? String(on) : null, 'data-key': o.on ? `mark-${q.id}` : null, disabled: !mine || !fits, title: fits ? null : o.why || 'You must leave room for five bowlers and a keeper', 'aria-label': `${verb} ${q.name}`, onclick: () => o.take(q)}, ...(on ? [make('span.df-hide', null, 'Marked'), make('span.df-tick', null, '✓')] : [verb]))));
      }));
      info.textContent = rows.length ? `${rows.length} available${rows.length > 80 ? ', best 80 shown: search for anyone else' : ''}. Value is runs a match he adds to an average side.${rows.some((q) => q.span) ? ' For a new youngster it is a guess from the middle of his range.' : ''}` : 'Nobody matches. Try another role or name.';
    }
    const search = make('input.tc-search', {type: 'search', value: view.find, placeholder: 'e.g. Bumrah', oninput: (e) => { view.find = e.target.value; fill(); }});
    const role = make('select.dash-select', {onchange: (e) => { view.role = e.target.value; fill(); }}, [['', 'Everyone'], ['Batter', 'Batters'], ['Keeper', 'Keepers'], ['All-rounder', 'All-rounders'], ['Bowler', 'Bowlers']].map(([v, t]) => make('option', {value: v, selected: view.role === v}, t)));
    fill();
    return {fill, info, filters: [make('label', null, 'Find a player', search), make('label', null, 'Role', role)],
      table: make(`div.tc-wrap.df-pool${o.price ? '.has-price' : ''}`, {tabIndex: 0}, make('table.tc-table', null, make('caption.tc-vh', null, 'Players still available'), make('thead', null, head), body))};
  }
  function draft() {
    step('draft');
    const n = count(), side = turnAt(n), mine = human(side);
    const clock = make('div.df-clock', {'data-turn': side}, make('strong', null, mine ? (twoHere() ? `${S.names[side]} to pick` : 'Your pick') : NET ? `${S.names[side]} to pick…` : `${S.names[1]} are thinking…`),
      make('span', null, S.latest ? `${S.names[S.latest.side]} took ${S.latest.q.name}` : `${S.names[side]} won the toss and pick first`), make('span', null, `Round ${Math.floor(n / 2) + 1} of 11`));
    const t = poolTable(S, {all: pool, fits: (q) => E.allowed(S.xi[side], q), mine: () => mine, take: (q) => choose(side, q)});
    const was = document.activeElement, typing = was && was.matches('#df-stage input[type=search]') ? was.selectionStart : null;     // a friend's pick mustn't interrupt a search
    show(clock, make('div.df-room', null, xiList(0),
      make('section.tc-card.df-mainpool', null, make('div.df-row', null, t.filters,
        mine && make('button.tc-btn', {type: 'button', onclick: () => choose(side, E.pick(S.xi[side], pool(), 1, rng, 0))}, 'Pick for me'),
        make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: setup}, NET ? 'Leave' : 'Start over')),
      t.table, t.info), xiList(1)));
    if (typing != null) { const box = $('#df-stage input[type=search]'); box.focus({preventScroll: true}); try { box.setSelectionRange(typing, typing); } catch (e) { /* not every browser allows it */ } }
    if (!mine && !NET) timer = setTimeout(rivalPick, 650);
  }

  // ---------- 3. team sheets ----------
  function sheets() {
    step('sheets');
    save();
    if (!S.order || S.order.some((l, i) => l.length !== 11 || l.some((q) => !S.xi[i].includes(q)))) S.order = S.xi.map(E.battingOrder);
    S.ground = S.ground || 0;
    const odds = make('div'), run = () => {
      const t = [0, 1].map((i) => E.side(S.order[i], true)), env = DATA.grounds[S.ground].env, won = [0, 0, 0], N = 1000, made = [0, 0], dice = NET ? DraftEngine.random(1) : rng;      // online, both screens show the same odds
      for (let j = 0; j < N; j++) {
        const f = j % 2, m = E.match(t[f], t[1 - f], env, dice);
        made[f] += m.innings[0].runs; made[1 - f] += m.innings[1].runs;
        won[m.winner === null ? 2 : m.winner ^ f]++;
      }
      const a = (won[0] + won[2] / 2) / N;
      odds.replaceChildren(oddsBar(a), make('p.tc-note', {style: 'margin-top:8px'},
        `Played ${N.toLocaleString('en-GB')} times at ${DATA.grounds[S.ground].name}, half batting first: ${S.names[0]} won ${won[0]}, ${S.names[1]} won ${won[1]}, ${won[2]} tied. Average scores ${Math.round(made[0] / N)} and ${Math.round(made[1] / N)}.`));
    };
    const sheet = (side) => {
      const l = S.order[side], plan = E.side(l, true).plan, n = {}, mine = human(side) && !(NET && NET.ready[side]);
      plan.forEach((i) => { n[i] = (n[i] || 0) + 1; });
      const move = (i, d) => { [l[i], l[i + d]] = [l[i + d], l[i]]; sheets(); const b = document.querySelector(`[data-move="${side}-${i + d}-${d}"]`); if (b && !b.disabled) b.focus(); };
      return make('section.tc-card.df-xi', {'data-side': side}, make('h3', null, S.names[side]), make('ol.df-sheet', null, l.map((q, i) => make('li', null, make('small', null, String(i + 1)),
        make('span', null, q.name, q.keep ? ' †' : ''), make('small', null, n[i] ? `${n[i]} over${n[i] > 1 ? 's' : ''}` : ''),
        mine ? make('span.df-move', null, [-1, 1].map((d) => make('button', {type: 'button', 'data-move': `${side}-${i}-${d}`, disabled: !l[i + d], 'aria-label': `Move ${q.name} ${d < 0 ? 'up' : 'down'}`, onclick: () => move(i, d)}, d < 0 ? '↑' : '↓'))) : null))));
    };
    const ground = make('select.dash-select', {onchange: (e) => { S.ground = +e.target.value; run(); }}, DATA.grounds.map((g, i) => make('option', {value: i, selected: i === S.ground}, g.city ? `${g.name}, ${g.city}` : g.name)));
    const captain = make('input', {type: 'checkbox', checked: S.captain !== false, onchange: (e) => { S.captain = e.target.checked; }});
    const copied = make('span.tc-note', {role: 'status'});
    if (NET) {
      const me = NET.side, set = NET.ready[me];
      show(make('div.tc-card', null, make('h2.tc-h2', null, 'Who comes out on top?'), odds,
        make('div.df-row', null, me === 0 && !set ? make('label', null, 'Ground', ground) : NET.ready[0] ? make('span.tc-note', null, `At ${DATA.grounds[S.ground].name}`) : make('span.tc-note', null, `${S.names[0]} choose${twoWords(0)} the ground.`),
          make('button.tc-btn.tc-btn-primary', {type: 'button', disabled: !!set, onclick: () => NET.act({t: 'sheet', order: S.order[me].map((q) => q.id), ground: me === 0 ? S.ground : null})}, set ? 'Ready' : 'I’m ready'),
          make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: setup}, 'Leave')),
        make('p.tc-note', {role: 'status'}, set ? `Waiting for ${S.names[1 - me]} to be ready.` : 'Put your side in batting order, then say you’re ready. The toss follows once you both are.')),
      make('div.df-two', null, sheet(0), sheet(1)), make('p.tc-note', null, '† can keep wicket. Your friend’s order here is a guess until they are ready.'));
      run();
      return;
    }
    const poster = window.Poster.poster(() => ({kicker: 'THE DRAFT', title: `${S.names[0]} v ${S.names[1]}`, line: 'Picked in turn from the world’s T20 players, then settled on the pitch.', cols: ['Bat', 'Bowl'],
      sides: S.order.map((l, k) => ({name: S.names[k], rows: l.map((q) => ({name: q.name, note: q.role, a: q.rBat, b: q.rBowl}))}))}));
    show(make('div.tc-card', null, make('h2.tc-h2', null, 'Who comes out on top?'), odds,
      make('div.df-row', null, make('label', null, 'Ground', ground), make('label', null, captain, 'I’ll choose my bowlers and who bats next'),
        make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: toss}, 'Toss the coin'),
        make('button.tc-btn', {type: 'button', onclick: () => {
          const url = `${location.origin}${location.pathname}#xi=${S.order.map((l) => l.map((q) => q.id).join('.')).join('~')}`;
          (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(() => { copied.textContent = 'Link copied. It opens these two teams.'; }, () => { copied.replaceChildren('Copy this link: ', make('a', {href: url}, 'these two teams')); });
        }}, 'Copy a link to these teams'), make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: () => { store.set(null); history.replaceState(null, '', location.pathname); S = null; setup(); }}, 'New draft'), poster.open, copied), poster.box),
    make('div.df-two', null, sheet(0), sheet(1)), make('p.tc-note', null, '† can keep wicket. Overs shown are the plan; whoever captains can change it.'));
    run();
  }
  function oddsBar(a, names) {
    names = names || S.names;
    return make('div.df-odds', {role: 'img', 'aria-label': `${names[0]} ${pct(a)}, ${names[1]} ${pct(1 - a)}`}, 
      make('span.df-names', null, make('b', null, names[0]), make('b', null, names[1])),
      make('span.df-bar', null, make('i', {style: `width:${(100 * a).toFixed(1)}%`}, a > 0.16 ? pct(a) : ''), make('i', null, a < 0.84 ? pct(1 - a) : '')));
  }

  // ---------- 4. the match ----------
  // A season match: o = {names, order: [your XI, theirs], ground, captain, after(match) once it is over, which may return a line to
  // show under the result, and leave()}
  function playFor(o) { S = Object.assign({rival: 'fair'}, o); toss(); }
  function toss() {
    step('match', !!S.after);
    if (NET) {
      const w = NET.toss.w, call = (f) => NET.act({t: 'call', first: f});
      show(make('div.tc-card', null, make('p.df-win', null, human(w) ? 'You won the toss' : `${S.names[w]} won the toss`), human(w) ? make('div.df-row', null,
        make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: () => call(w)}, 'Bat first'), make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: () => call(1 - w)}, 'Bowl first')) : make('p.tc-note', null, 'Waiting for their choice.')));
      return;
    }
    const w = Math.floor(rng() * 2);
    if (!human(w)) {
      const bat = rng() < 0.4;
      show(make('div.tc-card', null, make('p.df-win', null, `${S.names[1]} won the toss and will ${bat ? 'bat' : 'bowl'}`), make('div.df-row', null, make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: () => start(bat ? 1 : 0)}, 'Play'))));
      return;
    }
    show(make('div.tc-card', null, make('p.df-win', null, S.rival === 'friend' ? `${S.names[w]} won the toss` : 'You won the toss'), make('div.df-row', null,
      make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: () => start(w)}, 'Bat first'), make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: () => start(1 - w)}, 'Bowl first'))));
  }
  function start(first, seed) {
    const g = DATA.grounds[S.ground], dice = seed == null ? rng : DraftEngine.random(seed);      // online, both devices roll the same dice
    M = {first, dice, env: E.day(g.env, dice), inn: [], n: 0, talk: [], over: [], odds: [[0, null]], auto: false, speed: 550, captain: !!NET || S.captain !== false, waiting: null};
    M.inn.push(E.innings(S.order[first].slice(), S.order[1 - first].slice(), M.env, 0));
    M.odds[0][1] = chance();
    paint();
    if (!G && !NET && window.STADIUM && wants3d.get()) open3d(); else if (G && G.on()) G.board(shown());
  }
  let M = null;

  // ---------- the 3D ground (assets/stadium-panel.js) ----------
  // The engine has already played the ball; the ground acts it out, and the page shows the score when it is over. Not offered in a
  // match against another device, where both screens move together.
  let G = null;
  const wants3d = keep('draft-3d');
  function open3d() {
    wants3d.set(true);
    const g = G = window.StadiumPanel({closed: () => { G = null; wants3d.set(null); paint(); }});
    paint();
    g.open().then((ok) => { if (G !== g) return; if (!ok) { G = null; wants3d.set(null); no3d = true; } else g.board(shown()); if (M && !g.busy()) paint(); });
  }
  let no3d = false;
  function shown() {
    const inn = now(), side = batting(), need = inn.target - inn.runs, left = 120 - inn.balls;
    return {side, team: S.names[side], score: `${inn.runs}/${inn.wickets}`, note: !inn.target ? `${overs(inn.balls)} overs` : need <= 0 ? 'Target reached' : inn.done ? (need === 1 ? 'Scores level' : `Fell ${need - 1} short`) : `Need ${need} from ${left}`};
  }
  // Shows ball e, which has just been bowled, then the page behind it.
  function reveal(e) {
    if (!G || !G.on() || NET || !e) { paint(); return; }
    clearTimeout(timer);
    const g = G, m = M, talk = M.talk.find((t) => t.at && (t.cls !== 'is-over'));
    G.focus = document.activeElement && stage.contains(document.activeElement) && !g.el.contains(document.activeElement) ? document.activeElement.textContent : null;
    stage.querySelectorAll('button,select').forEach((b) => { if (!g.el.contains(b) && b.textContent !== 'Pause') b.disabled = true; });
    g.play(e, {...shown(), bowler: now().bowlers[e.bowler].id, text: talk && talk.text}, M.speed > 1000 ? 0.85 : M.speed > 300 ? 1.25 : 2.6).then(() => { if (M === m && G === g) paint(); });
  }
  const now = () => M.inn[M.n];
  const batting = () => (M.n ? 1 - M.first : M.first);
  // side 0's chance of winning from here
  function chance() {
    const inn = now(), p = E.winChance(inn, {bat: S.order[1 - batting()]}, 240, NET ? DraftEngine.random(M.n * 1000 + inn.balls + 1) : rng);
    return batting() === 0 ? p : 1 - p;
  }

  // Must the captain decide something before the next ball?
  function question() {
    const inn = now();
    if (!M.captain || inn.done) return null;
    if (NET && NET.plan[1 - batting()]) return null;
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
    const e = E.ball(inn, M.dice, opts);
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
    reveal(e);
  }
  function tick() {
    if (!M || !M.auto || now().done || question()) { if (M) { paint(); } return; }
    reveal(bowl());
  }

  function chooseBowler(i) {
    if (NET) { NET.act({t: 'over', id: now().bowlers[i].id, n: overNo()}); return; }
    setBowler(i);
    reveal(bowl({bowler: i}));
  }
  function setBowler(i) {
    const inn = now();
    M.asked = inn.balls;
    inn.plan = inn.plan.slice();
    inn.plan[inn.balls / 6] = i;
    const keep = inn.bowler;
    inn.bowler = i;
    E.replan(inn);
    inn.bowler = keep;
  }
  function nextMan(i) {                             // moves him to the top of those waiting, in every list of the innings
    if (NET) { NET.act({t: 'next', id: now().bat[i].id}); return; }
    sendIn(i);
    paint();
  }
  function sendIn(i) {
    const inn = now(), at = inn.next;
    for (const k of ['bat', 'faced', 'made', 'fours', 'sixes', 'out', 'batValue']) inn[k].splice(at, 0, inn[k].splice(i, 1)[0]);
  }
  const figures = (inn, i) => `${overs(inn.bowled[i])}–${inn.conceded[i]}–${inn.took[i]}`;

  function askBowler(inn) {
    const ok = E.mayBowl(inn), plan = inn.plan[inn.balls / 6];
    ok.sort((a, b) => (b === plan) - (a === plan) || inn.bowlers[b].rBowl - inn.bowlers[a].rBowl);
    return make('div.df-ask', null, make('p', null, `Over ${inn.balls / 6 + 1}: who bowls${twoHere() ? ` for ${S.names[1 - batting()]}` : ''}?`),
      make('div.df-row', null, ok.map((i) => make(`button.tc-btn${i === plan ? '.tc-btn-primary' : ''}`, {type: 'button', onclick: () => chooseBowler(i)}, inn.bowlers[i].name,
        make('small', {style: i === plan ? 'color:inherit' : null}, `${inn.bowlers[i].rBowl} · ${4 - inn.bowled[i] / 6} left${inn.bowled[i] ? ` · ${inn.conceded[i]}/${inn.took[i]}` : ''}`)))),
      make('div.df-row', null, make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: () => { if (NET) { NET.act({t: 'auto'}); return; } M.captain = false; paint(); }}, 'Follow the plan for the rest of the match')));
  }
  function askNext(inn) {
    if (!M.captain || !human(batting()) || inn.done || inn.wickets >= 9) return null;
    const rest = inn.bat.map((q, i) => i).slice(inn.next);
    return rest.length < 2 ? null : make('label', null, 'Next batter in', make('select.dash-select', {onchange: (e) => nextMan(+e.target.value)}, rest.map((i) => make('option', {value: i, selected: i === inn.next}, inn.bat[i].name))));
  }

  function worm() {
    const W = 520, H = 150, L = 34, R = 8, T = 10, B = 20, x = (b) => L + (b / 240) * (W - L - R), y = (p) => T + (1 - p) * (H - T - B);
    const NS = 'http://www.w3.org/2000/svg', el = (n, a, t) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (t != null) e.textContent = t; return e; };
    const pts = M.odds.filter((o) => o[1] != null), svg = el('svg', {viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `${owns(S.names[0])} chance of winning, now ${pct(pts[pts.length - 1][1])}`});
    [0, 0.5, 1].forEach((p) => { svg.append(el('line', {x1: L, x2: W - R, y1: y(p), y2: y(p), stroke: `var(--cds-chart-${p === 0.5 ? 'reference' : 'grid'})`, 'stroke-dasharray': p === 0.5 ? '4 4' : 'none'}), el('text', {x: L - 6, y: y(p) + 4, 'text-anchor': 'end'}, pct(p))); });
    svg.append(el('line', {x1: x(120), x2: x(120), y1: T, y2: H - B, stroke: 'var(--cds-chart-axis)'}), el('text', {x: x(60), y: H - 5, 'text-anchor': 'middle'}, 'First innings'), el('text', {x: x(180), y: H - 5, 'text-anchor': 'middle'}, 'Chase'));
    svg.append(el('path', {d: 'M' + pts.map((o) => `${x(o[0]).toFixed(1)},${y(o[1]).toFixed(1)}`).join('L'), fill: 'none', stroke: 'var(--a)', 'stroke-width': 2.5, 'stroke-linejoin': 'round'}));
    const e = pts[pts.length - 1];
    svg.append(el('circle', {cx: x(e[0]), cy: y(e[1]), r: 4.5, fill: 'var(--a)', stroke: 'var(--color-panel)', 'stroke-width': 2}));
    return make('div.df-chart', null, make('p.tc-note', null, `${owns(S.names[0])} chance of winning`), svg);
  }
  function ballMark(e) {
    const out = e.kind === 'wicket' || e.kind === 'runout';
    const text = out ? 'W' : e.kind === 'wide' ? `${e.runs > 1 ? e.runs : ''}wd` : e.kind === 'noball' ? `${e.bat || ''}nb` : e.kind === 'bye' ? `${e.runs}b` : e.runs ? String(e.runs) : '•';
    return make(`span.df-b${out ? '.is-w' : e.bat === 6 ? '.is-6' : e.bat === 4 ? '.is-4' : ''}`, null, text);
  }

  function paint() {
    if (G && G.busy()) return;                        // it paints when the ball is dead
    clearTimeout(timer);
    const inn = now(), side = batting(), ask = question(), g = DATA.grounds[S.ground];
    if (M.over22) { result(); if (G && G.on() && !NET) { stage.prepend(G.el); if (M.result != null && !M.cheered) { M.cheered = true; G.win(M.result); } } return; }
    const left = 120 - inn.balls, need = inn.target - inn.runs;
    const bowler = inn.bowler != null ? inn.bowler : inn.lastBowler;
    const btn = (text, fn, cls) => make(`button.tc-btn${cls || ''}`, {type: 'button', onclick: fn}, text);
    const keepFocus = document.activeElement && stage.contains(document.activeElement) ? document.activeElement.textContent : G && G.focus || null;
    if (G) G.focus = null;
    const speed = make('label', null, 'Speed', make('select.dash-select', {onchange: (e) => { M.speed = +e.target.value; paint(); }}, [[1100, 'Slow'], [550, 'Normal'], [120, 'Fast']].map(([v, t]) => make('option', {value: v, selected: M.speed === v}, t))));
    const controls = NET ? (M.between ? btn('Start the chase', () => NET.act({t: 'chase'}), '.tc-btn-primary') : [!ask && !M.rolling && make('span.tc-note', {role: 'status'}, NET.plan[1 - side] ? 'The next over is coming up.' : `${S.names[1 - side]} to choose who bowls over ${inn.balls / 6 + 1}…`), speed]) : M.between ? btn(`Start the chase`, chase, '.tc-btn-primary') : ask ? null : [
      btn('Next ball', () => { M.auto = false; play(() => true); }, '.tc-btn-primary'), btn('To the end of the over', () => { M.auto = false; play((e) => e.end); }),
      btn(M.auto ? 'Pause' : 'Play on', () => { M.auto = !M.auto; paint(); }),
      btn('Finish the innings', () => { M.auto = false; const c = M.captain; M.captain = false; play(() => false); M.captain = c; if (!M.over22) paint(); }),
      speed];
    const p = M.odds.filter((o) => o[1] != null).pop()[1];
    show(make('div.tc-card', null,
      make('div.df-score', null, make('div', null, make('p.df-side', null, `${S.names[side]} batting`), make('h2', null, `${inn.runs}/${inn.wickets}`)),
        make('div.df-eq', null, make('p.df-side', null, `${overs(inn.balls)} overs`), make('p', null, M.between ? 'Innings break' : inn.target ? `Need ${need} from ${left}` : `Run rate ${(inn.balls ? 6 * inn.runs / inn.balls : 0).toFixed(2)}`), make('p', null, g.city ? `${g.name}, ${g.city}` : g.name))),
      oddsBar(p),
      !NET && (G ? G.el : window.STADIUM && make('div.df-row', null, btn('Watch in the 3D stadium', open3d), no3d && make('span.tc-note', {role: 'status'}, 'The 3D stadium didn’t open in this browser. The match plays on without it.'))),
      ask === 'bowler' && askBowler(inn), make('div.df-row', null, controls, !M.between && askNext(inn)),
      make('div.df-mid', null,
        make('div', null, make('div.df-balls', {'aria-label': 'This over'}, M.over.length ? M.over.map(ballMark) : make('span.tc-note', null, 'First ball coming up')),
          make('table.df-now', null, make('tbody', null, !inn.done && [inn.striker, inn.partner].sort((a, b) => a - b).map((i) => make('tr', null, make('td', null, inn.bat[i].name, i === inn.striker ? ' *' : ''), make('td', null, `${inn.made[i]} (${inn.faced[i]})`), make('td', null, `${inn.fours[i]}×4  ${inn.sixes[i]}×6`))),
            bowler != null && make('tr', null, make('td', null, inn.bowlers[bowler].name), make('td', null, figures(inn, bowler)), make('td', null, 'bowling')))), worm()),
        make('ol.df-talk', {tabIndex: 0, 'aria-label': 'Commentary'}, M.talk.slice(0, 150).map((t) => make(`li${t.cls ? '.' + t.cls : ''}`, null, make('span', null, t.at), make('span', null, t.text)))))));
    if (keepFocus) { const b = [...stage.querySelectorAll('button')].find((x) => x.textContent === keepFocus); if (b) b.focus({preventScroll: true}); }
    if (M.rolling) timer = setTimeout(roll, M.speed);
    if (M.auto && !inn.done && !ask) timer = setTimeout(tick, G && G.on() ? Math.min(M.speed, 350) : M.speed);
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
      NET ? make('div.df-row', null, make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: () => NET.act({t: 'again'})}, 'Play again'), make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: setup}, 'Leave')) :
      S.after ? make('div.df-row', null, make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: S.leave}, 'Back to the season')) :
      make('div.df-row', null, make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: toss}, 'Play again'), make('button.tc-btn', {type: 'button', onclick: sheets}, 'Back to team sheets'),
        make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: () => { store.set(null); history.replaceState(null, '', location.pathname); S = null; setup(); }}, 'New draft')), worm()),
    make('div.df-two', null, card(0), card(1)));
  }

  // ---------- a friend on another device ----------
  // assets/draft-online.js carries the events and keeps them in order. Here: which events are allowed, and what each one does.
  let NET = null;                                    // {side, host, act, ready, plan, toss, ...} while an online match is on
  const twoWords = (i) => (/s$/i.test(S.names[i]) ? '' : 's');
  const version = () => [window.DRAFT_DATA, ...[...document.querySelectorAll('script[src*="draft"]')].map((x) => x.getAttribute('src'))].join('|').replace(/[^\w.=|-]/g, '');
  // Both sides may be tabs of one browser, so each tab keeps its own copy, and a lock says which side is already open somewhere.
  const unfinished = () => [tabStore, netStore].map((s) => s.get()).find((v) => v && DraftOnline.valid(v.id) && typeof v.who === 'string' && Array.isArray(v.log) && v.version === version() && Date.now() - v.at < 864e5) || null;
  const lockName = (o) => `draft-${o.id}-${o.who}`;
  const elsewhere = async (o) => { try { return (await navigator.locks.query()).held.some((l) => l.name === lockName(o)); } catch (e) { return false; /* an old browser */ } };
  function lock(net, o) { if (navigator.locks) navigator.locks.request(lockName(o), () => new Promise((free) => { net.free = free; if (NET !== net) free(); })).catch(() => {}); }
  const invite = (id) => `${location.origin}${location.pathname}#room=${id}`;
  function hangUp() {
    if (NET) { const n = NET; NET = null; S = null; M = null; n.stop(); history.replaceState(null, '', location.pathname); }
    $('#df-net').hidden = true;
  }
  const host = (o) => connect({id: `xi-${DraftOnline.code(16)}`, host: true, who: DraftOnline.code(16), name: o.name, pool: o.pool, log: []});
  // The friend's side of the link: a name, then in.
  function join(id, second) {
    step('setup');
    show(make('form.tc-card', {onsubmit(e) { e.preventDefault(); connect({id, second, host: false, who: DraftOnline.code(16), name: (new FormData(e.target).get('name') || '').trim() || 'Player 2', log: []}); }},
      make('h2.tc-h2', null, 'You’ve been challenged'), make('p.tc-p', null, 'A friend wants to draft against you. Pick eleven players each, in turn, then play the match.'),
      make('div.df-row', null, make('label', null, 'Your team’s name', make('input.tc-search', {name: 'name', maxLength: 24, placeholder: 'Player 2', autocomplete: 'off'})), make('button.tc-btn.tc-btn-primary', {type: 'submit'}, 'Join the match'),
        make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: () => { history.replaceState(null, '', location.pathname); setup(); }}, 'No thanks'))));
  }
  let peerJs = null;
  const loadPeer = () => peerJs || (peerJs = new Promise((yes, no) => {
    if (window.Peer) { yes(window.Peer); return; }
    document.head.append(make('script', {src: window.DRAFT_PEER, onload: () => yes(window.Peer), onerror: () => { peerJs = null; no(new Error('The connection code didn’t load')); }}));
  }));
  function connect(o) {                              // o: {id, host, who, name, pool, log}, new or saved
    hangUp();
    const net = NET = {side: o.host ? 0 : 1, host: o.host, id: o.id, name: o.name, ready: [null, null], plan: [false, false], toss: null, line: 'connecting', stop() { clearTimeout(net.soon); if (net.free) net.free(); if (net.wire) net.wire.stop(); }};
    S = null; M = null;
    history.replaceState(null, '', `#room=${o.id}`);
    const room = net.room = DraftOnline.Room({host: o.host, who: o.who, name: o.name, version: version(), log: o.log, ok: allowed, busy: () => NET !== net || !!(M && M.rolling),
      send: (m) => net.wire && net.wire.send(m), apply: (e, live) => { if (NET === net) happen(e, live && net.live); },
      saved: (log) => { const v = {id: o.id, second: o.second, host: o.host, who: o.who, name: o.name, pool: o.pool, log, version: version(), at: Date.now()}; tabStore.set(v); if (!o.second) netStore.set(v); }, state: (x) => status(x === 'together' ? 'together' : x)});
    lock(net, o);
    net.act = (e) => { if (!o.host && !net.wire?.up()) { say('You aren’t connected. Try again in a moment.'); status(net.line); return; } room.act(e); };
    status('connecting');
    if (o.host && !o.log.length) room.act({t: 'open', pool: o.pool, name: o.name}); else room.pump();
    net.live = true;
    if (!S || !S.names[1]) lobby(); else if (net.redraw) net.redraw();
    loadPeer().then((Peer) => {
      if (NET !== net) return;
      net.wire = DraftOnline.Wire({Peer, id: o.id, host: o.host, vet: room.vet, hear: room.hear, up: () => { if (!o.host) room.hello(); }, down: (why) => { room.lost(); status(why); }});
    }, () => { if (NET === net) status('server'); });
  }
  window.addEventListener('hashchange', () => { if (/^#room=/.test(location.hash) && !(NET && location.hash === `#room=${NET.id}`)) location.reload(); });
  document.addEventListener('visibilitychange', () => { if (!document.hidden && NET && NET.wire) NET.wire.wake(); });
  function status(why) {
    if (!NET) return;
    const them = S && S.names[1 - NET.side] ? S.names[1 - NET.side] : 'your friend', p = $('#df-net');
    if (['full', 'version', 'apart'].includes(NET.line)) return;      // these don't mend themselves
    const text = {connecting: 'Connecting…', together: `Connected to ${them}.`, waiting: NET.host ? `Waiting for ${them}…` : `Looking for ${them}. They need to have the page open.`, lost: `The line to ${them} dropped. Trying again…`,
      blocked: `Can’t get through to ${them}. If you are both online, one of your networks is probably blocking it. Try another Wi-Fi, or mobile data.`, server: 'Can’t reach the service that connects you. Trying again…',
      browser: 'This browser can’t play online matches. Try a current Chrome, Firefox or Safari.', full: 'This match already has two players.', apart: `The two screens no longer agree. ${S ? S.names[0] : ''} started the match, so their score counts.`, version: 'One of you has an older copy of this page. Both refresh, then start again.'}[why];
    NET.line = why;
    if (why === 'full' || why === 'version') NET.wire.stop();
    p.hidden = false; p.dataset.line = why;
    if (p.textContent !== text) p.textContent = text;
    drive();
  }
  function lobby() {
    step('setup');
    const url = invite(NET.id), note = make('p.tc-note', {role: 'status'}), box = make('input.tc-search', {type: 'text', readOnly: true, value: url, 'aria-label': 'The link for your friend', onfocus: (e) => e.target.select()});
    const copy = () => (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(() => { note.textContent = 'Link copied.'; }, () => { box.focus(); note.textContent = 'Copy the link from the box.'; });
    if (!NET.host) { show(make('div.tc-card', null, make('h2.tc-h2', null, 'Joining the match'), make('p.tc-p', null, 'It starts as soon as your friend’s page answers. Ask them to keep it open.'), make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: setup}, 'Leave'))); return; }
    show(make('div.tc-card.df-invite', null, make('h2.tc-h2', null, 'Send this link to your friend'), make('p.tc-p', null, 'The draft starts when they open it. Only send it to them: whoever opens it first is your opponent.'),
      make('div.df-row', null, box, make('button.tc-btn.tc-btn-primary', {type: 'button', onclick: copy}, 'Copy the link'),
        navigator.share && make('button.tc-btn', {type: 'button', onclick: () => navigator.share({title: 'The Draft', text: 'Draft a T20 side against me', url}).catch(() => {})}, 'Share it'), make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: setup}, 'Leave')), note,
      make('p.tc-note', null, 'Come back to this page after you send it, and keep it open. A free public service, PeerJS, introduces your two browsers, and Google or Cloudflare tells each its internet address. After that they talk to each other directly, so each can see the other’s address. A few networks don’t allow this.')));
  }

  const overNo = () => M.n * 20 + now().balls / 6, score = (inn) => `${inn.runs}/${inn.wickets}/${inn.balls}`;
  // Host only: may this side do this now? n says which pick or over it was meant for, so a second tap can't count for the next one.
  function allowed(e, side) {
    const text = (x) => typeof x === 'string', full = S && S.xi && count() === 22;
    if (e.t === 'open') return !S && side === 0;
    if (!S) return false;
    if (e.t === 'join') { e.first = Math.floor(rng() * 2); return side === 1 && !S.names[1] && text(e.who) && text(e.name); }
    if (!S.names[1]) return false;
    if (e.t === 'pick') { const q = byId.get(e.id); return !full && e.n === count() && turnAt(count()) === side && !!q && pool().includes(q) && E.allowed(S.xi[side], q); }
    if (e.t === 'sheet') return full && !M && !NET.ready[side] && Array.isArray(e.order) && e.order.length === 11 && new Set(e.order).size === 11 && S.xi[side].every((q) => e.order.includes(q.id)) && (side === 1 || !!DATA.grounds[e.ground]);
    if (e.t === 'toss') return side === 0 && !M && !NET.toss && !!NET.ready[0] && !!NET.ready[1];
    if (e.t === 'call') return !M && !!NET.toss && NET.toss.w === side && (e.first === 0 || e.first === 1);
    if (!M) return false;
    const inn = now(), bowls = 1 - batting();
    if (e.t === 'again') return !!M.over22;
    if (M.over22) return false;
    if (e.t === 'chase') return !!M.between;
    if (M.between) return false;
    if (e.t === 'auto') return side === bowls && !NET.plan[side];
    if (e.t === 'next') { const i = inn.bat.findIndex((q) => q.id === e.id); return side === batting() && i >= inn.next; }
    if (e.t !== 'over' || e.n !== overNo()) return false;
    e.at = score(inn);                               // the guest checks this against its own
    return NET.plan[bowls] ? side === 0 && e.id == null : side === bowls && E.mayBowl(inn).some((i) => inn.bowlers[i].id === e.id);
  }
  // Both devices: what an event does. live: show it as it happens; otherwise just catch up.
  function happen(e, live) {
    const net = NET, view = (f) => { net.redraw = f; if (live) f(); };
    if (e.t === 'open') { S = {pool: ['now', 'all', 'ipl'].includes(e.pool) ? e.pool : 'now', rival: 'friend', first: 0, names: [String(e.name).slice(0, 24), ''], xi: [[], []], sort: 'worth', role: '', find: ''}; }
    else if (e.t === 'join') {
      S.names[1] = e.name.slice(0, 24) || 'Player 2';
      if (S.names[1] === S.names[0]) S.names[1] += ' 2';
      S.first = e.first ? 1 : 0;
      status(net.line);
      say(`${S.names[1]} joined.`);
      view(draft);
    } else if (e.t === 'pick') {
      const q = byId.get(e.id);
      S.xi[e.s].push(q);
      S.latest = {side: e.s, q};
      if (live) say(`${S.names[e.s]} picked ${q.name}.`);
      view(count() === 22 ? sheets : draft);
    } else if (e.t === 'sheet') {
      if (!S.order) S.order = S.xi.map(E.battingOrder);
      net.ready[e.s] = true;
      S.order[e.s] = e.order.map((id) => byId.get(id));
      if (e.s === 0) S.ground = e.ground;
      view(sheets);
    } else if (e.t === 'toss') { net.toss = {w: e.w ? 1 : 0, seed: e.seed >>> 0}; view(toss); }
    else if (e.t === 'call') { start(e.first, net.toss.seed); view(paint); }
    else if (e.t === 'auto') { net.plan[e.s] = true; view(paint); }
    else if (e.t === 'next') { const i = now().bat.findIndex((q) => q.id === e.id); if (i >= now().next) sendIn(i); view(paint); }
    else if (e.t === 'chase') { chase(); view(paint); }
    else if (e.t === 'over') {
      const inn = now(), i = inn.bowlers.findIndex((q) => q.id === e.id);
      if (e.at !== score(inn)) status('apart');        // never seen; it would take a browser with different arithmetic
      if (i >= 0) setBowler(i);
      net.redraw = paint;
      if (live) { M.rolling = true; roll(); } else { let b; do b = bowl(); while (!b.end && !now().done); }
    } else if (e.t === 'again') { M = null; net.ready = [null, null]; net.plan = [false, false]; net.toss = null; view(sheets); }
    drive();
  }
  function roll() {                                  // one ball of an over that both devices are watching
    const b = bowl();
    if (b.end || now().done) M.rolling = false;
    paint();
    if (!M.rolling) { NET.room.pump(); drive(); }
  }
  // The host does what nobody chooses: the toss, and overs left to the plan.
  function drive() {
    const net = NET;
    if (!net || !net.host || !net.room || !S) return;
    clearTimeout(net.soon);
    if (net.line !== 'together') return;
    net.soon = setTimeout(() => {
      if (NET !== net || !net.room.together() || (M && M.rolling)) return;
      if (!M && !net.toss && net.ready[0] && net.ready[1]) net.act({t: 'toss', w: Math.floor(rng() * 2), seed: Math.floor(rng() * 2 ** 32)});
      else if (M && !M.over22 && !M.between && net.plan[1 - batting()] && now().bowler == null) net.act({t: 'over', id: null, n: overNo()});
    }, 300);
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
  const get = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); });
  // Without the IPL squads the rest of the page still works.
  Promise.all([get(window.DRAFT_DATA), window.DRAFT_IPL ? get(window.DRAFT_IPL).catch((e) => { console.warn(e); return null; }) : null]).then(async ([d, real]) => {
    DATA = d; E = DraftEngine.Engine(d.tables); E.weigh(d.players);
    if (real) { DATA.real = real; E.weigh(real.players); } byId = new Map(d.players.map((q) => [q.id, q]));
    rng = DraftEngine.random((Date.now() ^ (Math.random() * 2 ** 31)) >>> 0);
    YEAR = +d.meta.last.slice(0, 4);
    rate();
    season = DraftSeasonPage({$, make, show, step, say, chip, mark, tag, squadList, poolTable, oddsBar, scorecard, playFor, setup, overs, store: keep('draft-season'), DATA, E, rng,
      rated, later: (f, ms) => { clearTimeout(timer); timer = setTimeout(f, ms); }});
    const link = shared(), room = (/^#room=([\w-]+)$/.exec(location.hash) || [])[1], mine = unfinished(), here = !!room && !!mine && mine.id === room, taken = here && await elsewhere(mine);
    if (here && !taken) connect(mine); else if (room && DraftOnline.valid(room)) join(room, taken); else if (link) { S = link; sheets(); } else setup();
  }).catch((err) => {
    console.error(err);
    show(make('div.tc-card', null, make('p.tc-p', null, 'The player file didn’t load. Check your connection and try again.'), make('button.tc-btn', {type: 'button', onclick: () => location.reload()}, 'Try again')));
  });
})();
