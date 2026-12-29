/* The Second Screen, the part without a page: keeps a match ball by ball, checks what is typed, and asks the site's own sums what they
   say of it. Nothing is worked out here that another page doesn't: T20s are The Rain Rule (rain-engine.js), Tests are The Long Game's
   "Try any position" (long-game-core.js), look-alikes are Echoes (echoes-core.js). What may be shown is decided by data/watch/check.json
   (scripts/watch_check.py). scripts/test_watch.js replays whole matches through this file. */
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.WatchCore = make();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const FULL = { T20: 120, ODI: 300 }, DAYS = 2700;                      // balls; a Test is 5 days of 90 overs on paper
  const COMPS = ['T20I', 'IPL', 'BBL', 'PSL', 'CPL', 'NTB', 'SMA', 'SAT', 'ILT', 'MLC', 'BPL', 'LPL'];
  const overs = (n) => `${Math.floor(n / 6)}${n % 6 ? `.${n % 6}` : ''}`;
  const many = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
  const pct = (p) => (p <= 0 ? '0%' : p >= 1 ? '100%' : p < .01 ? 'under 1%' : p > .99 ? 'over 99%' : `${Math.round(100 * p)}%`);
  const cap = (s) => s[0].toUpperCase() + s.slice(1);

  // ---- a position ----
  // f: T20, ODI or TEST. bat: 0 or 1, which side bats. inn: 0-3. r, w, n: this innings' runs, wickets and balls.
  // t: the target of a white-ball chase. lead: in a Test, the batting side's runs in the match less the other's. left: a Test's balls left on paper.
  const say = (error, at) => ({ error, at });

  /** The form's words as a position, or { error, at }. `at` is the box to look at. */
  function read(q) {
    const whole = (v) => (/^\s*\d{1,4}\s*$/.test(String(v)) ? +v : NaN), test = q.f === 'TEST';
    const s = { f: q.f, inn: +q.inn, bat: +q.bat, r: whole(q.r), w: whole(q.w), n: 0 };
    if (isNaN(s.r)) return say('How many runs have they made? A whole number, like 87.', 'r');
    if (isNaN(s.w)) return say('How many wickets are down? A whole number from 0 to 10.', 'w');
    if (s.w > 10) return say('A side has only ten wickets to lose.', 'w');
    if (test) {
      const day = +q.day, session = +q.session, gone = String(q.gone).trim() === '' ? 0 : whole(q.gone);
      if (isNaN(gone) || gone > 40) return say('Overs bowled this session: a whole number from 0 to 40.', 'gone');
      s.left = Math.max(0, DAYS - 6 * (90 * (day - 1) + 30 * (session - 1) + gone));
      const used = (DAYS - s.left) / 6;
      if (s.inn) {
        const x = whole(q.lead);
        if (isNaN(x)) return say(s.inn === 3 ? 'How many more runs do they need to win?' : 'How far ahead or behind are they? A whole number, 0 if level.', 'lead');
        s.lead = s.inn === 3 ? 1 - x : q.way === 'behind' ? -x : x;
        if (s.inn === 3 && x < 1) return say('They need no more runs, so the match is over.', 'lead');
        if (s.inn === 1 && s.lead > s.r) return say(`They can’t lead by more than the ${s.r} they’ve made.`, 'lead');
        if (x > 1200) return say('No Test has had a gap like that. Check the runs.', 'lead');
        if (used < 1) return say('The other side has already batted, so some time must have gone. Check the day and session.', 'day');
      } else s.lead = s.r;
      if (s.r > 1000) return say('No side has made that many in a Test. Check the runs.', 'r');
      if (s.r > 12 * used + 12 || s.w > 6 * used) return say('That is a lot for so few overs. Check the day, the session and the overs.', 'day');
      if (s.w === 10) return say('Ten down means the innings is over. Give the next innings.', 'w');
      return s;
    }
    const m = /^\s*(\d{1,3})(?:\.(\d))?\s*$/.exec(String(q.overs)), full = FULL[q.f];
    if (!m) return say('How many overs have gone? Like 12, or 12.3.', 'overs');
    if (+m[2] > 5) return say('An over has six balls, so after 12.5 comes 13.', 'overs');
    s.n = 6 * m[1] + +(m[2] || 0);
    if (s.n > full) return say(`${q.f === 'ODI' ? 'An ODI' : 'A T20'} innings has ${full / 6} overs.`, 'overs');
    if (s.r > 4 * s.n + 24) return say('No side has ever scored that fast. Check the runs and the overs.', 'r');
    if (s.w > s.n) return say('That is more wickets than balls. Check the wickets and the overs.', 'w');
    if (s.inn) {
      s.t = whole(q.t);
      if (isNaN(s.t) || s.t < 1) return say('What are they chasing? The runs they need to win, like 180.', 't');
      if (s.t > 6 * full) return say('No side has set a target like that. Check it.', 't');
      if (s.r >= s.t) return say('They already have the runs, so the match is over. Check the target.', 't');
      if (s.n === full || s.w === 10) return say('That chase is over. Give an earlier score.', s.w === 10 ? 'w' : 'overs');
    }
    return s;
  }

  // ---- ball by ball ----
  // One letter a ball: 0-7 runs, W wicket, x a wide or no-ball, m a maiden, N the next innings, F the next innings but the same side bats (follow-on),
  // E all out with a man short. [..] a score typed again.
  const ORDER = ['inn', 'bat', 'r', 'w', 'n', 't', 'lead', 'left'];
  const pack = (s) => ORDER.map((k) => (s[k] === undefined ? '' : s[k])).join('.');
  function unpack(f, text) {
    const v = String(text).split('.');
    if (v.length !== ORDER.length || v.some((x) => !/^-?\d{0,4}$/.test(x))) return null;
    const s = { f };
    ORDER.forEach((k, i) => { if (v[i] !== '' && v[i] !== '-') s[k] = +v[i]; });
    const ok = (k, lo, hi) => Number.isInteger(s[k]) && s[k] >= lo && s[k] <= hi;
    if (!ok('bat', 0, 1) || !ok('r', 0, 1200) || !ok('w', 0, 10) || !ok('n', 0, 3000)) return null;
    if (f === 'TEST') return ok('inn', 0, 3) && ok('lead', -1200, 1200) && ok('left', 0, DAYS) && (s.inn || s.lead === s.r) ? s : null;
    return ok('inn', 0, 1) && s.n <= FULL[f] && s.w <= Math.max(s.n, 0) && (!s.inn || ok('t', 1, 6 * FULL[f])) ? s : null;
  }

  /** Is the innings over, or the match? { inn: true } or { won: 0|1|null, how } with null for a tie or a draw. */
  function over(s) {
    const other = 1 - s.bat;
    if (s.f !== 'TEST') {
      const done = s.w >= 10 || s.n >= FULL[s.f];
      if (!s.inn) return done ? { inn: true } : null;
      if (s.r >= s.t) return { won: s.bat, how: `by ${many(10 - s.w, 'wicket')}` };
      return done ? (s.r === s.t - 1 ? { won: null, how: 'tied' } : { won: other, how: `by ${many(s.t - 1 - s.r, 'run')}` }) : null;
    }
    if (s.inn === 3 && s.lead > 0) return { won: s.bat, how: `by ${many(10 - s.w, 'wicket')}` };
    if (s.w >= 10) {
      if (s.inn === 3) return s.lead === 0 ? { won: null, how: 'tied' } : { won: other, how: `by ${many(-s.lead, 'run')}` };
      if (s.inn === 2 && s.lead < 0) return { won: other, how: `by an innings and ${many(-s.lead, 'run')}` };
      if (s.left > 0) return { inn: true };
    }
    return s.left <= 0 ? { won: null, how: 'drawn' } : null;
  }

  /** May this letter be pressed now? */
  function may(s, c) {
    const end = over(s);
    if (c[0] === '[') return !!unpack(s.f, c.slice(1, -1));
    if (c === 'F') return s.f === 'TEST' && s.inn === 1 && !!end && !!end.inn && s.lead < 0;
    if (c === 'N') return s.f === 'TEST' ? (end ? !!end.inn : s.inn < 3 && !(s.inn === 2 && s.lead < 0)) : !!(end && end.inn);
    if (c === 'm' && s.f !== 'TEST') return false;
    if (c === 'E') return !end && s.w >= 6;
    return !end && /^[0-7Wxm]$/.test(c);
  }

  function next(s, c) {
    if (c[0] === '[') return unpack(s.f, c.slice(1, -1));
    const test = s.f === 'TEST', o = { ...s };
    if (c === 'N' || c === 'F') {
      Object.assign(o, { inn: s.inn + 1, r: 0, w: 0, n: 0, bat: c === 'F' ? s.bat : 1 - s.bat });
      if (test) o.lead = c === 'F' ? s.lead : -s.lead; else o.t = s.r + 1;
      return o;
    }
    if (c === 'E') return { ...o, w: 10 };
    const balls = c === 'm' ? 6 : c === 'x' ? 0 : 1, runs = c === 'x' ? 1 : /\d/.test(c) ? +c : 0;
    o.r += runs; o.n += balls; o.w += c === 'W' ? 1 : 0;
    if (test) { o.lead += runs; o.left = Math.max(0, o.left - balls); }
    return o;
  }

  const letters = (log) => String(log).match(/\[[^\]]*\]|./g) || [];
  /** Every position of a match, the first included. A letter that can't be is left out. */
  function play(start, log) {
    const at = [start], kept = [];
    for (const c of letters(log)) if (may(at[at.length - 1], c)) { at.push(next(at[at.length - 1], c)); kept.push(c); }
    return { at, log: kept };
  }

  // ---- to keep and to share ----
  const clean = (s) => String(s || '').replace(/[\u0000-\u001f<>]/g, '').trim().slice(0, 24);
  const write = (m) => [1, m.f, m.c, encodeURIComponent(clean(m.names[0])), encodeURIComponent(clean(m.names[1])), pack(m.start), m.log.join('')].join('~');
  /** A link stays short: a long match is sent from where it stands. */
  const link = (m, s) => (m.log.length > 1200 ? write({ ...m, start: s, log: [] }) : write(m));
  function open(text) {
    try {
      const v = String(text).split('~');
      if (v.length !== 7 || v[0] !== '1' || !['T20', 'ODI', 'TEST'].includes(v[1])) return null;
      const start = unpack(v[1], v[5]);
      if (!start || v[6].length > 20000) return null;
      const names = [clean(decodeURIComponent(v[3])) || 'Side one', clean(decodeURIComponent(v[4])) || 'Side two'];
      return { f: v[1], c: v[1] !== 'T20' ? v[1] : COMPS.includes(v[2]) ? v[2] : 'T20I', names, start, log: play(start, v[6]).log };
    } catch (e) { return null; }
  }

  // ---- what the site's sums say ----
  /** Tests: { bat, draw, bowl } for the side batting. An innings that is over is read as the next one's start. */
  function test(ask, s) {
    const end = over(s);
    if (end && !end.inn) return { bat: +(end.won === s.bat), draw: +(end.won === null), bowl: +(end.won === 1 - s.bat) };
    if (end) { const p = ask(s.inn + 1, -s.lead, 0, s.left / 6); return { bat: p.lose, draw: p.draw, bowl: p.win }; }
    const p = ask(s.inn, s.lead, s.w, s.left / 6);
    return { bat: p.win, draw: p.draw, bowl: p.lose };
  }
  /** The lead that would make the two sides equal, all else the same; null if none in the table's reach does. */
  function level(ask, s) {
    let lo = s.inn ? -600 : 0, hi = s.inn === 3 ? 0 : 600;
    const gap = (x) => { const p = ask(s.inn, x, s.w, s.left / 6); return p.win - p.lose; };
    if (over(s) || gap(lo) >= 0 || gap(hi) <= 0) return null;
    while (hi - lo > .5) { const mid = (lo + hi) / 2; if (gap(mid) < 0) lo = mid; else hi = mid; }
    return Math.round(hi);
  }

  /** T20s: a first innings gives { total, low, high }, a chase { lead } in runs and, where it passed its check, { chance }. Nothing before the fifth over is done. */
  function t20(R, K, s) {
    const left = 120 - s.n, o = Math.min(19, Math.floor(s.n / 6));
    if (over(s) || o < 5) return null;
    if (!s.inn) {
      const total = R.heading(left, s.w, s.r), band = K.bands.find((b) => b[0] === o);
      return { total, low: Math.max(s.r, total + band[1]), high: total + band[2] };
    }
    const out = { lead: R.parNeed(left, s.w, s.t) - (s.t - s.r) };
    if (shown(K, left)) out.chance = R.chance(left, s.w, s.t - s.r, s.t);
    return out;
  }
  const shown = (K, left) => left > K.quiet && Object.entries(K.parts).some(([k, v]) => { const m = /^(\d+)-(\d+)$/.exec(k); return m && v.shown && left >= +m[1] && left <= +m[2]; });

  /** The likeliest things to swing it next, the biggest first: [what, before, after] in this format's measure. */
  function swings(L, s) {
    if (over(s)) return [];
    const run = (list) => list.reduce((o, c) => (over(o) ? o : next(o, c)), s), out = [];
    if (s.f === 'TEST') {
      const now = test(L.ask, s).bat;
      const bulk = (r, w, n) => { const o = { ...s, r: s.r + r, w: Math.min(10, s.w + w), n: s.n + n, lead: s.lead + r, left: Math.max(0, s.left - n) }; return test(L.ask, o).bat; };
      out.push(['A wicket now', now, bulk(0, 1, 1)]);
      if (s.left >= 60) {
        if (s.w < 9) out.push(['Two wickets and 20 runs in ten overs', now, bulk(20, 2, 60)]);
        out.push(['50 runs and no wicket in ten overs', now, bulk(50, 0, 60)], ['10 runs and no wicket in ten overs', now, bulk(10, 0, 60)]);
      }
    } else if (s.f === 'T20') {
      const get = (o) => { const p = t20(L.R, L.K, o); return p && (s.inn ? p.lead : p.total); }, now = get(s);
      if (now === null || (s.inn && 120 - s.n <= L.K.quiet + 1)) return [];
      const odds = s.inn && t20(L.R, L.K, s).chance !== undefined;
      const add = (what, o) => {
        const end = over(o);
        if (odds) out.push([what, t20(L.R, L.K, s).chance, end ? (end.won === null ? .5 : +(end.won === s.bat)) : t20(L.R, L.K, o).chance]);
        else if (!end) out.push([what, now, get(o)]);
      };
      if (odds) for (const [what, c] of [['A wicket', 'W'], ['A dot ball', '0'], ['A four', '4'], ['A six', '6']]) add(what, run([c]));
      else {
        add('A wicket next ball', run(['W']));
        if (120 - s.n > 6) { add('15 runs from the next over', run([...'402441'])); add('3 runs from the next over', run([...'010101'])); add('A wicket and 5 runs in the next over', run([...'1W0121'])); }
      }
    }
    return out.filter((x) => Number.isFinite(x[2]) && (s.f === 'T20' && !s.inn || Math.abs(x[2] - x[1]) >= .005)).sort((a, b) => Math.abs(b[2] - b[1]) - Math.abs(a[2] - a[1]));
  }

  /** The same question Echoes would be asked: at the end of an over, from the first. null when it has no answer. */
  function echo(m, s) {
    if (s.f === 'TEST') return null;
    const T = FULL[s.f] / 6, end = over(s), o = Math.max(1, Math.round(s.n / 6));
    if (!s.n || (s.inn && (end || o >= T))) return null;
    const q = { fmt: s.f, comp: m.c, inn: s.inn, runs: s.r, down: s.w, over: end ? T : o };
    if (s.inn) q.target = s.t;
    return q;
  }
  /** The same question as Echoes' own box would take it. */
  const ASK = { NTB: 'Blast', SMA: 'SMAT', SAT: 'SA20', ILT: 'ILT20' };
  const ask = (q) => `${ASK[q.comp] || q.comp} ${q.runs}/${q.down} after ${q.over}${q.inn ? `, chasing ${q.target}` : ''}`;
  /** Where the middle half of the look-alikes finished a first innings, in today's runs, as Echoes gives it. */
  function finish(list) {
    const end = list.map((b) => Math.round(b.inn.r[b.inn.n] * b.scale)).sort((a, b) => a - b), k = Math.floor(end.length / 4);
    return [end[k], end[end.length - 1 - k]];
  }

  const score = (s) => (s.w === 10 ? `${s.r} all out` : `${s.r}/${s.w}`);
  function where(s) {
    if (s.f !== 'TEST') {
      const left = FULL[s.f] - s.n;
      return s.inn ? `need ${many(Math.max(0, s.t - s.r), 'run')} from ${left > 60 ? `${overs(left)} overs` : many(left, 'ball')}` : `${overs(s.n)} of ${FULL[s.f] / 6} overs`;
    }
    const gap = s.inn === 3 ? `need ${many(1 - s.lead, 'run')} to win` : !s.inn ? 'first innings' : s.lead ? `${Math.abs(s.lead)} ${s.lead > 0 ? 'ahead' : 'behind'}` : 'level';
    return `${gap}, ${time(s.left)}`;
  }
  function time(left) {
    if (left <= 0) return 'no time left';
    const gone = DAYS - left, day = Math.floor(gone / 540) + 1, part = Math.floor((gone % 540) / 180);
    return `day ${day}, ${['morning', 'afternoon', 'evening'][part]}`;
  }

  return { FULL, DAYS, COMPS, overs, many, pct, cap, read, pack, unpack, over, may, next, letters, play, write, link, open, clean, test, level, t20, shown, swings, echo, ask, finish, score, where, time };
}));
