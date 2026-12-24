// Career mode's screens for The Draft: who stays, the auction, the last signings, trades and the club's records.
// assets/draft-career.js keeps the career; assets/draft-season-page.js lends its helpers (`kit`) and shows the seasons themselves.
(function (root) {
  'use strict';
  root.DraftCareerPage = function (kit) {
    const {$, make, step, say, chip, squadList, poolTable, L, C, E, rng, btn, draw, setup, now, mood, plural, nth, signed, num, heads, save, hub, later, TITLES, CALLED, career, view} = kit;
    const {PURSE, MIN, KEEP, DEALS} = root.DraftCareer, SQUAD = root.DraftSeason.SQUAD, cash = C.money;
    const facts = (q) => [q.role, q.style, q.keep && 'keeps wicket'].filter(Boolean).join(' · ');
    const who = (q, ...more) => make('td.df-who', null, make('b', null, q.name), make('small', null, [q.role, mood(q.id), ...more].filter(Boolean).join(' · ')));
    const rows = (l) => l.map((id) => now(id)).sort((a, b) => b.worth - a.worth);
    const invented = 'Form is invented: the data doesn’t say who will do better next year. It drifts from season to season, by about a run a match, and is already in the ratings.';
    const news = (s) => (s.news.length ? make('ul.df-news', null, s.news.map((t) => make('li', null, t))) : null);

    const leave = () => btn('Leave for now', setup, '.tc-btn-ghost', {title: 'Your career is saved in this browser'});

    // ---------- who stays ----------
    function keepPage() {
      const c = career(), s = c.season, v = view(), was = s.was || {};
      step('draft', true, '2. Auction');
      v.keep = (v.keep || C.chooseKeep(s, 0)).filter((id) => s.squads[0].includes(id));
      const ids = v.keep, left = PURSE - C.fees(s, ids), fault = C.keepFault(s, 0, ids);
      const go = () => { if (!C.keep(c, ids, rng)) return; v.keep = null; v.find = v.role = ''; save(); say('The auction is open.'); hub(); };
      const row = (q) => {
        const on = ids.includes(q.id), stuck = !on && C.keepFault(s, 0, ids.concat([q.id])), x = was[q.id];
        const box = make('input', {type: 'checkbox', checked: on, disabled: !!stuck, title: stuck || null, 'data-key': `keep-${q.id}`, 'aria-label': `Keep ${q.name}`, onchange: () => { v.keep = on ? ids.filter((id) => id !== q.id) : ids.concat([q.id]); keepPage(); }});
        return make(`tr${on ? '.is-you' : ''}`, null, make('td', null, box), who(q, x && x[0] ? [x[1] && plural(x[1], 'run'), x[2] && plural(x[2], 'wicket')].filter(Boolean).join(', ') : ''),
          make('td.tc-num.df-hide', null, chip(q.rBat)), make('td.tc-num.df-hide', null, chip(q.rBowl)), num(signed(q.worth, 1), cash(C.fee(s, q.id))));
      };
      draw(make('section.tc-card', null, make('p.tc-eyebrow', null, `Before season ${C.no(s)}`), make('h2.tc-h2', null, 'Who stays?'),
        make('p.tc-p', null, `Keep up to ${KEEP}, for a fee out of your ${cash(PURSE)}. Everyone else goes back to the pool, and you fill up to ${SQUAD} at the auction. A fee is 15% more than a player usually fetches.`), news(s),
        make('div.df-row', null, btn('Go to the auction', go, '.tc-btn-primary', {disabled: !!fault}), btn('Choose for me', () => { v.keep = null; keepPage(); }), btn('Keep nobody', () => { v.keep = []; keepPage(); }), leave()),
        make('p.tc-p', {role: 'status'}, make('b', null, `Keeping ${ids.length}. `), fault || `${cash(left)} left for ${plural(SQUAD - ids.length, 'place')}.`),
        make('div.df-scroll', null, make('table.tc-table.df-keep', null, make('caption.tc-vh', null, 'Your squad and what each player costs to keep'),
          heads([['Keep'], ['Player and last season'], ['Bat', '', 1], ['Bowl', '', 1], ['Value', 'Runs a match he adds to an average side'], ['Fee']]), make('tbody', null, rows(s.squads[0]).map(row)))),
        make('label', null, make('input', {type: 'checkbox', 'data-key': 'knocks', checked: s.knocks, onchange: (e) => { L.setKnocks(s, e.target.checked); v.keep = null; save(); keepPage(); }}), 'Tiredness, knocks and form'),
        make('p.tc-note', null, invented)),
      recordCard());
    }

    // ---------- the auction ----------
    function sold(x) { const s = career().season; return x.t == null ? `${L.get(x.id).name} went unsold.` : `${L.get(x.id).name} to ${s.names[x.t]} for ${cash(x.p)}.`; }
    function purses() {
      const c = career(), s = c.season;
      return make('section.tc-card', null, make('h3.tc-h3', null, 'Purses'), make('div.df-scroll', null, make('table.tc-table.df-board.df-purses', null, make('caption.tc-vh', null, 'What each team has left and still needs'),
        heads([['Team'], ['Purse'], ['Places', 'Places still to fill']]), make('tbody', null, s.names.map((name, t) => {
          const n = E.needs(L.men(s.squads[t]), SQUAD), need = [n.bowlers && `${n.bowlers} more who can bowl`, n.keeper && 'a keeper'].filter(Boolean).join(' and ');
          return make(`tr${t ? '' : '.is-you'}`, null, make('td', null, name, need && make('small', null, `Needs ${need}`)), num(cash(c.off.purse[t]), C.open(s, t)));
        })))));
    }
    function squads(again) {
      const s = career().season, v = view(), pick = make('select.dash-select', {'data-key': 'team', onchange: (e) => { v.team = +e.target.value; again(); }}, s.names.slice(1).map((n, i) => make('option', {value: i + 1, selected: v.team === i + 1}, n)));
      return make('div.df-two', null, squadList(s.names[0], L.men(s.squads[0]), SQUAD, 0), make('section.df-xi', {'data-side': 1}, make('label', null, 'Another team’s squad', pick),
        make('ol', null, L.men(s.squads[v.team]).map((q) => make('li', null, make('span', null, q.name), make('small', null, q.role)))), make('p.df-need', null, `Picked by ${CALLED[s.skill[v.team]]}.`)));
    }
    const latest = (o) => o.sales.length > 0 && make('section.tc-card', null, make('h3.tc-h3', null, 'Latest sales'), o.sales.slice(-8).reverse().map((x) => make('p.tc-note', null, sold(x))));

    const still = () => !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
    // The auction room: who is up, the price and the eight paddles. paint(call) shows the lot as it stands; call: what the auctioneer says.
    function room(q, lot, tools) {
      const c = career(), s = c.season, o = c.off, price = make('p.df-price'), by = make('p.df-by'), word = make('p.df-call');
      const paddles = s.names.map((name, t) => make('li.df-paddle', {'data-team': t}, make('i', {'aria-hidden': 'true'}, String(t + 1)), make('b', null, name), make('small')));
      const el = make('section.df-gavel', {'aria-label': 'The auction room'}, make('p.df-up', null, o.marks.includes(q.id) ? 'Up now · You marked him' : 'Up now'), make('h2', null, q.name), make('p.df-facts', null, make('span', null, facts(q)), make('span', null, 'Bat ', chip(q.rBat)),
        make('span', null, 'Bowl ', chip(q.rBowl)), make('span', null, `Value ${signed(q.worth, 1)}`), mood(q.id) && make('span', null, mood(q.id))), price, by, word, make('ol.df-paddles', {'aria-label': 'The clubs'}, paddles), tools);
      let was = null;
      function paint(call, sale) {
        const holder = sale ? sale.t : lot.by, at = sale ? sale.p : lot.price;
        price.textContent = holder == null ? (sale ? 'Unsold' : cash(MIN)) : cash(at);
        by.textContent = sale ? (holder == null ? 'Nobody bid. He can be signed at the end.' : `Sold to ${s.names[holder]}`) : holder == null ? `Any bids? He usually fetches ${cash(C.price(s, q.id))}.` : `Bid by ${holder ? s.names[holder] : 'you'}. He usually fetches ${cash(C.price(s, q.id))}.`;
        word.textContent = call || '\u00a0';
        el.classList.toggle('is-sold', !!sale);
        paddles.forEach((p, t) => {
          p.classList.toggle('is-up', t === holder); p.classList.toggle('is-full', !C.open(s, t));
          p.lastChild.textContent = C.open(s, t) ? `${cash(o.purse[t])}, ${C.open(s, t)} to buy` : 'Squad full';
        });
        if (was !== null && was !== at && !still() && price.animate) price.animate([{transform: 'scale(1.18)'}, {transform: 'none'}], {duration: 260, easing: 'ease-out'});
        was = at;
      }
      return {el, paint};
    }

    function auctionPage() {
      const c = career(), s = c.season, o = c.off, v = view();
      if (v.live == null) v.live = !still();
      step('draft', true, '2. Auction');
      const full = () => !C.open(s, 0), able = (id) => !C.bidFault(c, 0, id), marked = (id) => o.marks.includes(id);
      // Goes on to the next man the user could bid for (or has marked), and out of the auction when there is none.
      function on(want, since) {
        const from = since == null ? o.sales.length : since;
        if (full()) C.skip(c); else C.skip(c, want || able, v.live);
        const l = o.sales.slice(from);
        say([...(l.length > 3 ? [`${l.length} players went by.`] : l.map(sold)), o.lot && `${L.get(o.lot.id).name} is up.`].filter(Boolean).join(' '));
        save();
        auctionPage();
      }
      if (o.lot && !v.live) { C.rest(c); if (o.lot.by === 0) { on(null, (C.pass(c), o.sales.length - 1)); return; } }      // the clock was stopped half-way through his bidding
      if (!o.lot && !C.filling(c)) { if (full()) C.skip(c); else C.skip(c, able, v.live); save(); }
      if (!o.lot) { lastPlaces(); return; }
      const lot = o.lot, q = now(lot.id), ahead = o.marks.some((id) => o.lots.includes(id)), places = C.open(s, 0);
      const settle = (f) => { const from = o.sales.length; f(); if (o.lot) { save(); say(`${s.names[o.lot.by]} bid ${cash(o.lot.price)}.`); auctionPage(); } else on(null, from); };
      const t = poolTable(v, {all: () => L.pool(s).filter((x) => x.id !== lot.id).map((x) => now(x.id)), fits: (x) => !o.sales.some((y) => y.id === x.id), mine: () => true, verb: 'Mark', why: 'He went unsold. You can sign him at the end.',
        on: (x) => marked(x.id), price: (x) => cash(C.price(s, x.id)), take: (x) => { C.mark(c, x.id); if (marked(x.id)) C.summon(c); save(); say(`${x.name} ${marked(x.id) ? 'marked' : 'unmarked'}.`); auctionPage(); }});
      const table = $('.df-pool'), top = table ? table.scrollTop : 0;

      // ---------- the bidding ----------
      // With the clock running the clubs bid one at a time, and he is sold when nobody has raised it for three calls.
      const raise = make('button.tc-btn.df-raise', {type: 'button', 'data-key': 'bid', onclick: mine}), wait = make('p.tc-note'), letGo = btn('Pass', () => (v.live ? hammer() : settle(() => C.pass(c))));
      const hall = room(q, lot, make('div.df-tools', null, make('div.df-row', null, raise, letGo), wait));
      let quiet = 0;
      function paint(sale) {
        const fault = C.bidFault(c, 0, lot.id), lead = lot.by === 0;
        hall.paint(sale ? 'Sold!' : v.live ? ['', 'Going once…', 'Going twice…'][quiet] : '', sale);
        if (sale && sale.t == null) hall.el.querySelector('.df-call').textContent = 'No sale';
        raise.textContent = lead ? 'You have the bid' : `Bid ${cash(C.nextBid(lot))}`;
        raise.disabled = !!sale || lead || !!fault; letGo.disabled = !!sale || lead;
        wait.textContent = sale || lead ? '' : fault || '';
      }
      function mine() {
        if (!v.live) { settle(() => C.bid(c)); return; }
        if (o.lot !== lot || !C.bid(c, true)) return;
        quiet = 0; save(); paint(); later(beat, 700 + rng() * 900);
      }
      function beat() {
        if (o.lot !== lot || !hall.el.isConnected) return;
        if (C.rival(c, rng)) { quiet = 0; save(); paint(); later(beat, 420 + rng() * 780); return; }
        if (++quiet > 2) { hammer(); return; }
        paint(); later(beat, lot.by == null ? 800 : 1300);
      }
      function hammer() {
        const from = o.sales.length;
        C.pass(c); save(); paint(o.sales[from]);
        later(() => { if (hall.el.isConnected) on(null, from); }, o.sales[from].t === 0 ? 1900 : 1100);
      }

      draw(make('div.df-clock.is-still', null, make('strong', null, `Your purse: ${cash(o.purse[0])}`), make('span', null, `${plural(places, 'place')} to fill. Most you can bid: ${cash(C.most(c, 0))}`), make('span', null, `${plural(o.lots.length, 'player')} still to come`)),
        hall.el,
        make('div.df-row', null, btn(v.live ? 'Stop the clock' : 'Start the clock', () => { v.live = !v.live; say(v.live ? 'The clubs bid in turn, and the hammer won’t wait.' : 'Take as long as you like over each player.'); auctionPage(); }, '', {'data-key': 'clock', title: v.live ? 'Take as long as you like over each player' : 'Bid live, before the hammer falls'}),
          btn('Skip to my next marked player', () => { C.pass(c); on(marked); }, '', {disabled: !ahead, title: ahead ? null : 'Mark somebody in the list below first'}),
          btn('Buy the rest for me', () => { C.buy(c); C.settle(c, rng, true); save(); say('Your squad is complete.'); hub(); }), leave()),
        make('div.df-hub', null, make('section.tc-card', null, squads(auctionPage)), make('div.df-col', null, purses(), latest(o))),
        make('section.tc-card', null, make('h3.tc-h3', null, 'Who else is out there'), make('p.tc-note', null, 'Mark the players you want, then skip to them. Anyone you mark who wasn’t due comes up next.'), make('div.df-row', null, t.filters), t.table, t.info));
      t.table.scrollTop = top;
      paint();
      if (v.live) later(beat, 1100);
    }

    // ---------- the last places ----------
    function lastPlaces() {
      const c = career(), s = c.season, v = view();
      if (C.settle(c, rng)) { save(); say('Every squad is full. The season begins.'); hub(); return; }
      save();
      const left = C.open(s, 0), t = poolTable(v, {all: () => L.pool(s).map((q) => now(q.id)), fits: (q) => L.mayTake(s, 0, q), mine: () => true, verb: 'Sign', take: (q) => { if (C.fill(c, q.id)) { say(`${q.name} joins you.`); lastPlaces(); } }});
      draw(make('div.df-clock', null, make('strong', null, `${plural(left, 'place')} to fill`), make('span', null, `Anyone left costs ${cash(MIN)}`)),
        make('div.df-hub', null, make('section.tc-card', null, make('p.tc-eyebrow', null, 'The auction is over'), make('h2.tc-h2', null, 'Fill your last places'),
          make('p.tc-p', null, C.no(s) > 1 ? 'Clubs take turns to sign from those still unsold, last season’s bottom club first.' : 'Clubs take turns to sign from those still unsold, in an order drawn at the start.'),
          make('div.df-row', null, t.filters, btn('Fill them for me', () => { C.settle(c, rng, true); save(); say('Your squad is complete.'); hub(); })), t.table, t.info),
        make('div.df-col', null, make('section.tc-card', null, squadList(s.names[0], L.men(s.squads[0]), SQUAD, 0)), purses())));
    }

    // ---------- trades ----------
    function tradeCard(again) {
      const c = career(), s = c.season, v = view(), left = C.dealsLeft(s), d = v.deal = v.deal || {t: 1, give: ['', ''], get: ['', ''], word: ''};
      const clean = (l, squad) => l.map((id, i) => (squad.includes(id) && (!i || id !== l[0]) ? id : ''));
      d.give = clean(d.give, s.squads[0]); d.get = clean(d.get, s.squads[d.t]);
      const pick = (k, i, label) => {
        const l = rows(s.squads[k === 'give' ? 0 : d.t]);
        return make('label', null, label, make('select.dash-select', {'data-key': `${k}-${i}`, onchange: (e) => { d[k][i] = e.target.value; d.word = ''; again(); }}, make('option', {value: ''}, i ? 'Nobody else' : 'Choose a player'),
          l.filter((q) => q.id !== d[k][1 - i]).map((q) => make('option', {value: q.id, selected: q.id === d[k][i]}, `${q.name} (${q.role.toLowerCase()}, value ${signed(q.worth, 1)})`))));
      };
      const offer = () => {
        const give = d.give.filter(Boolean), get = d.get.filter(Boolean), them = s.names[d.t], fault = give.length && get.length ? C.tradeFault(s, d.t, give, get) : 'Choose a player on each side first.';
        if (!fault) {
          s.news = [];
          C.trade(s, d.t, give, get);
          const names = (l) => l.map((id) => L.get(id).name).join(' and ');
          s.news.unshift(`${names(get)} ${get.length > 1 ? 'join' : 'joins'} you from ${them} for ${names(give)}.`);
          d.give = ['', '']; d.get = ['', ''];
          save();
        }
        d.word = fault || `${them} agree. It’s done.`;
        say(d.word);
        again();
      };
      return make('section.tc-card', null, make('h3.tc-h3', null, 'Trade with another team'),
        make('p.tc-p', null, `One for one or two for two, ${DEALS} trades at most${s.stage === 'window' ? ' in this window' : ' before the first round'}. They agree only if it helps their side, and never give more value than they get.`),
        left ? make('div.df-offer', null, make('div', null, make('label', null, 'With', make('select.dash-select', {'data-key': 'deal-team', onchange: (e) => { Object.assign(d, {t: +e.target.value, get: ['', ''], word: ''}); again(); }}, s.names.slice(1).map((n, i) => make('option', {value: i + 1, selected: d.t === i + 1}, n))))),
          make('div', null, pick('give', 0, 'You give'), pick('give', 1, 'and')), make('div', null, pick('get', 0, 'You get'), pick('get', 1, 'and'))) : null,
        make('div.df-row', null, left > 0 && btn('Offer the trade', offer), make('p.tc-p', {role: 'status', style: 'margin:0'}, d.word || (left ? '' : 'You have made all your trades for now.'))));
    }

    // ---------- the owner ----------
    const WANTS = {4: 'a place in the play-offs', 6: 'a finish in the top six', 7: 'anything but last place'};
    const mind = (x) => (x >= 75 ? 'delighted' : x >= 45 ? 'content' : x >= 25 ? 'uneasy' : 'losing patience');
    const trust = (x) => make('span.df-trust', null, make('i', {'aria-hidden': 'true'}, make('b', {style: `width:${x}%`})), `Trust in you: ${x} out of 100, ${mind(x)}`);
    // One line for the hub: what he wants and how you stand.
    function ownerLine() {
      const c = career(), goal = C.target(c);
      return goal && make('p.df-owner', null, make('span', null, 'The owner wants ', make('b', null, WANTS[goal.place]), '.'), trust(c.owner.trust));
    }
    // After the season: his verdict, or the sack and who else would have you. go(club) starts the next season there.
    function verdict(go) {
      const c = career(), s = c.season, o = c.owner, l = o && o.last;
      if (!l || o.off || l.no !== C.no(s)) return null;
      const said = `The owner wanted ${WANTS[l.place]}. You finished ${l.at === 1 ? 'as champions' : nth(l.at)}.`;
      if (!o.sacked) return make('section.tc-card', null, make('h3.tc-h3', null, 'The owner’s verdict'), make('p.tc-p', null, `${said} ${o.trust > l.was ? 'That went down well.' : o.trust ? 'That went down badly.' : 'One more like that and you’re out.'}`), make('p.df-owner', null, trust(o.trust)));
      const last = c.log[c.log.length - 1];
      return make('section.tc-card', null, make('p.tc-eyebrow', null, `After ${plural(o.terms, 'season')}`), make('h2.tc-h2', null, 'You’ve been sacked'), make('p.tc-p', null, `${said} His patience has run out. Three clubs would have you, with their players and their ground. Your record comes with you.`),
        make('ul.df-jobs', null, C.jobs(c).map((t) => { const top = s.squads[t].map((id) => L.fresh(s, id)).sort((a, b) => b.worth - a.worth)[0]; return make('li', null, make('span', null, make('b', null, s.names[t]), make('small', null, `Finished ${nth(last.at[t])}. Best player: ${top ? top.name : 'nobody'}.`)), btn(`Take charge of ${s.names[t]}`, () => go(t), '.tc-btn-primary')); })),
        make('div.df-row', null, btn(`Stay at ${s.names[0]}, with no owner`, () => go(null))));
    }

    // ---------- the club's records ----------
    function recordCard() {
      const c = career(), s = c.season, r = C.records(c), b = c.best, last = c.log.slice(-12).reverse();
      const award = (title, name, note) => make('div', null, make('dt', null, title), make('dd', null, name, make('small', null, note)));
      const board = (title, col, l, k) => make('section', null, make('h3.tc-h3', null, title), make('table.tc-table.df-board', null, heads([['Player'], [col], ['M', 'Matches']]),
        make('tbody', null, l.map((x) => make(`tr${s.squads[0].includes(x.id) ? '.is-you' : ''}`, null, make('td', null, x.n, make('small', null, plural(x.s, 'season'))), num(x[k], x.m))))));
      const margin = () => { const [x, y] = b.inn; return b.first === 0 ? (x.runs === y.runs ? 'tied, but you went through' : `by ${plural(x.runs - y.runs, 'run')}`) : x.runs === y.runs ? 'tied, but you went through' : `by ${plural(10 - y.wickets, 'wicket')}`; };
      const rolls = s.names.map((name, t) => [name, r.champions[t]]).filter((x) => x[1]).sort((x, y) => y[1] - x[1]).map(([name, n]) => `${name} ${n}`).join(', ');
      return make('section.tc-card', null, make('h3.tc-h3', null, c.log.some((x) => x.club) ? 'Your record as a manager' : `${s.names[0]}: the record so far`), make('dl.df-awards', null,
        award('Titles', String(r.titles), `in ${plural(r.seasons, 'season')}`),
        r.served && award('Longest-serving player', r.served.n, `${plural(r.served.s, 'season')}, ${plural(r.served.m, 'match')}`),
        b && award('Best win', `v ${b.them || s.names[b.h === 0 ? b.a : b.h]}`, `${margin()}, ${b.k ? TITLES[b.k].toLowerCase() : `round ${b.round + 1}`}, season ${b.no}`)),
      make('div.df-three.df-years', null, make('section', null, make('h3.tc-h3', null, c.log.length > last.length ? `Last ${last.length} seasons` : 'Season by season'), make('table.tc-table.df-board', null, heads([['Season'], ['Won–lost'], ['Finish']]),
        make('tbody', null, last.map((x) => make(`tr${x.at[x.me || 0] === 1 ? '.is-you' : ''}`, null, make('td', null, `Season ${x.no}${x.club ? `, ${x.club}` : ''}`, make('small', null, `Champions: ${s.names[x.at.indexOf(1)]}`)), num(`${x.won}–${x.lost}${x.tied ? `–${x.tied}` : ''}`, x.at[x.me || 0] === 1 ? 'Champions' : nth(x.at[x.me || 0]))))))),
      board('Most runs for the club', 'Runs', r.runs, 'r'), board('Most wickets for the club', 'Wkts', r.wickets, 'w')),
      make('p.tc-note', null, `Champions so far: ${rolls}. Highlighted players are in your squad now. Won–lost is the league; a finish of 1st to 4th counts the play-offs. The best win is the one your men were worth most in.`));
    }

    return {keepPage, auctionPage, tradeCard, recordCard, ownerLine, verdict};
  };
})(window);
