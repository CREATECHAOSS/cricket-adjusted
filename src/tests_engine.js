// Filter engine for the ball-by-ball section: rebuilds the batter/bowler leaderboards and yearly rows
// from one-row-per-player-per-Test data, so every number follows the filters.
(function () {
  const F = TC.F = {team: '', opp: '', side: '', country: '', y0: 0, y1: 9999, kind: '', series: '',
    bMin: 3000, wMinBalls: 3000, wMinWkts: 30};
  let ML = null, cacheKey = '', cache = {};
  const ready = () => {
    const g = dash.data('ml');
    if (g.status !== 'ok') return g.status;
    if (!ML) {
      const d = g.data, idx = (cols) => Object.fromEntries(cols.map((c, i) => [c, i]));
      ML = {players: d.players, teams: d.teams, M: d.matches, mc: idx(d.match_cols), bat: d.bat, bc: idx(d.bat_cols), bowl: d.bowl, wc: idx(d.bowl_cols)};
      const years = d.matches.map((m) => m[ML.mc.year]);
      ML.yMin = Math.min(...years); ML.yMax = Math.max(...years);
    }
    return 'ok';
  };
  TC.ml = () => (ready() === 'ok' ? ML : null);
  // Does this player-match row pass the match filters? t = player's team, o = opposition
  const pass = (row, c, useF) => {
    const f = useF ? F : null;
    if (!f) return true;
    const m = ML.M[row[c.m]], mc = ML.mc;
    if (f.team !== '' && row[c.t] !== +f.team) return false;
    if (f.opp !== '' && row[c.o] !== +f.opp) return false;
    if (m[mc.year] < f.y0 || m[mc.year] > f.y1) return false;
    if (f.kind && m[mc.kind] !== f.kind) return false;
    if (f.country && m[mc.country] !== f.country) return false;
    if (f.series && !String(m[mc.event]).toLowerCase().includes(f.series)) return false;
    if (f.side !== '') {
      const side = row[c.t] === m[mc.t1] ? m[mc.side1] : m[mc.side2];
      if (side !== +f.side) return false;
    }
    return true;
  };
  TC.filtersOn = () => F.team !== '' || F.opp !== '' || F.side !== '' || F.country || F.kind || F.series ||
    (ML && (F.y0 > ML.yMin || F.y1 < ML.yMax));
  function sumBy(rows, c, keyFn, fields) {
    const out = new Map();
    for (const r of rows) {
      const k = keyFn(r);
      let a = out.get(k);
      if (!a) { a = {n: 0, mids: new Set(), teams: new Map(), y0: 9999, y1: 0}; fields.forEach((f) => { a[f] = 0; }); out.set(k, a); }
      fields.forEach((f) => { a[f] += r[c[f]]; });
      a.n++; a.mids.add(r[c.m]);
      a.teams.set(r[c.t], (a.teams.get(r[c.t]) || 0) + 1);
      const y = ML.M[r[c.m]][ML.mc.year]; if (y < a.y0) a.y0 = y; if (y > a.y1) a.y1 = y;
    }
    return out;
  }
  const teamName = (a) => [...a.teams.keys()].map((t) => ML.teams[t]).filter((t) => t !== 'ICC World XI').sort().join('/');
  const BF = ['runs', 'outs', 'balls', 'xr', 'xo', 'xrc', 'xoc', 'xrb', 'xob', 'top', 'dots', 'fours', 'sixes', 'ir', 'io', 'oR', 'oO'];
  const WF = ['balls', 'wkts', 'xw', 'conc', 'xc', 't7', 'oC', 'oW'];
  const r1 = (v) => Math.round(v * 10) / 10, r2 = (v) => Math.round(v * 100) / 100;
  function build(useF) {
    const c = ML.bc, w = ML.wc;
    const bat = ML.bat.filter((r) => pass(r, c, useF)), bowl = ML.bowl.filter((r) => pass(r, w, useF));
    const bMin = useF ? F.bMin : 3000, wB = useF ? F.wMinBalls : 3000, wW = useF ? F.wMinWkts : 30;
    const xbat = [];
    sumBy(bat, c, (r) => r[c.p], BF).forEach((a, p) => {
      if (a.balls < bMin || a.outs < 3 || a.top / a.balls < 0.6) return;
      const avg = a.runs / a.outs, xavg = a.xr / a.xo;
      xbat.push({player: ML.players[p], team: teamName(a), span: a.y0 + '–' + a.y1, tests: a.mids.size, balls: a.balls, runs: a.runs, outs: a.outs,
        avg: r2(avg), xavg: r2(xavg), bat_plus: r1(100 * avg / xavg), survival_plus: r1(100 * a.xo / a.outs), scoring_plus: r1(100 * a.runs / a.xr),
        runs_above_avg: Math.round((avg - xavg) * a.outs), pitch_toughness: r1(100 * (a.xrb / a.xob) / (a.xrc / a.xoc)),
        attack_toughness: r1(100 * (a.xrc / a.xoc) / xavg), sr: r1(100 * a.runs / a.balls), dot_pct: r1(100 * a.dots / a.balls),
        match_factor: a.io && a.oO ? r2((a.ir / a.io) / (a.oR / a.oO)) : null, match_avg: a.oO ? r2(a.oR / a.oO) : null});
    });
    const xbowl = [];
    sumBy(bowl, w, (r) => r[w.p], WF).forEach((a, p) => {
      if (a.balls < wB || a.wkts < wW || a.wkts === 0) return;
      const avg = a.conc / a.wkts, xavg = a.xc / a.xw;
      xbowl.push({player: ML.players[p], team: teamName(a), span: a.y0 + '–' + a.y1, tests: a.mids.size, balls: a.balls, wkts: a.wkts,
        xwkts: r1(a.xw), wkts_above_exp: r1(a.wkts - a.xw), avg: r2(avg), xavg: r2(xavg), bowl_plus: r1(100 * xavg / avg),
        wkts_plus: r1(100 * a.wkts / a.xw), econ_plus: r1(100 * a.xc / a.conc), sr: r1(a.balls / a.wkts), econ: r2(6 * a.conc / a.balls),
        top7_wkt_pct: r1(100 * a.t7 / a.wkts), match_factor: a.oW ? r2((a.oC / a.oW) / avg) : null, match_avg: a.oW ? r2(a.oC / a.oW) : null});
    });
    const xyears = [];
    sumBy(bat, c, (r) => r[c.p] + '|' + ML.M[r[c.m]][ML.mc.year], BF).forEach((a, k) => {
      if (a.balls < 300) return;
      const [p, y] = k.split('|'), xa = a.xr / a.xo;
      xyears.push({player: ML.players[+p], year: +y, balls: a.balls, runs: a.runs, outs: a.outs, bat_plus: r1(100 * ((a.runs + 3 * xa) / (a.outs + 3)) / xa)});
    });
    const xbowlyears = [];
    sumBy(bowl, w, (r) => r[w.p] + '|' + ML.M[r[w.m]][ML.mc.year], WF).forEach((a, k) => {
      if (a.balls < 600 || a.xw === 0) return;
      const [p, y] = k.split('|'), xa = a.xc / a.xw;
      xbowlyears.push({player: ML.players[+p], year: +y, balls: a.balls, wkts: a.wkts, runs: a.conc, bowl_plus: r1(100 * xa / ((a.conc + 3 * xa) / (a.wkts + 3)))});
    });
    return {xbat, xbowl, xyears, xbowlyears, nTests: new Set(bat.map((r) => r[c.m])).size};
  }
  // Same shape as dash.data: computed sets come from the filtered rows, everything else passes through.
  TC.get = function (id, base) {
    if (!['xbat', 'xbowl', 'xyears', 'xbowlyears'].includes(id)) return dash.data(id);
    const st = ready();
    if (st !== 'ok') return {status: st, data: []};
    const key = base ? 'base' : JSON.stringify(F);
    if (!cache[key]) cache[key] = build(!base);
    return {status: 'ok', data: cache[key][id]};
  };
  TC.count = () => (ready() === 'ok' ? (cache[JSON.stringify(F)] || (cache[JSON.stringify(F)] = build(true))).nTests : 0);
  TC.redrawModel = () => ['xb_rows', 'xw_rows', 'bat_scatter', 'bowl_scatter', 'trend_pick', 'trend_chart', 'btrend_pick', 'btrend_chart', 'f_summary']
    .forEach((n) => dash.draw(n));

  // Filter controls whose choices come from the data
  const opts = (sel, list, value, allLabel) => {
    sel.replaceChildren(new Option(allLabel, ''), ...list.map(([v, l]) => new Option(l, v)));
    sel.value = value;
  };
  const teamList = () => ML.teams.map((t, i) => [String(i), t]).filter(([, t]) => t !== 'ICC World XI').sort((a, b) => a[1].localeCompare(b[1]));
  dash.draw('f_team', (sel) => { if (ready() !== 'ok') return; opts(sel, teamList(), F.team, 'All teams'); sel.onchange = () => { F.team = sel.value; TC.redrawModel(); }; });
  dash.draw('f_opp', (sel) => { if (ready() !== 'ok') return; opts(sel, teamList(), F.opp, 'Any opposition'); sel.onchange = () => { F.opp = sel.value; TC.redrawModel(); }; });
  dash.draw('f_country', (sel) => {
    if (ready() !== 'ok') return;
    const cs = [...new Set(ML.M.map((m) => m[ML.mc.country]))].filter((x) => x && x !== 'Other').sort();
    opts(sel, cs.map((x) => [x, x]), F.country, 'Any country');
    sel.onchange = () => { F.country = sel.value; TC.redrawModel(); };
  });
  const yearSel = (key, first) => (sel) => {
    if (ready() !== 'ok') return;
    const ys = []; for (let y = ML.yMin; y <= ML.yMax; y++) ys.push(y);
    if (first ? F.y0 < ML.yMin : F.y1 > ML.yMax) F[key] = first ? ML.yMin : ML.yMax;
    sel.replaceChildren(...ys.map((y) => new Option(String(y), String(y))));
    sel.value = String(F[key]);
    sel.onchange = () => { F[key] = +sel.value; TC.redrawModel(); };
  };
  dash.draw('f_y0', yearSel('y0', true));
  dash.draw('f_y1', yearSel('y1', false));
  dash.draw('f_summary', (el) => {
    if (ready() !== 'ok') { el.textContent = 'Loading match data…'; return; }
    const n = TC.count(), b = TC.get('xbat').data.length, w = TC.get('xbowl').data.length;
    el.textContent = `${n} Tests match these filters: ${b} batters and ${w} bowlers qualify.` + (TC.filtersOn() ? '' : ' No filters on.');
  });
  const on = (sel, ev, fn) => document.querySelectorAll(sel).forEach((e) => e.addEventListener(ev, () => fn(e)));
  on('#f-side', 'change', (e) => { F.side = e.value; TC.redrawModel(); });
  on('#f-kind', 'change', (e) => { F.kind = e.value; TC.redrawModel(); });
  let tmr = null;
  on('#f-series', 'input', (e) => { clearTimeout(tmr); tmr = setTimeout(() => { F.series = e.value.trim().toLowerCase(); TC.redrawModel(); }, 250); });
  on('#xb-min', 'change', (e) => { F.bMin = +e.value; TC.redrawModel(); });
  on('#xw-min', 'change', (e) => { F.wMinBalls = +e.value; TC.redrawModel(); });
  on('#xw-minw', 'change', (e) => { F.wMinWkts = +e.value; TC.redrawModel(); });
  on('#f-reset', 'click', () => {
    Object.assign(F, {team: '', opp: '', side: '', country: '', y0: ML ? ML.yMin : 0, y1: ML ? ML.yMax : 9999, kind: '', series: ''});
    document.querySelectorAll('#f-side, #f-kind').forEach((e) => { e.value = ''; });
    document.querySelectorAll('#f-series').forEach((e) => { e.value = ''; });
    ['f_team', 'f_opp', 'f_country', 'f_y0', 'f_y1'].forEach((n) => dash.draw(n));
    TC.redrawModel();
  });
})();
