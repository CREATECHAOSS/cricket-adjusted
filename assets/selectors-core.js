// The Selectors: reading a country's file and the words about a man. No page in here, so Node can test it (scripts/test_selectors.js).
(function (root, make) { if (typeof module === 'object') module.exports = make(); else root.SelectorsCore = make(); })(typeof self === 'undefined' ? this : self, function () {
  'use strict';
  const ROLES = ['batter', 'keeper', 'all-rounder', 'fast bowler', 'spinner'], PLURAL = ['Batters', 'Keepers', 'All-rounders', 'Fast bowlers', 'Spinners'];
  const PICKED = 0, FREE = 1, UNSEEN = 2, NEVER = 3;
  const FORMATS = {TEST: ['Tests', 'Test'], ODI: ['ODIs', 'ODI'], T20I: ['T20Is', 'T20I']};
  const MISSING = {TEST: 'Only the twelve Test countries have a list.',
    ODI: 'Only the twelve Test countries have a list. Other sides are here as opponents: for Kenya’s 2003 World Cup semi-final, choose India. Afghanistan’s ODIs stop in March 2024.',
    T20I: 'T20Is start in 2009, so the 2007 World Cup isn’t here. Afghanistan, and matches against sides outside the Test countries, are missing too.'};
  const sign = (v, d) => { const t = Math.abs(v).toFixed(d == null ? 1 : d); return (Number(t) === 0 ? '' : v < 0 ? '−' : '+') + t; };
  const plural = (n, one, many) => `${n.toLocaleString('en')} ${n === 1 ? one : many || one + 's'}`;
  const day = (d) => { const [y, m, n] = d.split('-').map(Number); return `${n} ${'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[m - 1]} ${y}`; };

  // One match of a country's file: a row for every man weighed
  function match(file, i) {
    const [date, opp, n, cup, round] = file.matches[i], rows = [];
    for (let k = 0; k < n.length; k += 4) rows.push({man: n[k], role: n[k + 1] % 5, state: Math.floor(n[k + 1] / 5), worth: n[k + 2] / 10, did: n[k + 3] / 10});
    return {date, opp, rows, i, cup: cup == null ? null : file.cups[cup], round: round || null};
  }
  const titled = (m) => (m.cup ? m.round ? m.cup.replace(/ (\S+)$/, ` ${m.round} $1`) : m.cup : '');                  // World Cup final 2019
  // The matches to choose from: a tournament's, or a year's. A tournament's say their round, a year's the tournament too
  function choices(file, by) {
    return file.matches.map((x, i) => match({cups: file.cups, matches: [[x[0], x[1], [], x[3], x[4]]]}, 0)).map((m, i) => ({...m, i}))
      .filter((m) => (by.cup ? m.cup === by.cup : m.date.startsWith(by.year)))
      .map((m) => [m.i, `v ${m.opp}, ${day(m.date).slice(0, -5)}${by.cup ? (m.round ? `, ${m.round}` : '') : m.cup ? ` (${titled(m).replace(/ [^ ]+$/, '')})` : ''}`]);
  }
  // A link's end: ODI/England/2019-07-14 for a match, ODI/k:60806 for a man
  const slug = (t) => t.replace(/ /g, '-');
  const matchLink = (format, file, i) => `${format}/${slug(file.team)}/${file.matches[i][0]}`;
  const findMatch = (file, date) => file.matches.findIndex((m) => m[0] === date);

  // Role by role: who was picked, and the men left out who were projected above the lowest of them
  function sides(m) {
    return ROLES.map((_, role) => {
      const by = (f) => m.rows.filter((r) => r.role === role && f(r)).sort((a, b) => b.worth - a.worth), picked = by((r) => r.state === PICKED), out = by((r) => r.state !== PICKED);
      const low = picked.length ? picked[picked.length - 1].worth : Infinity;
      return {role, picked, better: out.filter((r) => r.worth > low && r.state !== UNSEEN), unseen: out.filter((r) => r.worth > low && r.state === UNSEEN), rest: out.filter((r) => r.worth <= low).length};
    }).filter((s) => s.picked.length || s.better.length);
  }

  // A man through one country's file: every match he was weighed for
  function career(file, id) {
    const man = file.men.findIndex((m) => m[1] === id), out = [];
    if (man < 0) return out;
    file.matches.forEach((x, i) => {
      const n = x[2];
      for (let k = 0; k < n.length; k += 4) {
        if (n[k] !== man) continue;
        const role = n[k + 1] % 5, state = Math.floor(n[k + 1] / 5), worth = n[k + 2] / 10;
        let low = Infinity;
        if (state !== PICKED) for (let j = 0; j < n.length; j += 4) if (n[j + 1] === role) low = Math.min(low, n[j + 2] / 10);
        out.push({i, date: x[0], opp: x[1], role, state, worth, did: n[k + 3] / 10, over: state !== PICKED && worth > low});
        break;
      }
    });
    return out;
  }
  const mean = (a, f) => a.reduce((t, x) => t + f(x), 0) / a.length;
  function summary(rows) {
    const picked = rows.filter((r) => r.state === PICKED), free = rows.filter((r) => r.state === FREE || r.state === NEVER);
    return {picked: picked.length, expected: picked.length ? mean(picked, (r) => r.worth) : null, did: picked.length ? mean(picked, (r) => r.did) : null,
      free: free.length, over: free.filter((r) => r.over).length, unseen: rows.filter((r) => r.state === UNSEEN).length};
  }
  function words(s, name, format) {
    const one = FORMATS[format][1], out = [], games = (n) => plural(n, one);
    if (s.picked) out.push(`Picked for ${games(s.picked)}. The numbers put him at ${sign(s.expected)} runs a match against the usual man in his role, and he made ${sign(s.did)}.`);
    else out.push(`Never picked in these ${FORMATS[format][0]}.`);
    if (s.free) out.push(`He missed ${games(s.free)} while playing elsewhere, and the numbers had him above a man picked in his role for ${s.over ? s.over === s.free ? 'all of them' : s.over : 'none of them'}.`);
    if (s.unseen) out.push(`For ${s.unseen === 1 ? 'one more' : `${s.unseen.toLocaleString('en')} more`} there’s no match of his on file within two months either side, so he may have been hurt, resting or finished.`);
    return out.join(' ');
  }
  const plain = (t) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  function find(players, typed, most) {
    const q = plain(typed.trim()), hits = [];
    if (!q) return [];
    for (const p of players) {
      const n = plain(p[0]), last = n.slice(n.lastIndexOf(' ') + 1);
      const rank = last.startsWith(q) || n.startsWith(q) ? 0 : n.split(/[ -]/).some((w) => w.startsWith(q)) ? 1 : n.includes(q) ? 2 : 9;
      if (rank < 9) hits.push([rank, p]);
    }
    return hits.sort((a, b) => a[0] - b[0]).slice(0, most || 8).map((h) => h[1]);          // the list comes with the most capped first
  }
  return {ROLES, PLURAL, PICKED, FREE, UNSEEN, NEVER, FORMATS, MISSING, sign, plural, day, match, titled, choices, slug, matchLink, findMatch, sides, career, summary, words, find};
});
