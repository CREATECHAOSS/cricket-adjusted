// The Rivalry Engine's sums: two men's ratings (data/rivalry/TEST.json and so on, made by scripts/rivalry_page.py) to runs, dismissals and ranges.
(function (root, make) { if (typeof module === 'object' && module.exports) module.exports = make(); else root.RivalryCore = make(); }(this, () => {
  'use strict';
  const FORMATS = [['TEST', 'test', 'Tests'], ['ODI', 'odi', 'ODIs'], ['T20', 't20', 'T20s']], BALLS = [30, 100, 300], WHAT = ['wickets', 'runs'], Z = 1.2816;     // eight in ten
  const HANDS = ['', 'left-hander', 'right-hander'], KINDS = ['', 'right-arm pace', 'left-arm pace', 'off spin', 'leg spin', 'left-arm spin'];
  const BAT = 7, BOWL = 8;

  /** The number of events that a share q of all outcomes don't pass: a Poisson count whose rate is itself in doubt (shape), as in rivalry_model.py. */
  function quantile(q, mu, shape) {
    if (mu <= 0) return 0;
    const p = shape / (shape + mu);
    let term = Math.exp(shape * Math.log(p)), sum = term, k = 0;
    while (sum < q && k < 5000) { k += 1; term *= (shape + k - 1) / k * (1 - p); sum += term; }
    return k;
  }
  /** What hand against kind of bowling, and each man's own record against it, do to a count: 1 is nothing. */
  function twist(d, bat, bowl, what) {
    const h = bat[5], b = bowl[6], at = 4 * WHAT.indexOf(what);
    if (!h || !b) return 1;
    return Math.exp(d.table[what][h][b] + (bat[BAT][at + (b <= 2 ? 2 : 3)] + bowl[BOWL][at + 1 + h]) / 1000);
  }
  const level = (d, year) => { const y = d.years, r = y.find((x) => x[0] === year) || y[y.length - 1]; return {wickets: r[1], runs: r[2], year: r[0]}; };

  /** Bat against bowl over so many balls in a year: the likeliest, the range for the rate, and what one such spell could bring. */
  function meet(d, bat, bowl, year, balls) {
    const l = level(d, year), out = {balls, year: l.year}, sd = {};
    for (const [i, what] of WHAT.entries()) {
      const u = bat[BAT], v = bowl[BOWL], rate = l[what] * Math.exp(d.level[what][+!!(bat[5] && bowl[6])] + (u[4 * i] + v[4 * i]) / 1000) * twist(d, bat, bowl, what), mu = rate * balls;
      sd[what] = Math.hypot(u[4 * i + 1], v[4 * i + 1]) / 1000;
      const doubt = sd[what] ** 2 + (d.scatter[what] - 1) * d.wide[what] / mu, shape = 1 / Math.max(doubt, 1e-6);
      out[what] = {rate, mu, sd: sd[what], low: rate * Math.exp(-Z * sd[what]), high: rate * Math.exp(Z * sd[what]), from: quantile(.1, mu, shape), to: quantile(.9, mu, shape), usual: l[what], twist: twist(d, bat, bowl, what)};
    }
    const a = out.runs.rate / out.wickets.rate, s = Math.hypot(sd.runs, sd.wickets);
    out.average = {rate: a, low: a * Math.exp(-Z * s), high: a * Math.exp(Z * s), usual: l.runs / l.wickets};
    return out;
  }

  /** #test+donald-bradman+shane-warne+2000+100; the format, year and balls can be left out. */
  function parse(hash) {
    let h = String(hash).replace(/^#/, '');
    try { h = decodeURIComponent(h); } catch (e) { /* as it is */ }
    const p = h.split('+').filter((s) => /^~?[a-z0-9-]+$/.test(s)), f = FORMATS.find((x) => x[1] === p[0]);
    if (f) p.shift();
    if (p.length < 2) return null;
    const year = /^\d{4}$/.test(p[2]) ? +p[2] : null, balls = BALLS.includes(+p[3]) ? +p[3] : 100;
    return {fmt: f ? f[0] : null, bat: p[0], bowl: p[1], year, balls};
  }
  const address = (s) => `#${FORMATS.find((f) => f[0] === s.fmt)[1]}+${s.bat}+${s.bowl}+${s.year}+${s.balls}`;
  /** Rows for assets/find-man.js: those who batted, or bowled, enough to be rated. */
  const rows = (d, part) => d.men.filter((m) => m[part]).map((m) => [m[0], m[1], m[2] || 0, m[3], m[4], '']);
  const man = (d, slug, part) => d.men.findIndex((m) => m[1] === slug && (!part || m[part]));

  // ---- words ----
  const num = (v) => Math.round(v).toLocaleString('en-GB'), surname = (n) => n.split(' ').slice(-1)[0];
  const times = (v) => { const r = Math.round(v * 10) / 10; return r === 1 ? 'once' : r === 2 ? 'twice' : `${r} times`; };
  const span = (a, b) => (a === b ? `${a}` : `${a} to ${b}`);
  /** Runs and dismissals together, without saying "takes … off" twice. */
  const both = (x, o) => { const p = Math.round(100 * (x - 1)), q = Math.round(100 * (o - 1)); return p && q && p > 0 === q > 0 ? (p > 0 ? `adds ${p}% to the runs and ${q}% to the dismissals` : `takes ${-p}% off the runs and ${-q}% off the dismissals`) : `${change(x, 'runs')} and ${change(o, 'dismissals')}`; };
  const change = (x, what) => { const p = Math.round(100 * (x - 1)); return p === 0 ? `leaves the ${what} as they were` : p > 0 ? `adds ${p}% to the ${what}` : `takes ${-p}% off the ${what}`; };
  /** What lies behind the two ratings. */
  function basis(d, bat, bowl, fmt) {
    const out = [], b = bat[BAT][8], w = bowl[BOWL][8], when = fmt === 'ODI' ? 'ODIs' : 'Tests';
    const old = [b && bat, w && bowl].filter(Boolean).map((m) => m[0]);
    if (old.length) out.push(`${old.join(' and ')} ${old.length > 1 ? 'are' : 'is'} measured from scorecards, because we don’t have most of ${old.length > 1 ? 'their' : 'his'} ${when} ball by ball. That makes the ranges wider.`);
    if (b === 2) out.push(`Too few of the balls ${bat[0]} faced were written down, so his scoring speed is a guess from men with his average.`);
    const h = bat[5], k = bowl[6];
    if (h && k) {
      const x = twist(d, bat, bowl, 'runs'), o = twist(d, bat, bowl, 'wickets');
      const used = fmt === 'TEST' ? both(x, o) : change(x, 'runs');
      out.push(`${bat[0]} is a ${HANDS[h]} and ${bowl[0]} bowled ${KINDS[k]}. That match-up, and how each man has done in it, ${used}.`);
    } else out.push(`We don’t have ${!h ? `${bat[0]}’s batting hand` : ''}${!h && !k ? ' or ' : ''}${!k ? `what kind of bowler ${bowl[0]} was` : ''} on file, so that isn’t allowed for.`);
    if (fmt === 'ODI') out.push('The dismissals go by the batter alone. In ODIs, adding the bowler’s wicket-taking didn’t clearly improve our forecasts.');
    return out;
  }
  /** Their real meetings. r: [bowler, balls, runs, out, matches, first, last, dismissals due, runs due] */
  function met(d, r, bat, bowl, fmt) {
    if (!r) {
      if (bat[4] < bowl[3] || bowl[4] < bat[3]) return ['They never played at the same time.'];
      return [`We have fewer than ${d.least} balls between them on file${fmt !== 'T20' && Math.min(bat[3], bowl[3]) < 2002 ? ', and hardly any from before 2002' : ''}.`];
    }
    const out = [`${bat[0]} faced ${num(r[1])} balls from ${bowl[0]} in ${r[4]} ${r[4] === 1 ? 'match' : 'matches'}, ${span(r[5], r[6])}. He made ${num(r[2])} runs and was out ${r[3] ? times(r[3]) : 'not once'}.`,
      `From their records against everyone else, we’d expect ${num(r[8])} runs and ${r[7] < 1 ? 'less than one dismissal' : `about ${Math.round(r[7])} dismissal${Math.round(r[7]) === 1 ? '' : 's'}`} off those balls.`];
    if (fmt !== 'T20' && Math.min(bat[3], bowl[3]) < 2002) out.push('Balls from before 2002 are mostly missing.');
    return out;
  }
  return {FORMATS, BALLS, BAT, BOWL, KINDS, HANDS, quantile, twist, level, meet, parse, address, rows, man, num, surname, times, span, change, basis, met};
}));
