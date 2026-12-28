// Ask Cricket, the counting: unpacks the balls (scripts/ask_data.py says how they are packed) and answers a question already read into parts by ask-read.js.
(function (root) {
  'use strict';
  const FULL = new Set(['Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan', 'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe']);
  const T20 = ['T20I', 'IPL', 'BBL', 'PSL', 'CPL', 'NTB', 'SMA', 'SAT', 'ILT', 'MLC', 'BPL', 'LPL'], NATIONAL = ['TEST', 'ODI', 'T20I'];
  const PHASE = {T20: {powerplay: '1-6', middle: '7-15', death: '16-20'}, ODI: {powerplay: '1-10', middle: '11-40', death: '41-50'}, TEST: {}};
  const KIND = {spin: [3, 4, 5, 6], pace: [1, 2], 'left-arm_pace': [2], 'right-arm_pace': [1], 'off-spin': [3], 'leg-spin': [4], 'left-arm_spin': [5, 6]};
  const KINDS = ['Kind not on file', 'Right-arm pace', 'Left-arm pace', 'Off spin', 'Leg spin', 'Left-arm spin', 'Left-arm wrist spin'];
  const HOW = {bowled: 1, caught: 2, lbw: 3, stumped: 4, hit_wicket: 5, run_out: 6};
  const ASIA = new Set(['India', 'Pakistan', 'Sri Lanka', 'Bangladesh', 'UAE', 'Afghanistan', 'Nepal', 'Oman', 'Malaysia', 'Singapore', 'Hong Kong', 'Thailand', 'Qatar', 'Kuwait', 'Bahrain']);
  // what can be counted. better: which way is good. ratio: [top, bottom, times]. one: a single performance, not a career
  const WHAT = {
    runs: {job: 'bat', better: 1}, avg: {job: 'bat', better: 1, ratio: ['r', 'o', 1]}, sr: {job: 'bat', better: 1, ratio: ['k', 'b', 100]}, hs: {job: 'bat', better: 1, one: 1},
    hundreds: {job: 'bat', better: 1}, fifties: {job: 'bat', better: 1}, sixes: {job: 'bat', better: 1}, fours: {job: 'bat', better: 1}, ducks: {job: 'bat', better: 1}, balls: {job: 'bat', better: 1}, innings: {job: 'bat', better: 1}, outs: {job: 'bat', better: 1},
    isix: {job: 'bat', better: 1, one: 1}, ifour: {job: 'bat', better: 1, one: 1},
    dot: {job: 'bat', better: -1, ratio: ['d', 'b', 100]}, bpct: {job: 'bat', better: 1, ratio: ['e', 'b', 100]}, fast50: {job: 'bat', better: -1, one: 1}, fast100: {job: 'bat', better: -1, one: 1},
    wkts: {job: 'bowl', better: 1}, bavg: {job: 'bowl', better: -1, ratio: ['r', 'o', 1]}, econ: {job: 'bowl', better: -1, ratio: ['k', 'b', 6]}, bsr: {job: 'bowl', better: -1, ratio: ['b', 'q', 1]}, bbi: {job: 'bowl', better: 1, one: 1},
    fivefors: {job: 'bowl', better: 1}, bdot: {job: 'bowl', better: 1, ratio: ['d', 'b', 100]}, maidens: {job: 'bowl', better: 1},
    matches: {job: 'both', better: 1}, stand: {job: 'pair', better: 1, one: 1},
    total: {job: 'team', better: 1, one: 1}, chase: {job: 'team', better: 1, one: 1}, defended: {job: 'team', better: 1, one: 1}, wins: {job: 'team', better: 1}, winpct: {job: 'team', better: 1},
  };
  const kindOfGame = (c) => (c === 'TEST' || c === 'ODI' ? c : 'T20');
  const comps = (fmt) => (!fmt ? NATIONAL : fmt === 'T20' ? T20 : [fmt]);

  /** The balls of one file, as arrays: who faced, who was with him, who bowled, the over, the code, where he came in. */
  function unpack(D) {
    const N = [...D.b].length, S = new Uint16Array(N), O = new Uint16Array(N), W = new Uint16Array(N), V = new Uint16Array(N), C = new Uint16Array(N), P = new Uint8Array(N), Q = new Uint8Array(N), L = new Uint8Array(N);
    const code = new Map([...D.chars].map((c, i) => [c, i])), K = D.codes, runs = K.map((c) => Math.floor(c[0])), n = D.inns.game.length, start = new Int32Array(n + 1);
    let t = 0;
    for (const c of D.b) C[t++] = code.get(c);
    let f = 0, nf = D.fix.length ? D.fix[0] : -1, e = 0, ne = D.ends.length ? D.ends[0] : -1, v = 0;
    t = 0;
    for (let i = 0; i < n; i++) {
      const came = D.came[i], end = t + D.inns.balls[i];
      let a = 0, b = 1, seen = 2, over = 0, legal = 0, first = true, bowler = 0;
      start[i] = t;
      for (; t < end; t++) {
        if (first) { bowler = D.overs[v++]; legal = 0; first = false; }
        while (t === nf) { a = D.fix[f + 1]; b = D.fix[f + 2]; f += 3; nf = f < D.fix.length ? t + D.fix[f] : -1; }
        let flip = false;
        while (t === ne) { if (D.ends[e + 1] < 0) flip = true; else bowler = D.ends[e + 1]; e += 2; ne = e < D.ends.length ? t + D.ends[e] : -1; }
        seen = Math.max(seen, a + 1, b + 1);
        const k = K[C[t]], ok = !k[1] && !k[2];
        S[t] = came[a]; O[t] = came[b]; W[t] = bowler; V[t] = over; P[t] = a + 1; Q[t] = b + 1;
        if (ok) legal++;
        const last = (legal === 6 && ok) !== flip;
        L[t] = last ? 1 : 0;
        const ran = (k[0] === 1 || k[0] === 3 || k[0] === 5 ? k[0] : 0) + k[3] + Math.max(k[1] - 1, 0);
        if (k[4]) { if (k[5]) b = seen; else a = seen; }
        if (ran % 2) { const x = a; a = b; b = x; }
        if (last) { const x = a; a = b; b = x; over++; first = true; }
      }
    }
    start[n] = t;
    return {...D, b: null, n, start, S, O, W, V, C, P, Q, L, runs, four: K.map((c) => (c[0] === 4 ? 1 : 0)), six: K.map((c) => (c[0] === 6 ? 1 : 0)), code: K};
  }

  // ---- which files a question needs ----
  const BALLS_ONLY = new Set(['dot', 'bdot', 'bpct', 'maidens', 'fast50', 'fast100', 'stand']);
  /** Scorecards go back to 1877 and 1971, so they are used whenever they can answer. */
  function source(q, comp) {
    if (comp !== 'TEST' && comp !== 'ODI') return 'balls';
    const by = q.by, need = q.overs || q.kind || q.vs || q.how || q.pos || BALLS_ONLY.has(q.what) || ['phase', 'kind', 'vs', 'pos'].includes(by) || comp === 'TEST' && ['sixes', 'fours', 'isix', 'ifour'].includes(q.what);
    return need ? 'balls' : 'cards';
  }
  function files(q) {
    const out = new Set();
    for (const c of used(q)) {
      if (source(q, c) === 'balls') { out.add(`balls-${c}`); continue; }
      out.add(`cards-${c}`);
      const job = WHAT[q.what] ? WHAT[q.what].job : 'both';
      if (job === 'bat' || job === 'both') out.add(`cards-${c}-bat`);
      if (job === 'bowl' || job === 'both') out.add(`cards-${c}-bowl`);
    }
    return [...out];
  }
  /** A stretch of overs as [first, last], or null where the format has no such thing. */
  function stretch(overs, comp) {
    if (!overs) return [1, 999];
    const s = /^\d/.test(overs) ? overs : PHASE[kindOfGame(comp)][overs];
    return s ? s.split('-').map(Number) : null;
  }
  /** The formats a question is about, leaving out those that can't have it. */
  function used(q) {
    let list = comps(q.fmt);
    if (q.event && !q.fmt) list = {World_Cup: ['ODI'], T20_World_Cup: ['T20I'], Champions_Trophy: ['ODI'], Asia_Cup: ['ODI', 'T20I'], World_Test_Championship: ['TEST'], Ashes: ['TEST']}[q.event] || list;
    list = list.filter((c) => stretch(q.overs, c) && !(c === 'TEST' && q.what === 'defended') && !(q.at && !NATIONAL.includes(c)));
    if (!q.fmt && (q.what === 'defended' || q.what === 'chase')) list = list.filter((c) => c !== 'TEST');
    return list;
  }

  // ---- matches ----
  const name = (s) => (s || '').replace(/_/g, ' ');
  function gate(q, D, comp) {
    const G = D.games, team = name(q.team), foe = name(q.against), ev = q.event && 1 + D.events.indexOf(name(q.event)), from = q.from ? +q.from : 0, to = q.to ? +q.to : 9999, st = q.stage;
    const ground = q.ground && new Set(D.grounds.map((g, i) => [g, i]).filter(([g]) => g[0] === q.ground || g[1] === name(q.ground)).map(([, i]) => i)), land = name(q.in);
    const ashes = q.event === 'Ashes', urn = (t) => t === 'England' || t === 'Australia';
    if (q.event && !ev && !ashes) return () => false;
    /** Does a match count for the man or side on side s of it? */
    return (g, s) => {
      const y = +G.day[g].slice(0, 4);
      if (y < from || y > to) return false;
      if (ev && !ashes && G.event[g] !== ev || ashes && !(urn(D.teams[G.a[g]]) && urn(D.teams[G.b[g]]))) return false;
      if (st && (st === 'knockout' ? !G.stage[g] : D.stages[G.stage[g]] !== name(st))) return false;
      if (ground && !ground.has(G.ground[g])) return false;
      const a = D.teams[s ? G.b[g] : G.a[g]], b = D.teams[s ? G.a[g] : G.b[g]], c = D.grounds[G.ground[g]][3];
      if (land && (land === 'Asia' ? !ASIA.has(c) : c !== land)) return false;
      if (team && a !== team || foe && b !== foe) return false;
      if (q.sides === 'full' && NATIONAL.includes(comp) && !(FULL.has(a) && FULL.has(b))) return false;
      if (q.result && !(q.result === 'won' ? G.won[g] === s : q.result === 'lost' ? G.won[g] === 1 - s : G.won[g] === 2 || G.won[g] === 3)) return false;
      if (q.at && where(a, b, c) !== q.at) return false;
      return true;
    };
  }
  const where = (a, b, c) => (a === c ? 'home' : b === c ? 'away' : 'neutral');

  // ---- adding up ----
  const blank = (man) => ({man, inns: 0, k: 0, q: 0, blind: 0, r: 0, b: 0, o: 0, four: 0, six: 0, d: 0, e: 0, best: -1, no: false, n50: 0, n100: 0, duck: 0, five: 0, mdn: 0, games: new Set(), sq: {}});
  const RATIOS = {bat: [['r', 'o'], ['k', 'b'], ['d', 'b'], ['e', 'b']], bowl: [['r', 'o'], ['k', 'b'], ['b', 'q'], ['d', 'b']]};
  function add(T, key, man, x, g, job, comp) {
    let t = T.get(key);
    if (!t) T.set(key, t = blank(man));
    if (x.blind) { t.blind++; x.k = x.q = 0; } else { x.k = x.r; x.q = x.o; }             // k and q: the runs and wickets of innings whose balls are known
    t.inns++; t.games.add(comp + g);
    x.e = (x.four || 0) + (x.six || 0);
    for (const k of ['r', 'k', 'q', 'b', 'o', 'four', 'six', 'd', 'e', 'mdn']) t[k] += x[k] || 0;
    for (const [a, b] of RATIOS[job]) { const s = t.sq[a + b] || (t.sq[a + b] = [0, 0, 0]), y = x[a] || 0, z = x[b] || 0; s[0] += y * y; s[1] += y * z; s[2] += z * z; }
    if (job === 'bat') {
      if (x.r > t.best || x.r === t.best && !x.o) { t.best = x.r; t.no = !x.o; }
      if (x.r >= 100) t.n100++; else if (x.r >= 50) t.n50++;
      if (!x.r && x.o) t.duck++;
    } else {
      if (x.o >= 5) t.five++;
      const v = x.o * 1000 - x.r;
      if (t.best < 0 && !t.set || v > t.best) { t.best = v; t.fig = [x.o, x.r]; t.set = true; }
    }
  }
  const ONE = (x, what) => (what === 'hs' ? x.r : what === 'bbi' ? x.o * 1000 - x.r : what === 'isix' ? x.six : what === 'ifour' ? x.four : x.fast);
  /** What a career comes to: {v, lo, hi, n (innings), size}. The range is how far innings to innings luck could have moved it, nine times in ten. */
  function value(t, what) {
    const w = WHAT[what];
    if (!w.ratio) {
      const v = {runs: t.r, hundreds: t.n100, fifties: t.n50, sixes: t.six, fours: t.four, ducks: t.duck, balls: t.b, innings: t.inns, outs: t.o, wkts: t.o, fivefors: t.five, maidens: t.mdn, matches: t.games.size}[what];
      return {v, lo: null, hi: null};
    }
    const [a, b, k] = w.ratio, X = t[b], n = t.inns;
    if (!X) return {v: null, lo: null, hi: null};
    const R = t[a] / X, s = t.sq[a + b], sd = n > 1 ? Math.sqrt(Math.max(0, s[0] - 2 * R * s[1] + R * R * s[2]) * n / (n - 1)) / X : NaN;
    const thin = b === 'o' || b === 'q' ? X < 5 : n < 5;
    return {v: k * R, lo: thin ? null : Math.max(0, k * (R - 1.645 * sd)), hi: thin ? null : k * (R + 1.645 * sd), se: thin ? null : k * sd};
  }

  // ---- balls ----
  /** Goes through one file for a question. T collects careers, one the single performances. ctx: men (local -> who's row), kind (of each), find (ids asked for). */
  function countBalls(q, D, comp, ctx, T, one, job) {
    const pass = gate(q, D, comp), [o1, o2] = stretch(q.overs, comp), I = D.inns, G = D.games, men = D.men, kinds = q.kind && new Set(KIND[q.kind]), how = q.how && HOW[q.how], by = q.by, pos = q.pos && q.pos.split('-').map(Number);
    const want = ctx.man && new Set(ctx.man), vs = ctx.vs, kindOf = men.map((m) => ctx.kind[m]), part = q.overs || kinds || vs != null || how, inn = q.inn && +q.inn;
    const cuts = PHASE[kindOfGame(comp)], phase = (v) => { for (const [k, s] of Object.entries(cuts)) { const [a, b] = s.split('-').map(Number); if (v >= a && v <= b) return k; } return 'whole'; };
    const what = q.what, fast = what === 'fast50' ? 50 : what === 'fast100' ? 100 : 0;
    for (let i = 0; i < D.n; i++) {
      const g = I.game[i], bs = I.side[i], s = job === 'bat' ? bs : 1 - bs;
      if (inn && I.n[i] + 1 !== inn || !pass(g, s)) continue;
      if (want && job === 'bat' && !D.came[i].some((m) => want.has(men[m]))) continue;
      const M = new Map(), a = D.start[i], z = D.start[i + 1], team = D.teams[s ? G.b[g] : G.a[g]], foe = D.teams[s ? G.a[g] : G.b[g]], spot = D.grounds[G.ground[g]];
      const fixed = by === 'year' ? G.day[g].slice(0, 4) : by === 'against' ? foe : by === 'in' ? spot[3] : by === 'ground' ? spot[1] : by === 'inn' ? I.n[i] + 1 : by === 'at' ? where(team, foe, spot[3]) : by === 'result' ? (G.won[g] === s ? 'won' : G.won[g] === 1 - s ? 'lost' : 'neither') : by === 'event' ? D.events[G.event[g] - 1] || 'Other' : '';
      const rec = (m, sub, p) => { const k = m + '|' + sub; let x = M.get(k); if (!x) M.set(k, x = {m, sub, p, r: 0, b: 0, o: 0, four: 0, six: 0, d: 0, mdn: 0}); return x; };
      const place = (m) => D.came[i].indexOf(m) + 1;
      if (job === 'bat' && !part && !['phase', 'kind', 'vs'].includes(by)) D.came[i].forEach((m, k) => { if ((!want || want.has(men[m])) && (!pos || k + 1 >= pos[0] && k + 1 <= pos[1])) rec(m, by === 'pos' ? k + 1 : fixed, k + 1); });
      let ov = 0, clean = true, legal = 0;
      for (let t = a; t < z; t++) {
        const v = D.V[t] + 1, k = D.code[D.C[t]];
        if (job === 'bowl' && what === 'maidens') {                       // counted by the over
          if (v !== ov) { ov = v; clean = true; legal = 0; }
          if (D.runs[D.C[t]] + k[1] + k[2]) clean = false;
          if (!k[1] && !k[2]) legal++;
        }
        if (v < o1 || v > o2) continue;
        const bw = D.W[t], bk = kindOf[bw];
        if (kinds) { ctx.kinds = (ctx.kinds || 0) + 1; if (!bk) ctx.nokind = (ctx.nokind || 0) + 1; }
        if (kinds && !kinds.has(bk)) continue;
        const sub0 = by === 'phase' ? phase(v) : by === 'kind' ? bk : null, r = D.runs[D.C[t]];
        if (job === 'bat') {
          if (vs != null && men[bw] !== vs) continue;
          const st = D.S[t], out = k[4] && k[4] !== 8, his = k[4] >= 1 && k[4] <= 5, counts = out && (!(kinds || vs != null || by === 'kind' || by === 'vs') || his) && (!how || k[4] === how);
          if ((!want || want.has(men[st])) && (!pos || D.P[t] >= pos[0] && D.P[t] <= pos[1]) && (!how || counts && !k[5])) {
            const x = rec(st, sub0 != null ? sub0 : by === 'vs' ? men[bw] : by === 'pos' ? D.P[t] : fixed, D.P[t]);
            x.r += r; if (!k[1]) { x.b++; if (!r) x.d++; if (fast && !x.fast && x.r >= fast) x.fast = x.b; }
            x.four += D.four[D.C[t]]; x.six += D.six[D.C[t]];
            if (counts && !k[5]) x.o++;
          }
          if (counts && k[5]) { const m = D.O[t]; if ((!want || want.has(men[m])) && (!pos || D.Q[t] >= pos[0] && D.Q[t] <= pos[1])) rec(m, sub0 != null ? sub0 : by === 'vs' ? men[bw] : by === 'pos' ? D.Q[t] : fixed, D.Q[t]).o++; }
        } else {
          if (want && !want.has(men[bw]) || vs != null && men[D.S[t]] !== vs || pos && (D.P[t] < pos[0] || D.P[t] > pos[1])) continue;
          const x = rec(bw, sub0 != null ? sub0 : by === 'vs' ? men[D.S[t]] : by === 'pos' ? D.P[t] : fixed, 0);
          x.r += r + k[1] + k[2];
          if (!k[1] && !k[2]) { x.b++; if (!r) x.d++; }
          if (k[4] >= 1 && k[4] <= 5 && (!how || k[4] === how)) x.o++;
          if (what === 'maidens' && D.L[t] && legal === 6 && clean) x.mdn++;
        }
      }
      for (const x of M.values()) {
        const man = men[x.m];
        if (one) {
          const v = ONE(x, what);
          if (v != null && !(what === 'bbi' && !x.b)) one.push({v, man, team, foe, day: G.day[g], ground: spot[1], comp, r: x.r, b: x.b, o: x.o, id: G.id[g]});
        }
        add(T, comp0(q, comp) + man + '|' + x.sub, man, x, g, job, comp);
        T.get(comp0(q, comp) + man + '|' + x.sub).sub = x.sub;
      }
    }
  }
  const comp0 = () => '';

  /** Every stand: runs added while two men were together, extras too. */
  function stands(q, D, comp, ctx, one) {
    const pass = gate(q, D, comp), I = D.inns, G = D.games, pos = q.pos && q.pos.split('-').map(Number), want = ctx.man && new Set(ctx.man);
    for (let i = 0; i < D.n; i++) {
      const g = I.game[i], s = I.side[i];
      if (q.inn && I.n[i] + 1 !== +q.inn || !pass(g, s)) continue;
      let runs = 0, wk = 1, p1 = -1, p2 = -1;
      const put = (out) => {
        if (runs && p1 >= 0 && (!pos || wk >= pos[0] && wk <= pos[1])) {
          const m = [D.men[p1], D.men[p2]];
          if (!want || [...want].every((w) => m.includes(w))) one.push({v: runs, out, men: m, wk, team: D.teams[s ? G.b[g] : G.a[g]], foe: D.teams[s ? G.a[g] : G.b[g]], day: G.day[g], ground: D.grounds[G.ground[g]][1], comp, id: G.id[g]});
        }
        runs = 0;
      };
      for (let t = D.start[i]; t < D.start[i + 1]; t++) {
        const a = D.S[t], b = D.O[t], k = D.code[D.C[t]];
        if (!(a === p1 && b === p2 || a === p2 && b === p1)) { put(false); p1 = a; p2 = b; }              // one went off hurt
        runs += D.runs[D.C[t]] + k[1] + k[2] + k[3];
        if (k[4] && k[4] !== 8) { put(true); wk++; p1 = p2 = -1; }
      }
      put(false);
    }
  }

  // ---- scorecards ----
  function countCards(q, D, F, comp, ctx, T, one, job) {
    const pass = gate(q, D, comp), G = D.games, R = F.rows, men = F.men, by = q.by, inn = q.inn && +q.inn, want = ctx.man && new Set(ctx.man), n = R.g.length, what = q.what;
    for (let i = 0; i < n; i++) {
      const man = men[R.w[i]];
      if (want && !want.has(man)) continue;
      const g = R.g[i], s = R.s[i];
      if (!pass(g, s)) continue;
      if (inn && R.n[i] !== inn) { if (!R.n[i]) ctx.unknown = (ctx.unknown || 0) + 1; continue; }
      const team = D.teams[s ? G.b[g] : G.a[g]], foe = D.teams[s ? G.a[g] : G.b[g]], spot = D.grounds[G.ground[g]];
      const sub = by === 'year' ? G.day[g].slice(0, 4) : by === 'against' ? foe : by === 'in' ? spot[3] : by === 'ground' ? spot[1] : by === 'inn' ? R.n[i] : by === 'at' ? where(team, foe, spot[3]) : by === 'result' ? (G.won[g] === s ? 'won' : G.won[g] === 1 - s ? 'lost' : 'neither') : by === 'event' ? D.events[G.event[g] - 1] || 'Other' : '';
      const x = job === 'bat' ? {r: R.r[i], b: Math.max(0, R.f[i]), o: R.o[i], four: R.four ? R.four[i] : 0, six: R.six ? R.six[i] : 0, blind: R.f[i] < 0} : {r: R.c[i], b: Math.max(0, R.l[i]), o: R.k[i], blind: R.l[i] < 0};
      if (one) one.push({v: ONE(x, what), man, team, foe, day: G.day[g], ground: spot[1], comp, r: x.r, b: x.b, o: x.o});
      const k = man + '|' + sub;
      add(T, k, man, x, g, job, comp);
      T.get(k).sub = sub;
    }
  }

  // ---- sides ----
  /** Every innings total: {g, s, n, r, w, over (was it finished)} */
  function totalsOf(D, comp) {
    const out = [], G = D.games;
    if (D.totals) {
      for (let i = 0; i < D.totals.length; i += 5) { const [g, s, n, r, w] = D.totals.slice(i, i + 5); out.push({g, s, n, r, w}); }
    } else {
      const run = D.code.map((c, i) => D.runs[i] + c[1] + c[2] + c[3]);
      for (let i = 0; i < D.n; i++) { let r = D.inns.extra[i], w = 0; for (let t = D.start[i]; t < D.start[i + 1]; t++) { r += run[D.C[t]]; const k = D.code[D.C[t]][4]; if (k && k !== 8) w++; } out.push({g: D.inns.game[i], s: D.inns.side[i], n: D.inns.n[i] + 1, r, w, done: D.inns.done[i]}); }
    }
    for (const x of out) x.over = comp === 'TEST' ? x.w >= 10 : x.w >= 10 || x.done === 3 || x.n === 2 && G.won[x.g] === 1 - x.s || x.n === 1 && G.won[x.g] < 3;
    return out;
  }
  function team(q, D, comp, ctx, one) {
    const pass = gate(q, D, comp), G = D.games;
    for (const x of totalsOf(D, comp)) {
      if (!pass(x.g, x.s) || q.inn && x.n !== +q.inn) continue;
      const cut = G.cut && G.cut[x.g];
      if (q.what === 'chase' && !(x.n === (comp === 'TEST' ? 4 : 2) && G.won[x.g] === x.s) || q.what === 'defended' && !(x.n === 1 && G.won[x.g] === x.s && !cut)) continue;
      if (q.what === 'total' && q.order === 'low' && (!x.over || cut)) continue;
      one.push({v: x.r, w: x.w, team: D.teams[x.s ? G.b[x.g] : G.a[x.g]], foe: D.teams[x.s ? G.a[x.g] : G.b[x.g]], day: G.day[x.g], ground: D.grounds[G.ground[x.g]][1], n: x.n, comp, id: G.id && G.id[x.g], res: G.won[x.g] === x.s ? 'won' : G.won[x.g] === 1 - x.s ? 'lost' : ['tied', 'drawn', 'no result'][G.won[x.g] - 2]});
    }
  }
  function records(q, D, comp, ctx, T) {
    const pass = gate(q, D, comp), G = D.games, first = G.first || (() => { const f = new Int8Array(G.day.length).fill(-1); for (let i = 0; i < D.n; i++) if (!D.inns.n[i]) f[D.inns.game[i]] = D.inns.side[i]; return f; })();
    for (let g = 0; g < G.day.length; g++) for (const s of [0, 1]) {
      if (!pass(g, s)) continue;
      if (q.inn) { if (first[g] < 0) { if (!s) ctx.unknown = (ctx.unknown || 0) + 1; continue; } if ((first[g] === s ? 1 : 2) !== +q.inn) continue; }
      const a = D.teams[s ? G.b[g] : G.a[g]], foe = D.teams[s ? G.a[g] : G.b[g]], c = D.grounds[G.ground[g]], by = q.by;
      const sub = by === 'year' ? G.day[g].slice(0, 4) : by === 'against' ? foe : by === 'in' ? c[3] : by === 'ground' ? c[1] : by === 'at' ? where(a, foe, c[3]) : '';
      let t = T.get(a + '|' + sub);
      if (!t) T.set(a + '|' + sub, t = {team: a, sub, m: 0, w: 0, l: 0, d: 0, nr: 0});
      const w = G.won[g];
      if (w === 4) { t.nr++; continue; }
      t.m++; if (w === s) t.w++; else if (w === 1 - s) t.l++; else t.d++;
    }
  }
  function wilson(w, n) { if (!n) return [0, 0]; const z = 1.645, p = w / n, d = 1 + z * z / n, m = (p + z * z / (2 * n)) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return [100 * (m - h), 100 * (m + h)]; }

  // ---- the answer ----
  /** The least he must have done to be listed, when the question didn't say: a quarter of what the tenth-busiest man did, to a round number. */
  function usual(rows, what) {
    const unit = WHAT[what].ratio[1] === 'o' && WHAT[what].job === 'bat' ? 'i' : 'b', size = rows.map((t) => (unit === 'i' ? t.inns : t.b)).sort((a, b) => b - a), x = (size[Math.min(9, size.length - 1)] || 0) / 4;
    const step = x >= 1000 ? 500 : x >= 200 ? 100 : x >= 60 ? 30 : x >= 20 ? 10 : 5;
    return Math.max(unit === 'i' ? 3 : 12, Math.floor(x / step) * step) + unit;
  }
  const sized = (t, min) => { const n = parseInt(min, 10); return ({i: t.inns, b: t.b, r: t.r, w: t.o, m: t.games && t.games.size}[min.slice(-1)] || 0) >= n; };

  /** q: the question's parts. files: {name: the file, unpacked if balls}. who: who.json. Returns {shape, rows, ...}. */
  function answer(q, held, who) {
    const list = used(q), what = q.what, w = WHAT[what], ctx = {kind: who.map((r) => r[4]), man: q.ids && q.ids.length ? q.ids : null, vs: q.vsId != null ? q.vsId : null};
    const spans = [], notes = [];
    const groups = q.fmt || list.length === 1 ? [list] : list.map((c) => [c]), out = [];
    for (const set of groups) {
      if (w && w.job === 'team' && !w.one) {
        const T = new Map();
        for (const c of set) records(q, held[source(q, c) === 'cards' ? `cards-${c}` : `balls-${c}`], c, ctx, T);
        let rows = [...T.values()].filter((t) => t.m).map((t) => { const [lo, hi] = wilson(t.w, t.m); return {...t, v: what === 'wins' ? t.w : 100 * t.w / t.m, lo: what === 'wins' ? null : lo, hi: what === 'wins' ? null : hi, se: what === 'wins' ? null : (hi - lo) / 3.29}; });
        let min = q.min;
        if (what === 'winpct' && !q.team) { if (!min) min = Math.max(5, Math.floor((rows.map((r) => r.m).sort((a, b) => b - a)[Math.min(7, rows.length - 1)] || 0) / 2)) + 'm'; rows = rows.filter((r) => r.m >= parseInt(min, 10)); }
        order(rows, q, w);
        out.push({set, shape: 'record', rows, min, asked: !!q.min});
      } else if (w && w.job === 'team') {
        const one = [];
        for (const c of set) team(q, held[source(q, c) === 'cards' ? `cards-${c}` : `balls-${c}`], c, ctx, one);
        order(one, q, w);
        out.push({set, shape: 'totals', rows: one});
      } else if (what === 'stand') {
        const one = [];
        for (const c of set) stands(q, held[`balls-${c}`], c, ctx, one);
        order(one, q, w);
        out.push({set, shape: 'stands', rows: one});
      } else {
        const res = {set};
        for (const job of w ? (w.job === 'both' ? ['bat', 'bowl'] : [w.job]) : ['bat', 'bowl']) {
          const T = new Map(), one = w && w.one ? [] : null;
          for (const c of set) {
            if (source(q, c) === 'balls') countBalls(q, held[`balls-${c}`], c, ctx, T, one, job);
            else countCards(q, held[`cards-${c}`], held[`cards-${c}-${job}`], c, ctx, T, one, job);
          }
          res[job] = [...T.values()]; res[job + 'One'] = one;
        }
        if (what === 'matches') {                                         // batted or bowled in: the two lists together
          const T = new Map();
          for (const t of [...res.bat, ...res.bowl]) { const k = t.man + '|' + t.sub, x = T.get(k); if (x) t.games.forEach((g) => x.games.add(g)); else T.set(k, {...t, games: new Set(t.games)}); }
          res.bat = [...T.values()];
        }
        if (!w || ctx.man && !w.one && !q.by) { out.push({...res, shape: 'line'}); continue; }
        if (w.one) { const rows = res[w.job + 'One']; order(rows, q, w); out.push({set, shape: 'best', rows, job: w.job}); continue; }
        let rows = res[w.job === 'bowl' ? 'bowl' : 'bat'], min = q.min;
        if (w.ratio && !min && !ctx.man) min = usual(rows, what);
        if (min) rows = rows.filter((t) => sized(t, min));
        rows = rows.map((t) => ({...t, ...value(t, what)})).filter((t) => t.v != null && (w.ratio || t.v > 0));
        order(rows, q, w);
        out.push({set, shape: 'board', rows, min, asked: !!q.min, job: w.job});
      }
    }
    if (ctx.unknown) notes.push(`${ctx.unknown.toLocaleString('en-GB')} older ${ctx.unknown === 1 ? 'entry is' : 'entries are'} left out, because the scorecard doesn’t say who batted first.`);
    if (ctx.nokind && ctx.nokind / ctx.kinds >= .005) notes.push(`${Math.round(100 * ctx.nokind / ctx.kinds)}% of the balls looked at were bowled by men whose kind of bowling isn’t on file, so they aren’t counted.`);
    for (const c of list) { const s = source(q, c), D = held[s === 'cards' ? `cards-${c}` : `balls-${c}`]; spans.push({comp: c, source: s, first: D.first, last: D.last}); }
    return {groups: out, spans, notes};
  }
  /** Sorts from the end asked for, and marks everybody who can't be told apart from the man at the top. */
  function order(rows, q, w) {
    const up = w.better * (q.order === 'low' ? -1 : 1);
    rows.sort((a, b) => (b.v - a.v) * up || (b.b || 0) - (a.b || 0) || (a.day < b.day ? -1 : 1));
    const top = rows[0];
    if (top && top.se != null) for (const r of rows.slice(1)) r.close = r.se != null && Math.abs(r.v - top.v) < 1.645 * Math.hypot(r.se, top.se);
    if (q.by === 'year' && (q.ids && q.ids.length || w.job === 'team' && q.team)) rows.sort((a, b) => (a.sub < b.sub ? -1 : 1));
  }

  root.AskCore = {wilson, FULL, T20, NATIONAL, PHASE, KIND, KINDS, HOW, WHAT, comps, used, unpack, source, files, stretch, answer, value, totalsOf, name};
  if (typeof module !== 'undefined') module.exports = root.AskCore;
}(typeof window !== 'undefined' ? window : globalThis));
