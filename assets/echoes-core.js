/* Echoes, the part without a page: reads a typed score and finds the matches that looked most like it, by the distance scripts/echoes_test.py was
   tested with. scripts/test_echoes.py holds the two together. */
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.EchoesCore = make();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const FULL = { T20: 20, ODI: 50 }, NEAR = 50;
  const NAMES = { ODI: 'ODI', T20I: 'T20 international', IPL: 'IPL', BBL: 'Big Bash', PSL: 'Pakistan Super League', CPL: 'Caribbean Premier League', NTB: 'T20 Blast', SMA: 'Syed Mushtaq Ali Trophy', SAT: 'SA20', ILT: 'ILT20', MLC: 'Major League Cricket', BPL: 'Bangladesh Premier League', LPL: 'Lanka Premier League' };
  const LEAGUES = [['IPL', /\bipl\b|indian premier/], ['BBL', /\bbbl\b|big bash/], ['PSL', /\bpsl\b|pakistan super/], ['CPL', /\bcpl\b|caribbean premier/], ['NTB', /\bblast\b/], ['SMA', /\bsmat?\b|mushtaq ali/], ['SAT', /\bsa ?20\b/], ['ILT', /\bilt ?20\b|\bilt\b/], ['MLC', /\bmlc\b|major league/], ['BPL', /\bbpl\b|bangladesh premier/], ['LPL', /\blpl\b|lanka premier/]];
  const SIDES = { ind: 'India', india: 'India', aus: 'Australia', australia: 'Australia', eng: 'England', england: 'England', pak: 'Pakistan', pakistan: 'Pakistan', 'south africa': 'South Africa', sa: 'South Africa', nz: 'New Zealand', 'new zealand': 'New Zealand', 'west indies': 'West Indies', windies: 'West Indies', wi: 'West Indies', 'sri lanka': 'Sri Lanka', sl: 'Sri Lanka', bangladesh: 'Bangladesh', ban: 'Bangladesh', afghanistan: 'Afghanistan', afg: 'Afghanistan', ireland: 'Ireland', ire: 'Ireland', zimbabwe: 'Zimbabwe', zim: 'Zimbabwe' };

  /** One innings as [runs, wickets] at the end of every over, from its packed string. */
  function unpack(s) {
    const r = [0], w = [0];
    for (let i = 0; i < s.length; i++) {
      let a, b;
      if (s[i] === '!') { a = s.charCodeAt(++i) - 35; b = s.charCodeAt(++i) - 35; }
      else { const c = s.charCodeAt(i) - 35; a = c % 30; b = Math.floor(c / 30); }
      r.push(r[r.length - 1] + a); w.push(w[w.length - 1] + b);
    }
    return { r, w, n: r.length - 1 };
  }

  /** What the typed words say: { fmt, comp, side, inn, over, runs, down, target }, or { error }. */
  function parse(text) {
    let t = ` ${String(text).toLowerCase().replace(/[’']/g, '').replace(/[–—]/g, '-').replace(/\s+/g, ' ').trim()} `;
    const said = {}, eat = (re, f) => { const m = re.exec(t); if (m) { t = t.slice(0, m.index) + ' ; ' + t.slice(m.index + m[0].length); f(m); } return m; };
    if (/\btests?\b|\b(3rd|4th|third|fourth) inn|\bday \d\b/.test(t)) return { error: 'Tests aren’t here. Too few of them are close enough to each other: the reason is at the foot of the page.' };
    eat(/\bodis?\b|one[- ]day(?:er)?s?\b/, () => { said.fmt = 'ODI'; });
    for (const [k, re] of LEAGUES) if (!said.comp) eat(re, () => { said.comp = k; said.fmt = 'T20'; });
    eat(/\bt20is?\b|\bt20s?\b|\btwenty20s?\b/, () => { said.fmt = said.fmt || 'T20'; });
    eat(/\b(1st|2nd|first|second) inn(?:ings|s)?\b/, (m) => { said.inn = { '1st': 0, first: 0, '2nd': 1, second: 1 }[m[1]]; });
    eat(/\b(?:set|sets) (\d{2,3}) to win\b/, (m) => { said.target = +m[1]; });
    if (said.target === undefined) eat(/\b(?:chasing|chase of|target(?: of| is)?|to win|need(?:ing)?(?: a)? total of) (\d{2,3})\b/, (m) => { said.target = +m[1]; });
    if (said.target === undefined) eat(/\b(?:need(?:s|ing)?|require[sd]?|wants?) (\d{1,3})(?: more)?(?: runs)?\b(?: (?:from|off|in) (\d{1,3})(?: (balls?|overs?))?)?/, (m) => { said.need = +m[1]; if (m[2]) said.ballsLeft = m[3] && m[3][0] === 'o' ? 6 * m[2] : +m[2]; });
    const at = [];
    const SCORE = /(\d{1,3}) ?(?:\/|-| for ) ?(\d{1,2})\b(?: ?(?:after|in|at|,|;|\()? ?(\d{1,3})(?:\.(\d))? ?(?:overs?|ovs?|o)?\b\)?)?|(\d{1,3}) ?(all out|without loss|for no loss)(?: ?(?:after|in|at|,|\()? ?(\d{1,3})(?:\.(\d))? ?(?:overs?|ovs?)?\b)?/;
    let m;
    while ((m = SCORE.exec(t))) {
      const a = m[5] !== undefined;
      at.push({ runs: +(a ? m[5] : m[1]), down: a ? (m[6] === 'all out' ? 10 : 0) : +m[2], over: (a ? m[7] : m[3]) === undefined ? null : +(a ? m[7] : m[3]) + (+((a ? m[8] : m[4]) || 0)) / 6 });
      t = t.slice(0, m.index) + ' ; ' + t.slice(m.index + m[0].length);
    }
    if (!at.length) return { error: 'Type a score with wickets, like 87/4 after 15.' };
    if (at.some((x) => x.over === null)) {
      const o = /(\d{1,3})(?:\.(\d))? ?(?:overs?|ovs?)\b|after (\d{1,3})(?:\.(\d))?/.exec(t);
      if (o) { at.find((x) => x.over === null).over = +(o[1] || o[3]) + (+(o[2] || o[4] || 0)) / 6; t = t.replace(o[0], ' '); }
    }
    for (const k of Object.keys(SIDES).sort((a, b) => b.length - a.length)) { const p = t.search(new RegExp(`\\b${k}\\b`)); if (p >= 0 && (said.at === undefined || p < said.at)) { said.at = p; said.side = SIDES[k]; } }
    at.sort((a, b) => (a.over || 0) - (b.over || 0));
    const now = at[at.length - 1];                                 // two scores typed: the later one
    if (now.down > 10) return { error: 'A side has ten wickets to lose.' };
    const fmt = said.fmt || (said.ballsLeft > 120 || now.over > 20 || said.target > 280 || now.runs > 280 ? 'ODI' : 'T20');
    if (now.over === null && said.ballsLeft !== undefined) now.over = FULL[fmt] - said.ballsLeft / 6;
    if (now.over === null && now.down === 10) now.over = FULL[fmt];
    if (now.over === null) return { error: 'How many overs have gone? Add them, like “after 15”.' };
    const over = Math.max(1, Math.round(now.over)), target = said.target !== undefined ? said.target : said.need !== undefined ? now.runs + said.need : undefined;
    const q = { fmt, comp: fmt === 'T20' ? said.comp || 'T20I' : fmt, side: said.side || '', runs: now.runs, down: now.down, over, rounded: Math.abs(over - now.over) > .01 };
    q.inn = target !== undefined || said.inn === 1 ? 1 : 0;
    if (over > FULL[fmt]) return { error: `${fmt === 'ODI' ? 'An ODI' : 'A T20'} innings has ${FULL[fmt]} overs. Give a whole number from 1.` };
    if (q.inn === 1) {
      if (target === undefined) return { error: 'What are they chasing? Add it, like “chasing 180”.' };
      if (target <= now.runs) return { error: 'They already have the runs. Check the target.' };
      if (over === FULL[fmt] || now.down === 10) return { error: 'That chase is over. Give an earlier score.' };
      q.target = target;
    }
    return q;
  }

  /** The file made ready: every match with its innings unpacked. */
  function open(D) {
    D.games = D.matches.map((m, i) => {
      const inns = D.balls[i].split('~').map((s) => ({ side: +s[0], ...unpack(s.slice(1)) }));
      return { comp: D.comps[m[0]], id: m[1], date: m[2], sides: [D.sides[m[3]], D.sides[m[4]]], won: m[5], linked: !m[6], year: +m[2].slice(0, 4), inns };
    });
    return D;
  }

  const at = (inn, over) => { const o = Math.min(over, inn.n); return [inn.r[o], inn.w[o]]; };

  /** The matches of the file nearest to a position at that over, nearest first: by runs (in a chase, runs needed) against the pace of the day, and wickets.
      year: only matches before it, and its pace; without one, all of them and today's pace. */
  function nearest(D, q, wicket, opt) {
    const o = opt || {}, y = o.year || D.now, unit = Math.sqrt(q.over) * 2.2 / 5, whole = q.over === FULL[q.fmt], out = [];
    const pace = (comp, year, known) => { const p = D.pace[comp]; return (known ? p.now : p.own)[year - p.from]; };
    const f = pace(q.comp, y, true), mine = (q.inn ? q.target - 1 - q.runs : q.runs) / f;
    for (const g of D.games) {
      if (o.year && g.year >= o.year) continue;
      const inn = g.inns[q.inn];
      if (!whole && (q.over > inn.n || (inn.w[q.over] >= 10 && q.down < 10) || (q.inn && q.over === inn.n && inn.r[inn.n] > g.inns[0].r[g.inns[0].n]))) continue;
      const [runs, down] = at(inn, q.over), p = pace(g.comp, g.year, false), theirs = (q.inn ? g.inns[0].r[g.inns[0].n] - runs : runs) / p;
      out.push({ g, d: ((theirs - mine) / unit) ** 2 + ((down - q.down) * wicket) ** 2, runs, down, side: inn.side, inn, scale: f / p, today: (q.inn ? theirs * p + 1 : runs) / p * f });
    }
    return out.sort((a, b) => a.d - b.d).slice(0, o.k || NEAR);
  }

  /** How the side batting then got on: won or not, and the words. */
  function ended(b) {
    const [one, two] = b.g.inns, gap = Math.abs(one.r[one.n] - two.r[two.n]), left = 10 - two.w[two.n], won = b.g.won === b.side;
    const by = b.g.won === two.side ? `${left} wicket${left === 1 ? '' : 's'}` : `${gap} run${gap === 1 ? '' : 's'}`;
    return { won, by, words: `${won ? 'Won' : 'Lost'} by ${by}` };
  }

  const count = (list) => list.filter((b) => ended(b).won).length;
  return { FULL, NEAR, NAMES, parse, open, nearest, ended, count, unpack, at };
}));
