/* Name That Match: the line, its description in words, the guesses and the day. No page code: the page and scripts/test_name_match.js both run it. */
(function (root) {
  'use strict';
  const GUESSES = 5, AHEAD = 30, DAY = 86400000;                                   // endless play keeps off the next AHEAD days' matches
  const LONG = {Delhi: 'Delhi Capitals or Daredevils', Punjab: 'Punjab Kings or Kings XI', 'Royal Challengers': 'Royal Challengers', 'Rising Pune': 'Rising Pune'};

  function open(D) {
    const w = D, one = (t) => D.one[t] || t, sort = (s) => [...s].sort((a, b) => a.localeCompare(b));
    w.of = (id) => D.matches[id].sides.map(one);
    const lands = new Set(), clubs = new Set();
    D.order.forEach((id) => w.of(id).forEach((t) => (id.startsWith('IPL') ? clubs : lands).add(t)));
    w.lands = sort(lands); w.clubs = sort(clubs); w.say = (t) => LONG[t] || t;
    const years = D.order.map((id) => +D.matches[id].date.slice(0, 4));
    w.years = [Math.min(...years), Math.max(...years)];
    return w;
  }
  /* rec: a match's record in data/greatest-matches/. [{a: chance of the side batting first, b: the other's}], before each ball (or over, in a Test) and at the end. */
  function line(rec, test, won) {
    const s = typeof atob === 'function' ? atob(rec.o) : Buffer.from(rec.o, 'base64').toString('latin1'), step = test ? 4 : 2, out = [];
    for (let i = 0; i < s.length; i += step) { const a = s.charCodeAt(i) / 2.5, d = test ? s.charCodeAt(i + 1) / 2.5 : 0; out.push({a, b: Math.max(0, 100 - a - d)}); }
    out.push(won === 0 ? {a: 100, b: 0} : won === 1 ? {a: 0, b: 100} : test ? {a: 0, b: 0} : {a: 50, b: 50});
    return out;
  }
  const WHEN = ['soon after the start', 'an eighth of the way through', 'a quarter of the way through', 'three-eighths of the way through', 'at halfway', 'five-eighths of the way through', 'three-quarters of the way through', 'seven-eighths of the way through', 'close to the end'];
  const pct = (v) => (v < 1 ? 'almost nothing' : v > 99 ? 'near certainty' : `${Math.round(v)}%`);
  /* Where a line turns: each point from which it goes back by at least gap. */
  function turns(v, gap) {
    const out = [0]; let hi = 0, lo = 0, way = 0;
    for (let i = 1; i < v.length; i++) {
      if (v[i] > v[hi]) hi = i;
      if (v[i] < v[lo]) lo = i;
      if (way >= 0 && v[hi] - v[i] >= gap) { if (hi) out.push(hi); way = -1; lo = i; hi = i; }
      else if (way <= 0 && v[i] - v[lo] >= gap) { if (lo) out.push(lo); way = 1; hi = i; lo = i; }
    }
    if (out[out.length - 1] !== v.length - 1) out.push(v.length - 1);
    return out;
  }
  /* The line for someone who can't see it: no names, no scores, nothing the picture doesn't show. */
  function words(P) {
    const v = P.slice(0, -1).map((p) => p.a), n = v.length - 1, end = P[P.length - 1], draw = P.slice(0, -1).map((p) => 100 - p.a - p.b);
    let gap = 15, t = turns(v, gap);
    while (t.length > 9) t = turns(v, gap += 3);
    if (t.length > 2 && Math.abs(v[t[1]] - v[0]) < gap) t.splice(1, 1);              // a first wobble too small to mention
    const at = (i) => WHEN[Math.round(8 * i / n)], say = [`The side batting first starts with a ${Math.round(v[0])}% chance.`];
    let was = '';
    t.slice(1, -1).forEach((i, k) => {
      const now = at(i);
      say.push(`It ${v[i] > v[t[k]] ? 'climbs' : 'falls'} to ${pct(v[i])} ${now === was ? 'soon after' : now}.`);
      was = now;
    });
    if (t.length === 2) say.push('It never turns back by much.');
    say.push(`Just before the finish it is ${pct(v[n])}.`);
    const most = Math.max(...draw);
    if (most >= 1) say.push(`A draw is at its likeliest ${at(draw.indexOf(most))}, at ${pct(most)}.`);
    say.push(end.a === 100 ? 'The side batting first wins.' : end.b === 100 ? 'The side batting second wins.' : 'Neither side wins outright.');
    return say.join(' ');
  }

  /* One guess: two sides in any order, and a year. A year out is near enough. */
  function guess(w, id, sides, year) {
    const his = w.of(id), when = +w.matches[id].date.slice(0, 4), right = sides.filter((s) => his.includes(s)), off = Math.abs(year - when);
    return {done: right.length === 2 && off <= 1, exact: off === 0, right, off, later: when > year};
  }
  /* What a wrong guess is told. */
  function told(w, r) {
    const side = r.right.length === 2 ? 'You have both sides.' : r.right.length ? `${w.say(r.right[0])} played, but not against them.` : 'Neither of them played.';
    return `${side} ${r.off === 0 ? 'The year is right.' : r.off === 1 ? 'The year is one out.' : `It was ${r.later ? 'later' : 'earlier'}.`}`;
  }
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const dayNo = (first, day) => Math.max(1, Math.round((Date.parse(day) - Date.parse(first)) / DAY) + 1);
  const ofDay = (w, no) => w.order[(no - 1) % w.order.length];
  function any(w, no, rand, not = []) {
    const soon = new Set([...not, ...Array.from({length: AHEAD + 1}, (_, i) => ofDay(w, no + i))]), left = w.order.filter((id) => !soon.has(id));
    return left[Math.floor(rand() * left.length)];
  }
  const share = (no, tries, won, url) => [`Name That Match ${no}: ${won ? `${tries} of ${GUESSES}` : 'not this time'}`, '🟥'.repeat(won ? tries - 1 : tries) + (won ? '🟩' : '') + '⬜'.repeat(GUESSES - tries), url].join('\n');
  function tally(old, no, won, tries) {
    const s = {played: 0, won: 0, first: 0, days: 0, most: 0, last: 0, ...old};
    if (s.last >= no) return s;
    const days = s.last === no - 1 ? s.days + 1 : 1;
    return {played: s.played + 1, won: s.won + (won ? 1 : 0), first: s.first + (won && tries === 1 ? 1 : 0), days, most: Math.max(s.most, days), last: no};
  }
  const file = (w, id) => `${id.slice(0, id.indexOf('-'))}-${w.matches[id].date.slice(0, 4)}`;

  const api = {GUESSES, AHEAD, open, line, words, turns, guess, told, iso, dayNo, ofDay, any, share, tally, file, pct};
  if (typeof module !== 'undefined') module.exports = api; else root.NameMatchCore = api;
}(typeof window === 'undefined' ? globalThis : window));
