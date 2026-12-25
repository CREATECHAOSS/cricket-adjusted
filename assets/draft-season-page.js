// Season mode's screens for The Draft: the squad draft, the hub between rounds, the swap window and the last page.
// A season is the first of a career: draft-career-page.js draws what happens between seasons, the trades and the club's records.
// assets/draft-season.js keeps the season; assets/draft.js lends the pool table, match screen and scorecard (`kit`).
(function (root) {
  'use strict';
  root.DraftSeasonPage = function (kit) {
    const {$, make, show, step, say, chip, mark, tag, squadList, poolTable, oddsBar, scorecard, playFor, setup, later, overs, store, rated, DATA, E, rng} = kit;
    const {Season, SQUAD, PICKS, ROUNDS, TEAMS} = DraftSeason, L = Season(E, DATA), C = DraftCareer.Career(E, DATA, L);
    const TITLES = {q1: 'Qualifier 1', el: 'Eliminator', q2: 'Qualifier 2', final: 'The final'};
    const CALLED = {analyst: 'an analyst', selector: 'a decent selector', fan: 'a fan'};
    let c = null, s = null, view, saving = true, captain = true, shown = null;

    const nth = (n) => `${n}${[, 'st', 'nd', 'rd'][n % 100 > 10 && n % 100 < 14 ? 0 : n % 10] || 'th'}`;
    const plural = (n, word) => `${n} ${word}${n === 1 ? '' : word.endsWith('ch') ? 'es' : 's'}`;
    const signed = (x, d) => `${x < 0 ? '−' : '+'}${Math.abs(x).toFixed(d)}`;
    const save = () => { saving = store.set(c); };
    // The player with this season's form and age in his ratings; a new youngster, before the season, as the user sees him, with his range.
    function now(id) {
      const q = rated(L.seen(s, id, 0)), ends = L.ends(s, id);
      q.isNew = L.isNew(s, id);
      if (ends) { const [a, b] = ends.map(rated); q.span = [[a.rBat, b.rBat], q.bowlf ? [a.rBowl, b.rBowl] : null]; }
      return q;
    }
    const mood = (id) => { const f = L.formOf(s, id); return f > 0.7 ? 'in form' : f < -0.7 ? 'out of form' : ''; };
    const btn = (text, fn, cls, props) => make(`button.tc-btn${cls || ''}`, Object.assign({type: 'button', onclick: fn, 'data-key': text}, props), text);
    const place = (s, g) => { const x = DATA.grounds[L.groundOf(s, g.h)]; return x.city ? `${x.name}, ${x.city}` : x.name; };
    const num = (...l) => l.map((x) => make('td.tc-num', null, String(x)));
    const heads = (l) => make('thead', null, make('tr', null, l.map(([t, title, hide], i) => make(`th${i ? '.tc-num' : ''}${hide ? '.df-hide' : ''}`, {scope: 'col', title}, t))));
    // Redraws and gives the keyboard its place back: the control with the same data-key, or else the new screen's heading.
    function draw(...kids) {
      const a = document.activeElement, key = a && a.dataset && a.dataset.key;
      show(...kids);
      if (a && a !== document.body && !a.isConnected) {
        const same = [...document.querySelectorAll('#df-stage [data-key]')].find((x) => x.dataset.key === key && !x.disabled), to = same || $('#df-stage h2');
        if (to) { if (!same) to.tabIndex = -1; to.focus({preventScroll: !!same}); }
      }
    }

    // ---------- set-up ----------
    const saved = () => { const v = store.get(); return !!(v && (v.squads || v.season)); };
    const fields = () => make('div.df-row', {id: 'df-season', hidden: true},
      make('label', {id: 'df-ground'}, 'Your home ground', make('select.dash-select', {name: 'ground'}, DATA.grounds.filter((g) => g.city).map((g) => make('option', {value: g.name}, `${g.name}, ${g.city}`)))),
      make('label', null, make('input', {type: 'checkbox', name: 'knocks', checked: true}), 'Tiredness, knocks and form (invented, mild)'),
      make('label', {id: 'df-blood'}, make('input', {type: 'checkbox', name: 'blood', checked: true}), 'New Blood: from the second season players age, some retire and made-up youngsters arrive'));
    // The ten real clubs to choose from, each with its three men worth most.
    const clubs = () => DATA.real && make('fieldset.df-choice', {id: 'df-club', hidden: true}, make('legend', null, 'Which club?'),
      make('div.df-opts', null, DATA.real.clubs.map((x, i) => make('label.df-opt', null, make('input', {type: 'radio', name: 'club', value: x.code, checked: i === 0}), make('b', null, x.name),
        L.men(x.squad).sort((a, b) => b.worth - a.worth).slice(0, 3).map((q) => q.name).join(', ')))));
    function begin(o) {
      if (o.club) { c = C.start(L.real(o.club, o.knocks, rng)); opened(); say(`You are in charge of ${s.names[0]}.`); hub(); return; }
      c = o.auction ? C.opening(L.create(o, rng), rng) : C.start(L.create(o, rng));
      opened();
      if (o.auction) { say('The auction is open.'); hub(); } else draft();
    }
    function resume() {
      const kept = store.get();
      if (kept && kept.season && kept.season.real && !DATA.real) { say('The IPL squads didn’t load. Reload the page to carry on with your season.'); return; }
      c = C.restore(store.get(), rng);
      if (!c) { store.set(null); say('That season could not be opened, so it was cleared.'); setup(); return; }
      opened();
      try { if (s.stage === 'draft') draft(); else hub(); } catch (e) { console.error(e); c = s = null; store.set(null); setup(); }
    }
    function opened() { s = c.season; view = {sort: 'worth', role: '', find: '', team: 1}; shown = null; save(); }

    // ---------- the draft: one screen, redrawn in parts so the search box keeps its place ----------
    function draft() {
      step('draft', true);
      const latest = [], clock = make('div.df-clock'), mine = make('div'), board = make('div'), tools = make('div.df-row');
      const t = poolTable(view, {all: () => L.pool(s), fits: (q) => L.mayTake(s, 0, q), mine: () => L.turn(s) === 0, take: choose});
      const again = btn('Start over', setup, '.tc-btn-ghost');
      function pick(q) {                             // one pick for whoever's turn it is; false once the draft is over
        const team = L.turn(s);
        if (!L.take(s, q, rng)) return true;
        latest.unshift({team, q});
        latest.length = Math.min(latest.length, TEAMS);
        save();
        if (s.stage === 'draft') return true;
        say('The draft is over.');
        hub();
        return false;
      }
      function choose(q) { say(`You picked ${q.name}.`); if (pick(q)) tick(); }
      function skip(all) {                           // at once, until it is the user's turn, or to the end
        const from = L.picked(s);
        while (all || L.turn(s) !== 0) if (!pick(L.choose(s, rng, L.turn(s) === 0 ? 0 : null))) return;
        tick();
        say(`${plural(L.picked(s) - from, 'pick')} made. Your pick.`);
      }
      function tick() {
        const n = L.picked(s), team = L.turn(s), my = team === 0, w = my ? 0 : wait();
        clock.dataset.turn = my ? 0 : 1;
        clock.replaceChildren(make('strong', null, my ? 'Your pick' : `${s.names[team]} are thinking…`),
          make('span', null, my ? (n < PICKS - 1 ? `Then ${plural(L.wait(s), 'pick')} until your next` : 'The last pick of the draft') : `${plural(w, 'pick')} until yours`), make('span', null, `Round ${Math.floor(n / TEAMS) + 1} of ${SQUAD}`));
        tools.replaceChildren(...(my ? [btn('Pick for me', () => choose(L.choose(s, rng, 0)))] : [btn('Skip to my next pick', () => skip(false), '.tc-btn-primary')]), btn('Draft the rest for me', () => skip(true)), again);
        mine.replaceChildren(squadList(s.names[0], L.men(s.squads[0]), SQUAD, 0));
        board.replaceChildren(teams(team));
        t.fill();
        later(() => { if (!my && pick(L.choose(s, rng))) tick(); }, 420);
      }
      const wait = () => { let w = 0; while (L.picked(s) + w < PICKS && DraftSeason.snake(s.order, L.picked(s) + w) !== 0) w++; return w; };
      function teams(turn) {
        const pick = make('select.dash-select', {'data-key': 'team', onchange: (e) => { view.team = +e.target.value; tick(); $('[data-key="team"]', board).focus(); }}, s.names.map((n, i) => (i ? make('option', {value: i, selected: view.team === i}, n) : null)).filter(Boolean));
        return make('div.df-teams', null, make('section.df-xi', {'data-side': 1}, make('h3', null, 'Latest picks'),
          make('ol', null, latest.length ? latest.map((x) => make('li', null, make('span', null, x.q.name), make('small', null, s.names[x.team]))) : make('li.is-empty', null, L.picked(s) ? 'None since you came back' : `${s.names[turn]} pick first`))),
          make('section.df-xi', {'data-side': 1}, make('label', null, 'Another team’s squad', pick), make('ol', null, L.men(s.squads[view.team]).map((q) => make('li', null, make('span', null, q.name), make('small', null, q.role)))),
            make('p.df-need', null, `Picked by ${CALLED[s.skill[view.team]]}. Home: ${DATA.grounds[L.groundOf(s, view.team)].name}.`)));
      }
      draw(clock, make('div.df-room', null, mine, make('section.tc-card.df-mainpool', null, make('div.df-row', null, t.filters, tools), t.table, t.info), board));
      tick();
    }

    // ---------- the hub ----------
    // A result in words: "beat Perth Swans by 12 runs"
    function margin(g) {
      const first = g.first === g.h ? 0 : 1, [a, b] = [g.inn[first], g.inn[1 - first]];
      return g.so ? `in a super over, ${Math.max(...g.so)}–${Math.min(...g.so)}` : g.tied || g.won == null ? 'tied' : g.won === g.first ? `by ${plural(a[0] - b[0], 'run')}` : `by ${plural(10 - b[1], 'wicket')}`;
    }
    const total = (i) => `${i[0]}/${i[1]}${i[1] >= 10 || i[2] < 120 ? ` (${overs(i[2])})` : ''}`;
    function gameRow(g) {
      const side = (t, i) => make(`span${g.won === t ? '.is-won' : ''}`, null, s.names[t], g.inn ? make('small', null, total(g.inn[i])) : '');
      return make(`li${g.h === 0 || g.a === 0 ? '.is-you' : ''}`, null, g.k && make('small.df-tag', null, TITLES[g.k]), side(g.h, 0), side(g.a, 1),
        make('small', null, !g.inn ? `at ${place(s, g)}` : `${g.tied && !g.so ? `Tied: ${s.names[g.won]} go through, having finished higher` : g.won == null ? 'Tied' : `${s.names[g.won]} won ${margin(g)}`}. ${s.called[g.star]}: ${g.starFor}`));
    }
    function tableCard() {
      return make('section.tc-card', {id: 'df-table'}, make('h3.tc-h3', null, 'Table'), make('div.df-scroll', null, make('table.tc-table.df-league', null, make('caption.tc-vh', null, 'League table'),
        heads([['Team'], ['P', 'Played'], ['W', 'Won'], ['L', 'Lost'], ['T', 'Tied', 1], ['NRR', 'Net run rate'], ['Pts', 'Points']]),
        make('tbody', null, L.standings(s).map((r, i) => make(`tr${r.team === 0 ? '.is-you' : ''}${i === 3 ? '.is-cut' : ''}`, null, make('td', null, `${i + 1}  `, s.names[r.team]), num(r.p, r.w, r.l), make('td.tc-num.df-hide', null, String(r.t)), num(r.p ? signed(r.nrr, 2) : '–', r.pts)))))),
        make('p.tc-note', null, 'Two points for a win, one each for a tie. A side bowled out is charged its full 20 overs in net run rate. The top four go through.'));
    }
    // Every club's place after each round, yours picked out. Drawn at the card's own width, so the names stay readable on a phone.
    function raceCard(grand) {
      const at = L.race(s), n = at.length;
      if (n < 3) return null;
      const NS = 'http://www.w3.org/2000/svg', el = (tag, a, ...kids) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); e.append(...kids); return e; };
      const W = Math.max(290, Math.min(1130, ($('#df-stage').clientWidth || 700) - 42)), slim = W < 520, L0 = slim ? (s.names.length > 9 ? 25 : 18) : 26;
      const towns = s.names.map((x, t) => (t && x.includes(' ') && !/^New \S+$/.test(x) ? x.slice(0, x.lastIndexOf(' ')) : x)), short = slim && s.real ? s.codes : slim && new Set(towns).size === s.names.length ? towns : s.names;      // "Perth Swans" is Perth on a phone
      const called = short.map((x) => (slim && x.length > 16 ? `${x.slice(0, 15)}…` : x)), names = Math.max(...called.map((x) => x.length)) * (slim && s.real ? 10 : 7.4) + 16, T = 12, gap = slim ? 30 : 34, H = T + gap * s.names.length + 14;
      const x = (i) => L0 + 8 + i * (W - L0 - names - 8) / (n - 1), y = (p) => T + gap * (p - 0.5), end = at[n - 1], mine = at.map((l) => l[0]), form = L.standings(s).find((r) => r.team === 0).form;
      const line = (t) => at.map((l, i) => { const [a, b] = [x(i), y(l[t])]; if (!i) return `M${a.toFixed(1)},${b}`; const m = (x(i - 1) + a) / 2; return `C${m.toFixed(1)},${y(at[i - 1][t])} ${m.toFixed(1)},${b} ${a.toFixed(1)},${b}`; }).join('');
      const club = (t) => el('g', {class: t ? 'df-run' : 'df-run is-you'}, el('path', {d: line(t), class: 'df-hit'}), el('path', {d: line(t), pathLength: 1}),
        ...(t ? [el('circle', {cx: x(n - 1), cy: y(end[t]), r: 3.5})] : at.map((l, i) => el('circle', {cx: x(i), cy: y(l[0]), r: slim ? 3.4 : 4.5, class: form[i] === 'w' ? '' : 'is-loss'}))),
        el('text', {x: x(n - 1) + 14, y: y(end[t]) + 4}, called[t]));
      const high = Math.min(...mine), low = Math.max(...mine), top = mine.filter((p) => p <= 4).length, when = (p) => mine.indexOf(p) + 1;
      const story = high === low ? `${nth(high)} after every round.` : `Highest: ${nth(high)}, after round ${when(high)}. Lowest: ${nth(low)}, after round ${when(low)}. In the top four after ${top} of ${n} rounds.`;
      const svg = el('svg', {viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `Your place after each round: ${mine.map(nth).join(', ')}`},
        ...[1, 4, s.names.length].map((p) => el('text', {x: L0 - 6, y: y(p) + 4, 'text-anchor': 'end', class: 'df-tick'}, String(p))),
        el('line', {x1: L0, x2: W, y1: T + 4 * gap, y2: T + 4 * gap, class: 'df-cut'}),
        ...at.map((l, i) => (i === 0 || i === n - 1 || (!slim && i % 2 === 0 && i < n - 2) ? el('text', {x: x(i), y: H - 1, 'text-anchor': 'middle', class: 'df-tick'}, String(i + 1)) : '')),
        ...[...s.names.keys()].reverse().map(club));
      return make('section.tc-card', null, make('h3.tc-h3', null, 'The race, round by round'), make('p.tc-p', null, story), make(`div.df-race${grand ? '.is-drawn' : ''}`, null, svg),
        make('p.tc-note', null, 'Place in the league after each round. On your line a full dot is a win and a hollow one isn’t. The dashed line is the cut for the play-offs.'));
    }
    function resultsCard() {
      const rounds = s.league.map((l, i) => [`Round ${i + 1}`, l]);
      if (s.finals.length) rounds.push(['Play-offs', s.finals]);
      const last = s.stage === 'finals' || s.stage === 'done' ? ROUNDS : Math.max(0, s.round - 1), at = shown == null ? last : shown;
      const talk = at === last ? L.headlines(s) : [];
      return make('section.tc-card', {id: 'df-results'}, make('div.tc-card-head', null, make('h3.tc-h3', null, 'Results and fixtures'),
        make('label', null, 'Round', make('select.dash-select', {'data-key': 'round', onchange: (e) => { shown = +e.target.value; hub(); }}, rounds.map(([t], i) => make('option', {value: i, selected: i === at}, t))))),
        talk.length ? make('ul.df-news', {'aria-label': 'Talking points'}, talk.map((t) => make('li', null, t))) : null,
        make('ul.df-games', null, rounds[at][1].map(gameRow)));
    }
    function statsCards() {
      const board = (title, k, cols, row) => make('section.tc-card', null, make('h3.tc-h3', null, title), make('div.df-scroll', null, make('table.tc-table.df-board', null, heads(cols),
        make('tbody', null, L.leaders(s, k, 8).map((r) => make(`tr${r.team === 0 ? '.is-you' : ''}`, null, make('td', null, r.name, make('small', null, s.names[r.team])), num(...row(r.x))))))));
      return make('div.df-three', {id: 'df-stats'},
        board('Most runs', 'r', [['Batter'], ['Runs'], ['SR', 'Runs per 100 balls'], ['Best']], (x) => [x.r, x.b ? Math.round(100 * x.r / x.b) : '–', x.hs ? x.hs[0] + (x.hs[1] ? '*' : '') : '–']),
        board('Most wickets', 'w', [['Bowler'], ['Wkts'], ['Econ', 'Runs an over'], ['Best']], (x) => [x.w, (6 * x.c / x.bb).toFixed(1), `${x.bf[0]}/${x.bf[1]}`]),
        board('Most valuable', 'v', [['Player'], ['Value', 'Runs more than an average player facing and bowling the same balls'], ['Matches']], (x) => [signed(x.v, 0), x.m]));
    }
    function squadFigures() {
      const l = s.squads[0].map((id) => [id, s.stats[id]]).sort((a, b) => (b[1] ? b[1].v : -1e9) - (a[1] ? a[1].v : -1e9));
      return make('section.tc-card', null, make('h3.tc-h3', null, 'Your squad’s season'), make('div.df-scroll', null, make('table.tc-table.df-board', null,
        heads([['Player'], ['M', 'Matches'], ['Runs'], ['SR', 'Runs per 100 balls'], ['Best'], ['Wkts'], ['Econ', 'Runs an over'], ['Best'], ['Value', 'Runs more than an average player facing and bowling the same balls']]),
        make('tbody', null, l.map(([id, x]) => make('tr', null, make('td', null, L.get(id).name, make('small', null, L.get(id).role)), !x ? num(0, '–', '–', '–', '–', '–', '–', '–') :
          num(x.m, x.r, x.b ? Math.round(100 * x.r / x.b) : '–', x.hs ? x.hs[0] + (x.hs[1] ? '*' : '') : '–', x.bb ? x.w : '–', x.bb ? (6 * x.c / x.bb).toFixed(1) : '–', x.bf ? `${x.bf[0]}/${x.bf[1]}` : '–', signed(x.v, 0))))))),
        make('p.tc-note', null, 'Value is runs more than an average player facing and bowling the same balls. It includes the play-offs.'));
    }

    // The user's eleven in batting order, and the bench.
    function squadCard() {
      const fault = L.fault(s), plan = fault ? [] : E.side(s.xi.map((id) => L.today(s, id)), true).plan, bench = s.squads[0].filter((id) => !s.xi.includes(id));
      const legs = (id) => { const out = L.missing(s, id), t = L.tired(s, id); return out ? `out for ${plural(out, 'match')}` : t > 0.6 ? 'tired' : t > 0 ? 'tiring' : ''; };
      const about = (id) => { const q = now(id), x = [legs(id), mood(id)].filter(Boolean).join(', '); return make('span', null, q.name, q.keep ? ' †' : '', make('small', null, `${q.role}${L.overseas(s, id) ? ' · overseas' : ''} · bat ${q.rBat}${q.rBowl == null ? '' : ` · bowl ${q.rBowl}`}`, x && make('b', null, ` · ${x}`))); };
      const change = (f, words) => { f(); save(); if (words) say(words); hub(); };
      const move = (i, d) => change(() => { [s.xi[i], s.xi[i + d]] = [s.xi[i + d], s.xi[i]]; });
      const small = (key, label, text, fn, off) => make('button', {type: 'button', 'data-key': key, 'aria-label': label, disabled: off, onclick: fn}, text);
      const n = (i) => plan.filter((x) => x === i).length;
      return make('section.tc-card', {id: 'df-squad'}, make('div.tc-card-head', null, make('h3.tc-h3', null, 'Your eleven, in batting order'), btn('Pick the best eleven', () => change(() => { s.xi = L.pickXI(s, 0); }, 'Best eleven picked.'))),
        make('ol.df-sheet.df-eleven', null, s.xi.map((id, i) => make('li', null, make('small', null, String(i + 1)), about(id), make('small', null, n(i) ? plural(n(i), 'over') : ''),
          make('span.df-move', null, small(`up-${id}`, `Move ${L.get(id).name} up`, '↑', () => move(i, -1), !i), small(`down-${id}`, `Move ${L.get(id).name} down`, '↓', () => move(i, 1), i === s.xi.length - 1),
            small(`rest-${id}`, `Rest ${L.get(id).name}`, 'Rest', () => change(() => { s.xi.splice(i, 1); }, `${L.get(id).name} rested.`)))))),
        make('h3.tc-h3', null, 'Bench'),
        make('ul.df-sheet.df-eleven', null, bench.map((id) => make('li', null, make('small'), about(id), make('small'), make('span.df-move', null, small(`play-${id}`, `Play ${L.get(id).name}`, 'Play', () => change(() => {
          const at = E.battingOrder(L.men(s.xi.concat([id]))).indexOf(L.get(id));
          s.xi.splice(at, 0, id);
        }, `${L.get(id).name} is in.`), s.xi.length >= 11 || L.missing(s, id) > 0))))),
        make('p.tc-note', {role: 'status'}, fault || (s.xi.length === 11 ? '† can keep wicket. Rest somebody to make room for a man on the bench.' : '')),
        make('label', null, make('input', {type: 'checkbox', 'data-key': 'knocks', checked: s.knocks, onchange: (e) => change(() => L.setKnocks(s, e.target.checked))}), 'Tiredness, knocks and form'),
        make('p.tc-note', null, 'These are invented: no data here measures either. Playing match after match tires a player, bowlers sooner, and at worst costs about two runs a match. A match off mostly cures it. About one man in 40 picks up a knock in a match and misses one to three. From a second season on, form drifts a little from year to year, by about a run a match.'),
        s.real && realNote());
    }

    // Who is missing from a real squad, and what this season isn't.
    function realNote() {
      const {absent} = DATA.real.clubs.find((x) => x.code === s.codes[0]), names = absent.length > 1 ? `${absent.slice(0, -1).join(', ')} and ${absent[absent.length - 1]}` : absent[0];
      return make('p.tc-note', null, `An eleven may have four overseas players, as in the IPL. ${absent.length ? `${names} ${absent.length > 1 ? 'are' : 'is'} in the real squad but ${absent.length > 1 ? 'have' : 'has'} no T20 on record here. ` : ''}A man with few T20s behind him is rated close to an average player.`);
    }

    // What comes next: the user's match, or a round he isn't in.
    function nextCard() {
      const g = L.yours(s), list = L.games(s), fault = L.fault(s), row = L.standings(s), me = row.findIndex((r) => r.team === 0);
      const what = (s.real ? `IPL ${s.real} · ` : c.log.length ? `Season ${C.no(s)} · ` : '') + (s.stage === 'league' ? `Round ${s.round + 1} of ${ROUNDS}` : g ? TITLES[g.k] : list.map((x) => TITLES[x.k]).join(' and '));
      const news = s.news.length ? make('ul.df-news', null, s.news.map((t) => make('li', null, t))) : null;
      const warn = !saving && make('p.tc-note', null, 'This browser isn’t saving the season, so keep this tab open until you finish.');
      const jump = s.stage === 'league' ? btn(s.round < ROUNDS / 2 ? 'Skip to half-way' : 'Skip to the play-offs', () => { shown = null; const half = s.round < ROUNDS / 2; do { s.xi = L.pickXI(s, 0); L.play(s, rng); } while (s.stage === 'league' && half === s.round < ROUNDS / 2); save(); say('Played.'); hub(); }, '', {title: 'Plays every round up to then, with the best eleven picked for you each time'})
        : !g ? btn('Skip to the end', () => { while (s.stage !== 'done') L.play(s, rng); save(); hub(); }) : null;
      if (!g) {
        const t = s.finals.filter((x) => x.inn && (x.h === 0 || x.a === 0)).pop();
        const ready = !t ? `Your season is over: you finished ${nth(me + 1)}` : t.won === 0 ? 'You are in the final, and wait to see who joins you' : `Your season is over: you went out in the ${t.k === 'el' ? 'eliminator' : 'second qualifier'}`;
        return make('section.tc-card', null, make('p.tc-eyebrow', null, what), make('h2.tc-h2', null, ready), news, extra.ownerLine(), make('ul.df-games', null, list.map(gameRow)),
          make('div.df-row', null, btn('Play this round', () => round(), '.tc-btn-primary'), jump), warn);
      }
      const them = g.h === 0 ? g.a : g.h, r = row.find((x) => x.team === them), l = fault ? null : L.sides(s, g), env = L.env(s, g);
      let odds = null;
      if (l) {                                      // the same dice each time, so a change of eleven shows and luck doesn't
        const dice = DraftEngine.random(s.round * 97 + them), [a, b] = (g.h === 0 ? l : l.reverse()).map((x) => E.side(x, true)), N = 600;
        let won = 0;
        for (let j = 0; j < N; j++) { const w = (j % 2 ? E.match(b, a, env, dice) : E.match(a, b, env, dice)).winner; won += w == null ? 0.5 : w === j % 2 ? 1 : 0; }
        odds = make('div', null, oddsBar(won / N, [s.names[0], s.names[them]]), make('p.tc-note', {style: 'margin-top:8px'}, `Played ${N} times with today’s elevens. The odds are rough: this engine is only a little better than a coin toss at naming real winners.`));
      }
      const box = make('input', {type: 'checkbox', 'data-key': 'captain', checked: captain, onchange: (e) => { captain = e.target.checked; }});
      return make('section.tc-card', null, make('p.tc-eyebrow', null, what), make('h2.tc-h2', null, `${s.names[0]} v ${s.names[them]}`),
        make('p.tc-note', null, `${g.h === 0 ? 'At home' : 'Away'}: ${place(s, g)}. ${s.round ? `You are ${nth(me + 1)}` : 'Nobody has played yet'}${row[me].form.length ? ` (${row[me].form.slice(-5).join('').toUpperCase()})` : ''}${s.round ? `; they are ${nth(row.indexOf(r) + 1)}` : ''}${r.form.length ? ` (${r.form.slice(-5).join('').toUpperCase()})` : ''}${s.real ? '' : s.round ? `, picked by ${CALLED[s.skill[them]]}` : `. ${s.names[them]} were picked by ${CALLED[s.skill[them]]}`}.`),
        news, extra.ownerLine(), odds, fault && make('p.tc-p', {role: 'alert'}, make('b', null, `Your eleven isn’t ready. ${fault}`)),
        make('div.df-row', null, btn('Play it ball by ball', () => match(g, them), '.tc-btn-primary', {disabled: !!fault}), btn('Simulate it', () => round(), '', {disabled: !!fault}), jump,
          make('label', null, box, 'I’ll choose my bowlers and who bats next')), warn);
    }
    // Plays the round, with the user's own match if he has played it on the page.
    function finishRound(mine) {
      const g = L.yours(s);
      shown = null;
      L.play(s, rng, mine);
      save();
      if (g) say(`${s.names[g.h]} ${total(g.inn[0])}, ${s.names[g.a]} ${total(g.inn[1])}. ${g.won == null ? 'Tied.' : `${s.names[g.won]} won ${margin(g)}.`}`); else say('Round played.');
      return g;
    }
    function round() { finishRound(); hub(); }
    function match(g, them) {
      const l = L.sides(s, g).map((x) => x.map((q) => Object.assign(q, {rBowl: now(q.id).rBowl}))), home = g.h === 0;
      playFor({names: [s.names[0], s.names[them]], order: home ? l : [l[1], l[0]], ground: L.groundOf(s, g.h), captain, leave: hub, after(m) {
        finishRound({innings: m.innings, homeFirst: (m.first === 0) === home});
        const so = g.so ? `Super over: ${s.names[g.won]} win it ${Math.max(...g.so)}–${Math.min(...g.so)}. ` : '';
        return g.k && g.won !== 0 ? so || null : g.k && g.won === 0 ? so + (g.k === 'final' ? 'You are the champions.' : g.k === 'el' ? 'You are in the second qualifier.' : 'You are in the final.') : null;
      }});
    }
    const clubhouse = () => root.ClubhouseCard && root.ClubhouseCard({make, C, L, career: () => c});
    function hub() {
      if (s.stage === 'done') { lastPage(); return; }
      if (s.stage === 'keep') { extra.keepPage(); return; }
      if (s.stage === 'auction') { extra.auctionPage(); return; }
      step('sheets', true);
      if (s.stage === 'window') { swapPage(); return; }
      draw(nextCard(), C.trading(s) && extra.tradeCard(hub), make('div.df-hub', null, L.yours(s) || s.stage === 'league' ? squadCard() : null, make('div.df-col', null, tableCard(), resultsCard())), raceCard(), s.round > 0 && statsCards(), s.round > 0 && squadFigures(), c.log.length > 0 && extra.recordCard(), clubhouse(),
        make('div.df-row', {style: 'align-items:center'}, btn('Leave the season', setup, '.tc-btn-ghost'), make('span.tc-note', null, saving ? 'It is saved in this browser after every round.' : '')));
    }

    // ---------- the swap window ----------
    function swapPage() {
      let out = view.out && s.squads[0].includes(view.out) ? view.out : s.squads[0].slice().sort((a, b) => now(a).worth - now(b).worth)[0];
      const close = (q) => {
        const gone = L.get(out);
        if (q && !L.swap(s, 0, out, q)) return;
        const news = q ? [`${q.name} joins you and ${gone.name} leaves.`].concat(s.news.filter((x) => x.includes('comes into'))) : [];
        L.closeWindow(s, rng);
        s.news = news.concat(s.swaps.filter((x) => x.t !== 0).map((x) => `${s.names[x.t]} sign ${s.called[x.in]} and let ${s.called[x.out]} go.`));
        view.find = ''; view.role = ''; view.out = null;
        save(); say(q ? `${q.name} joins you.` : 'Squad unchanged.'); hub();
      };
      const t = poolTable(view, {all: () => L.pool(s).map((q) => now(q.id)), fits: (q) => !L.swapFault(s, 0, out, q), mine: () => true, take: close, verb: 'Sign', why: 'You would be short of five bowlers or a keeper'});
      const leaving = make('select.dash-select', {'data-key': 'out', onchange: (e) => { out = view.out = e.target.value; t.fill(); }}, s.squads[0].map((id) => {
        const q = L.get(id), x = s.stats[id];
        return make('option', {value: id, selected: id === out}, `${q.name} (${q.role.toLowerCase()}, ${x ? `${plural(x.m, 'match')}, value ${signed(x.v, 0)}` : 'not played'})`);
      }));
      draw(make('section.tc-card', null, make('p.tc-eyebrow', null, 'Half-way'), make('h2.tc-h2', null, 'One swap, if you want it'),
        make('p.tc-p', null, 'Every team may trade one player for somebody nobody drafted, bottom of the table first. Choose who leaves, then sign his replacement. You can also trade with another team below, but do that first: the swap ends the window.'),
        s.news.length > 0 && make('ul.df-news', null, s.news.map((x) => make('li', null, x))),
        make('div.df-row', null, make('label', null, 'Who leaves?', leaving), t.filters, btn('Keep my squad as it is', () => close(null))), t.table, t.info), extra.tradeCard(hub),
      make('div.df-hub', null, squadFigures(), make('div.df-col', null, tableCard(), resultsCard())), statsCards());
    }

    // ---------- the last page ----------
    // What is written on the cup (assets/trophy.mjs).
    function engraving() {
      const titles = C.titles(c), last = titles[titles.length - 1] || {no: C.no(s), star: ''};
      return {name: s.names[0], under: s.real ? `Champions, ${s.real}` : `Champions, season ${last.no}`, star: last.star, titles: s.real ? [] : titles};
    }
    function lastPage() {
      step('sheets', true);
      C.close(c); save();
      const sacked = !!(c.owner && c.owner.sacked), go = (job) => { C.next(c, rng, job); opened(); hub(); };
      const champ = L.champion(s), final = s.finals[3], mine = champ === 0, beaten = final.won === final.h ? final.a : final.h, at = L.finish(s, 0), row = L.standings(s), me = row.findIndex((r) => r.team === 0);
      const how = final.so ? `tied the final with ${s.names[beaten]}, then won the super over ${Math.max(...final.so)}–${Math.min(...final.so)}` : final.tied ? `tied the final with ${s.names[beaten]} and take the title for finishing higher in the league` : `beat ${s.names[beaten]} ${margin(final)} in the final`;
      const fate = {1: `You won the title from ${nth(me + 1)} in the league.`, 2: 'You lost the final.', 3: 'You went out in the second qualifier, one match from the final.', 4: 'You went out in the eliminator.'}[at] || `You finished ${nth(me + 1)} in the league and missed the play-offs.`;
      const hs = L.best(s, 'hs'), bf = L.best(s, 'bf'), top = (k) => L.leaders(s, k, 1)[0], who = (id) => s.called[id] || 'Unknown';
      const award = (title, name, note) => make('div', null, make('dt', null, title), make('dd', null, name, make('small', null, note)));
      const b = s.best, bestTitle = b && `${s.names[0]} v ${s.names[b.h === 0 ? b.a : b.h]}, ${b.k ? TITLES[b.k].toLowerCase() : `round ${b.round + 1}`}`;
      const poster = window.Poster.poster(() => ({kicker: s.real ? `THE DRAFT · IPL ${s.real}` : C.no(s) > 1 ? `THE DRAFT · SEASON ${C.no(s)}` : 'THE DRAFT', title: mine ? `${s.names[0]} are champions` : s.names[0], line: mine ? `They ${how}.` : fate, cols: ['Bat', 'Bowl'],
        sides: [{rows: s.squads[0].map(now).sort((a, b) => b.worth - a.worth).map((q) => ({name: q.name, note: q.role, a: q.rBat, b: q.rBowl}))}]}), 'Make a poster of your squad');
      draw(make(`section.df-front${mine ? '.is-yours' : ''}`, null, make('p.df-kicker', null, s.real ? `The Draft · End of IPL ${s.real}` : C.no(s) > 1 ? `The Draft · End of season ${C.no(s)}` : 'The Draft · End of season'), mine && root.TrophyBox && root.TrophyBox(engraving()),
        make('h2', null, mine ? `${s.names[0]} are champions` : `${s.names[champ]} are champions`),
        make('p.df-deck', null, `${mine ? 'You' : 'They'} ${how} at ${place(s, final)}. ${who(final.star)} was the player of the match: ${final.starFor}.`),
        make('p.df-final', null, `${s.names[final.h]} ${total(final.inn[0])}`, make('span', null, 'v'), `${s.names[final.a]} ${total(final.inn[1])}`), make('p.df-deck', null, fate),
        sacked || s.real ? null : btn('Next season', () => go(), '.tc-btn-primary'), make('p.tc-note', null, s.real ? 'A game, not a forecast: play it again and somebody else may well win.' : sacked ? 'The owner has something to say, below.' : 'Carry your club on: keep up to five players, then fill the squad at an auction.'), poster.open, poster.box),
      extra.verdict(go), clubhouse(),
      extra.classCard(),
      raceCard(true), c.log.length > 1 && extra.recordCard(),
      make('section.tc-card', null, make('h3.tc-h3', null, 'Awards'), make('dl.df-awards', null,
        award('Most valuable player', top('v').name, `${s.names[top('v').team]} · ${signed(top('v').x.v, 0)} runs above average`), award('Most runs', top('r').name, `${s.names[top('r').team]} · ${top('r').x.r} runs`),
        award('Most wickets', top('w').name, `${s.names[top('w').team]} · ${top('w').x.w} wickets`), award('Highest score', who(hs[0]), `${hs[1].hs[0]}${hs[1].hs[1] ? '*' : ''} off ${hs[1].hs[2]} v ${s.names[hs[1].hs[3]]}`),
        award('Best bowling', who(bf[0]), `${bf[1].bf[0]}/${bf[1].bf[1]} v ${s.names[bf[1].bf[2]]}`))),
      make('div.df-hub', null, make('section.tc-card', null, make('h3.tc-h3', null, 'Team of the season'), make('ol.df-sheet.df-eleven', null, L.dreamTeam(s).map((r, i) => make('li', null, make('small', null, String(i + 1)), make('span', null, r.name, make('small', null, s.names[r.team])), make('small'), make('small', null, signed(r.x.v, 0))))),
        make('p.tc-note', null, 'By runs above average, with five bowlers and a keeper.')), make('div.df-col', null, tableCard(), resultsCard())),
      b && make('section.tc-card', null, make('h3.tc-h3', null, 'Your best match'), make('p.tc-p', null, `${bestTitle}: the win your men were worth most in.`),
        make('div.df-two', null, b.inn.map((inn, i) => scorecard(inn, s.names[i ? (b.first === b.h ? b.a : b.h) : b.first])))),
      statsCards(), squadFigures(), make('div.df-row', null, btn('Start another season', () => { store.set(null); c = s = null; setup(); }, s.real ? '.tc-btn-primary' : '', {title: 'This one is cleared.'}), btn('Back to the set-up page', setup, '.tc-btn-ghost')));
      say(mine ? 'You are the champions.' : `${s.names[champ]} are champions.`);
    }

    const extra = root.DraftCareerPage(Object.assign({}, kit, {L, C, btn, draw, now, mood, plural, nth, signed, num, heads, save, hub, clubhouse, TITLES, CALLED, career: () => c, view: () => view}));
    return {fields, clubs, saved, begin, resume};
  };
})(window);
