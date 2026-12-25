// Career Story: one player's rolling impact curve with its Peak, Slump and Comeback stretches, and what changed
// between them. Everything comes from the one-row-per-player-per-match rows already on the page (wb_ml_<fmt>.json,
// through WB.pass, so every filter applies) plus wb_style_<fmt>.json for pace and spin, fetched when the section
// is near the screen. The detection half is plain functions so it can be checked in Node.
// Loaded by src/white_ball_page_v2.html after wb-match.js.
(function () {
  // win/winBalls/winMax: the rolling window. elig*: smallest record that gets a story. peak*/low*: smallest and
  // largest stretch a chapter may cover.
  const T20 = {win: 15, winBalls: 400, winMax: 25, eligN: 30, eligB: 500, peakN: 15, peakMax: 60, lowN: 10, lowBalls: 200, lowMax: 45};
  const CFG = {IPL: T20, T20I: T20,
    ODI: {win: 20, winBalls: 800, winMax: 35, eligN: 35, eligB: 1000, peakN: 20, peakMax: 80, lowN: 10, lowBalls: 350, lowMax: 55}};
  const DROP = 12;        // runs per 100 balls below the career rate that makes a stretch a slump or dip
  const DROP_NEG = 8;     // a smaller drop is enough when it takes the player below an average one (0)
  const LIFT = 10;        // the level before a slump, and the comeback after it, must be this far above it
  const CHANCE_MAX = 0.8; // hide a slump that reshuffled careers produce more often than this
  const SHUFFLES = 200;

  // Totals of the numeric fields over matches i..j come from running sums.
  const KEYS = ['v', 'balls', 'outs', 'dot', 'bd', 'v_pp', 'b_pp', 'v_mid', 'b_mid', 'v_death', 'b_death'];
  function prefix(ms) {
    const P = {};
    KEYS.forEach((k) => {
      const a = new Float64Array(ms.length + 1);
      for (let i = 0; i < ms.length; i++) a[i + 1] = a[i] + ms[i][k];
      P[k] = a;
    });
    return P;
  }
  const total = (P, i, j) => Object.fromEntries(KEYS.map((k) => [k, P[k][j + 1] - P[k][i]]));
  const rate = (v, b) => (b > 0 ? 100 * v / b : null);

  // Centred window round each match: widen until it holds enough matches and balls (or reaches the cap).
  function rolling(ms, cfg) {
    const P = prefix(ms), n = ms.length, out = [];
    for (let c = 0; c < n; c++) {
      let i, j;
      for (let h = Math.floor(cfg.win / 2); ; h++) {
        i = Math.max(0, c - h); j = Math.min(n - 1, c + h);
        const len = j - i + 1;
        if ((len >= cfg.win && P.balls[j + 1] - P.balls[i] >= cfg.winBalls) || len >= cfg.winMax || len === n) break;
      }
      out.push({at: c, i, j, rate: rate(P.v[j + 1] - P.v[i], P.balls[j + 1] - P.balls[i])});
    }
    return out;
  }

  // The contiguous stretch with the highest score(i, j, v, balls); score returns null to rule a stretch out.
  function best(V, B, from, to, minN, maxN, minBalls, score) {
    let top = null;
    for (let i = from; i <= to - minN + 1; i++) {
      for (let j = i + minN - 1; j <= Math.min(to, i + maxN - 1); j++) {
        const b = B[j + 1] - B[i];
        if (b < minBalls) continue;
        const s = score(i, j, V[j + 1] - V[i], b);
        if (s !== null && (!top || s > top.score)) top = {i, j, score: s};
      }
    }
    return top;
  }

  // Slump rule: DROP below the career rate (or DROP_NEG and below average), after at least lowN matches that ran
  // LIFT higher. Score is the shortfall in runs scaled by sqrt(balls), so longer stretches count for more.
  function slumpScore(V, B, mu) {
    return (i, j, v, b) => {
      const r = 100 * v / b, drop = mu - r;
      if (!(drop >= DROP || (r < 0 && drop >= DROP_NEG))) return null;
      if (i === 0 || 100 * V[i] / B[i] < r + LIFT) return null;
      return (mu / 100 * b - v) / Math.sqrt(b);
    };
  }

  // How often the same matches in a random order produce a slump at least this strong. Seeded, so it never flickers.
  function chanceOf(ms, cfg, mu, score) {
    let seed = 20240601;
    const rand = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
    const order = ms.map((_, i) => i), n = ms.length;
    const V = new Float64Array(n + 1), B = new Float64Array(n + 1);
    let hits = 0;
    for (let t = 0; t < SHUFFLES; t++) {
      for (let i = n - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); const x = order[i]; order[i] = order[j]; order[j] = x; }
      for (let i = 0; i < n; i++) { V[i + 1] = V[i] + ms[order[i]].v; B[i + 1] = B[i] + ms[order[i]].balls; }
      const s = best(V, B, 0, n - 1, cfg.lowN, cfg.lowMax, cfg.lowBalls, slumpScore(V, B, mu));
      if (s && s.score >= score) hits++;
    }
    return hits / SHUFFLES;
  }

  // ms: one entry per match, oldest first, each with the KEYS fields and a year.
  function analyse(ms, fmt) {
    const cfg = CFG[fmt], n = ms.length;
    const P = prefix(ms), V = P.v, B = P.balls;
    const balls = B[n] || 0;
    const base = {n, balls, need: {n: cfg.eligN, balls: cfg.eligB}, cfg};
    if (n < cfg.eligN || balls < cfg.eligB) return {...base, ok: false};
    const mu = rate(V[n], balls);
    const chapter = (kind, s) => {
      const t = total(P, s.i, s.j);
      return {kind, i: s.i, j: s.j, y0: ms[s.i].year, y1: ms[s.j].year, rate: rate(t.v, t.balls), t};
    };

    const peakN = Math.min(cfg.peakN, n);
    const peakMax = Math.max(peakN, Math.min(cfg.peakMax, Math.round(n / 2)));
    const pk = best(V, B, 0, n - 1, peakN, peakMax, cfg.lowBalls, (i, j, v, b) => (v - mu / 100 * b) / Math.sqrt(b));
    const peak = pk && chapter('peak', pk);

    // A slump after the peak is the story; failing that, one before it.
    const score = slumpScore(V, B, mu);
    const search = (from, to) => (to - from + 1 >= cfg.lowN ? best(V, B, from, to, cfg.lowN, cfg.lowMax, cfg.lowBalls, score) : null);
    let sl = peak ? search(peak.j + 1, n - 1) || search(0, peak.i - 1) : search(0, n - 1);
    let chance = null, hidden = false;
    if (sl) {
      chance = chanceOf(ms, cfg, mu, sl.score);
      if (chance > CHANCE_MAX) { hidden = true; sl = null; }
    }
    const slump = sl && chapter('slump', sl);
    if (slump) { slump.dip = slump.rate >= 0; slump.chance = chance; }

    // A comeback needs a slump first, and has to get back to the career rate (and at least to average).
    let comeback = null;
    const peakAfter = !!(slump && peak && peak.i > slump.j);
    if (slump && !peakAfter) {
      const floor = Math.max(0, mu);
      const cb = n - 1 - slump.j >= cfg.lowN && best(V, B, slump.j + 1, n - 1, cfg.lowN, peakMax, cfg.lowBalls, (i, j, v, b) => {
        const r = 100 * v / b;
        return r >= floor && r >= slump.rate + LIFT ? (v - floor / 100 * b) / Math.sqrt(b) : null;
      });
      if (cb) comeback = chapter('comeback', cb);
    }
    return {...base, ok: true, mu, career: total(P, 0, n - 1), roll: rolling(ms, cfg), peak, slump, comeback, peakAfter,
      hiddenByChance: hidden, openAfterSlump: slump && !peakAfter ? n - 1 - slump.j : 0};
  }

  // ---------- what changed between two stretches ----------
  const SIGMA = {IPL: 2.7, T20I: 2.7, ODI: 3.4};   // spread of the per-ball value, runs
  const SPLIT_MIN = 60;                             // balls needed in a phase or against a type to quote a rate
  const SPLITS = [['pp', 'Powerplay'], ['mid', 'Middle'], ['death', 'Death']];
  const signed = (v) => (v == null ? '—' : (v >= 0.05 ? '+' : v <= -0.05 ? '−' : '') + Math.abs(v).toFixed(1));
  const years = (a, b) => (a === b ? String(a) : `${a}–${Math.floor(a / 100) === Math.floor(b / 100) ? String(b).slice(2) : b}`);

  // The figures compared across chapters, from one stretch's totals (plus pace and spin when loaded).
  function measures(t, types) {
    const b = t.balls;
    const out = {balls: b, rate: rate(t.v, b), dot: b ? 100 * t.dot / b : null, bdry: b ? 100 * t.bd / b : null, outs: t.outs,
      per: t.outs ? b / t.outs : null};
    SPLITS.forEach(([k]) => { out[k] = t['b_' + k] >= SPLIT_MIN ? rate(t['v_' + k], t['b_' + k]) : null; out['b_' + k] = t['b_' + k]; });
    ['pace', 'spin'].forEach((k) => {
      const a = types && types[k];
      out[k] = a && a.b >= SPLIT_MIN ? rate(a.v, a.b) : null; out['b_' + k] = a ? a.b : 0;
    });
    return out;
  }

  // The changes from a to b that point the same way as the change in rate, biggest first, one per family. Each is
  // scored by how far it is beyond ordinary scatter for those ball counts, so unlike figures can be ranked together.
  function drivers(a, b, role, fmt) {
    const way = Math.sign(b.rate - a.rate) || 1, bat = role === 'bat';
    const se = (p, n1, n2) => Math.sqrt(Math.max(p * (1 - p), 0.01) * (1 / n1 + 1 / n2));
    const found = [];
    const share = (key, family, x, y, good) => {
      const z = good * (y - x) / 100 / se((x + y) / 200, a.balls, b.balls);
      found.push({key, family, from: x, to: y, z});
    };
    share('dot', 'dot', a.dot, b.dot, bat ? -1 : 1);
    share('bdry', 'bdry', a.bdry, b.bdry, bat ? 1 : -1);
    const p1 = a.outs / a.balls, p2 = b.outs / b.balls;
    found.push({key: 'outs', family: 'outs', from: a.per, to: b.per, z: (bat ? -1 : 1) * (p2 - p1) / se((p1 + p2) / 2, a.balls, b.balls)});
    SPLITS.concat([['pace', 'pace'], ['spin', 'spin']]).forEach(([k]) => {
      if (a[k] == null || b[k] == null) return;
      const z = (b[k] - a[k]) / (100 * SIGMA[fmt] * Math.sqrt(1 / a['b_' + k] + 1 / b['b_' + k]));
      found.push({key: k, family: k === 'pace' || k === 'spin' ? 'type' : 'phase', from: a[k], to: b[k], z});
    });
    const seen = new Set();
    return found.filter((d) => d.z * way > 0.5).sort((x, y) => y.z * way - x.z * way)
      .filter((d) => !seen.has(d.family) && seen.add(d.family)).slice(0, 2);
  }

  function phrase(d, role) {
    const bat = role === 'bat', up = d.to > d.from;
    const pct = (v) => (Math.abs(d.to - d.from) < 2 ? v.toFixed(1) : String(Math.round(v))) + '%';
    const move = (rose, fell, fmt) => `${up ? rose : fell} from ${fmt(d.from)} to ${fmt(d.to)}`;
    if (d.key === 'dot') return `dot % ${move('rose', 'fell', pct)}`;
    if (d.key === 'bdry') return `${bat ? 'boundary %' : 'the share of balls hit for four or six'} ${move('rose', 'fell', pct)}`;
    if (d.key === 'outs') {
      const every = (v) => (v == null ? 'never' : `every ${Math.round(v)} balls`);
      return `${bat ? 'dismissals' : 'wickets'} went from ${d.from == null ? 'none' : 'one ' + every(d.from)} to ${d.to == null ? 'none' : 'one ' + every(d.to)}`;
    }
    const rates = move('rose', 'fell', signed);
    if (d.key === 'pace' || d.key === 'spin') return `the rate against ${d.key} ${rates}`;
    if (bat) return `${{pp: 'Powerplay', mid: 'middle-overs', death: 'death-overs'}[d.key]} scoring ${rates}`;
    return `runs saved ${{pp: 'in the Powerplay', mid: 'in the middle overs', death: 'at the death'}[d.key]} ${rates}`;
  }
  const list = (ds, role) => (ds.length ? ds.map((d) => phrase(d, role)).join(' and ') : 'no one split moved much; the change is spread across the game');
  const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

  // Two or three sentences. m holds measures() for peak, slump, comeback and the rest of the career outside the peak.
  function story(res, m, role, fmt, who) {
    const {peak, slump, comeback} = res;
    const name = role === 'bat' ? 'Runs Added' : 'runs saved';
    const tag = (c) => years(c.y0, c.y1);
    const low = slump && (slump.dip ? 'dip' : 'slump');
    const out = [];
    if (!slump) {
      if (peak) {
        const ds = drivers(m.rest, m.peak, role, fmt);
        out.push(`${who}'s best stretch is ${tag(peak)}: ${signed(peak.rate)} ${name} per 100 balls, against ${signed(m.rest.rate)} in the rest of the career.`);
        out.push(ds.length ? `Set against the rest, ${list(ds, role)}.` : `${cap(list(ds, role))}.`);
      }
      out.push(res.hiddenByChance
        ? 'No slump is marked: the worst run is no deeper than the same matches in a random order would usually throw up.'
        : `No slump is marked: no run of ${res.cfg.lowN}+ matches fell far enough below the career rate of ${signed(res.mu)}.`);
    } else if (res.peakAfter) {
      out.push(`${who}'s ${tag(slump)} ${low} (${signed(slump.rate)} ${name} per 100 balls) came before the peak.`);
      out.push(`By ${tag(peak)} (${signed(peak.rate)}), ${list(drivers(m.slump, m.peak, role, fmt), role)}.`);
    } else {
      const from = peak ? `, down from ${signed(peak.rate)} at the ${tag(peak)} peak` : '';
      const before = peak && peak.j < slump.i;
      out.push(before
        ? `In the ${tag(slump)} ${low} (${signed(slump.rate)} ${name} per 100 balls${from}), ${list(drivers(m.peak, m.slump, role, fmt), role)}.`
        : `${who}'s ${low} was ${tag(slump)}: ${signed(slump.rate)} ${name} per 100 balls.`);
      if (comeback) {
        out.push(`In the ${tag(comeback)} comeback (${signed(comeback.rate)}), ${list(drivers(m.slump, m.comeback, role, fmt), role)}.`);
      } else {
        out.push(res.openAfterSlump === 0
          ? 'No matches have followed it yet, so there is no comeback to judge.'
          : res.openAfterSlump < res.cfg.lowN
          ? `Only ${res.openAfterSlump} ${res.openAfterSlump === 1 ? 'match has' : 'matches have'} followed, too few to judge a comeback.`
          : `No run of ${res.cfg.lowN}+ matches since has climbed back to ${res.mu > 0 ? `the career rate of ${signed(res.mu)}` : 'an average player'}.`);
      }
    }
    return out.map(cap);
  }

  const Story = {CFG, analyse, rolling, measures, drivers, story, years, signed};
  if (typeof module !== 'undefined' && module.exports) module.exports = Story;
  if (typeof window === 'undefined' || !window.WB) return;

  // ================= the page =================
  const section = document.querySelector('#career-story');
  const picker = section.querySelector('#cs-player');
  const roleButtons = [...section.querySelectorAll('[data-cs-role]')];
  const DRAWS = ['cs_pick', 'cs_body'];
  const redraw = () => DRAWS.forEach((n) => dash.draw(n));
  WB.more.push(...DRAWS);
  const chosen = {};          // format -> {player, role}
  const COLOR = {peak: 'var(--color-ok)', slump: 'var(--color-bad)', comeback: 'var(--series-2)'};
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  // Pace and spin load once the section is close to the screen.
  let seen = !('IntersectionObserver' in window);
  if (!seen) {
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      seen = true; io.disconnect(); dash.draw('cs_body');
    }, {rootMargin: '600px 0px'});
    io.observe(section);
  }

  // ---------- data ----------
  const index = {};           // source id -> player index -> its rows
  function byPlayer(id, rows, c) {
    if (!index[id]) index[id] = d3.group(rows, (r) => r[c.p]);
    return index[id];
  }
  const rowsOf = (ML, role) => (role === 'bat' ? byPlayer(WB.fmt + '|bat', ML.bat, ML.bc) : byPlayer(WB.fmt + '|bowl', ML.bowl, ML.wc));
  function matchesOf(ML, role, p) {
    const bat = role === 'bat', c = bat ? ML.bc : ML.wc, date = ML.mc.date, year = ML.mc.year;
    return (rowsOf(ML, role).get(p) || [])
      .filter((r) => (r[c.balls] > 0 || (bat && r[c.outs] > 0)) && WB.pass(ML, r, c))
      .map((r) => {
        const m = ML.M[r[c.m]];
        return {id: r[c.m], date: m[date], year: m[year], v: r[c.v], balls: r[c.balls], outs: bat ? r[c.outs] : r[c.wkts], dot: r[c.dot],
          bd: bat ? r[c.f4] + r[c.f6] : r[c.c4] + r[c.c6], v_pp: r[c.v_pp], b_pp: r[c.b_pp], v_mid: r[c.v_mid], b_mid: r[c.b_mid],
          v_death: r[c.v_death], b_death: r[c.b_death]};
      })
      .sort((a, b) => a.date.localeCompare(b.date) || a.id - b.id);
  }
  // Who has enough matches for a story under the filters, by role.
  const eligibleCache = {};
  function eligible(ML, role) {
    const key = WB.fmt + '|' + role + '|' + JSON.stringify(WB.F);
    if (!eligibleCache[key]) {
      const bat = role === 'bat', c = bat ? ML.bc : ML.wc, cfg = CFG[WB.fmt], out = new Map();
      rowsOf(ML, role).forEach((rows, p) => {
        let n = 0, b = 0;
        for (const r of rows) if ((r[c.balls] > 0 || (bat && r[c.outs] > 0)) && WB.pass(ML, r, c)) { n++; b += r[c.balls]; }
        if (n >= cfg.eligN && b >= cfg.eligB) out.set(ML.players[p], b);
      });
      eligibleCache[key] = out;
    }
    return eligibleCache[key];
  }
  function current(ML) {
    const pick = chosen[WB.fmt] || (chosen[WB.fmt] = {player: 'V Kohli', role: 'bat'});
    if (!ML.players.includes(pick.player)) {
      const top = d3.greatest([...eligible(ML, pick.role)], (e) => e[1]);
      pick.player = top ? top[0] : ML.players[0];
    }
    return pick;
  }
  let last = null;
  function analysis(ML, who, role) {
    const key = [WB.fmt, role, who, JSON.stringify(WB.F)].join('|');
    if (!last || last.key !== key) {
      const ms = matchesOf(ML, role, ML.players.indexOf(who));
      last = {key, ms, res: analyse(ms, WB.fmt)};
    }
    return last;
  }
  // Per-match balls and value against pace and spin, for the chosen batter.
  function typeRows(ML, who) {
    if (!seen) return {status: 'loading'};
    const g = dash.data('style_' + WB.fmt);
    if (g.status !== 'ok') return {status: g.status};
    const d = g.data, c = Object.fromEntries(d.bat_cols.map((k, i) => [k, i]));
    const side = d.subtypes.map((s) => (s === 'RAP' || s === 'LAP' ? 'pace' : s === 'Unknown' ? null : 'spin'));
    const out = new Map();
    for (const r of byPlayer(WB.fmt + '|style', d.bat, c).get(ML.players.indexOf(who)) || []) {
      const k = side[r[c.s]];
      if (!k || !WB.pass(ML, r, c)) continue;
      let a = out.get(r[c.m]);
      if (!a) { a = {pace: {v: 0, b: 0}, spin: {v: 0, b: 0}}; out.set(r[c.m], a); }
      a[k].v += r[c.v]; a[k].b += r[c.balls];
    }
    return {status: 'ok', byMatch: out};
  }
  function typeTotals(types, ms, keep) {
    if (types.status !== 'ok') return null;
    const out = {pace: {v: 0, b: 0}, spin: {v: 0, b: 0}};
    ms.forEach((m, i) => {
      const a = keep(i) && types.byMatch.get(m.id);
      if (a) ['pace', 'spin'].forEach((k) => { out[k].v += a[k].v; out[k].b += a[k].b; });
    });
    return out;
  }

  // ---------- chart ----------
  const label = (c, res) => (c.kind === 'peak' ? (res.peakAfter ? 'Comeback peak' : c.rate > 0 ? 'Peak' : 'Best run')
    : c.kind === 'slump' ? (c.dip ? 'Dip' : 'Slump') : 'Comeback');
  const chaptersOf = (res) => [res.peak, res.slump, res.comeback].filter(Boolean).sort((a, b) => a.i - b.i);

  function draw(box, ms, res, who, role) {
    const W = box.clientWidth, narrow = W < 520, H = narrow ? 300 : 360, n = ms.length;
    const chapters = chaptersOf(res), name = role === 'bat' ? 'Runs Added' : 'runs saved';
    const svg = d3.select(box).append('svg').attr('width', W).attr('height', H).attr('tabindex', 0).attr('role', 'img')
      .attr('aria-label', `${who}: rolling ${name} per 100 balls over ${n} matches. ` +
        chapters.map((c) => `${label(c, res)} ${years(c.y0, c.y1)}, ${signed(c.rate)}`).join('. ') + '. Left and right arrow keys step through matches.');
    const vals = res.roll.map((p) => p.rate).concat(chapters.map((c) => c.rate), [0, res.mu]);
    const [lo, hi] = d3.extent(vals);
    const side = {r: 8, b: 22, l: WB.marginFor(svg, ['+100']) + 8};
    // Chapter labels go above the plot, each on the first line where it doesn't run into another.
    const half = (W - side.l - side.r) / n / 2;
    const x = d3.scaleLinear().domain([0, Math.max(1, n - 1)]).range([side.l + half, W - side.r - half]);
    const rows = [];
    const labels = chapters.map((c) => {
      const t = svg.append('text').attr('class', 'cs-chlab').style('fill', COLOR[c.kind]).attr('text-anchor', 'middle')
        .text(`${label(c, res)} · ${years(c.y0, c.y1)} (${signed(c.rate)})`);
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
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat((v) => (v > 0 ? '+' + v : String(v).replace('-', '−'))));
    const rule = (v, cls) => svg.append('line').attr('class', cls).attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(v)).attr('y2', y(v));
    rule(0, 'wb-ref');
    rule(res.mu, 'wb-diag');
    chapters.forEach((c) => svg.append('line').attr('x1', x(c.i) - half).attr('x2', x(c.j) + half).attr('y1', y(c.rate)).attr('y2', y(c.rate))
      .style('stroke', COLOR[c.kind]).attr('stroke-width', 3));
    svg.append('path').datum(res.roll).attr('class', 'cs-curve').attr('d', d3.line().x((p) => x(p.at)).y((p) => y(p.rate)).curve(d3.curveMonotoneX));
    // a year under each season's first match, where there is room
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
    const tip = WB.tip(box);
    let at = -1;
    const show = (i) => {
      at = Math.max(0, Math.min(n - 1, i));
      const p = res.roll[at], chapter = chapters.find((c) => at >= c.i && at <= c.j);
      cursor.attr('x1', x(at)).attr('x2', x(at)).style('display', null);
      dot.attr('cx', x(at)).attr('cy', y(p.rate)).style('display', null);
      WB.showTip(box, tip, [`${signed(p.rate)} per 100 balls`, `Match ${at + 1} of ${n} · ${ms[at].year}`,
        `Average of matches ${p.i + 1}–${p.j + 1}`].concat(chapter ? [`In the ${label(chapter, res).toLowerCase()} stretch`] : []), x(at), y(p.rate));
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
  function table(res, m, role, types) {
    const bat = role === 'bat';
    const cols = ['peak', 'slump', 'comeback'];
    const wrap = el('table', 'cs-table');
    const head = wrap.createTHead().insertRow();
    head.append(el('th', null, 'Metric'));
    cols.forEach((k) => {
      const c = res[k], th = el('th');
      th.scope = 'col';
      const title = el('span', 'cs-col', c ? label(c, res).replace('Comeback peak', 'Peak') : k === 'peak' ? 'Peak' : k === 'slump' ? 'Slump' : 'Comeback');
      if (c) title.style.borderColor = COLOR[k];
      th.append(title, el('small', null, c ? years(c.y0, c.y1) : k === 'comeback' && res.peakAfter ? 'is the peak' : 'none'));
      head.append(th);
    });
    const body = wrap.createTBody();
    const row = (name, fn) => {
      const tr = body.insertRow(), th = el('th', null, name);
      th.scope = 'row'; tr.append(th);
      cols.forEach((k) => {
        const td = tr.insertCell();
        if (!res[k]) { td.textContent = '—'; td.className = 'cs-none'; return; }
        fn(td, m[k], res[k]);
      });
    };
    const rated = (td, v, balls) => {
      td.textContent = signed(v);
      if (v == null) td.title = `Under ${SPLIT_MIN} balls (${balls})`;
      else { td.className = v >= 0.05 ? 'cs-up' : v <= -0.05 ? 'cs-down' : ''; if (balls != null) td.title = `${balls} balls`; }
    };
    row('Matches', (td, _, c) => { td.textContent = String(c.j - c.i + 1); });
    row(`${bat ? 'Runs Added' : 'Runs saved'} /100b`, (td, v) => { rated(td, v.rate, v.balls); td.classList.add('cs-key'); });
    row('Dot %', (td, v) => { td.textContent = v.dot.toFixed(1); });
    row('Bdry %', (td, v) => { td.textContent = v.bdry.toFixed(1); });
    row(bat ? 'Balls per out' : 'Balls per wicket', (td, v) => { td.textContent = v.per == null ? '—' : v.per.toFixed(1); });
    SPLITS.forEach(([k, name]) => row(name, (td, v) => rated(td, v[k], v['b_' + k])));
    if (bat) {
      [['pace', 'v pace'], ['spin', 'v spin']].forEach(([k, name]) => row(name, (td, v) => {
        if (types.status === 'ok') rated(td, v[k], v['b_' + k]);
        else td.textContent = types.status === 'error' ? '—' : '…';
      }));
    }
    return wrap;
  }

  function card(ms, res, who, role, types) {
    const box = el('div', 'cs-story');
    box.append(el('h4', 'tc-h3', 'What actually changed?'));
    const within = (c) => (i) => i >= c.i && i <= c.j;
    const m = {};
    ['peak', 'slump', 'comeback'].forEach((k) => { if (res[k]) m[k] = measures(res[k].t, typeTotals(types, ms, within(res[k]))); });
    if (res.peak) {
      const rest = Object.fromEntries(KEYS.map((k) => [k, res.career[k] - res.peak.t[k]]));
      m.rest = measures(rest, typeTotals(types, ms, (i) => !within(res.peak)(i)));
    }
    const text = el('p', 'cs-text', story(res, m, role, WB.fmt, WB.surname(who)).join(' '));
    box.append(text, table(res, m, role, types));
    if (res.slump) {
      const pct = Math.round(100 * res.slump.chance);
      box.append(el('p', 'tc-note', `Luck check: the same matches in a random order give a stretch this bad ${pct < 1 ? 'less than 1' : pct}% of the time, so ${
        pct <= 20 ? 'it is unlikely to be luck alone' : pct <= 50 ? 'luck may have played some part' : 'luck could easily explain much of it'}.`));
    }
    if (role === 'bowl') box.append(el('p', 'tc-note', 'The pace and spin split covers batting only: the data has no batter handedness for bowlers.'));
    return box;
  }

  // ---------- draw ----------
  dash.draw('cs_pick', (sel) => {
    const ML = WB.ml();
    if (!ML) { sel.disabled = true; sel.replaceChildren(new Option('Loading…', '')); return; }
    const pick = current(ML);
    // everyone with a story either way; picking a bowler while on Batting switches over (see choose)
    const names = [...new Set([...eligible(ML, 'bat').keys(), ...eligible(ML, 'bowl').keys()])];
    if (!names.includes(pick.player)) names.push(pick.player);
    names.sort((a, b) => a.localeCompare(b));
    sel.disabled = false;
    sel.replaceChildren(...names.map((v) => new Option(v, v)));
    sel.value = pick.player;
  });

  dash.draw('cs_body', (box) => {
    const ML = WB.ml(), g = dash.data('ml_' + WB.fmt);
    if (!ML) {
      box.classList.toggle('dash-skeleton', g.status !== 'error');
      box.textContent = g.status === 'error' ? "Couldn't load the match data." : '';
      return;
    }
    box.classList.remove('dash-skeleton');
    box.replaceChildren();
    const {player: who, role} = current(ML);
    roleButtons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.csRole === role)));
    const {ms, res} = analysis(ML, who, role);
    const verb = role === 'bat' ? 'batted' : 'bowled';
    if (!res.ok) {
      box.append(el('p', 'tc-p', `Not enough for a career story: ${who} ${verb} in ${res.n} ${res.n === 1 ? 'match' : 'matches'} (${res.balls} balls) under these filters. ` +
        `It takes at least ${res.need.n} matches and ${res.need.balls} balls.`));
      return;
    }
    const grid = el('div', 'cs-grid'), left = el('div', 'cs-left'), chart = el('div', 'tc-chart cs-chart');
    const key = el('ul', 'cs-legend');
    [['cs-key-line', 'Rolling rate'], ['cs-key-mean', `Career rate (${signed(res.mu)})`], ['cs-key-zero', 'Average player (0)']].forEach(([cls, text]) => {
      const li = el('li'); li.append(el('i', cls), document.createTextNode(text)); key.append(li);
    });
    const cfg = res.cfg;
    left.append(el('h4', 'wb-h4', `${role === 'bat' ? 'Runs Added' : 'Runs saved'} per 100 balls, rolling`), chart, key,
      el('p', 'tc-note', `Each point on the line covers the ${cfg.win} or so matches around it (more if needed to reach ${cfg.winBalls} balls, up to ${cfg.winMax}). ` +
        'The flat bars in the shaded stretches are the average of just those matches, so a short, sharp spell reads further from zero than the smoother line. ' +
        'Matches are spaced evenly, so injuries and off-seasons take no room.'));
    grid.append(left);
    box.append(grid);
    grid.append(card(ms, res, who, role, role === 'bat' ? typeRows(ML, who) : {status: 'none'}));
    draw(chart, ms, res, who, role);
  });

  // ---------- controls ----------
  const choose = (player, role) => {
    const ML = WB.ml();
    const pick = chosen[WB.fmt] || {player, role: 'bat'};
    if (!role) {
      // no role given: stay in this one unless only the other has enough matches
      const other = pick.role === 'bat' ? 'bowl' : 'bat';
      role = ML && !eligible(ML, pick.role).has(player) && eligible(ML, other).has(player) ? other : pick.role;
    }
    chosen[WB.fmt] = {player, role};
    redraw();
  };
  picker.addEventListener('change', () => choose(picker.value));
  roleButtons.forEach((b) => b.addEventListener('click', () => {
    const pick = chosen[WB.fmt] || {player: 'V Kohli'};
    choose(pick.player, b.dataset.csRole);
  }));
  // Follow a player picked anywhere else on the page.
  const select0 = WB.selectPlayer;
  WB.selectPlayer = (role, name) => { select0(role, name); choose(name, role); };
  document.addEventListener('change', (e) => {
    const t = e.target;
    if (t.matches('[data-draw="bt_pick"]')) choose(t.value, 'bat');
    else if (t.matches('[data-draw="wt_pick"]')) choose(t.value, 'bowl');
    else if (t.matches('#phase-player')) choose(t.value, document.querySelector('#phase-role').value);
    else if (t.matches('#si-player')) choose(t.value);
  });
})();
