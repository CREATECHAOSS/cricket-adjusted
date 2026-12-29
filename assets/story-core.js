// Career Stories: a man's career in words, from his figures alone. No page in here, so Node can test it (scripts/test_stories.js).
// f is his record in data/player/ (scripts/player_file.py), s is what scripts/stories.py adds in data/stories/. Every sentence is chosen by what is true of him.
// A peak or a low is only called one if s says we can be sure of it (scripts/story_form.py). Anything else is told as figures.
(function (root) {
  'use strict';
  const ORDER = ['TEST', 'ODI', 'T20I', 'IPL'], ONE = {TEST: 'Test', ODI: 'ODI', T20I: 'T20I', IPL: 'IPL match'}, MANY = {TEST: 'Tests', ODI: 'ODIs', T20I: 'T20Is', IPL: 'IPL matches'};
  const NUMBER = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'], MONTH = 'January February March April May June July August September October November December'.split(' ');
  const num = (n) => Math.round(n).toLocaleString('en-GB'), word = (n) => NUMBER[n] || num(n), dec = (v, d = 1) => (Number(v.toFixed(d)) < 0 ? '−' : '') + Math.abs(v).toFixed(d);
  const games = (n, k) => `${word(n)} ${n === 1 ? ONE[k] : MANY[k]}`, some = (n, one, many) => `${word(n)} ${n === 1 ? one : many || one + 's'}`;
  const list = (a) => (a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`), cap = (t) => t[0].toUpperCase() + t.slice(1);
  const nth = (n) => n + (n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th'), year = (d) => Number(d.slice(0, 4)), when = (d) => `${MONTH[Number(d.slice(5, 7)) - 1]} ${d.slice(0, 4)}`;
  const the = (side) => (/^(West Indies|Netherlands|United Arab Emirates|United States of America|ICC World XI|Asia XI|Africa XI)$/.test(side) ? 'the ' : '') + side;
  /** From one day to another, in as few words as it takes. */
  const span = (a, b) => (a.slice(0, 7) === b.slice(0, 7) ? `in ${when(a)}` : year(a) === year(b) ? `in ${year(a)}` : `from ${year(a)} to ${year(b)}`);
  const average = (g) => (g[2] ? g[1] / g[2] : null), about = (n) => { const s = n >= 2000 ? 100 : n >= 500 ? 50 : 10; return Math.round(n / s) * s; };
  /** What he did in some matches: runs at an average, or wickets at one. */
  const haul = (job, g) => (job === 'bat' ? `${some(g[1], 'run')}${g[2] ? ` at ${average(g).toFixed(1)}` : ' without being out'}` : g[2] ? `${some(g[2], 'wicket')} at ${average(g).toFixed(1)}` : `no wickets for ${num(g[1])}`);
  const worth = (v) => (Math.abs(v) < .05 ? 'no better or worse than the average man' : `${dec(Math.abs(v))} runs a match ${v < 0 ? 'worse' : 'better'} than the average man`);

  const years = (a, b) => (a === b ? `${a}` : `${a}–${String(a).slice(0, 2) === String(b).slice(0, 2) ? String(b).slice(2) : b}`);

  /** The two sides of a stretch, in the measure that shows the gap: averages in a Test if they tell the same tale, else runs a match against the average man. */
  function sides(job, c, low) {
    const k = c[6], a = c[4][k], b = c[5][k], x = average(a), y = average(b), up = (job === 'bat') !== low;
    if (k === 'TEST' && x && y && (up ? x > 1.08 * y : y > 1.08 * x)) return {text: `${job === 'bat' ? 'averaged' : 'took his wickets at'} ${x.toFixed(1)}`, rest: y.toFixed(1), n: a[0], k, ratio: up ? x / y : y / x};
    return {text: `was ${worth(a[4])}`, rest: Math.abs(b[4]) < .05 ? 'level with him' : `${dec(Math.abs(b[4]))} ${b[4] < 0 ? 'worse' : 'better'}`, n: a[0], k, ratio: 0};
  }

  function tell(f, s) {
    const [k, job] = s.m, main = s.t[job][k], also = Object.keys(s.t).find((j) => j !== job), w = s.w || {}, side = list((f.t || []).map(the)), first = s.y[0][0], last = s.y[s.y.length - 1][0];
    const c = f.c && f.c[k], n = Math.max(main[0], c ? c[0] : f.w && f.w[k] ? f.w[k][0] : 0), from = c ? c[1] : first, to = c ? c[2] : last, fc = f.f && f.f[k], on = !!fc && fc.over < .5 && to >= fc.cut - 1;
    const day = s.d[job], out = [], para = (...l) => { const t = l.filter(Boolean).join(' '); if (t) out.push(t); }, keeper = w.k >= .5, both = !!also;
    const best = (j, lead) => { const d = s.d[j]; return d ? `${lead} ${j === 'bat' && !/off|&/.test(d[4]) ? 'an innings of ' : ''}${d[4].replace('&', 'and')} against ${the(d[2])} at ${d[3]} in ${when(d[1])}${d[5] ? `, ${{won: 'in a win', lost: 'and his side still lost', drew: 'in a draw', tied: 'in a tie'}[d[5]]}` : ''}.` : ''; };
    const other = ORDER.filter((q) => q !== k).map((q) => [q, (f.c && f.c[q] && f.c[q][0]) || (f.w && f.w[q] && f.w[q][0]) || Math.max(0, ...Object.values(s.t).map((t) => (t[q] ? t[q][0] : 0)))]).filter((q) => q[1]);

    // ---- a handful of matches: say what they were ----
    if (n < 10 || main[0] < 5) {
      const got = [c && c[3] ? `${some(c[3], 'run')}${c[4] ? ` at ${c[4].toFixed(1)}` : ''}` : !c && s.t.bat && s.t.bat[k] ? haul('bat', s.t.bat[k]) : '', c && c[5] ? `${some(c[5], 'wicket')} at ${c[6].toFixed(1)}` : !c && s.t.bowl && s.t.bowl[k] ? haul('bowl', s.t.bowl[k]) : ''].filter(Boolean);
      if (n === 1) para(`He played one ${ONE[k]}${side && k !== 'IPL' ? ` for ${side}` : ''}${day ? `, against ${the(day[2])} at ${day[3]} in ${when(day[1])}` : ` in ${from}`}.`, got.length ? `It brought ${list(got)}${day && day[5] ? `, ${{won: 'in a win', lost: 'in a defeat', drew: 'in a draw', tied: 'in a tie'}[day[5]]}` : ''}.` : '');
      else para(`He played ${games(n, k)}${side && k !== 'IPL' ? ` for ${side}` : ''}, ${from === to ? `${n === 2 ? 'both' : 'all'} in ${from}` : `${on ? 'since' : 'between'} ${from}${on ? '' : ` and ${to}`}`}${got.length ? `, for ${list(got)}` : ''}.`, day && best(job, `The best of ${n === 2 ? 'the two' : 'them'} was`));
      const more = other.length ? `He also played ${list(other.map((q) => games(q[1], q[0])))}.` : '';
      para(more, n === 1 && !other.length ? 'One match can’t say how good he was.' : `That’s too little to tell a good ${job === 'bat' ? 'batter' : 'bowler'} from a lucky one, or a poor one from an unlucky one.`);
      return {paras: out, sure: false};
    }

    // ---- who he was, and how he began ----
    const role = keeper ? `kept wicket${w.p <= 2 ? ' and opened the batting' : w.p <= 8 && job === 'bat' ? ` and batted at No. ${w.p}` : ''}` : both ? `batted${w.p <= 2 ? ' at the top of the order' : w.p ? ` at No. ${w.p}` : ''} and bowled${w.b ? ` ${w.b === 'Spin' ? 'spin' : 'seam'}` : ''}` : job === 'bat' ? (w.p && w.p <= 2 ? 'opened the batting' : w.p ? `batted at No. ${w.p}` : 'batted') : w.b ? `bowled ${w.b === 'Spin' ? 'spin' : 'seam'}` : 'bowled';
    let begin = '';
    if (s.s && average(s.s[0]) != null) {
      const [g, usual] = s.s, r = job === 'bat' ? average(g) / usual : usual / average(g), them = `a newcomer of his time averaged ${usual.toFixed(1)}`;
      begin = r >= 1.6 ? `He started with a rush: ${haul(job, g)} in his first ten, when ${them}.` : r >= 1.15 ? `His first ten brought ${haul(job, g)}, and ${them}.` : r > .85 ? `He began much as newcomers did, with ${haul(job, g)} in his first ten.` : r > .55 ? `His first ten were lean: ${haul(job, g)}, when ${them}.` : `The start was grim: his first ten brought only ${haul(job, g)}, when ${them}.`;
    }
    para(`He ${role} ${side && k !== 'IPL' ? `for ${side} ` : ''}in ${games(n, k)}, ${from === to ? `all in ${from}` : on ? `starting in ${from}` : `from ${from} to ${to}`}${other.length ? `, and played ${list(other.map((q) => games(q[1], q[0])))} too` : ''}.`, begin);

    // ---- his peak and his low, if we can be sure ----
    const chapters = (j) => {
      const [p, l] = (s.c && s.c[j]) || [0, 0], out2 = [], P = p && p[0] ? p : 0, L = l && l[0] ? l : 0, craft = also ? (j === 'bat' ? 'with the bat' : 'with the ball') : '', all = Object.values(s.t[j]).reduce((t, g) => t + g[0], 0);
      const start = (c2) => year(c2[1]) <= Math.min(...Object.keys(s.t[j]).map(() => first)) + 1, end = (c2) => !c2[7] || c2[7][0] < 5;
      const told = (c2, low) => { const q = sides(j, c2, low); return `he ${q.text} in ${games(q.n, q.k)}, against ${q.rest} in the rest`; };
      const one = P && L && L[7] && P[1] >= L[2];
      if (P && L && P[3] + L[3] === all && P[6] === L[6]) {                    // one line drawn through his career: say it once
        const [a, b] = P[1] < L[1] ? [P, L] : [L, P], p1 = sides(j, a, a === L), p2 = sides(j, b, b === L);
        out2.push(`${a === P ? `He was never as good${craft ? ' ' + craft : ''} after ${year(a[2])}` : `He became a better ${j === 'bat' ? 'batter' : 'bowler'} in ${year(b[1])}`}, and it’s more than luck. Up to then he ${p1.text} in ${games(p1.n, p1.k)}; from then on he ${p2.text} in ${games(p2.n, p2.k)}.`);
      } else if (one) out2.push(`He got better${craft ? ' ' + craft : ''}, and by more than luck. ${cap(span(L[1], L[2]))} ${told(L, true)}.`, `Then came his peak, ${span(P[1], P[2])}: ${told(P, false)}.`);
      else if (P && L) {
        out2.push(`His peak${craft ? ' ' + craft : ''} came ${start(P) ? 'at once' : span(P[1], P[2])}: ${start(P) ? `${span(P[1], P[2])} ` : ''}${told(P, false)}.`,
          `${end(L) ? (on ? 'He has not been the same since' : 'It didn’t last') : 'A slump followed'}. ${cap(span(L[1], L[2]))} ${told(L, true)}.`);
      } else if (P) out2.push(start(P) ? `He was at his best${craft ? ' ' + craft : ''} from the start. ${cap(span(P[1], P[2]))} ${told(P, false)}.` : end(P) ? `He ${on ? 'has saved' : 'saved'} the best${craft ? ' ' + craft : ''} for last. ${cap(span(P[1], P[2]))} ${told(P, false)}.` : `His peak${craft ? ' ' + craft : ''} ran ${span(P[1], P[2])}, when ${told(P, false)}.`);
      else if (L) out2.push(start(L) ? `He took time to arrive${craft ? ' ' + craft : ''}. ${cap(span(L[1], L[2]))} ${told(L, true)}.` : end(L) ? `He faded${craft ? ' ' + craft : ''}. ${cap(span(L[1], L[2]))} ${told(L, true)}.` : `He had a slump${craft ? ' ' + craft : ''} ${span(L[1], L[2])}, when ${told(L, true)}.`);
      if (L && !end(L) && !(P && P[1] >= L[2]) && L[7][0] >= 8) { const g = L[7], a = L[4][L[6]]; if (g[4] > a[4]) out2.push(`He came back from it: ${haul(j, g)} in the ${games(g[0], L[6])} after.`); }
      if (!P && !L && p && p[4][p[6]][0] >= 10 && j === job) {
        const q = sides(j, p, false), size = p[3] / all, place = start(p) ? 'early' : end(p) ? 'late' : '';
        out2.push(q.ratio >= 1.6 ? `One stretch looks like a peak: ${span(p[1], p[2])} ${told(p, false)}. But scores swing so much from match to match that luck can do that, so we don’t call it one.` :
          size > .45 ? `The better part of his career was the ${place === 'early' ? 'first' : place === 'late' ? 'last' : 'middle'} of it, ${span(p[1], p[2])}, when ${told(p, false)}. That gap is no bigger than luck can make.` :
            place ? `His best figures came ${place}: ${span(p[1], p[2])} ${told(p, false)}. It could be luck, so we don’t call it a peak.` : `His best spell of form was ${span(p[1], p[2])}, when ${told(p, false)}. We can’t tell that from luck.`);
      } else if (!P && !L && j === job) out2.push(all < 30 ? 'That’s too few matches to tell a peak or a slump from ordinary luck.' : 'No part of his career stands out from the rest by more than luck.');
      return out2.join(' ');
    };
    let stand = '';
    if (s.r && s.r[3] >= 8) {
      const [, , at, of, who] = s.r, named = s.c && s.c[job] && s.c[job][0] && s.c[job][0][0], act = job === 'bat' ? 'batted' : 'bowled', time = named ? 'In those years' : 'In his time';
      const them = `the ${word(of)} men who ${act} in at least half as many ${MANY[k]}`;
      stand = at === 1 ? `${time} nobody did better, of ${them}.` : at <= 3 ? `${time} only ${list(who)} did better, of ${them}.` : at <= of / 3 ? `${time} he ranked ${nth(at)} of ${them}.` : at <= of * 2 / 3 ? `That made him a middling ${job === 'bat' ? 'batter' : 'bowler'} for his time: ${nth(at)} of ${them}.` : `${time} most did better: he was ${nth(at)} of ${them}.`;
    }
    para(chapters(job), stand);

    // ---- his other trade, his best day, the gaps ----
    if (also) { const l = s.t[also], q = l[k] ? k : ORDER.find((x) => l[x]); para(`With the ${also === 'bat' ? 'bat' : 'ball'} he ${also === 'bat' ? 'made' : 'took'} ${haul(also, l[q])}${q === k ? '' : ` in ${games(l[q][0], q)}`}.`, chapters(also), best(also, 'His best match there was')); }
    const sum = f.w ? ORDER.reduce((t, q) => (f.w[q] ? [t[0] + f.w[q][4] + f.w[q][5], Math.hypot(t[1], f.w[q][6])] : t), [0, 0]) : null;
    const wins = sum && Math.abs(sum[0]) > sum[1] ? sum[0] >= 10 ? `He won matches: about ${num(sum[0])} more over his career than his sides would have won with a stand-in.` : sum[0] > 0 ? `All told he was worth about ${dec(sum[0])} extra wins to his sides, next to a stand-in.` : `His sides would have won about ${dec(-sum[0])} more matches with a stand-in.` : '';
    let away = '';
    const war = (f.l || []).find((x) => /^ww/.test(x.kind)), ban = (f.l || []).find((x) => /^(Banned|South Africa shut|Zimbabwe out)/.test(x.why));      // cricket's own reasons only
    if (war) away = `The ${war.kind === 'ww1' ? 'First' : 'Second'} World War took ${Math.max(war.a, war.kind === 'ww1' ? 1914 : 1939)} to ${war.b} from him.`;
    else if (ban) away = `The game was closed to him ${ban.a === ban.b ? `in ${ban.a}` : `from ${ban.a} to ${ban.b}`}: ${(ban.why[0] === 'B' ? 'b' : ban.why[0]) + ban.why.slice(1).split(/; he | and dealings/)[0]}.`;
    else if (s.g) { const y = Math.round((new Date(s.g[1]) - new Date(s.g[0])) / 31557600000); away = `He went ${word(y)} years without ${/^[OI]/.test(ONE[k]) ? 'an' : 'a'} ${ONE[k]}, from ${when(s.g[0])} to ${when(s.g[1])}, while his side played ${num(s.g[2])}.`; }
    para(best(job, also ? `With the ${job === 'bat' ? 'bat' : 'ball'} his best match was` : job === 'bat' ? 'His best match was' : 'His best bowling was'), wins, away);

    // ---- who he was like, and how it ended or may ----
    const twin = f.tw && 1 - f.tw[1][5] <= .02 ? f.tw[1] : null;
    let close = '';
    if (on) { const q = fc.fan[fc.fan.length - 1]; if (q[1] >= 500 && job === 'bat') close = `He has ${num(fc.now)} ${k === 'IPL' ? 'IPL' : ONE[k]} runs, and is likely to finish with about ${num(about(q[1]))}.`; }
    else if (fc && fc.over >= .5) close = `His ${MANY[k]} may already be over.`;
    if (!on && s.e && average(s.e) != null && average(main) != null && to < 2026 && main[0] >= 25) {
      const r = job === 'bat' ? average(s.e) / average(main) : average(main) / average(s.e);
      close = [r >= 1.35 ? `He finished strongly: his last ten brought ${haul(job, s.e)}.` : r <= .65 ? `The end was lean: ${haul(job, s.e)} in his last ten, against ${average(main).toFixed(1)} over his career.` : `His last ten brought ${haul(job, s.e)}, against ${average(main).toFixed(1)} over his career.`, close].filter(Boolean).join(' ');
    }
    para(twin && (() => {
      const [, name, team, a, b] = twin, he = `${name} (${team}, ${years(a, b)})`, own = (f.t || []).includes(team), what = f.tw[0].endsWith('bat') ? 'batted' : 'bowled', odi = f.tw[0].startsWith('odi') ? ' in ODIs' : '';
      return a > to ? `The man who ${what} most like him${odi} came later: ${he}.` : b < from ? `He ${what}${odi} most like a man from before his time, ${he}.` : own ? `The man who ${what} most like him${odi} was on his own side, ${name}.` : `Of all sides, the closest to how he ${what}${odi} was ${he}.`;
    })(), close);
    return {paras: out, sure: Object.values(s.c || {}).some((v) => v.some((x) => x && x[0]))};
  }

  /** For the chart: years of his main format, and the stretches to mark on it. */
  function chart(s) {
    const [k, job] = s.m, marks = ((s.c && s.c[job]) || []).map((c, i) => c && c[0] ? {name: i ? 'Low' : 'Peak', from: c[1], to: c[2], v: c[4][k] ? c[4][k][4] : null} : null).filter(Boolean);
    return {k, job, years: s.y, marks, all: s.t[job][k][4], unit: `${job === 'bat' ? 'Batting' : 'Bowling'} in ${MANY[k]}`};
  }
  root.StoryCore = {tell, chart, MANY};
  if (typeof module !== 'undefined') module.exports = root.StoryCore;
}(typeof window !== 'undefined' ? window : globalThis));
