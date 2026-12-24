// Mystery Cricketer: the rules, with no page code. Players come from data/timeless/players.json, the order of answers from data/mystery/answers.json.
(function (root, make) { if (typeof module === 'object' && module.exports) module.exports = make(); else root.MysteryCore = make(); })(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const GUESSES = 8, HINT_AFTER = 4, DAY = 86400000;
  const fold = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  // near: how far off still counts as close
  const CLUES = [
    {key: 'country', name: 'Country'}, {key: 'first', name: 'First Test', near: 5}, {key: 'tests', name: 'Tests', near: 15},
    {key: 'pos', name: 'Bats at', near: 1}, {key: 'rBat', name: 'Batting', near: 10}, {key: 'bowls', name: 'Bowls'},
  ];

  function Mystery(file, answers) {
    const at = Object.fromEntries(file.cols.map((c, i) => [c, i])), XI = file.teams.indexOf('ICC World XI');
    const players = file.players.map((r) => {
      const g = (c) => r[at[c]], teams = g('teams').filter((t) => t !== XI);
      return {pid: g('pid'), name: g('name'), key: fold(g('name')), teams, country: teams.map((t) => file.teams[t]).join(' and ') || 'World XI', first: g('first'), last: g('last'), tests: g('tests'), left: !!g('left'),
        pos: Math.max(1, Math.round(g('place'))), rBat: Math.round(100 * g('bat')), rBowl: g('share') >= 0.03 ? Math.round(100 / g('bowl')) : null, bowls: g('share') >= 0.03 ? (g('spin') ? 'Spin' : 'Pace') : 'Rarely'};
    });
    const byPid = Object.fromEntries(players.map((q) => [q.pid, q])), pool = answers.order.map((p) => byPid[p]).filter(Boolean);
    const [y, m, d] = answers.first.split('-').map(Number), start = Date.UTC(y, m - 1, d);
    // Day 1 is answers.first; the day changes at the reader's own midnight. After the last answer the list starts again.
    const dayNo = (date) => Math.max(1, Math.round((Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) - start) / DAY) + 1);
    const answer = (no) => byPid[answers.order[(no - 1) % answers.order.length]];

    // One clue: {key, name, text, is: 'hit' | 'near' | 'miss', way: 1 if the answer's number is bigger, -1 if smaller, 0}
    function compare(guess, who) {
      return CLUES.map(({key, name, near}) => {
        const a = guess[key], b = who[key], o = {key, name, text: String(a), way: 0};
        if (key === 'country') o.is = guess.teams.some((t) => who.teams.includes(t)) ? 'hit' : 'miss';
        else if (!near) o.is = a === b ? 'hit' : 'miss';
        else { o.is = a === b ? 'hit' : Math.abs(a - b) <= near ? 'near' : 'miss'; o.way = Math.sign(b - a); }
        return o;
      });
    }
    function find(text, not = [], most = 7) {
      const words = fold(text).split(' ').filter(Boolean);
      if (!words.length) return [];
      return players.filter((q) => !not.includes(q.pid) && words.every((w) => q.key.split(' ').some((x) => x.startsWith(w)))).sort((a, b) => b.tests - a.tests || (a.pid < b.pid ? -1 : 1)).slice(0, most);
    }
    const hint = (q) => `He batted ${q.left ? 'left' : 'right'}-handed, and his surname starts with ${q.name.split(' ').pop()[0].toUpperCase()}.`;
    const over = (guesses, who) => (guesses.includes(who.pid) ? 'won' : guesses.length >= GUESSES ? 'lost' : null);
    // What to paste in a chat: squares, no names
    function share(no, guesses, who, hinted, url) {
      const rows = guesses.map((p) => compare(byPid[p], who).map((c) => ({hit: '🟩', near: '🟨', miss: '⬛'})[p === who.pid ? 'hit' : c.is]).join(''));
      return [`Mystery Cricketer ${no}: ${over(guesses, who) === 'won' ? guesses.length : 'X'}/${GUESSES}${hinted ? ' with a hint' : ''}`, ...rows, url].join('\n');
    }
    return {players, byPid, pool, dayNo, answer, compare, find, hint, over, share};
  }

  // Your record. Playing day after day keeps the run going; a loss or a missed day ends it.
  function tally(old, no, tries) {
    const s = {played: 0, won: 0, run: 0, best: 0, last: 0, by: Array(GUESSES).fill(0), ...old};
    if (s.last >= no) return old;
    const run = tries ? (s.last === no - 1 ? s.run : 0) + 1 : 0, by = s.by.slice();
    if (tries) by[tries - 1]++;
    return {played: s.played + 1, won: s.won + (tries ? 1 : 0), run, best: Math.max(s.best, run), last: no, by};
  }
  return {Mystery, tally, fold, GUESSES, HINT_AFTER, CLUES};
});
