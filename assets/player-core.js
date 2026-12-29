// The Player File: what is said about a man, and about two. No page in here, so Node can test it (scripts/test_player.js).
// Every number comes out of his record in data/player/ (scripts/player_file.py), which is copied from the other pages' own files.
(function (root) {
  'use strict';
  const LABEL = {TEST: 'Tests', ODI: 'ODIs', T20I: 'T20Is', IPL: 'IPL', T20: 'T20s'}, ONE = {TEST: 'Test', ODI: 'ODI', T20I: 'T20I', IPL: 'IPL'}, ORDER = ['TEST', 'ODI', 'T20I', 'IPL', 'T20'];
  const e = encodeURIComponent;
  const num = (n) => Math.round(n).toLocaleString('en-GB'), dec = (v, d = 1) => (Number(v.toFixed(d)) < 0 ? '−' : '') + Math.abs(v).toFixed(d);
  const plus = (v, d = 1) => (Number(v.toFixed(d)) > 0 ? '+' : '') + dec(v, d), to = (a, b, f = dec) => `${f(a)} to ${f(b)}`;
  const count = (n, one, many) => `${num(n)} ${n === 1 ? one : many || one + 's'}`;
  const pct = (p) => (p < .01 ? 'under 1%' : p > .99 ? 'over 99%' : `${Math.round(100 * p)}%`), whose = (n) => n + (/s$/.test(n) ? '’' : '’s');
  const about = (n) => { const s = n >= 2000 ? 100 : n >= 500 ? 50 : 10; return Math.round(n / s) * s; };                    // as Career Forecasts rounds
  const list = (a) => (a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`);
  const day = (d) => { const [y, m, n] = d.split('-').map(Number); return `${n} ${'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[m - 1]} ${y}`; };
  const PLACES = {2: 'opener'}, place = (p) => PLACES[p] || `No. ${p}`;
  const RECORD = {runs: 'most runs', hundreds: 'most hundreds', caps: 'most matches batted or bowled in', wickets: 'most wickets', fifers: 'most five-wicket hauls', ducks: 'most ducks', doubles: 'most double hundreds',
    average: 'highest average, 20 innings or more', nohundred: 'most runs without a hundred', yruns: 'most runs in a year', yhundreds: 'most hundreds in a year', ywickets: 'most wickets in a year',
    score: 'highest score', mruns: 'most runs in a match', spell: 'best bowling in an innings', mwickets: 'most wickets in a match'};
  const amount = (k, v) => (k === 'average' ? v.toFixed(2) : num(v) + (k === 'spell' ? ' wickets' : ''));

  /** The file his record is in: the same sum as shelf() in scripts/player_file.py. */
  function shelf(slug) { let h = 0; for (const c of slug) h = (h * 33 + c.codePointAt(0)) % 65521; return (h % 256).toString(16).padStart(2, '0'); }
  const {plain, years, small, search, parse} = root.FindMan || require('./find-man.js');

  // ---- his ratings ----
  const main = (f) => {                                                       // a second trade is shown only if it was a real part of his game
    const by = {};
    for (const r of f.r || []) (by[r[0]] = by[r[0]] || []).push(r);
    return ORDER.flatMap((k) => { const l = (by[k] || []).sort((a, b) => b[5] - a[5]); return l.filter((r, i) => !i || r[5] >= .4 * l[0][5]); });
  };
  const good = ([fmt, job, v]) => (fmt === 'TEST' ? `${dec(v)} runs ${job === 'bat' ? 'each time he’s out' : 'a wicket'}` : `${dec(Math.abs(v))} runs ${v < 0 ? 'worse' : 'better'} than average per 100 balls`);
  const trade = (r) => `${LABEL[r[0]]}, ${r[1] === 'bat' ? 'batting' : 'bowling'}`;
  const labLink = (f, r) => (r[0] === 'TEST' ? `../tests/?player=${e(f.o || f.n)}&role=${r[1]}#player` : `../white-ball/?player=${e(f.o || f.n)}&role=${r[1]}&format=${r[0]}#player`);

  const wins = (f) => { const l = ORDER.filter((k) => f.w && f.w[k]).map((k) => [k, f.w[k]]); return l.length ? {by: l, n: l.reduce((s, [, x]) => s + x[0], 0), v: l.reduce((s, [, x]) => s + x[4] + x[5], 0), half: Math.hypot(...l.map(([, x]) => x[6]))} : null; };
  const kinds = {ww1: 'The First World War', ww2: 'The Second World War'};

  /** What there is to say: [{key, title, lines, link, chart}]. Lines are plain text; nothing is said that isn't on file. */
  function facts(f) {
    const out = [], add = (key, title, lines, href, link, more) => { if (lines.length) out.push({key, title, lines, href, link, ...more}); };
    const rated = main(f), era = f.e || {}, lines = [];
    if (rated.length) lines.push(`${rated.some((r) => r[0] === 'TEST') ? 'His Test figure is what he’d average against ordinary opponents on ordinary pitches. ' : ''}${rated.some((r) => r[0] !== 'TEST') ? 'In white-ball cricket it’s runs per 100 balls, made or saved, against the average player. ' : ''}Since 2001 only.`.replace('Since 2001 only', rated.some((r) => r[0] === 'TEST') ? 'Every ball since late 2001 counts, and nothing before it' : 'Only matches with every ball on file count'));
    if (era.bat && (!era.bowl || era.bat[5] >= 1000)) lines.push(`His Test batting average of ${era.bat[2].toFixed(2)} is worth ${era.bat[3].toFixed(1)} once you allow for when he played.`);
    if (era.bowl) lines.push(`His ${count(era.bowl[5], 'Test wicket')} cost ${era.bowl[2].toFixed(2)} each: ${era.bowl[3].toFixed(1)} once you allow for when he played.`);
    add('ratings', 'How good he is', lines, rated.length ? labLink(f, rated[0]) : '../tests/', rated.length ? (rated[0][0] === 'TEST' ? 'Test cricket' : 'IPL, T20Is and ODIs') : 'Test cricket', {rated});
    const w = wins(f);
    if (w) add('wins', 'Matches he won', [`${Math.abs(w.v) < .05 ? 'His sides won about as many matches as they would have' : `His sides won about ${dec(Math.abs(w.v))} ${w.v < 0 ? 'fewer' : 'more'} matches than they would have`} with a stand-in${w.by.length === 1 ? `, in ${count(w.by[0][1][0], ONE[w.by[0][0]])}` : `: ${list(w.by.map(([k, x]) => `${dec(x[4] + x[5])} in ${count(x[0], ONE[k])}`))}`}.`,
      `Nine times in ten the true figure is ${to(w.v - w.half, w.v + w.half)}.`], f.x && f.x[2] ? `../wins/#${f.x[2]}` : '../wins/', 'Match Winners', {line: f.wy, half: w.half});
    for (const k of ORDER) {
      const c = f.f && f.f[k];
      if (!c || Math.max(c.now, c.fan[c.fan.length - 1][1]) < 500) continue;                           // Career Forecasts counts runs only
      const end = c.fan[c.fan.length - 1], l = [];
      if (c.over >= .5) l.push(`He may already be done with ${LABEL[k]}: in ${pct(c.over)} of the futures he never plays another.`);
      else {
        l.push(`He has ${num(c.now)} ${ONE[k]} runs and is likely to finish with about ${num(about(end[1]))}. Four times in five it’s ${num(about(end[0]))} to ${num(about(end[2]))}.`);
        if (c.marks) l.push(`${list(c.marks.map(([m, p]) => `${pct(p)} to reach ${num(m)}`))}.`.replace(/^./, (x) => x.toUpperCase()));
        for (const [side, who, v, p] of c.rec || []) if (who !== f.n && (side === 'World' || !c.rec.some((r) => r[0] === 'World' && r[1] === who))) l.push(`${pct(p).replace(/^u/, 'U')} to pass ${who}${/s$/.test(who) ? '’' : '’s'} ${side === 'World' ? 'world' : side} record of ${num(v)}.`);
      }
      const at = f.x && f.x[8] && f.x[8].find((x) => x[0].toUpperCase() === k);
      add(`career-${k}`, `What’s next: ${LABEL[k]}`, l, at ? `../careers/?f=${at[0]}&p=${e(at[1])}` : '../careers/', 'Career Forecasts', c.over >= .5 ? {} : {fan: c});
    }
    if (f.rb) add('records', f.rb.length > 1 ? 'Records he holds' : 'A record he holds', f.rb.map(([k, key, v, p, by]) => `${LABEL[k].replace(/s$/, '')}: ${k === 'IPL' ? RECORD[key].replace('in a year', 'in a season') : RECORD[key]}, ${amount(key, v)}.${p == null ? '' : ` ${pct(p).replace(/^./, (x) => x.toUpperCase())} chance it falls by ${by}.`}`), '../records/', 'The Record Book');
    if (f.tw) {
      const [g, ...men] = f.tw, r = 1 - men[0][5], rare = r < .00015 ? '1 pair in 10,000 is this close' : r > .1 ? `${Math.round(100 * r)} pairs in 100 are this close` : `1 pair in ${num(+(1 / r).toPrecision(1 / r < 100 ? 2 : 1))} is this close`;
      add('twins', 'Who he plays like', [`${r > .1 ? 'Nobody is much like him. ' : ''}His nearest twin as ${g.startsWith('odi') ? 'an ODI' : 'a Test'} ${g.endsWith('bat') ? 'batter' : 'bowler'} is ${men[0][1]} (${men[0][2]}, ${years(men[0][3], men[0][4])}). ${rare[0].toUpperCase()}${rare.slice(1)}.`,
        ...(men[1] ? [`Then ${list(men.slice(1).map((m) => `${m[1]} (${years(m[3], m[4])})`))}.`] : [])], `../twins/#${g}/${f.id}`, 'Cricket Twins', {men: men.filter((m) => m[0]).map((m) => [m[0], m[1]])});
    }
    if (f.g) {
      const [p, inns, mid, lo, hi, runs, usual] = f.g, w100 = Math.round(100 * Math.abs(mid)), s = (v) => plus(100 * v, 0) + '%';
      add('start', 'How he starts in T20s', [w100 ? `He’s ${w100}% ${mid < 0 ? 'less' : 'more'} likely than average to be out on any ball (${s(lo)} to ${s(hi)}), over ${count(inns, 'innings', 'innings')}.` : `He’s as likely as the average batter to be out on any ball (${s(lo)} to ${s(hi)}), over ${count(inns, 'innings', 'innings')}.`,
        `As he walks in he has about ${num(runs)} runs coming. The average ${place(p)} has ${num(usual)}.`], `../getting-in/?p=${e(f.o || f.n)}`, 'Getting In');
    }
    if (f.p) {
      const l = Object.entries(f.p).sort((a, b) => b[1][0] - a[1][0] || b[1][3] - a[1][3]).slice(0, 3).map(([k, [n, want, did, free, over]]) => {
        const at = k.indexOf('-'), one = ONE[k.slice(0, at)], team = k.slice(at + 1).replace(/-/g, ' ');
        return `${n ? `${team} picked him for ${count(n, one)}. The numbers put him at ${plus(want)} runs a match against the usual man in his role, and he made ${plus(did)}.` : `${team} never picked him for ${one}s.`}` +
          (free ? ` He missed ${count(free, one)} while playing elsewhere, and the numbers ${over ? `had him above a man picked in his role for ${over === free ? 'all of them' : num(over)}` : 'never had him above a man picked in his role'}.` : '');
      });
      add('picks', 'What the selectors did', l, f.x && f.x[3] ? `../selectors/#${f.x[3]}` : '../selectors/', 'The Selectors');
    }
    if (f.s) {
      const [y, age, ints, p, lo, hi, next, star] = f.s.rows[0];
      add('scout', 'Did anyone see him coming?', [`In January ${Math.floor(y)}, aged ${Math.floor(age)} with ${count(ints, 'international')}, the forecast gave him a ${p < 1 ? 'less than 1' : p}% chance of a long career (${lo} to ${hi}).`,
        ...(next == null ? [] : [y > f.s.marked ? `He has played ${next} since.` : `He played ${next} in the next five years${star === 1 ? ' and became a star' : next >= 30 ? ', so he lasted' : ''}.`])], `../scout/#${f.id}`, 'The Scout');
    }
    for (const g of f.l || []) {
      const what = [['R', 'runs'], ['W', 'wickets']].filter(([k]) => g[k]), at = {R: g.tot[0], W: g.tot[1]};
      add('lost', 'The years he missed', [`${kinds[g.kind] || g.why || 'Out of the side'}, ${years(g.a, g.b)}. ${list(what.map(([k, w]) => `He might have ${k === 'R' ? 'made' : 'taken'} about ${num(g[k][1])} more Test ${w} (${num(g[k][0])} to ${num(g[k][2])}), on top of his ${num(at[k])}`))}.`], `../lost-years/#${f.id}`, 'The Lost Years');
    }
    const drama = [], match = (m) => ({id: m[0], text: `${m[1]} v ${m[2]}`, more: `${m[4]}. ${m[5]}, ${day(m[3])}`});
    if (f.b) for (const job of ['bat', 'bowl']) if (f.b[job]) {
      const b = f.b[job], how = b[2] ? `got ${b[3]} out` : `hit ${['', 'one', 'two', 'three', 'four', 'five', 'six'][b[1]] || b[1]} off ${b[3]}`, p = (v) => (v <= 0 || v >= 100 ? `${Math.round(v)}%` : v < 1 ? 'under 1%' : v > 99 ? 'over 99%' : `${Math.round(v)}%`);
      drama.push({id: b[7], text: `He ${how}: ${p(b[4])} to ${p(b[5])}`, more: `His biggest ball with the ${job === 'bat' ? 'bat' : 'ball'}, by his side’s chance of winning. ${b[8]} v ${b[9]}, ${b[12]}, ${day(b[10])}`});
    }
    if (f.m) for (const m of f.m.slice(1)) drama.push({...match(m), side: `${(m[7] / 100).toFixed(1)}×`, sub: 'the usual swing'});
    if (drama.length) add('matches', 'His biggest matches', [f.m ? `The matches that swung most, of ${num(f.m[0])} he batted or bowled in that we can follow ball by ball${f.b ? ', and the balls that turned one' : ''}.` : 'The ball he did most to win a match with.'], '../greatest-matches/', 'The Greatest Matches', {matches: drama});
    if (f.gr) add('grounds', 'What the grounds did for him', f.gr.sort((a, b) => ORDER.indexOf(a[0]) - ORDER.indexOf(b[0])).map(([k, job, n, was, fair, half, ground, share]) => {
      const d = job === 'bat' ? 1 : 2;
      return `${LABEL[k]}, ${job === 'bat' ? 'batting' : 'bowling'}: ${was.toFixed(d)} runs ${job === 'bat' ? 'per 100 balls' : 'an over'}, ${was.toFixed(d) === fair.toFixed(d) ? 'the same' : `and ${fair.toFixed(d)}`} on ordinary grounds (±${half.toFixed(d)}). The ground he used most is ${ground}, ${share}% of his balls.`;
    }), '../grounds/', 'The Ground Report');
    return out;
  }
  const more = (f) => (f.x && f.x[6] ? [{href: `../one-cricket/?p=${e(f.o || f.n)}`, text: 'How he’d bowl in any format'}] : []);
  /** The line under his name. */
  function line(f) {
    const got = ORDER.map((k) => (f.c && f.c[k]) || (f.w && f.w[k])).filter(Boolean), from = Math.min(...got.map((r) => r[1])), last = Math.max(...got.map((r) => r[2]));
    return [list(f.t) || 'T20 leagues', got.length ? years(from, last) : ''].filter(Boolean).join(', ');
  }
  /** What our files lack of him: they hold a fifth of Afghanistan's T20Is and few of its latest Tests and ODIs. */
  const lacks = (f) => {
    if (!(f.t || []).includes('Afghanistan')) return '';
    const last = Math.max(0, ...['c', 'w'].flatMap((k) => Object.entries(f[k] || {}).filter(([x]) => x !== 'IPL').map(([, x]) => x[2])));
    return `We have only about a fifth of Afghanistan’s T20Is${last >= 2024 ? ', and few of its latest Tests and ODIs' : ''}. So ${whose(f.n)} T20I figures here are far from his whole career${last >= 2024 ? ', and the others may be short' : ''}.`;
  };
  /** His plain record, for the table at the top: [format, matches, runs, average, wickets, average]. */
  const record = (f) => ORDER.filter((k) => f.c && f.c[k]).map((k) => { const c = f.c[k]; return [LABEL[k], c[0], c[3], c[4], c[5], c[6]]; });

  // ---- two men ----
  const call = (a, b, ha, hb, low) => { const d = a - b; return Math.abs(d) <= Math.hypot(ha, hb) ? 0 : (d > 0) !== !!low ? 1 : 2; };       // 0: too close to call
  /** Format by format, and only what both have: [{fmt, rows: [{what, a, b, ra, rb, who}]}], with what stands in the way of comparing them. */
  function compare(f, g) {
    const parts = [], notes = [], had = (x) => ORDER.filter((k) => (x.w && x.w[k]) || (x.c && x.c[k]) || (x.r || []).some((r) => r[0] === k));
    for (const k of ORDER) {
      const rows = [], a = f.w && f.w[k], b = g.w && g.w[k], r1 = main(f).filter((r) => r[0] === k), r2 = main(g).filter((r) => r[0] === k), c1 = f.c && f.c[k], c2 = g.c && g.c[k];
      if (c1 && c2) rows.push({what: 'Matches', a: num(c1[0]), b: num(c2[0])}, {what: 'Years', a: years(c1[1], c1[2]), b: years(c2[1], c2[2])});
      if (a && b) {
        const [x, y] = [a, b].map((w) => ({v: 100 * (w[4] + w[5]) / w[0], h: 100 * w[6] / w[0]}));
        rows.push({what: 'Wins he was worth, per 100 matches', a: dec(x.v), b: dec(y.v), ra: to(x.v - x.h, x.v + x.h), rb: to(y.v - y.h, y.v + y.h), who: call(x.v, y.v, x.h, y.h)});
      }
      for (const p of r1) for (const q of r2) if (p[1] === q[1]) rows.push({what: `${p[1] === 'bat' ? 'Batting' : 'Bowling'} rating${k === 'TEST' ? ' since 2001' : ''}`, a: k === 'TEST' ? dec(p[2]) : plus(p[2]), b: k === 'TEST' ? dec(q[2]) : plus(q[2]), ra: to(p[3], p[4]), rb: to(q[3], q[4]),
        who: call(p[2], q[2], (p[4] - p[3]) / 2, (q[4] - q[3]) / 2, k === 'TEST' && p[1] === 'bowl')});
      if (k === 'TEST') for (const [job, what] of [['bat', 'Batting average, allowing for his era'], ['bowl', 'Bowling average, allowing for his era']]) if (f.e && g.e && f.e[job] && g.e[job]) rows.push({what, a: f.e[job][3].toFixed(1), b: g.e[job][3].toFixed(1), who: null});
      if (rows.some((r) => 'who' in r)) parts.push({fmt: LABEL[k], rows});
    }
    const ha = had(f), hb = had(g), only = (x, y, n) => { const l = x.filter((k) => !y.includes(k)); if (l.length) notes.push(`Only ${n} has figures in ${list(l.map((k) => (k === 'IPL' ? 'the IPL' : LABEL[k])))}.`); };
    only(ha, hb, f.n); only(hb, ha, g.n);
    const span = (x) => { const t = ORDER.map((k) => x.c && x.c[k]).filter(Boolean); return t.length ? [Math.min(...t.map((r) => r[1])), Math.max(...t.map((r) => r[2]))] : null; }, s = span(f), t = span(g);
    if (s && t && (s[0] > t[1] || t[0] > s[1])) notes.unshift('They never played at the same time. Each is measured against his own era, so this says who stood further above it, not who would win if they met.');
    for (const x of [f, g]) if (lacks(x)) notes.push(lacks(x));
    if (!parts.length) notes.push('There’s no format where both have figures we can set side by side.');
    return {parts, notes};
  }
  root.PlayerCore = {LABEL, shelf, search, small, parse, facts, main, trade, good, line, lacks, record, compare, more, wins, about, num, dec, plus, to, whose, plain, years};
  if (typeof module !== 'undefined') module.exports = root.PlayerCore;
}(typeof window !== 'undefined' ? window : globalThis));
