/* The Fortress: the words and lists (scripts/test_fortress.js runs them), then the page. Draws data/fortress/ (scripts/fortress.py). */
(function (root) {
  'use strict';
  const FORMATS = [['TEST', 'Tests', 'Test'], ['ODI', 'ODIs', 'ODI'], ['T20I', 'T20Is', 'T20I'], ['LEAGUES', 'T20 leagues', 'league match']];
  const PLACES = [['all', 'Anywhere'], ['home', 'At home'], ['away', 'Away'], ['@', 'At one ground']];
  const LEAGUE = {IPL: 'IPL', BBL: 'Big Bash', PSL: 'PSL', CPL: 'CPL', NTB: 'T20 Blast', SAT: 'SA20', ILT: 'ILT20', MLC: 'Major League Cricket', BPL: 'BPL', LPL: 'LPL'};
  const SHORT = {'United Arab Emirates': 'UAE', 'United States of America': 'USA'};
  const MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  const when = (d) => { const [y, m, x] = d.split('-').map(Number); return `${x} ${MONTHS[m - 1]} ${y}`; };
  const plural = (n, w, more) => `${n.toLocaleString('en-GB')} ${n === 1 ? w : more || (/ch$/.test(w) ? w + 'es' : w + 's')}`;
  const side = (t, league) => { const [c, n] = t.includes('|') ? t.split('|') : ['', t]; return `${SHORT[n] || n}${c && league !== false ? ` (${LEAGUE[c]})` : ''}`; };
  const ground = (g) => (!g[1] || g[0].includes(g[1]) ? g[0] : `${g[0]}, ${g[1]}`);
  const two = (x) => { const k = 10 ** Math.max(0, Math.floor(Math.log10(x)) - 1); return Math.round(x / k) * k; };
  /* A chance in words: in 100 when it's one anybody would take, otherwise one in so many. */
  const chance = (p) => (p === null || p === undefined ? '–' : p >= .1 ? `${Math.round(100 * p)} in 100` : `1 in ${two(1 / p).toLocaleString('en-GB')}`);

  const runs = (F) => F.runs.map(([s, at, unbeaten, n, w, d, t, nr, a, b, end, p, alive]) => ({side: F.teams[s], place: typeof at === 'string' ? at : '@', ground: typeof at === 'string' ? null : F.grounds[at], unbeaten, n, w, d, t, nr, a, b, p, alive,
    end: end && {by: F.teams[end[0]], day: end[1], ground: end[2] < 0 ? null : F.grounds[end[2]], how: end[3], margin: end[4]}}));
  /* How a run ended. A run of wins can stop at a draw or a tie. */
  function ended(r) {
    if (!r.end) return r.alive ? 'Still going' : 'Never ended: they haven’t played for two years or more';
    const by = side(r.end.by, false), what = r.end.how === 'D' ? `Draw with ${by}` : r.end.how === 'T' ? `Tie with ${by}` : `Lost to ${by}${r.end.margin && r.end.margin !== 'awarded' ? ` by ${r.end.margin}` : ''}`;
    return `${what}, ${when(r.end.day)}`;
  }
  const size = (r) => (r.unbeaten && (r.d || r.t) ? `${r.n} (won ${r.w})` : String(r.n));
  function pick(R, {place, unbeaten, order, team}) {
    const L = R.filter((r) => r.place === place && r.unbeaten === unbeaten && (!team || r.side === team) && (order !== 'odds' || r.p !== null));
    return L.sort(order === 'odds' ? (a, b) => a.p - b.p || b.n - a.n : (a, b) => b.n - a.n || (a.a < b.a ? -1 : 1));
  }
  /* Runs alive now. At one ground only if they've played there in the last six years: a run at a ground nobody uses isn't going anywhere. */
  function alive(R, last, unbeaten) {
    const since = `${+last.slice(0, 4) - 6}${last.slice(4)}`;
    return R.filter((r) => r.alive && r.unbeaten === unbeaten && (r.place !== '@' || r.b > since)).sort((a, b) => b.n - a.n || (a.a < b.a ? -1 : 1));
  }
  const place = (r) => (r.place === '@' ? `at ${ground(r.ground)}` : r.place === 'all' ? 'anywhere' : r.place === 'home' ? 'at home' : 'away');
  /* Each ground a side has played at, best record first; a ground counts once it has had enough matches. */
  function record(F, team, least) {
    const i = F.teams.indexOf(team);
    return F.record.filter((r) => r[0] === i && r[2] - r[7] >= least).map(([, g, n, w, l, d, t, no, a, b]) => ({ground: F.grounds[g], n, w, l, d, t, no, a, b})).sort((x, y) => y.w / (y.n - y.no) - x.w / (x.n - x.no) || x.l - y.l || y.n - x.n);
  }
  const hard = (F) => F.hard.map(([g, s, n, won, lost, other, a, b, m, real, odds]) => ({ground: F.grounds[g], side: F.teams[s], n, won, lost, other, a, b, m, real, odds}));
  function why(key, P) {
    if (key === 'TEST') return 'Tests have no odds here. Greatest Sides’ ratings failed their test for Tests, so we can’t fairly say which of these runs were hard.';
    if (key === 'T20I') return 'T20Is have no odds here. Greatest Sides’ ratings failed their test for T20Is, so we can’t fairly say which of these runs were hard.';
    const o = P.odds, many = key === 'ODI' ? 'ODI' : 'league match';
    return `“Chance” is how likely they were, before the first match, to win every one that had a winner. It multiplies the odds Greatest Sides gave them each time, from the strength of both sides and where they met. Odds start in ${o.first}. With thousands of starting points, some long run was bound to happen: we replayed every ${many} by these odds, and in ${Math.round(o.reach)} of 100 replays somebody won ${o.longest} or more in a row.`;
  }
  const holds = (P) => `Do sides on a run win more than their odds? No sign of it. After five wins in a row the odds gave them ${Math.round(P.odds.after[5][1])} in 100, and they won ${Math.round(P.odds.after[5][2])} in 100 (${P.odds.after[5][0].toLocaleString('en-GB')} matches).`;
  const lib = {FORMATS, PLACES, when, plural, side, ground, chance, runs, ended, size, pick, alive, place, record, hard, why, holds};
  if (typeof module === 'object' && module.exports) { module.exports = lib; return; }

  const $ = (id) => document.getElementById('ft-' + id);
  const S = {key: 'TEST', place: '@', unbeaten: true, order: 'long', team: '', more: false, live: false, all: false, grounds: false}, got = {};
  let D, F, R;
  const el = (tag, text, cls) => { const e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; return e; };
  const cell = (main, small) => { const e = document.createDocumentFragment(); e.append(main); if (small) e.append(el('small', small)); return e; };
  const row = (cells) => { const tr = document.createElement('tr'); cells.forEach((c, i) => { const td = el(i ? 'td' : 'th', c instanceof Node ? '' : c, typeof c === 'number' || (/^\d/.test(c) && !/[A-Z][a-z]+ \d{4}$/.test(c)) || c === '–' ? 'is-n' : ''); if (!i) td.scope = 'row'; if (c instanceof Node) td.append(c); tr.append(td); }); return tr; };
  const head = (id, names) => { const tr = document.createElement('tr'); names.forEach(([n, num]) => { const th = el('th', n, num ? 'is-n' : ''); th.scope = 'col'; tr.append(th); }); $(id).replaceChildren(tr); };
  const nil = (n, text) => { const tr = document.createElement('tr'), td = el('td', text); td.colSpan = n; tr.append(td); return tr; };
  const chips = (id, list, now, set) => $(id).replaceChildren(...list.map(([k, n]) => { const b = el('button', n); b.type = 'button'; b.setAttribute('aria-pressed', String(k === now)); b.onclick = () => { set(k); const x = [...$(id).children][list.findIndex((y) => y[0] === k)]; if (x) x.focus(); }; return b; }));

  function streaks() {
    const priced = !!D.formats[S.key].odds, places = S.key === 'LEAGUES' ? PLACES.filter(([k]) => k === 'all' || k === '@') : PLACES;
    if (!places.some(([k]) => k === S.place)) S.place = 'all';
    if (!priced) S.order = 'long';
    chips('places', places, S.place, (k) => { S.place = k; S.more = false; streaks(); });
    chips('kinds', [[true, 'Unbeaten'], [false, 'Won every one']], S.unbeaten, (k) => { S.unbeaten = k; S.more = false; streaks(); living(); });
    chips('orders', [['long', 'Longest'], ['odds', 'Least likely']], S.order, (k) => { S.order = k; S.more = false; streaks(); });
    $('orders').hidden = !priced;
    const L = pick(R, S), n = S.more ? L.length : 10;
    head('run-head', [['Side'], ['Matches', 1], ['When'], ['How it ended'], ...(priced ? [['Chance', 1]] : [])]);
    $('runs').replaceChildren(...(L.length ? L.slice(0, n).map((r) => row([cell(side(r.side), r.ground ? ground(r.ground) : ''), size(r), `${when(r.a)} to ${when(r.b)}`, ended(r), ...(priced ? [chance(r.p)] : [])])) : [nil(4 + priced, 'No run of two or more.')]));
    $('more').hidden = S.more || L.length <= n;
    $('note').textContent = S.team ? `For one side this shows its longest run, any still going, and any long enough for the full list.` : '';
    $('note').hidden = !S.team;
  }
  function living() {
    const L = alive(R, F.last, S.unbeaten), priced = !!D.formats[S.key].odds;
    $('live-say').textContent = `${S.unbeaten ? 'Unbeaten' : 'Winning'} runs still going on ${when(F.last)}, longest first.`;
    head('live-head', [['Side'], ['Matches', 1], ['Since'], ['Last one'], ...(priced ? [['Chance', 1]] : [])]);
    $('live').replaceChildren(...(L.length ? (S.live ? L : L.slice(0, 8)).map((r) => row([cell(side(r.side), place(r)), size(r), when(r.a), when(r.b), ...(priced ? [chance(r.p)] : [])])) : [nil(4 + priced, 'None.')]));
    $('live-more').hidden = S.live || L.length <= 8;
  }
  function places() {
    const P = D.formats[S.key], H = hard(F), odds = !!P.odds;
    head('hard-head', [['Ground'], ['Visitors won', 1], ['Drew or tied', 1], ...(odds ? [['Odds said', 1]] : [])]);
    $('hard').replaceChildren(...(S.all ? H : H.slice(0, 10)).map((h) => row([cell(ground(h.ground), `against ${side(h.side)}, ${h.a} to ${h.b}`), `${h.won} of ${h.n}`, h.other, ...(odds ? [h.m ? `${Math.round(h.odds)} of ${h.m}` : '–'] : [])])));
    $('hard-more').hidden = S.all || H.length <= 10;
    $('hard-say').textContent = `Grounds where visitors have beaten the home side least often, among those with ${P.least} matches or more.${odds ? ' “Odds said” is how many the visitors were expected to win, counting only matches with odds and a winner.' : ''}`;
  }
  function own() {
    const team = S.team || $('own').value, L = record(F, team, 3), X = F.split[F.teams.indexOf(team)], bits = X ? [['all', 'In all'], ['home', 'At home'], ['away', 'Away'], ['neutral', 'On neutral grounds']].filter(([k]) => X[k] && (k === 'all' || S.key !== 'LEAGUES')) : [];
    $('own-say').textContent = bits.map(([k, n]) => `${n}: played ${X[k][0].toLocaleString('en-GB')}, won ${X[k][1].toLocaleString('en-GB')}, lost ${X[k][2].toLocaleString('en-GB')}.`).join(' ');
    $('own-rows').replaceChildren(...(L.length ? (S.grounds ? L : L.slice(0, 10)).map((g) => row([cell(ground(g.ground), g.a === g.b ? String(g.a) : `${g.a} to ${g.b}`), g.n, g.w, g.l, g.n - g.w - g.l])) : [nil(5, 'No ground with three matches yet.')]));
    $('own-more').hidden = S.grounds || L.length <= 10;
  }
  function show(k) {
    S.key = k;
    const draw = () => {
      F = got[k]; R = runs(F); Object.assign(S, {more: false, live: false, all: false, grounds: false});
      const P = D.formats[k], names = F.teams.slice(0, F.shown), byName = (a, b) => (side(a) < side(b) ? -1 : 1);
      if (!names.includes(S.team)) S.team = '';
      chips('formats', FORMATS.map(([a, b]) => [a, b]), k, show);
      const opts = (list) => [...list].sort(byName).map((t) => { const o = el('option', side(t)); o.value = t; return o; });
      const any = el('option', 'Every side'); any.value = '';
      $('team').replaceChildren(any, ...opts(names)); $('team').value = S.team;
      $('own').replaceChildren(...opts(names)); $('own').value = S.team || (names.includes('Australia') ? 'Australia' : names.find((t) => t === 'IPL|Mumbai Indians'));
      $('why').textContent = why(k, P);
      $('holds').hidden = !P.odds; if (P.odds) $('holds').textContent = holds(P);
      $('facts').replaceChildren(...facts(k, P).map((t) => el('li', t)));
      streaks(); living(); places(); own();
    };
    if (got[k]) draw(); else fetch(root.FORTRESS[k]).then((r) => r.json()).then((d) => { got[k] = d; if (S.key === k) draw(); });
  }
  function facts(k, P) {
    const many = FORMATS.find((f) => f[0] === k)[1], out = [`${P.matches.toLocaleString('en-GB')} men’s matches, ${when(P.first)} to ${when(P.last)}. A match counts on the day it ended.`];
    if (k === 'LEAGUES') out.push('Ten leagues. India’s Syed Mushtaq Ali Trophy is left out, and the BPL before 2015, because our files lack too many of their matches. They also lack some matches in the rest, so a run could hide one.', 'Leagues don’t say who is at home, so there are only runs anywhere and at one ground. A franchise that was sold and renamed starts afresh, except in the IPL.', 'The league odds passed their test narrowly, and mostly on the Syed Mushtaq Ali Trophy. Take them as a guide.');
    else out.push('Home is a side’s own country. Away is the opponent’s country. Anywhere else is neutral, such as Pakistan’s years in the Emirates, and is in neither list.', 'World XIs and the Asia and Africa XIs are left out.');
    if (k === 'T20I') out.push(`Only the twelve full members are shown. ${P.missing} official T20Is have no result in our files, nearly all between smaller nations.`);
    if (k === 'TEST') out.push('An abandoned Test counts as drawn, as in the record books.');
    if (P.unknown) out.push(`We don’t know the ground for ${plural(P.unknown, 'match')}, so a run at one ground could be missing one.`);
    if (P.nohost) out.push(`We don’t know the country for ${plural(P.nohost, 'match')}, so a run at home or away could be missing one.`);
    out.push('A tie stays a tie, whatever Super Over followed. A match with no result neither adds to a run nor ends it.', `A second program, written separately, counted all the runs and records of these ${many === 'T20 leagues' ? 'leagues' : many} again and agreed.`);
    return out;
  }
  fetch(root.FORTRESS.page).then((r) => r.json()).then((d) => {
    D = d;
    $('team').onchange = (e) => { S.team = e.target.value; S.more = false; if (S.team) $('own').value = S.team; streaks(); own(); };
    $('own').onchange = (e) => { S.team = S.team && e.target.value; $('team').value = S.team; S.grounds = false; streaks(); own(); };
    $('more').onclick = () => { S.more = true; streaks(); };
    $('live-more').onclick = () => { S.live = true; living(); };
    $('hard-more').onclick = () => { S.all = true; places(); };
    $('own-more').onclick = () => { S.grounds = true; own(); };
    const h = root.location.hash.slice(1).toUpperCase();
    show(D.formats[h] ? h : 'TEST');
  });
})(typeof self !== 'undefined' ? self : this);
