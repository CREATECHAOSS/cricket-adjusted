// Career Story for Tests: one player's rolling Bat+ or Bowl+ with its Peak, Slump and Comeback stretches and what
// changed between them, plus the Spotlight's match-by-match impact strip and its best and toughest Tests.
// Mirrors assets/wb-stories.js. Everything comes from the one-row-per-player-per-Test rows already on the page
// (tests_matchlevel.json through TC.passesMatch, so every filter applies) and tests_meta.json (ground names and
// 3rd/4th-innings splits, fetched when needed). The detection half is plain functions so it can be checked in Node.
// Loaded by src/tests_page_v2.html after tests-geography.js; assets/tests-venues.js uses TC.testsMeta from here.
(function () {
  // win/winBalls/winMax/winCount: the rolling window (it widens until it holds win Tests, winBalls balls and winCount
  // dismissals or wickets, up to winMax). elig*: the smallest record that gets a story. peak*/low*: the shortest and
  // longest stretch a chapter may cover, and the balls and dismissals (or wickets) it needs.
  const CFG = {
    bat: {win: 15, winBalls: 1500, winCount: 8, winMax: 25, eligN: 30, eligB: 3000, peakN: 12, peakMax: 50, lowN: 10, lowMax: 40, lowBalls: 1000, minCount: 8},
    bowl: {win: 15, winBalls: 1500, winCount: 10, winMax: 25, eligN: 30, eligB: 3000, peakN: 12, peakMax: 50, lowN: 10, lowMax: 40, lowBalls: 1000, minCount: 10}
  };
  const DROP = 0.2;       // a slump runs this far (as a share) below the career Bat+ or Bowl+
  const DROP_NEG = 0.12;  // a smaller drop is enough when it takes the player below an average one (100)
  const LIFT = 0.15;      // the level before a slump, and the comeback after it, must be this much higher
  const CHANCE_MAX = 0.8; // hide a slump that reshuffled careers produce more often than this
  const SHUFFLES = 200;

  // Per-Test totals that add up. Bat+ = 100 x (runs/outs) / (xr/xo); Bowl+ = 100 x (xc/xw) / (conc/wkts).
  const FIELDS = {bat: ['runs', 'outs', 'balls', 'xr', 'xo'], bowl: ['wkts', 'conc', 'balls', 'xw', 'xc']};
  const plus = {
    bat: (t) => (t.outs > 0 && t.xo > 0 && t.xr > 0 ? 100 * (t.runs / t.outs) / (t.xr / t.xo) : null),
    bowl: (t) => (t.wkts > 0 && t.conc > 0 && t.xw > 0 ? 100 * (t.xc / t.xw) / (t.conc / t.wkts) : null)
  };
  const count = (role, t) => (role === 'bat' ? t.outs : t.wkts);
  function prefix(ms, role) {
    const P = {};
    FIELDS[role].forEach((k) => {
      const a = new Float64Array(ms.length + 1);
      for (let i = 0; i < ms.length; i++) a[i + 1] = a[i] + ms[i][k];
      P[k] = a;
    });
    return P;
  }
  const total = (P, role, i, j) => Object.fromEntries(FIELDS[role].map((k) => [k, P[k][j + 1] - P[k][i]]));
  // The same totals written into a reused object: the stretch searches below run hundreds of thousands of times.
  function fill(P, role, i, j, out) {
    const keys = FIELDS[role];
    for (let k = 0; k < keys.length; k++) out[keys[k]] = P[keys[k]][j + 1] - P[keys[k]][i];
    return out;
  }

  // Centred window round each Test: widen until it holds enough Tests, balls and dismissals (or reaches the cap).
  function rolling(ms, role, cfg) {
    const P = prefix(ms, role), n = ms.length, out = [];
    for (let c = 0; c < n; c++) {
      let i, j, t;
      for (let h = Math.floor(cfg.win / 2); ; h++) {
        i = Math.max(0, c - h); j = Math.min(n - 1, c + h);
        t = total(P, role, i, j);
        const len = j - i + 1;
        if ((len >= cfg.win && t.balls >= cfg.winBalls && count(role, t) >= cfg.winCount) || len >= cfg.winMax || len === n) break;
      }
      out.push({at: c, i, j, rate: plus[role](t)});
    }
    return out;
  }

  // The contiguous stretch with the highest score(t, i, j); score returns null to rule a stretch out.
  function best(P, role, from, to, minN, maxN, cfg, score) {
    let top = null;
    const t = {};
    for (let i = from; i <= to - minN + 1; i++) {
      for (let j = i + minN - 1; j <= Math.min(to, i + maxN - 1); j++) {
        fill(P, role, i, j, t);
        if (t.balls < cfg.lowBalls || count(role, t) < cfg.minCount) continue;
        const s = score(t, i, j);
        if (s !== null && (!top || s > top.score)) top = {i, j, score: s};
      }
    }
    return top;
  }
  // Both scores are in "standard errors": a Test average's spread is about the average itself, so n dismissals
  // (or wickets) at a level x% off the career figure are about x% x sqrt(n) standard errors away.
  const peakScore = (role, mu) => (t) => { const r = plus[role](t); return r == null ? null : (r / mu - 1) * Math.sqrt(count(role, t)); };
  // Slump rule: DROP below the career level (or DROP_NEG and below average), after at least a few Tests that ran
  // LIFT higher.
  function slumpScore(P, role, mu) {
    const head = {};
    return (t, i) => {
      const r = plus[role](t);
      if (r == null || i === 0) return null;
      if (!(r <= mu * (1 - DROP) || (r < 100 && r <= mu * (1 - DROP_NEG)))) return null;
      const before = plus[role](fill(P, role, 0, i - 1, head));
      if (before == null || before < r * (1 + LIFT)) return null;
      return (1 - r / mu) * Math.sqrt(count(role, t));
    };
  }

  // How often the same Tests in a random order produce a slump at least this strong. Seeded, so it never flickers.
  function chanceOf(ms, role, cfg, mu, score) {
    let seed = 20240601;
    const rand = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
    const order = ms.map((_, i) => i), n = ms.length;
    let hits = 0;
    for (let s = 0; s < SHUFFLES; s++) {
      for (let i = n - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); const x = order[i]; order[i] = order[j]; order[j] = x; }
      const P = prefix(order.map((k) => ms[k]), role);
      const top = best(P, role, 0, n - 1, cfg.lowN, cfg.lowMax, cfg, slumpScore(P, role, mu));
      if (top && top.score >= score) hits++;
    }
    return hits / SHUFFLES;
  }

  // ms: one entry per Test, oldest first, each with the role's FIELDS and a year.
  function analyse(ms, role) {
    const cfg = CFG[role], n = ms.length, P = prefix(ms, role);
    const career = total(P, role, 0, Math.max(0, n - 1));
    const balls = n ? career.balls : 0;
    const base = {n, balls, need: {n: cfg.eligN, balls: cfg.eligB}, cfg, role};
    const mu = n ? plus[role](career) : null;
    if (n < cfg.eligN || balls < cfg.eligB || mu == null) return {...base, ok: false};
    const chapter = (kind, s) => {
      const t = total(P, role, s.i, s.j);
      return {kind, i: s.i, j: s.j, y0: ms[s.i].year, y1: ms[s.j].year, rate: plus[role](t), t};
    };

    const peakN = Math.min(cfg.peakN, n);
    const peakMax = Math.max(peakN, Math.min(cfg.peakMax, Math.round(n / 2)));
    const pk = best(P, role, 0, n - 1, peakN, peakMax, cfg, peakScore(role, mu));
    const peak = pk && chapter('peak', pk);

    // A slump after the peak is the story; failing that, one before it.
    const score = slumpScore(P, role, mu);
    const search = (from, to) => (to - from + 1 >= cfg.lowN ? best(P, role, from, to, cfg.lowN, cfg.lowMax, cfg, score) : null);
    let sl = peak ? search(peak.j + 1, n - 1) || search(0, peak.i - 1) : search(0, n - 1);
    let chance = null, hidden = false;
    if (sl) {
      chance = chanceOf(ms, role, cfg, mu, sl.score);
      if (chance > CHANCE_MAX) { hidden = true; sl = null; }
    }
    const slump = sl && chapter('slump', sl);
    if (slump) { slump.dip = slump.rate >= 100; slump.chance = chance; }

    // A comeback needs a slump first, and has to get back to the career level (and at least to average).
    let comeback = null;
    const peakAfter = Boolean(slump && peak && peak.i > slump.j);
    if (slump && !peakAfter) {
      const floor = Math.max(100, mu);
      const cb = n - 1 - slump.j >= cfg.lowN && best(P, role, slump.j + 1, n - 1, cfg.lowN, peakMax, cfg, (t) => {
        const r = plus[role](t);
        return r != null && r >= floor && r >= slump.rate * (1 + LIFT) ? (r / floor - 1) * Math.sqrt(count(role, t)) : null;
      });
      if (cb) comeback = chapter('comeback', cb);
    }
    return {...base, ok: true, mu, career, roll: rolling(ms, role, cfg), peak, slump, comeback, peakAfter,
      hiddenByChance: hidden, openAfterSlump: slump && !peakAfter ? n - 1 - slump.j : 0};
  }

  // ---------- what changed between two stretches ----------
  const MIN_SPLIT = {bat: 4, bowl: 5};   // dismissals or wickets needed to quote a figure for one part of a stretch
  const RUN_VAR = 1.2;                   // variance of runs off the bat per ball, for the scoring and economy figures
  const sum = (list, f) => list.reduce((a, x) => a + (f(x) || 0), 0);

  // The figures compared across chapters, from that stretch's Tests. Each split carries its count for the z-scores.
  function measures(list, role, meta) {
    const bat = role === 'bat';
    const t = Object.fromEntries(FIELDS[role].map((k) => [k, sum(list, (m) => m[k])]));
    const out = {n: list.length, balls: t.balls, rate: plus[role](t), cnt: count(role, t)};
    if (bat) {
      out.surv = t.outs ? 100 * t.xo / t.outs : null;
      out.score = t.xr ? 100 * t.runs / t.xr : null;
      out.runs = t.runs; out.xr = t.xr;
    } else {
      out.surv = t.xw ? 100 * t.wkts / t.xw : null;
      out.score = t.conc ? 100 * t.xc / t.conc : null;
      out.runs = t.conc; out.xr = t.xc;
      const t7 = sum(list, (m) => m.t7);
      out.top7 = t.wkts ? 100 * t7 / t.wkts : null;
    }
    const part = (keep) => {
      const sub = list.filter(keep), s = Object.fromEntries(FIELDS[role].map((k) => [k, sum(sub, (m) => m[k])]));
      const c = count(role, s);
      return {v: c >= MIN_SPLIT[role] ? plus[role](s) : null, cnt: c, n: sub.length};
    };
    out.away = part((m) => m.side === 1);
    out.sena = part((m) => m.sena);
    const typed = (k) => {
      const s = {runs: sum(list, (m) => m[k] && m[k].runs), outs: sum(list, (m) => m[k] && m[k].outs),
        balls: sum(list, (m) => m[k] && m[k].balls), xr: sum(list, (m) => m[k] && m[k].xr), xo: sum(list, (m) => m[k] && m[k].xo)};
      return {v: s.outs >= MIN_SPLIT.bat ? plus.bat(s) : null, cnt: s.outs, balls: s.balls};
    };
    if (bat) { out.pace = typed('pace'); out.spin = typed('spin'); }
    // Raw 3rd/4th-innings average: runs per dismissal (bat) or runs conceded per wicket (bowl).
    if (meta) {
      const r34 = sum(list, (m) => m.r34), c34 = sum(list, (m) => m.c34);
      out.late = {v: c34 >= MIN_SPLIT[role] ? r34 / c34 : null, cnt: c34};
    }
    return out;
  }

  // The changes from a to b that point the same way as the change in Bat+ or Bowl+, biggest first, one per family.
  // Each is scored by how far it is beyond ordinary scatter for those dismissal or wicket counts.
  function drivers(a, b, role) {
    if (a.rate == null || b.rate == null) return [];
    const way = Math.sign(b.rate - a.rate) || 1, bat = role === 'bat';
    const found = [];
    const ln = (x) => Math.log(x);
    const ratio = (key, family, x, y, nx, ny, good = 1) => {
      if (x == null || y == null || !(x > 0) || !(y > 0) || nx < 1 || ny < 1) return;
      found.push({key, family, from: x, to: y, z: good * (ln(y) - ln(x)) / Math.sqrt(1 / nx + 1 / ny)});
    };
    ratio('surv', 'surv', a.surv, b.surv, a.cnt, b.cnt);
    if (a.score && b.score && a.runs > 0 && b.runs > 0) {
      const se = Math.sqrt(RUN_VAR * a.balls / a.runs ** 2 + RUN_VAR * b.balls / b.runs ** 2);
      found.push({key: 'score', family: 'score', from: a.score, to: b.score, z: (ln(b.score) - ln(a.score)) / se});
    }
    ratio('away', 'place', a.away.v, b.away.v, a.away.cnt, b.away.cnt);
    ratio('sena', 'place', a.sena.v, b.sena.v, a.sena.cnt, b.sena.cnt);
    if (a.late && b.late) ratio('late', 'late', a.late.v, b.late.v, a.late.cnt, b.late.cnt, bat ? 1 : -1);
    if (bat) {
      ratio('pace', 'type', a.pace.v, b.pace.v, a.pace.cnt, b.pace.cnt);
      ratio('spin', 'type', a.spin.v, b.spin.v, a.spin.cnt, b.spin.cnt);
    } else if (a.top7 != null && b.top7 != null) {
      const p = (a.top7 + b.top7) / 200, se = Math.sqrt(Math.max(p * (1 - p), 0.01) * (1 / a.cnt + 1 / b.cnt));
      found.push({key: 'top7', family: 'top7', from: a.top7, to: b.top7, z: (b.top7 - a.top7) / 100 / se});
    }
    const seen = new Set();
    return found.filter((d) => d.z * way > 0.8).sort((x, y) => y.z * way - x.z * way)
      .filter((d) => !seen.has(d.family) && seen.add(d.family)).slice(0, 2);
  }

  const f0 = (v) => (v == null ? '—' : String(Math.round(v)));
  const f1 = (v) => (v == null ? '—' : v.toFixed(1));
  const years = (a, b) => (a === b ? String(a) : `${a}–${Math.floor(a / 100) === Math.floor(b / 100) ? String(b).slice(2) : b}`);
  function phrase(d, role) {
    const bat = role === 'bat', up = d.to > d.from, idx = bat ? 'Bat+' : 'Bowl+';
    const arrow = (fmt) => `${fmt(d.from)} → ${fmt(d.to)}`;
    switch (d.key) {
      case 'surv': return bat ? `dismissals came ${up ? 'less' : 'more'} often than expected (Survival+ ${arrow(f0)})`
        : `wickets came ${up ? 'more' : 'less'} often than expected (Wkts+ ${arrow(f0)})`;
      case 'score': return bat ? `the scoring rate ${up ? 'rose' : 'fell'} against expectation (Scoring+ ${arrow(f0)})`
        : `runs ${up ? 'dried up more' : 'came more freely'} than expected (Econ+ ${arrow(f0)})`;
      case 'away': return `${idx} away from home went ${arrow(f0)}`;
      case 'sena': return `${idx} in SENA countries went ${arrow(f0)}`;
      case 'late': return `the 3rd–4th-innings ${bat ? 'average' : 'bowling average'} went ${arrow(f1)}`;
      case 'pace': case 'spin': return `Bat+ against ${d.key} went ${arrow(f0)}`;
      case 'top7': return `top-seven batters made up ${Math.round(d.to)}% of the wickets, from ${Math.round(d.from)}%`;
      default: return '';
    }
  }
  const list = (ds, role) => (ds.length ? ds.map((d) => phrase(d, role)).join(' and ') : 'no one split moved much; the change is spread across the game');
  const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

  // Two or three sentences. m holds measures() for peak, slump, comeback and the rest of the career outside the peak.
  function story(res, m, role, who) {
    const {peak, slump, comeback} = res;
    const name = role === 'bat' ? 'Bat+' : 'Bowl+';
    const tag = (c) => years(c.y0, c.y1);
    const low = slump && (slump.dip ? 'dip' : 'slump');
    const out = [];
    if (!slump) {
      if (peak) {
        const ds = drivers(m.rest, m.peak, role);
        out.push(`${who}'s best stretch is ${tag(peak)}: ${name} ${f0(peak.rate)}, against ${f0(m.rest.rate)} in the rest of the career.`);
        out.push(ds.length ? `Set against the rest, ${list(ds, role)}.` : `${cap(list(ds, role))}.`);
      }
      out.push(res.hiddenByChance
        ? 'No slump is marked: the worst run is no deeper than the same Tests in a random order would usually throw up.'
        : `No slump is marked: no run of ${res.cfg.lowN}+ Tests fell far enough below the career ${name} of ${f0(res.mu)}.`);
    } else if (res.peakAfter) {
      out.push(`${who}'s ${tag(slump)} ${low} (${name} ${f0(slump.rate)}) came before the peak.`);
      out.push(`By ${tag(peak)} (${name} ${f0(peak.rate)}), ${list(drivers(m.slump, m.peak, role), role)}.`);
    } else {
      const from = peak ? `, down from ${f0(peak.rate)} at the ${tag(peak)} peak` : '';
      const before = peak && peak.j < slump.i;
      out.push(before
        ? `In the ${tag(slump)} ${low} (${name} ${f0(slump.rate)}${from}), ${list(drivers(m.peak, m.slump, role), role)}.`
        : `${who}'s ${low} was ${tag(slump)}: ${name} ${f0(slump.rate)}.`);
      if (comeback) {
        out.push(`In the ${tag(comeback)} comeback (${name} ${f0(comeback.rate)}), ${list(drivers(m.slump, m.comeback, role), role)}.`);
      } else {
        out.push(res.openAfterSlump === 0
          ? 'No Tests have followed it yet, so there is no comeback to judge.'
          : res.openAfterSlump < res.cfg.lowN
          ? `Only ${res.openAfterSlump} ${res.openAfterSlump === 1 ? 'Test has' : 'Tests have'} followed, too few to judge a comeback.`
          : `No run of ${res.cfg.lowN}+ Tests since has climbed back to ${res.mu > 100 ? `the career ${name} of ${f0(res.mu)}` : 'an average player'}.`);
      }
    }
    return out.map(cap);
  }

  const Story = {CFG, analyse, rolling, measures, drivers, story, years, plus};
  if (typeof module !== 'undefined' && module.exports) module.exports = Story;
  if (typeof window === 'undefined' || !window.TC) return;

  // ================= the page =================
  const $ = (s) => document.querySelector(s);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const int = d3.format(',d');
  const surname = (name) => name.replace(/^(?:Sir\s+)?(?:[A-Z]{1,4}\.?\s+)+(?=\S)/, '');
  const when = d3.utcFormat('%-d %b %Y'), parse = d3.utcParse('%Y-%m-%d');
  const day = (e) => { const d = parse(String(e.date)); return d ? when(d) : String(e.date); };
  const section = $('#career-story');
  const form = $('#cs-search');
  const roleButtons = [...section.querySelectorAll('[data-cs-role]')];
  const COLOR = {peak: 'var(--color-ok)', slump: 'var(--color-bad)', comeback: 'var(--series-2)'};

  // ---------- tests_meta.json: ground names and 3rd/4th-innings splits ----------
  let metaSrc = null, metaIdx = null;
  TC.testsMeta = () => {
    const g = dash.data('meta');
    if (g.status !== 'ok') return {status: g.status};
    if (metaSrc !== g.data) {
      metaSrc = g.data;
      const d = g.data, bc = Object.fromEntries(d.bat_cols.map((k, i) => [k, i])), wc = Object.fromEntries(d.bowl_cols.map((k, i) => [k, i]));
      const bat = new Map(), bowl = new Map();
      d.bat.forEach((r) => bat.set(r[bc.p] * 1024 + r[bc.m], {pos: r[bc.pos], b34: r[bc.b34], r34: r[bc.r34], o34: r[bc.o34]}));
      d.bowl.forEach((r) => bowl.set(r[wc.p] * 1024 + r[wc.m], {b34: r[wc.b34], w34: r[wc.w34], c34: r[wc.c34]}));
      metaIdx = {grounds: d.grounds, matchGround: d.match_ground, bat, bowl};
    }
    return {status: 'ok', ...metaIdx, ground: (m) => metaIdx.grounds[metaIdx.matchGround[m]]};
  };
  // Fetch it once the reader nears a section that needs it.
  let near = !('IntersectionObserver' in window);
  if (!near) {
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      near = true; io.disconnect(); redraw();
    }, {rootMargin: '700px 0px'});
    [section, $('#player-spotlight'), $('#ground-stories')].filter(Boolean).forEach((x) => io.observe(x));
  }
  const meta = () => (near ? TC.testsMeta() : {status: 'loading'});

  // ---------- match records ----------
  const index = {};
  const rowsOf = (ML, role) => (index[role] ||= d3.group(role === 'bat' ? ML.bat : ML.bowl, (r) => r[role === 'bat' ? ML.bc.p : ML.wc.p]));
  const filterKey = () => JSON.stringify(TC.F);
  const split = (a) => (a ? {balls: a[0], runs: a[1], outs: a[2], xr: a[3], xo: a[4]} : null);
  // One record per Test the player batted (or bowled) in under the filters, oldest first.
  function matchesOf(ML, role, p, md) {
    const bat = role === 'bat', c = bat ? ML.bc : ML.wc, mc = ML.mc;
    return (rowsOf(ML, role).get(p) || [])
      .filter((r) => (r[c.balls] > 0 || (bat && r[c.outs] > 0)) && TC.passesMatch(r, c, true))
      .map((r) => {
        const id = r[c.m], m = ML.M[id];
        const rec = {id, date: m[mc.date], year: m[mc.year], opp: ML.teams[r[c.o]], team: ML.teams[r[c.t]],
          side: TC.matchSide(m, r[c.t], mc), sena: TC.hostRegion(m, mc) === 'SENA', place: m[mc.place], country: m[mc.country],
          balls: r[c.balls]};
        if (bat) {
          Object.assign(rec, {runs: r[c.runs], outs: r[c.outs], xr: r[c.xr], xo: r[c.xo], pace: split(r[c.pace]), spin: split(r[c.spin])});
        } else {
          Object.assign(rec, {wkts: r[c.wkts], conc: r[c.conc], xw: r[c.xw], xc: r[c.xc], t7: r[c.t7]});
        }
        if (md && md.status === 'ok') {
          rec.ground = md.ground(id);
          const x = (bat ? md.bat : md.bowl).get(p * 1024 + id);
          rec.r34 = x ? (bat ? x.r34 : x.c34) : 0;
          rec.c34 = x ? (bat ? x.o34 : x.w34) : 0;
        }
        return rec;
      })
      .sort((a, b) => String(a.date).localeCompare(String(b.date)) || a.id - b.id);
  }
  const eligibleCache = {};
  function eligible(ML, role) {
    const key = role + '|' + filterKey();
    if (!eligibleCache[key]) {
      const bat = role === 'bat', c = bat ? ML.bc : ML.wc, cfg = CFG[role], out = new Map();
      rowsOf(ML, role).forEach((rows, p) => {
        let n = 0, b = 0;
        for (const r of rows) if ((r[c.balls] > 0 || (bat && r[c.outs] > 0)) && TC.passesMatch(r, c, true)) { n++; b += r[c.balls]; }
        if (n >= cfg.eligN && b >= cfg.eligB) out.set(ML.players[p], b);
      });
      eligibleCache[key] = out;
    }
    return eligibleCache[key];
  }
  const pick = {player: (TC.selectionFor && TC.selectionFor('bat')) || 'JE Root', role: 'bat'};
  let last = null;
  function analysis(ML, who, role, md) {
    const key = [role, who, filterKey(), md.status].join('|');
    if (!last || last.key !== key) {
      const ms = matchesOf(ML, role, ML.players.indexOf(who), md);
      last = {key, ms, res: analyse(ms, role)};
    }
    return last;
  }

  // ---------- chart ----------
  const label = (c, res) => (c.kind === 'peak' ? (res.peakAfter ? 'Comeback peak' : c.rate > 100 ? 'Peak' : 'Best run')
    : c.kind === 'slump' ? (c.dip ? 'Dip' : 'Slump') : 'Comeback');
  const chaptersOf = (res) => [res.peak, res.slump, res.comeback].filter(Boolean).sort((a, b) => a.i - b.i);

  function draw(box, ms, res, who, role) {
    const W = box.clientWidth, narrow = W < 520, H = narrow ? 300 : 360, n = ms.length;
    const chapters = chaptersOf(res), name = role === 'bat' ? 'Bat+' : 'Bowl+';
    const svg = d3.select(box).append('svg').attr('width', W).attr('height', H).attr('tabindex', 0).attr('role', 'img')
      .attr('aria-label', `${who}: rolling ${name} over ${n} Tests. ` +
        chapters.map((c) => `${label(c, res)} ${years(c.y0, c.y1)}, ${f0(c.rate)}`).join('. ') + '. Left and right arrow keys step through Tests.');
    const vals = res.roll.map((p) => p.rate).filter((v) => v != null).concat(chapters.map((c) => c.rate), [100, res.mu]);
    const [lo, hi] = d3.extent(vals);
    const side = {r: 8, b: 22, l: TC.marginFor(svg, ['300']) + 10};
    const half = (W - side.l - side.r) / n / 2;
    const x = d3.scaleLinear().domain([0, Math.max(1, n - 1)]).range([side.l + half, W - side.r - half]);
    // Chapter labels go above the plot, each on the first line where it doesn't run into another.
    const rows = [];
    const labels = chapters.map((c) => {
      const t = svg.append('text').attr('class', 'cs-chlab').style('fill', COLOR[c.kind]).attr('text-anchor', 'middle')
        .text(`${label(c, res)} · ${years(c.y0, c.y1)} (${f0(c.rate)})`);
      const w = t.node().getComputedTextLength(), mid = (x(c.i) + x(c.j)) / 2;
      const cx = Math.max(w / 2, Math.min(W - w / 2, mid));
      let row = 0;
      while ((rows[row] || []).some(([a, b]) => cx - w / 2 < b + 10 && cx + w / 2 > a - 10)) row++;
      (rows[row] = rows[row] || []).push([cx - w / 2, cx + w / 2]);
      t.attr('x', cx).attr('y', 13 + row * 17);
      return {c, row, mid};
    });
    const m = {...side, t: Math.max(1, rows.length) * 17 + 10};
    const pad = (hi - lo) * 0.08 || 5;
    const y = d3.scaleLinear().domain([lo - pad, hi + pad]).nice(5).range([H - m.b, m.t]);
    labels.forEach(({c, row, mid}) => {
      svg.insert('rect', 'text').attr('x', x(c.i) - half).attr('width', Math.max(2, x(c.j) - x(c.i) + 2 * half))
        .attr('y', m.t).attr('height', H - m.t - m.b).style('fill', COLOR[c.kind]).attr('fill-opacity', 0.11);
      svg.insert('line', 'text').attr('x1', mid).attr('x2', mid).attr('y1', 17 + row * 17).attr('y2', m.t)
        .style('stroke', COLOR[c.kind]).attr('stroke-opacity', 0.5);
    });
    svg.append('g').attr('class', 'tc-grid').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickSize(-(W - m.l - m.r)).tickFormat(''));
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5));
    const rule = (v, cls) => svg.append('line').attr('class', cls).attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(v)).attr('y2', y(v));
    rule(100, 'cs-ref');
    rule(res.mu, 'cs-mean');
    chapters.forEach((c) => svg.append('line').attr('x1', x(c.i) - half).attr('x2', x(c.j) + half).attr('y1', y(c.rate)).attr('y2', y(c.rate))
      .style('stroke', COLOR[c.kind]).attr('stroke-width', 3));
    svg.append('path').datum(res.roll).attr('class', 'cs-curve')
      .attr('d', d3.line().defined((p) => p.rate != null).x((p) => x(p.at)).y((p) => y(p.rate)).curve(d3.curveMonotoneX));
    // a year under each season's first Test, where there is room
    let edge = -Infinity;
    ms.forEach((e, i) => {
      if (i && ms[i - 1].year === e.year) return;
      const left = Math.min(x(i), W - 32);
      if (left < edge) return;
      edge = left + (narrow ? 38 : 44);
      svg.append('text').attr('class', 'tc-axlab').attr('x', left).attr('y', H - 5).text(e.year);
    });

    const cursor = svg.append('line').attr('class', 'cs-cursor').attr('y1', m.t).attr('y2', H - m.b).style('display', 'none');
    const dot = svg.append('circle').attr('class', 'cs-dot').attr('r', 4).style('display', 'none');
    const tip = TC.tip(box);
    let at = -1;
    const show = (i) => {
      at = Math.max(0, Math.min(n - 1, i));
      const p = res.roll[at], chapter = chapters.find((c) => at >= c.i && at <= c.j), e = ms[at];
      cursor.attr('x1', x(at)).attr('x2', x(at)).style('display', null);
      if (p.rate != null) dot.attr('cx', x(at)).attr('cy', y(p.rate)).style('display', null);
      TC.showTip(box, tip, [`${name} ${f0(p.rate)} (rolling)`, `Test ${at + 1} of ${n} · ${day(e)} v ${e.opp}`,
        `Average of Tests ${p.i + 1}–${p.j + 1}`].concat(chapter ? [`In the ${label(chapter, res).toLowerCase()} stretch`] : []),
        x(at), p.rate != null ? y(p.rate) : m.t);
    };
    const hide = () => { tip.hidden = true; cursor.style('display', 'none'); dot.style('display', 'none'); };
    const point = (ev) => { const [px] = d3.pointer(ev); show(Math.round(x.invert(px))); };
    svg.on('pointermove', point).on('pointerdown', point)
      .on('pointerleave', (ev) => { if (ev.pointerType === 'mouse') hide(); })
      .on('blur', hide)
      .on('keydown', (ev) => {
        const jump = {ArrowLeft: -1, ArrowRight: 1, Home: -Infinity, End: Infinity}[ev.key];
        if (ev.key === 'Escape') { hide(); return; }
        if (jump === undefined) return;
        ev.preventDefault();
        show(at < 0 && Number.isFinite(jump) ? (jump < 0 ? n - 1 : 0) : at + jump);
      });
  }

  // ---------- story card ----------
  function table(res, m, role, md) {
    const bat = role === 'bat', idx = bat ? 'Bat+' : 'Bowl+';
    const cols = ['peak', 'slump', 'comeback'];
    const wrap = el('table', 'cs-table');
    const head = wrap.createTHead().insertRow();
    head.append(el('th', null, 'Measure'));
    cols.forEach((k) => {
      const c = res[k], th = el('th');
      th.scope = 'col';
      const title = el('span', 'cs-col', c ? label(c, res).replace('Comeback peak', 'Peak') : k === 'peak' ? 'Peak' : k === 'slump' ? 'Slump' : 'Comeback');
      if (c) title.style.borderColor = COLOR[k];
      th.append(title, el('small', null, c ? years(c.y0, c.y1) : k === 'comeback' && res.peakAfter ? 'is the peak' : 'none'));
      head.append(th);
    });
    const body = wrap.createTBody();
    const row = (name, fn, hint) => {
      const tr = body.insertRow(), th = el('th', null, name);
      th.scope = 'row'; if (hint) th.title = hint; tr.append(th);
      cols.forEach((k) => {
        const td = tr.insertCell();
        if (!res[k]) { td.textContent = '—'; td.className = 'cs-none'; return; }
        fn(td, m[k], res[k]);
      });
    };
    // An index: above 100 is better than an average Test player on the same balls.
    const index = (td, v, n, unit) => {
      td.textContent = f0(v);
      if (v == null) { td.className = 'cs-none'; td.title = `Fewer than ${MIN_SPLIT[role]} ${unit} (${n})`; return; }
      td.className = v >= 100.5 ? 'cs-up' : v <= 99.5 ? 'cs-down' : '';
      if (n != null) td.title = `${n} ${unit}`;
    };
    const unit = bat ? 'dismissals' : 'wickets';
    row('Tests', (td, v) => { td.textContent = String(v.n); });
    row(idx, (td, v) => { index(td, v.rate, v.cnt, unit); td.classList.add('cs-key'); });
    row(bat ? 'Survival+' : 'Wkts+', (td, v) => index(td, v.surv, v.cnt, unit));
    row(bat ? 'Scoring+' : 'Econ+', (td, v) => index(td, v.score, int(v.balls), 'balls'));
    row(`${idx} away`, (td, v) => index(td, v.away.v, v.away.cnt, unit), 'Tests away from home (neutral venues not counted)');
    row(`${idx} in SENA`, (td, v) => index(td, v.sena.v, v.sena.cnt, unit), 'Tests in South Africa, England, New Zealand and Australia');
    row(bat ? '3rd–4th inns avg' : '3rd–4th inns bowl avg', (td, v) => {
      if (md.status !== 'ok' || !v.late) { td.textContent = md.status === 'error' ? '—' : '…'; td.className = 'cs-none'; return; }
      td.textContent = f1(v.late.v);
      td.title = v.late.v == null ? `Fewer than ${MIN_SPLIT[role]} ${unit} (${v.late.cnt})` : `${v.late.cnt} ${unit} · raw, not adjusted`;
      if (v.late.v == null) td.className = 'cs-none';
    }, 'Raw average in the 3rd and 4th innings of the match (runs per dismissal, or runs conceded per wicket)');
    if (bat) {
      [['pace', 'Bat+ v pace'], ['spin', 'Bat+ v spin']].forEach(([k, name]) => row(name, (td, v) => index(td, v[k].v, v[k].cnt, unit)));
    } else {
      row('Top-7 wkts %', (td, v) => { td.textContent = v.top7 == null ? '—' : String(Math.round(v.top7)); }, 'Share of wickets that were top-seven batters');
    }
    return wrap;
  }

  function card(ms, res, who, role, md) {
    const box = el('div', 'cs-story');
    box.append(el('h4', 'tc-h3 cs-q', 'What actually changed?'));
    const within = (c) => ms.slice(c.i, c.j + 1);
    const m = {};
    const late = md.status === 'ok';
    ['peak', 'slump', 'comeback'].forEach((k) => { if (res[k]) m[k] = measures(within(res[k]), role, late); });
    if (res.peak) m.rest = measures(ms.filter((_, i) => i < res.peak.i || i > res.peak.j), role, late);
    box.append(el('p', 'cs-text', story(res, m, role, surname(who)).join(' ')), table(res, m, role, md));
    if (res.slump) {
      const pct = Math.round(100 * res.slump.chance);
      box.append(el('p', 'tc-note', `Luck check: the same Tests in a random order give a stretch this bad ${pct < 1 ? 'less than 1' : pct}% of the time, so ${
        pct <= 20 ? 'it is unlikely to be luck alone' : pct <= 50 ? 'luck may have played some part' : 'luck could easily explain much of it'}.`));
    }
    box.append(el('p', 'tc-note', role === 'bat'
      ? 'Indexes: 100 is an average Test batter on the same balls. The 3rd–4th innings average is raw. Hover a figure for its sample.'
      : 'Indexes: 100 is an average Test bowler on the same balls. The 3rd–4th innings bowling average is raw; lower is better. Bowlers have no pace-or-spin split, so the last row is the share of top-seven wickets.'));
    return box;
  }

  // ---------- draw: career story ----------
  function namesFor(ML) {
    return [...new Set([...eligible(ML, 'bat').keys(), ...eligible(ML, 'bowl').keys()])].sort((a, b) => a.localeCompare(b));
  }
  dash.draw('cs_body', (box) => {
    const ML = TC.ml(), g = dash.data('ml');
    if (!ML) {
      box.classList.toggle('dash-skeleton', g.status !== 'error');
      box.textContent = g.status === 'error' ? "Couldn't load the match data." : '';
      return;
    }
    box.classList.remove('dash-skeleton');
    box.replaceChildren();
    const names = namesFor(ML);
    $('#cs-names').replaceChildren(...names.map((v) => new Option(v)));
    if (document.activeElement !== form.elements.player) form.elements.player.value = pick.player;
    const {player: who, role} = pick;
    roleButtons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.csRole === role)));
    const md = meta();
    const {ms, res} = analysis(ML, who, role, md);
    const verb = role === 'bat' ? 'batted' : 'bowled';
    if (!res.ok) {
      const other = role === 'bat' ? 'bowl' : 'bat';
      const hint = eligible(ML, other).has(who) ? ` Switch to ${other === 'bat' ? 'Batting' : 'Bowling'} for their story.` : '';
      box.append(el('p', 'tc-p', `Not enough for a career story: ${who} ${verb} in ${res.n} ${res.n === 1 ? 'Test' : 'Tests'} (${int(res.balls)} balls) in the ball-by-ball data under these filters. ` +
        `It takes at least ${res.need.n} Tests and ${int(res.need.balls)} balls.` + hint));
      return;
    }
    const grid = el('div', 'cs-grid'), left = el('div', 'cs-left'), chart = el('div', 'tc-chart cs-chart');
    const key = el('ul', 'cs-legend');
    const name = role === 'bat' ? 'Bat+' : 'Bowl+';
    [['cs-key-line', `Rolling ${name}`], ['cs-key-mean', `Career ${name} (${f0(res.mu)})`], ['cs-key-zero', 'Average Test player (100)']].forEach(([cls, text]) => {
      const li = el('li'); li.append(el('i', cls), document.createTextNode(text)); key.append(li);
    });
    const cfg = res.cfg;
    left.append(el('h4', 'cs-h4', `${who} · ${name}, rolling · ${ms.length} Tests, ${years(ms[0].year, ms[ms.length - 1].year)}`), chart, key,
      el('p', 'tc-note', `Each point covers the ${cfg.win} or so Tests around it (more if needed to reach ${int(cfg.winBalls)} balls and ${cfg.winCount} ${role === 'bat' ? 'dismissals' : 'wickets'}, up to ${cfg.winMax}). ` +
        'The flat bars in the shaded stretches are those Tests on their own, so a short, sharp spell reads further from 100 than the smoother line. ' +
        'Tests are spaced evenly, so injuries and gaps between series take no room.'));
    grid.append(left, card(ms, res, who, role, md));
    box.append(grid);
    draw(chart, ms, res, who, role);
  });

  // ---------- controls ----------
  const redraw = () => ['cs_body', 'spotlight_matches'].forEach((n) => dash.draw(n));
  const choose = (player, role) => {
    const ML = TC.ml();
    if (!role) {
      // no role given: stay in this one unless only the other has enough Tests
      const other = pick.role === 'bat' ? 'bowl' : 'bat';
      role = ML && !eligible(ML, pick.role).has(player) && eligible(ML, other).has(player) ? other : pick.role;
    }
    Object.assign(pick, {player, role});
    form.elements.player.value = player;
    $('#cs-feedback').textContent = '';
    dash.draw('cs_body');
  };
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const ML = TC.ml();
    if (!ML) return;
    const name = TC.findPlayer(namesFor(ML), form.elements.player.value) || TC.findPlayer(ML.players, form.elements.player.value);
    if (name) choose(name);
    else $('#cs-feedback').textContent = 'Choose a player from the suggestions. A story needs 30+ Tests in the ball-by-ball data.';
  });
  form.elements.player.addEventListener('change', () => {
    const ML = TC.ml();
    const name = ML && namesFor(ML).find((n) => n === form.elements.player.value);
    if (name) choose(name);
  });
  roleButtons.forEach((b) => b.addEventListener('click', () => choose(pick.player, b.dataset.csRole)));
  // Follow the Spotlight player, and every filter change.
  const select0 = TC.selectPlayer;
  TC.selectPlayer = (role, name) => { select0(role, name); choose(TC.canonicalName ? TC.canonicalName(name) : name, role); dash.draw('spotlight_matches'); };
  const model0 = TC.redrawModel;
  TC.redrawModel = () => { model0(); redraw(); };
  $('#spotlight-clear')?.addEventListener('click', () => dash.draw('spotlight_matches'));
  TC.openCareerStory = (role, name) => {
    TC.selectPlayer(role, name);
    choose(name, role);
    const ML = TC.ml();
    const story = ML && eligible(ML, role).has(name);
    const target = story ? section : $('#player-spotlight');
    // The target may sit in a tab that isn't showing: TC.reveal opens that tab first.
    if (TC.reveal) TC.reveal(target);
    else target.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
    (story ? form.elements.player : $('#spotlight-search input[name="player"]'))?.focus({preventScroll: true});
  };

  // ================= Spotlight: match-by-match impact =================
  const sgn = (v, d) => (v > 0 && +v.toFixed(d) !== 0 ? '+' : v < 0 && +v.toFixed(d) !== 0 ? '−' : '') + Math.abs(v).toFixed(d);
  // Batting: dismissal-adjusted runs above expected, r − o × xAvg, on a neutral 31-par pitch (TC.batImpact).
  // Bowling: wickets above expected, w − xw.
  const batParts = (e) => (e.bi ??= TC.batImpactParts(TC.ml(), e.runs, e.outs, e.xr, e.xo, [e.id]));
  const delta = (e, bat) => (bat ? batParts(e).impact : e.wkts - e.xw);
  const xAvgOf = (e) => batParts(e).xAvg;
  const figures = (e, bat) => (bat
    ? `${e.runs} runs${e.outs === 0 ? ' (not out)' : e.outs === 1 ? ', out once' : `, out ${e.outs} times`}, ${int(e.balls)} balls · xAvg ${xAvgOf(e).toFixed(1)} on a ${batParts(e).par.toFixed(0)}-par pitch`
    : `${e.wkts}/${e.conc} off ${int(e.balls)} balls · ${e.xw.toFixed(1)} wickets expected`);
  // "Ground, place" unless the ground's name already says where it is.
  const where = (e) => {
    const g = e.ground || e.place;
    return `v ${e.opp} · ${g}${e.ground && e.place && !g.includes(e.place) && !/,/.test(g) ? ', ' + e.place : ''}`;
  };

  function strip(box, ms, bat, who) {
    const W = box.clientWidth, H = 150, n = ms.length;
    const vals = ms.map((e) => delta(e, bat));
    const big = d3.max(vals, (v) => Math.abs(v)) || 1;
    const svg = d3.select(box).append('svg').attr('width', W).attr('height', H).attr('tabindex', 0).attr('role', 'img')
      .attr('aria-label', `${who}: ${bat ? 'runs' : 'wickets'} against expectation in each of ${n} Tests, oldest first. ` +
        `${vals.filter((v) => v > 0).length} beat it. Left and right arrow keys step through Tests.`);
    const m = {t: 8, r: 4, b: 20, l: TC.marginFor(svg, ['+' + Math.round(big)]) + 8};
    const x = d3.scaleBand().domain(d3.range(n)).range([m.l, W - m.r]).paddingInner(n > 80 ? 0.15 : 0.25);
    const y = d3.scaleLinear().domain([-big, big]).nice(4).range([H - m.b, m.t]);
    svg.append('g').attr('class', 'tc-grid').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickSize(-(W - m.l - m.r)).tickFormat(''));
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat((v) => (v > 0 ? '+' + v : String(v).replace('-', '−'))));
    svg.append('g').selectAll('rect').data(ms).join('rect')
      .attr('class', (e) => (delta(e, bat) >= 0 ? 'imp-up' : 'imp-down'))
      .attr('x', (_, i) => x(i)).attr('width', Math.max(1, x.bandwidth()))
      .attr('y', (e) => y(Math.max(0, delta(e, bat)))).attr('height', (e) => Math.max(1, Math.abs(y(delta(e, bat)) - y(0))));
    svg.append('line').attr('class', 'cs-ref').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(0)).attr('y2', y(0));
    let edge = -Infinity;
    ms.forEach((e, i) => {
      if (i && ms[i - 1].year === e.year) return;
      const left = Math.min(x(i), W - 30);
      if (left < edge) return;
      edge = left + 40;
      svg.append('text').attr('class', 'tc-axlab').attr('x', left).attr('y', H - 5).text(e.year);
    });
    const cursor = svg.append('rect').attr('class', 'imp-cursor').attr('y', m.t).attr('height', H - m.t - m.b).style('display', 'none');
    const tip = TC.tip(box);
    let at = -1;
    const show = (i) => {
      at = Math.max(0, Math.min(n - 1, i));
      const e = ms[at], d = delta(e, bat);
      cursor.attr('x', x(at) - 1).attr('width', Math.max(3, x.bandwidth() + 2)).style('display', null);
      TC.showTip(box, tip, [`${sgn(d, bat ? 0 : 1)} ${bat ? 'runs' : 'wickets'} vs expected`, `${day(e)} · ${where(e)}`, figures(e, bat)],
        x(at) + x.bandwidth() / 2, y(Math.max(0, d)));
    };
    const hide = () => { tip.hidden = true; cursor.style('display', 'none'); };
    const point = (ev) => {
      const [px] = d3.pointer(ev), step = x.step();
      show(Math.round((px - m.l - x.bandwidth() / 2) / step));
    };
    svg.on('pointermove', point).on('pointerdown', point)
      .on('pointerleave', (ev) => { if (ev.pointerType === 'mouse') hide(); })
      .on('blur', hide)
      .on('keydown', (ev) => {
        const jump = {ArrowLeft: -1, ArrowRight: 1, Home: -Infinity, End: Infinity}[ev.key];
        if (ev.key === 'Escape') { hide(); return; }
        if (jump === undefined) return;
        ev.preventDefault();
        show(at < 0 && Number.isFinite(jump) ? (jump < 0 ? n - 1 : 0) : at + jump);
      });
  }
  function testList(title, list, bat) {
    const wrap = el('div', 'imp-board');
    wrap.append(el('h4', 'cs-h4', title));
    const ol = el('ol', 'imp-list');
    list.forEach((e) => {
      const li = el('li', 'imp-row'), d = delta(e, bat);
      const what = el('span', 'imp-what');
      what.append(el('strong', null, `${day(e)} · ${where(e)}`), el('small', null, figures(e, bat)));
      li.append(what, el('span', 'imp-val ' + (d >= 0 ? 'cs-up' : 'cs-down'), sgn(d, bat ? 0 : 1)));
      ol.append(li);
    });
    wrap.append(ol);
    return wrap;
  }
  dash.draw('spotlight_matches', (box) => {
    const ML = TC.ml();
    const role = TC.selectionFor('bat') ? 'bat' : TC.selectionFor('bowl') ? 'bowl' : null;
    box.replaceChildren();
    if (!ML || !role) { box.hidden = true; return; }
    const who = TC.selectionFor(role), p = ML.players.indexOf(who);
    const ms = p < 0 ? [] : matchesOf(ML, role, p, meta());
    if (!ms.length) { box.hidden = true; return; }
    box.hidden = false;
    const bat = role === 'bat';
    const head = el('div', 'imp-head');
    const won = ms.filter((e) => delta(e, bat) > 0).length;
    head.append(el('h4', 'tc-h3', 'Match by match'),
      el('p', 'tc-note', `${bat ? 'Runs' : 'Wickets'} against expectation in each of ${who}'s ${ms.length} Tests under the filters, oldest first: ` +
        `green beat what an average Test ${bat ? 'batter would have scored for the same dismissals in those conditions' : 'bowler would have managed on the same balls'} (${won} of ${ms.length}), red fell short.`));
    const chart = el('div', 'tc-chart imp-strip');
    box.append(head, chart);
    strip(chart, ms, bat, who);
    if (ms.length >= 2) {
      const sorted = ms.slice().sort((a, b) => delta(b, bat) - delta(a, bat));
      const k = Math.min(5, Math.floor(ms.length / 2));
      const boards = el('div', 'imp-boards');
      boards.append(testList(`Top ${k} greatest Tests`, sorted.slice(0, k), bat),
        testList(`${k} toughest Tests`, sorted.slice(-k).reverse(), bat));
      box.append(boards);
    }
    const foot = el('p', 'tc-note');
    foot.append(el('span', 'tt-term', bat ? 'Runs above expected' : 'Wickets above expected'), bat
      ? ': runs scored above what an average batter would manage in the same number of dismissals under those exact match conditions (runs − dismissals × xAvg), scaled to a normal 31-par Test pitch, as in Greatest series & single Tests on the Matches & Grounds tab. It rewards both scoring and survival, and a run above expected on a minefield counts for more than one on a road.'
      : ': wickets taken minus the wickets an average Test bowler would have taken with the same balls to the same batters, as in Greatest series & single Tests on the Matches & Grounds tab.');
    box.append(foot);
  });
})();
