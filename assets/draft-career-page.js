// Career mode's screens for The Draft: who stays, the auction, the last signings, trades and the club's records.
// assets/draft-career.js keeps the career; assets/draft-season-page.js lends its helpers (`kit`) and shows the seasons themselves.
(function (root) {
  'use strict';
  root.DraftCareerPage = function (kit) {
    const {$, make, step, say, chip, mark, tag, squadList, poolTable, L, C, E, rng, btn, draw, setup, now, mood, plural, nth, signed, num, heads, save, hub, later, TITLES, CALLED, career, view} = kit;
    const {PURSE, MIN, KEEP, DEALS} = root.DraftCareer, {SQUAD, BLOOD} = root.DraftSeason, cash = C.money;
    const facts = (q) => [q.role, q.style, q.keep && 'keeps wicket'].filter(Boolean).join(' · ');
    const who = (q, ...more) => make('td.df-who', null, make('b', null, q.name), tag(q), make('small', null, [q.role, years(q), mood(q.id), ...more].filter(Boolean).join(' · ')));
    const rows = (l) => l.map((id) => now(id)).sort((a, b) => b.worth - a.worth);
    const invented = 'Form is invented: the data doesn’t say who will do better next year. It drifts from season to season, by about a run a match, and is already in the ratings.';
    // His age, where a birth date is known, and what the last off-season did to him.
    const years = (q) => { const s = career().season, a = C.ageOf(s, q.id), x = L.trend(s, q.id); return [a && s.blood && `age ${a}`, x > 0.4 ? 'improving' : x < -0.4 ? 'fading' : ''].filter(Boolean).join(', '); };
    const listed = (l) => (l.length > 1 ? `${l.slice(0, -1).join(', ')} and ${l[l.length - 1]}` : l[0]);
    const news = (s) => (s.news.length ? make('ul.df-news', null, s.news.map((t) => make('li', null, t))) : null);

    const leave = () => btn('Leave for now', setup, '.tc-btn-ghost', {title: 'Your career is saved in this browser'});

    // ---------- who stays ----------
    function keepPage() {
      const c = career(), s = c.season, v = view(), was = s.was || {};
      step('draft', true, '2. Auction');
      v.keep = (v.keep || C.chooseKeep(s, 0)).filter((id) => s.squads[0].includes(id));
      const ids = v.keep, stay = s.squads[0].filter((id) => !L.retired(s, id)), left = PURSE - C.fees(s, ids), fault = C.keepFault(s, 0, ids);
      const go = () => { if (!C.keep(c, ids, rng)) return; v.keep = null; v.find = v.role = ''; save(); say('The auction is open.'); hub(); };
      const row = (q) => {
        const on = ids.includes(q.id), stuck = !on && C.keepFault(s, 0, ids.concat([q.id])), x = was[q.id];
        const box = make('input', {type: 'checkbox', checked: on, disabled: !!stuck, title: stuck || null, 'data-key': `keep-${q.id}`, 'aria-label': `Keep ${q.name}`, onchange: () => { v.keep = on ? ids.filter((id) => id !== q.id) : ids.concat([q.id]); keepPage(); }});
        return make(`tr${on ? '.is-you' : ''}`, null, make('td', null, box), who(q, x && x[0] ? [x[1] && plural(x[1], 'run'), x[2] && plural(x[2], 'wicket')].filter(Boolean).join(', ') : ''),
          make('td.tc-num.df-hide', null, chip(q.rBat)), make('td.tc-num.df-hide', null, chip(q.rBowl)), num(signed(q.worth, 1), cash(C.fee(s, q.id))));
      };
      const blood = s.blood && newBlood();
      draw(blood, make('section.tc-card', null, make('p.tc-eyebrow', null, `Before season ${C.no(s)}`), make('h2.tc-h2', null, 'Who stays?'),
        make('p.tc-p', null, `Keep up to ${KEEP}, for a fee out of your ${cash(PURSE)}. Everyone else goes back to the pool, and you fill up to ${SQUAD} at the auction. A fee is 15% more than a player usually fetches.`), news(s),
        make('div.df-row', null, btn('Go to the auction', go, '.tc-btn-primary', {disabled: !!fault}), btn('Choose for me', () => { v.keep = null; keepPage(); }), btn('Keep nobody', () => { v.keep = []; keepPage(); }), leave()),
        make('p.tc-p', {role: 'status'}, make('b', null, `Keeping ${ids.length}. `), fault || `${cash(left)} left for ${plural(SQUAD - ids.length, 'place')}.`),
        make('div.df-scroll', null, make('table.tc-table.df-keep', null, make('caption.tc-vh', null, 'Your squad and what each player costs to keep'),
          heads([['Keep'], ['Player and last season'], ['Bat', '', 1], ['Bowl', '', 1], ['Value', 'Runs a match he adds to an average side'], ['Fee']]), make('tbody', null, rows(stay).map(row)))),
        make('label', null, make('input', {type: 'checkbox', 'data-key': 'knocks', checked: s.knocks, onchange: (e) => { L.setKnocks(s, e.target.checked); v.keep = null; save(); keepPage(); }}), 'Tiredness, knocks and form'),
        make('label', null, make('input', {type: 'checkbox', 'data-key': 'blood', checked: !!s.blood, onchange: (e) => { L.setBlood(s, e.target.checked); v.keep = null; save(); keepPage(); }}), 'New Blood: ageing, retirements and youngsters'),
        make('p.tc-note', null, invented, s.blood ? '' : ' With New Blood on, players age, some retire and made-up youngsters arrive.')),
      recordCard(), kit.clubhouse());
    }

    // ---------- New Blood: who has retired, and this year's youngsters to scout ----------
    function newBlood() {
      const c = career(), s = c.season, v = view(), gone = s.squads.map((l) => l.filter((id) => L.retired(s, id))), left = L.tripsLeft(s), trips = s.trips || {};
      const l = L.arrivals(s, s.time).map((q) => now(q.id)).sort((a, b) => C.price(s, b.id) - C.price(s, a.id) || b.worth - a.worth), some = v.allYoung ? l : l.filter((q, i) => i < 10 || trips[q.id]);
      const bye = gone[0].map((id) => { const a = C.ageOf(s, id), k = c.club[id]; return `${L.get(id).name} retires${a ? ` at ${a}` : ''}${k ? `, after ${plural(k.s, 'season')} with you` : ''}.`; });
      const best = gone.slice(1).flatMap((x, i) => x.map((id) => ({id, t: i + 1}))).sort((a, b) => C.worth(s, b.id) - C.worth(s, a.id)), more = best.length - 4;
      if (best.length) bye.push(`${bye.length ? 'Also retired' : 'Retired'}: ${listed([...best.slice(0, more === 1 ? 5 : 4).map((x) => `${L.get(x.id).name} (${s.names[x.t]})`), ...(more > 1 ? [`${more} more from other clubs`] : [])])}.`);
      const look = (q) => {
        const n = trips[q.id] || 0;
        return n >= BLOOD.looks ? make('span.tc-note', null, 'Seen twice') : btn(n ? 'Again' : 'Scout', () => { if (!L.scout(s, q.id)) return; save(); say(`You have been to see ${q.name}.`); keepPage(); }, '.df-pick', {disabled: !left, 'data-key': `scout-${q.id}`, 'aria-label': `Scout ${q.name}${n ? ' again' : ''}`, title: left ? null : 'No trips left'});
      };
      const level = (q) => [q.role !== 'Bowler' && make('span', null, 'Bat ', mark(q, 0)), q.bowlf && make('span', null, 'Bowl ', mark(q, 1))].filter(Boolean);
      return make('section.tc-card', {id: 'df-youth'}, make('p.tc-eyebrow', null, `Before season ${C.no(s)}`), make('h2.tc-h2', null, 'New blood'),
        make('p.tc-p', null, `Everyone is a year older, and ${l.length} youngsters have arrived. They are made up. Nobody knows how good they are yet, only a range. A scouting trip narrows it, and a youngster can have ${BLOOD.looks}. The other clubs are guessing too: analysts guess best, fans worst.`),
        bye.length ? make('ul.df-news', {'aria-label': 'Retired'}, bye.map((x) => make('li', null, x))) : null,
        make('p.tc-p', {role: 'status'}, make('b', null, left ? `${plural(left, 'scouting trip')} left. ` : 'No scouting trips left. '), 'Anyone you scout starts the auction marked.'),
        make('div.df-scroll', null, make('table.tc-table.df-keep.df-youth.df-fit', null, make('caption.tc-vh', null, 'This year’s youngsters'), heads([['Player'], ['Level', 'He is somewhere in this range'], ['Value', 'Runs a match he adds to an average side, if he is in the middle of the range', 1], ['Price', 'What the clubs are likely to pay, without scouting'], ['Trips']]),
          make('tbody', null, some.map((q) => make(`tr${trips[q.id] ? '.is-you' : ''}`, null, make('td.df-who', null, make('b', null, q.name), make('small', null, [`${L.age(s, q.id)}`, q.role, q.style].filter(Boolean).join(' · '))),
            make('td.tc-num.df-level', null, level(q)), make('td.tc-num.df-hide', null, signed(q.worth, 1)), num(cash(C.price(s, q.id))), make('td.tc-num', null, look(q))))))),
        l.length > 10 && make('div.df-row', null, btn(v.allYoung ? 'Show the dearest ten' : `Show all ${l.length}`, () => { v.allYoung = !v.allYoung; keepPage(); }, '', {'data-key': 'all-young'})),
        make('p.tc-note', null, 'Who retires and how anybody ages is a rule of the game, not news and not a forecast. ', make('a', {href: 'https://github.com/CREATECHAOSS/cricket-adjusted#living-talent-moving-ratings-dont-predict-better'}, 'We tried to measure ageing from real matches'), ' and could not. Birth dates are known only for some who have played Tests; everybody else is counted as 23 in his first year in the data.'));
    }
    // How this season's youngsters did, for the season's last page.
    function classCard() {
      const s = career().season, all = L.newcomers(s).filter((r) => r.team >= 0), top = all[0];
      if (!top) return null;
      const l = all.filter((r, i) => i < 5 || r.team === 0), mine = all.filter((r) => r.team === 0)[0], line = (r) => `${r.name}, ${L.story(s, r)}, ${r.x.m ? `made ${L.haul(r.x)}`.replace(/made (\d+ wicket)/, 'took $1').replace(/ and (\d+ wicket)/, ' and took $1') : 'didn’t play'}`;
      return make('section.tc-card', {id: 'df-class'}, make('h3.tc-h3', null, 'The youngsters’ first season'), make('p.tc-p', null, `${top.x.v > 0 ? `The find of the season: ${line(top)}.` : 'Nobody made a name for himself.'}${mine && mine !== top ? ` Your best: ${line(mine)}.` : ''}`),
        make('div.df-scroll', null, make('table.tc-table.df-board.df-fit', null, heads([['Player'], ['Price'], ['Runs'], ['Wkts'], ['Value', 'Runs more than an average player facing and bowling the same balls']]),
          make('tbody', null, l.map((r) => make(`tr${r.team === 0 ? '.is-you' : ''}`, null, make('td', null, r.name, make('small', null, `${s.names[r.team]}${(s.trips || {})[r.id] ? ' · you scouted him' : ''}`)), num(cash(r.price), r.x.r, r.x.w, signed(r.x.v, 0))))))));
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
      const el = make('section.df-gavel', {'aria-label': 'The auction room'}, make('p.df-up', null, o.marks.includes(q.id) ? 'Up now · You marked him' : 'Up now'), make('h2', null, q.name, tag(q)), make('p.df-facts', null, make('span', null, facts(q)), years(q) && make('span', null, years(q)), make('span', null, 'Bat ', mark(q, 0)),
        make('span', null, 'Bowl ', mark(q, 1)), make('span', null, `Value ${signed(q.worth, 1)}`), !q.isNew && mood(q.id) && make('span', null, mood(q.id))), price, by, word, make('ol.df-paddles', {'aria-label': 'The clubs'}, paddles), tools);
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
      return goal && make('p.df-owner', {id: 'df-owner'}, make('span', null, 'The owner wants ', make('b', null, WANTS[goal.place]), '.'), trust(c.owner.trust));
    }
    // After the season: his verdict, or the sack and who else would have you. go(club) starts the next season there.
    function verdict(go) {
      const c = career(), s = c.season, o = c.owner, l = o && o.last;
      if (!l || o.off || l.no !== C.no(s)) return null;
      const said = `The owner wanted ${WANTS[l.place]}. You finished ${l.at === 1 ? 'as champions' : nth(l.at)}.`;
      if (!o.sacked) return make('section.tc-card', {id: 'df-owner'}, make('h3.tc-h3', null, 'The owner’s verdict'), make('p.tc-p', null, `${said} ${C.pleased(o) ? 'That went down well.' : o.trust ? 'That went down badly.' : 'One more like that and you’re out.'}`), make('p.df-owner', null, trust(o.trust)));
      const last = c.log[c.log.length - 1];
      return make('section.tc-card', {id: 'df-owner'}, make('p.tc-eyebrow', null, `After ${plural(o.terms, 'season')}`), make('h2.tc-h2', null, 'You’ve been sacked'), make('p.tc-p', null, `${said} His patience has run out. Three clubs would have you, with their players and their ground. Your record comes with you.`),
        make('ul.df-jobs', null, C.jobs(c).map((t) => { const top = s.squads[t].map((id) => L.fresh(s, id)).sort((a, b) => b.worth - a.worth)[0]; return make('li', null, make('span', null, make('b', null, s.names[t]), make('small', null, `Finished ${nth(last.at[t])}. Best player: ${top ? top.name : 'nobody'}.`)), btn(`Take charge of ${s.names[t]}`, () => go(t), '.tc-btn-primary')); })),
        make('div.df-row', null, btn(`Stay at ${s.names[0]}, with no owner`, () => go(null))));
    }

    // ---------- the club's records ----------
    function recordCard() {
      const c = career(), s = c.season, r = C.records(c), b = c.best, last = c.log.slice(-12).reverse();
      const top = c.tops || {}, kept = top.since > 1 ? `; kept since season ${top.since}` : '';
      const award = (title, name, note) => make('div', null, make('dt', null, title), make('dd', null, name, make('small', null, note)));
      const board = (title, col, l, k) => make('section', null, make('h3.tc-h3', null, title), make('table.tc-table.df-board', null, heads([['Player'], [col], ['M', 'Matches']]),
        make('tbody', null, l.map((x) => make(`tr${s.squads[0].includes(x.id) ? '.is-you' : ''}`, null, make('td', null, x.n, make('small', null, plural(x.s, 'season'))), num(x[k], x.m))))));
      const did = (x) => [x.r && plural(x.r, 'run'), x.w && plural(x.w, 'wicket')].filter(Boolean).join(', ') || plural(x.m, 'match');
      const memory = [r.eleven && make('section', {id: 'df-ever'}, make('h3.tc-h3', null, 'Your best eleven ever'), make('ol.df-sheet.df-eleven', null, r.eleven.map((x, i) => make('li', null, make('small', null, String(i + 1)), make('span', null, x.n, make('small', null, `${plural(x.s, 'season')} · ${did(x)}`)), make('small'), make('small', null, signed(x.v, 0)))))),
        r.finds.length > 0 && make('section', null, make('h3.tc-h3', null, 'Your greatest finds'), make('table.tc-table.df-board.df-fit', null, heads([['Player'], ['Cost'], ['Value', 'Runs above average for you, all seasons']]),
          make('tbody', null, r.finds.map((x) => make(`tr${s.squads[0].includes(x.id) ? '.is-you' : ''}`, null, make('td', null, x.n, make('small', null, `${x.t ? 'Scouted' : 'Signed'} before season ${x.y} · ${did(x)}`)), num(cash(x.p), signed(x.v, 0))))))),
        r.gone.length > 0 && make('section', {id: 'df-retired'}, make('h3.tc-h3', null, 'Retired'), make('table.tc-table.df-board.df-fit', null, heads([['Player'], ['Seasons', 'Seasons with you'], ['Value', 'Runs above average for you, all seasons']]),
          make('tbody', null, r.gone.map((x) => make('tr', null, make('td', null, x.n, make('small', null, `${x.age ? `At ${x.age} · ` : ''}${did(x)}`)), num(x.s, signed(x.v, 0)))))))].filter(Boolean);
      const margin = () => { const [x, y] = b.inn; return b.first === 0 ? (x.runs === y.runs ? 'tied, but you went through' : `by ${plural(x.runs - y.runs, 'run')}`) : x.runs === y.runs ? 'tied, but you went through' : `by ${plural(10 - y.wickets, 'wicket')}`; };
      const rolls = s.names.map((name, t) => [name, r.champions[t]]).filter((x) => x[1]).sort((x, y) => y[1] - x[1]).map(([name, n]) => `${name} ${n}`).join(', ');
      return make('section.tc-card', {id: 'df-records'}, make('h3.tc-h3', null, c.log.some((x) => x.club) ? 'Your record as a manager' : `${s.names[0]}: the record so far`), make('dl.df-awards', null,
        award('Titles', String(r.titles), `in ${plural(r.seasons, 'season')}`),
        r.served && award('Longest-serving player', r.served.n, `${plural(r.served.s, 'season')}, ${plural(r.served.m, 'match')}`),
        b && award('Best win', `v ${b.them || s.names[b.h === 0 ? b.a : b.h]}`, `${margin()}, ${b.k ? TITLES[b.k].toLowerCase() : `round ${b.round + 1}`}, season ${b.no}`),
        top.hs && award('Highest score', `${top.hs.n}, ${top.hs.x[0]}${top.hs.x[1] ? '*' : ''}`, `off ${top.hs.x[2]} v ${top.hs.them}, season ${top.hs.no}${kept}`), top.bf && award('Best bowling', `${top.bf.n}, ${top.bf.x.join('/')}`, `v ${top.bf.them}, season ${top.bf.no}${kept}`)),
      make('div.df-three.df-years', null, make('section', {id: 'df-seasons'}, make('h3.tc-h3', null, c.log.length > last.length ? `Last ${last.length} seasons` : 'Season by season'), make('table.tc-table.df-board', null, heads([['Season'], ['Won–lost'], ['Finish']]),
        make('tbody', null, last.map((x) => make(`tr${x.at[x.me || 0] === 1 ? '.is-you' : ''}`, null, make('td', null, `Season ${x.no}${x.club ? `, ${x.club}` : ''}`, make('small', null, `Champions: ${s.names[x.at.indexOf(1)]}`)), num(`${x.won}–${x.lost}${x.tied ? `–${x.tied}` : ''}`, x.at[x.me || 0] === 1 ? 'Champions' : nth(x.at[x.me || 0]))))))),
      board('Most runs for the club', 'Runs', r.runs, 'r'), board('Most wickets for the club', 'Wkts', r.wickets, 'w')),
      memory.length ? make('div.df-three.df-years', null, memory) : null,
      make('p.tc-note', null, `Champions so far: ${rolls}. Highlighted players are in your squad now. Won–lost is the league; a finish of 1st to 4th counts the play-offs. The best win is the one your men were worth most in.${memory.length ? ' The best eleven, the finds and the retired go by runs above average for the club, with five bowlers and a keeper in the eleven.' : ''}`));
    }

    return {classCard, keepPage, auctionPage, tradeCard, recordCard, ownerLine, verdict};
  };
})(window);
