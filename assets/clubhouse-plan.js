// What stands in the Draft's clubhouse, worked out from a career and never saved: the cups, the shirts on the pegs, the records, the retired,
// the owner's letter, the scouting board and the view. No page code and no drawing: assets/clubhouse-page.js lists it, assets/clubhouse.mjs
// builds it in 3D, and scripts/test_clubhouse.js tests it.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.ClubhousePlan = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const CUPS = 24, NAMES = 10, PEGS = 11;                             // the most that fit in the cabinet, on the board and on the pegs
  const plural = (n, word) => `${n} ${word}${n === 1 ? '' : word === 'match' ? 'es' : 's'}`;
  const nth = (n) => `${n}${[, 'st', 'nd', 'rd'][n % 100 > 10 && n % 100 < 14 ? 0 : n % 10] || 'th'}`;
  const listed = (l) => (l.length > 1 ? `${l.slice(0, -1).join(', ')} and ${l[l.length - 1]}` : l[0] || '');
  // "DA Warner" is Warner on his shirt, "AB de Villiers" de Villiers.
  const surname = (name) => { const w = name.trim().split(/\s+/); return w.length > 1 ? w.slice(1).join(' ') : name; };
  const did = (x) => [x.r && plural(x.r, 'run'), x.w && plural(x.w, 'wicket')].filter(Boolean).join(', ') || plural(x.m, 'match');
  const WANTS = {4: 'a place in the play-offs', 6: 'a finish in the top six', 7: 'anything but last place'};
  const mood = (x) => (x >= 75 ? 'delighted' : x >= 45 ? 'content' : x >= 25 ? 'uneasy' : 'losing patience');

  // The time of year outside the window: before the season it is winter, the play-offs are under lights.
  const time = (s) => (s.stage === 'done' ? 'autumn' : s.stage === 'finals' ? 'night' : s.stage === 'league' && s.round < 7 ? 'spring' : s.stage === 'league' || s.stage === 'window' ? 'summer' : 'winter');
  const VIEW = {winter: 'Winter. The covers are on and the trees are bare.', spring: 'Spring. The season is young.', summer: 'High summer. The season is past half-way.', night: 'The play-offs, under lights.', autumn: 'The season is over, and the sun is low.'};

  // C and L: the career's and the season's rules. c: the career. Each of `things` is {id, title, say, more: [lines], go: where on the page, bare}.
  function plan(C, L, c) {
    const s = c.season, no = C.no(s), r = C.records(c), won = C.titles(c), last = c.log[c.log.length - 1] || null, at = (x) => x.at[x.me || 0], club = s.names[0];
    const holds = !!last && at(last) === 1 && last.no >= no - 1, xi = (r.eleven || []).map((x, i) => ({id: x.id, no: i + 1, name: x.n, back: surname(x.n), seasons: x.s, did: did(x), here: s.squads[0].includes(x.id)}));
    const top = c.tops || {}, best = c.best && {them: c.best.them || s.names[c.best.h === 0 ? c.best.a : c.best.h], no: c.best.no, runs: c.best.inn[c.best.first === 0 ? 0 : 1], reply: c.best.inn[c.best.first === 0 ? 1 : 0]};
    const records = {hs: top.hs ? {name: top.hs.n, score: `${top.hs.x[0]}${top.hs.x[1] ? '*' : ''}`, balls: top.hs.x[2], them: top.hs.them, no: top.hs.no} : null, bf: top.bf ? {name: top.bf.n, figures: top.bf.x.join('/'), them: top.bf.them, no: top.bf.no} : null,
      win: best && {them: best.them, no: best.no, score: `${best.runs.runs}/${best.runs.wickets}`, reply: `${best.reply.runs}/${best.reply.wickets}`}, runs: r.runs[0] ? {name: r.runs[0].n, n: r.runs[0].r} : null, wickets: r.wickets[0] ? {name: r.wickets[0].n, n: r.wickets[0].w} : null};
    const retired = r.gone.filter((x) => x.m).slice(0, NAMES).map((x) => ({name: x.n, seasons: x.s, age: x.age, did: did(x)}));

    // the owner's letter: what he wants now, or what he made of the season
    const mine = {...c, owner: c.owner && {...c.owner}}, goal = C.target(mine), o = mine.owner,      // a copy: asking him also writes down what he said
      judged = o && o.last && o.last.no === no && s.stage === 'done' ? o.last : null;
    let owner = null;
    if (o && !o.off && o.trust != null) {
      const text = o.sacked ? 'My patience has run out. Please clear your desk.' : judged ? `I asked for ${WANTS[judged.place]}. You finished ${judged.at === 1 ? 'as champions' : nth(judged.at)}. ${C.pleased(o) ? 'That will do nicely.' : 'That isn’t what we agreed.'}` : goal ? `This season I want ${WANTS[goal.place]}.` : 'Build me a side. I will tell you what I expect of it when the squad is full.';
      owner = {trust: o.trust, mood: o.sacked ? 'finished with you' : mood(o.trust), sacked: !!o.sacked, text};
    }

    // the scouting board: before an auction those you have been to see, in the season this year's youngsters of yours
    const early = s.stage === 'keep' || s.stage === 'auction', trips = s.trips || {}, young = [];
    if (s.blood && early) for (const id of Object.keys(trips).filter((x) => L.get(x))) young.push({id, name: L.get(id).name, note: `${L.get(id).role}, ${L.age(s, id)}`, under: trips[id] > 1 ? 'Seen twice' : 'Seen once'});
    else if (s.blood) for (const x of L.newcomers(s).filter((x) => x.team === 0)) young.push({id: x.id, name: x.name, note: `${L.get(x.id).role}, ${L.age(s, x.id)}`, under: x.x.m ? did(x.x) : 'Yet to play', cost: C.money(x.price)});
    young.splice(6);

    const things = [], add = (id, title, say, go, more, bare) => things.push({id, title, say, go, more: more || [], bare: !!bare});
    const bare = !c.log.length, caps = Math.min(c.log.length, PEGS);
    add('cabinet', 'The trophy cabinet', won.length ? `${plural(won.length, 'title')} in ${plural(c.log.length, 'season')}.${won.length > CUPS ? ` The last ${CUPS} cups are on show.` : ''}` : bare ? 'A pale patch on the wall, where a cabinet once stood. Finish a season and a new one goes in.' : 'Empty so far. Every title you win puts a cup in here.', ['df-seasons', 'df-records'],
      won.map((x) => `Season ${x.no}${x.club ? ` with ${x.club}` : ''}${x.star ? `. Best player: ${x.star}` : ''}`), !won.length);
    if (holds) add('cup', 'The cup', `${club} are the champions, so the cup itself is here until somebody else wins it.${last.star ? ` ${last.star} was your best player.` : ''}`, ['df-seasons', 'df-records']);
    add('eleven', 'Your best eleven ever', xi.length ? `Shirts for the best side you could pick from everybody who has played for ${club}.` : c.log.length ? `The pegs are waiting. Your best eleven ever hangs here once you have finished three seasons${c.club && !Object.keys(c.club).length ? ' at this club' : ''}.` : 'One bench, and no pegs yet.', ['df-ever', 'df-squad'], xi.map((x) => `${x.no}. ${x.name}: ${plural(x.seasons, 'season')}, ${x.did}${x.here ? '' : '. No longer in your squad'}`).concat(caps ? [`${plural(caps, 'cap')} on the shelf above, one for ${c.log.length > PEGS ? `each of the last ${PEGS} seasons` : 'every season you have finished'}`] : []), !xi.length);
    const lines = [records.hs && `Highest score: ${records.hs.name}, ${records.hs.score} off ${records.hs.balls} v ${records.hs.them}, season ${records.hs.no}`, records.bf && `Best bowling: ${records.bf.name}, ${records.bf.figures} v ${records.bf.them}, season ${records.bf.no}`, records.win && `Best win: ${records.win.score} to ${records.win.reply} v ${records.win.them}, season ${records.win.no}`,
      records.runs && `Most runs: ${records.runs.name}, ${records.runs.n}`, records.wickets && `Most wickets: ${records.wickets.name}, ${records.wickets.n}`].filter(Boolean);
    add('records', 'The record wall', lines.length ? 'The bat and ball that set your records.' : 'Bare hooks. The bat from your highest score and the ball from your best bowling will hang here.', ['df-records', 'df-stats'], lines, !lines.length);
    add('retired', 'The honours board', retired.length ? `${plural(retired.length, 'player')} who retired after playing for ${club}.` : `Nobody has retired from ${club} yet. When a player does, his name goes up in gold.`, ['df-retired', 'df-records'], retired.map((x) => `${x.name}: ${plural(x.seasons, 'season')}, ${x.did}${x.age ? `, retired at ${x.age}` : ''}`), !retired.length);
    add('desk', 'The owner’s letter', owner ? `“${owner.text}”` : 'No letter. You run this club without an owner.', ['df-owner'], owner ? [`Trust in you: ${owner.trust} out of 100, ${owner.mood}`] : [], !owner);
    add('scouts', 'The scouting board', young.length ? (early ? 'The youngsters you have been to see.' : 'The youngsters you signed this season.') : !s.blood ? 'Empty: New Blood is switched off, so no youngsters arrive.' : no < 2 ? 'Empty. From your second season, youngsters arrive and you can send scouts.' : early ? 'Empty. You haven’t scouted anybody this year.' : 'Empty. You signed no youngsters this season.', ['df-youth', 'df-class', 'df-squad'], young.map((x) => `${x.name}: ${x.note}. ${x.under}${x.cost ? `, cost ${x.cost}` : ''}`), !young.length);
    const t = time(s), row = s.round ? L.standings(s).findIndex((x) => x.team === 0) + 1 : 0;
    add('window', 'The window', `${VIEW[t]}${s.stage === 'league' || s.stage === 'window' ? (row ? ` You are ${nth(row)} after ${plural(s.round, 'round')}.` : ' Nobody has played yet.') : ''}`, ['df-table', 'df-results']);
    return {club, no, bare, time: t, party: holds && s.stage === 'done', holds, cups: won.slice(-CUPS), titles: won, caps, star: last && last.star || '', eleven: xi, records, retired, owner, young, early, things};
  }
  return {plan, surname, time, CUPS};
});
