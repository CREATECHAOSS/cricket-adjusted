// Filter engine: rebuilds every leaderboard, chart and season row from one-row-per-player-per-match data,
// so all numbers follow the filters. Each format's file loads the first time you switch to it.
// Loaded by src/white_ball_page_v2.html after window.WB is set up; wb-tactics.js builds on WB.pass and WB.ml.
(function () {
  const DEF = {IPL: {bMin: 500, wMin: 480}, T20I: {bMin: 500, wMin: 480}, ODI: {bMin: 1500, wMin: 1200}};
  const F = WB.F = {team: '', opp: '', side: '', country: '', y0: 0, y1: 9999, kind: '', series: '', inn: '',
    bMin: 500, bRuns: 0, wMin: 480, wWk: 0, wMat: 0};
  const MLS = {}, cache = {};
  // Renamed IPL franchises are one franchise everywhere on the page: the same aliases as scripts/wb_ridge_model.py
  // (TEAM_ALIASES) and scripts/wb_ipl_stints.py. Different clubs (Deccan Chargers and Sunrisers, the two Gujarat sides,
  // Pune Warriors and Rising Pune Supergiant) stay apart. Each format's ML.fr maps a raw team index to its franchise's.
  const ALIAS = {'Delhi Daredevils': 'Delhi Capitals', 'Kings XI Punjab': 'Punjab Kings',
    'Royal Challengers Bangalore': 'Royal Challengers Bengaluru', 'Rising Pune Supergiants': 'Rising Pune Supergiant'};
  const CODE = {'Chennai Super Kings': 'CSK', 'Deccan Chargers': 'DCH', 'Delhi Capitals': 'DC', 'Gujarat Lions': 'GL',
    'Gujarat Titans': 'GT', 'Kochi Tuskers Kerala': 'KTK', 'Kolkata Knight Riders': 'KKR', 'Lucknow Super Giants': 'LSG',
    'Mumbai Indians': 'MI', 'Pune Warriors': 'PWI', 'Punjab Kings': 'PBKS', 'Rajasthan Royals': 'RR',
    'Rising Pune Supergiant': 'RPS', 'Royal Challengers Bengaluru': 'RCB', 'Sunrisers Hyderabad': 'SRH'};
  WB.franchise = (name) => ALIAS[name] || name;
  WB.teamCode = (name) => CODE[name] || name;
  function ml() {
    const id = 'ml_' + WB.fmt, g = dash.data(id);
    if (g.status !== 'ok') return {status: g.status};
    if (!MLS[WB.fmt]) {
      const d = g.data, idx = (cols) => Object.fromEntries(cols.map((c, i) => [c, i]));
      const M = {players: d.players, teams: d.teams, M: d.matches, mc: idx(d.match_cols), bat: d.bat, bc: idx(d.bat_cols), bowl: d.bowl, wc: idx(d.bowl_cols)};
      M.fr = d.teams.map((t, i) => (WB.fmt === 'IPL' && ALIAS[t] ? d.teams.indexOf(ALIAS[t]) : i));
      const ys = d.matches.map((m) => m[M.mc.year]);
      M.yMin = Math.min(...ys); M.yMax = Math.max(...ys);
      MLS[WB.fmt] = M;
    }
    return {status: 'ok', ML: MLS[WB.fmt]};
  }
  WB.ml = () => ml().ML || null;
  // inn: '1' keeps matches where the player's side batted first (setting a target), '2' where it chased.
  // skipInn lets a chart compare both innings under every other filter.
  const pass = WB.pass = (ML, row, c, skipInn) => {
    const m = ML.M[row[c.m]], mc = ML.mc;
    if (F.inn && !skipInn && (m[mc.bat1] === row[c.t]) !== (F.inn === '1')) return false;
    if (F.team !== '' && ML.fr[row[c.t]] !== +F.team) return false;
    if (F.opp !== '' && ML.fr[row[c.o]] !== +F.opp) return false;
    if (m[mc.year] < F.y0 || m[mc.year] > F.y1) return false;
    if (F.kind && m[mc.kind] !== F.kind) return false;
    if (F.country && m[mc.country] !== F.country) return false;
    if (F.series) {
      const hay = (String(m[mc.event]) + ' ' + String(m[mc.season])).toLowerCase();
      if (!hay.includes(F.series)) return false;
    }
    if (F.side !== '') {
      const side = row[c.t] === m[mc.t1] ? m[mc.side1] : m[mc.side2];
      if (side !== +F.side) return false;
    }
    return true;
  };
  WB.filtersOn = () => {
    const M = WB.ml();
    return F.team !== '' || F.opp !== '' || F.side !== '' || F.inn || F.country || F.kind || F.series || (M && (F.y0 > M.yMin || F.y1 < M.yMax));
  };
  function sumBy(ML, rows, c, keyFn, fields) {
    const out = new Map();
    for (const r of rows) {
      const k = keyFn(r);
      let a = out.get(k);
      if (!a) { a = {n: 0, apps: 0, wpa: 0, wn: 0, teams: new Map(), tballs: new Map(), y0: 9999, y1: 0}; fields.forEach((f) => { a[f] = 0; }); out.set(k, a); }
      fields.forEach((f) => { a[f] += r[c[f]]; });
      a.n++;
      const app = c.outs === undefined || r[c.balls] > 0 || r[c.outs] > 0;
      if (app) a.apps++;
      // Win probability added (percentage points) and the innings it covers: a no-result has wpa null and is left out.
      if (c.wpa !== undefined && r[c.wpa] != null) { a.wpa += r[c.wpa]; if (app) a.wn++; }
      a.teams.set(r[c.t], (a.teams.get(r[c.t]) || 0) + 1);
      const fr = ML.fr ? ML.fr[r[c.t]] : r[c.t];   // balls per franchise (IPL renames merged)
      a.tballs.set(fr, (a.tballs.get(fr) || 0) + (r[c.balls] || 0) + 1e-6);
      const y = ML.M[r[c.m]][ML.mc.year]; if (y < a.y0) a.y0 = y; if (y > a.y1) a.y1 = y;
    }
    return out;
  }
  const BF = ['runs', 'balls', 'outs', 'v', 'v_pp', 'b_pp', 'v_mid', 'b_mid', 'v_death', 'b_death', 'oR', 'oF', 'oO', 'f4', 'f6', 'dot'];
  const WF = ['balls', 'conc', 'wkts', 'v', 'v_pp', 'b_pp', 'v_mid', 'b_mid', 'v_death', 'b_death', 'oC', 'oB', 'oW', 'dot', 'c4', 'c6'];
  WB.sumBy = sumBy;
  const r1 = (v) => Math.round(v * 10) / 10, r2 = (v) => Math.round(v * 100) / 100;
  const per100 = (v, b) => (b >= 60 ? r1(100 * v / b) : null);
  // Wins Added: summed win probability added, in whole matches (100 percentage points = one match swung from certain
  // defeat to certain win). WPA / Inns: the average swing per innings (bowlers: per match bowled), in points.
  // Both sum only the rows the filters keep, so Setting / Chasing and a franchise stint apply as everywhere else.
  const wpaCols = (a) => ({wa: r2(a.wpa / 100), wpai: a.wn ? r2(a.wpa / a.wn) : null});
  // IPL: the franchise with the most balls under the filters is the player's team; `teams` lists every franchise in
  // that order, with its balls (`teamBalls`), for the tables' "+N" badge. Internationals keep the joined side names.
  function teamName(ML, a) {
    if (WB.fmt !== 'IPL') {
      const ts = [...a.teams.entries()].sort((x, y) => y[1] - x[1]).map(([t]) => ML.teams[t]);
      return {team: ts.slice().sort().join('/')};
    }
    const fs = [...a.tballs.entries()].sort((x, y) => y[1] - x[1] || ML.teams[x[0]].localeCompare(ML.teams[y[0]]));
    return {team: ML.teams[fs[0][0]], teams: fs.map(([t]) => ML.teams[t]), teamBalls: fs.map(([, b]) => Math.round(b))};
  }
  function build(ML, useF) {
    const c = ML.bc, w = ML.wc, fmt = WB.fmt;
    const ok = (row, cc) => !useF || pass(ML, row, cc);
    const bat = ML.bat.filter((r) => ok(r, c)), bowl = ML.bowl.filter((r) => ok(r, w));
    const d = DEF[fmt];
    const bMin = useF ? F.bMin : d.bMin, bRuns = useF ? F.bRuns : 0, wMin = useF ? F.wMin : d.wMin, wWk = useF ? F.wWk : 0, wMat = useF ? F.wMat : 0;
    const matchIds = new Set(bat.map((r) => r[c.m]));
    const matchPairs = d3.rollups(matchIds, (ids) => ids.length, (id) => {
      const m = ML.M[id];
      return [m[ML.mc.t1], m[ML.mc.t2]].sort((a, b) => a - b).join(',');
    }).map(([key, count]) => [...key.split(',').map((i) => ML.teams[+i]), count]);
    const out = {bat: [], bowl: [], batyears: [], bowlyears: [], matchPairs, nMatches: matchIds.size};
    sumBy(ML, bat, c, (r) => r[c.p], BF).forEach((a, p) => {
      if (a.balls < bMin || a.runs < bRuns || a.balls === 0) return;
      const sr = 100 * a.runs / a.balls, avg = a.outs ? a.runs / a.outs : null;
      out.bat.push({fmt, player: ML.players[p], ...teamName(ML, a), span: a.y0 + '–' + a.y1, inns: a.apps, runs: a.runs, balls: a.balls,
        sr: r1(sr), avg: avg == null ? null : r1(avg), dotp: r1(100 * a.dot / a.balls), bdry: r1(100 * (a.f4 + a.f6) / a.balls),
        f4: a.f4, f6: a.f6, ra: r1(a.v), ra100: r2(100 * a.v / a.balls), ...wpaCols(a),
        ra_pp: per100(a.v_pp, a.b_pp), ra_mid: per100(a.v_mid, a.b_mid), ra_death: per100(a.v_death, a.b_death), phaseTotals: [a.v_pp, a.v_mid, a.v_death],
        b_pp: a.b_pp, b_mid: a.b_mid, b_death: a.b_death,
        mf_sr: a.oF ? r2(sr / (100 * a.oR / a.oF)) : null, mf_avg: avg != null && a.oO ? r2(avg / (a.oR / a.oO)) : null});
    });
    sumBy(ML, bowl, w, (r) => r[w.p], WF).forEach((a, p) => {
      if (a.balls < wMin || a.wkts < wWk || a.n < wMat || a.balls === 0) return;
      const econ = 6 * a.conc / a.balls, avg = a.wkts ? a.conc / a.wkts : null;
      out.bowl.push({fmt, player: ML.players[p], ...teamName(ML, a), span: a.y0 + '–' + a.y1, matches: a.n, balls: a.balls, wkts: a.wkts,
        econ: r2(econ), avg: avg == null ? null : r1(avg), dotp: r1(100 * a.dot / a.balls), bdry: r1(100 * (a.c4 + a.c6) / a.balls),
        wk100: r2(100 * a.wkts / a.balls), rs: r1(a.v), rs100: r2(100 * a.v / a.balls), ...wpaCols(a),
        rs_pp: per100(a.v_pp, a.b_pp), rs_mid: per100(a.v_mid, a.b_mid), rs_death: per100(a.v_death, a.b_death), phaseTotals: [a.v_pp, a.v_mid, a.v_death],
        b_pp: a.b_pp, b_mid: a.b_mid, b_death: a.b_death,
        mf_econ: a.oB ? r2((6 * a.oC / a.oB) / econ) : null, mf_avg: avg != null && a.oW ? r2((a.oC / a.oW) / avg) : null});
    });
    const yMinBalls = fmt === 'ODI' ? 300 : 120;
    sumBy(ML, bat, c, (r) => r[c.p] + '|' + ML.M[r[c.m]][ML.mc.year], BF).forEach((a, k) => {
      if (a.balls < yMinBalls) return;
      const [p, y] = k.split('|');
      out.batyears.push({fmt, player: ML.players[+p], year: +y, ra100: r2(100 * a.v / a.balls), runs: a.runs, balls: a.balls});
    });
    sumBy(ML, bowl, w, (r) => r[w.p] + '|' + ML.M[r[w.m]][ML.mc.year], WF).forEach((a, k) => {
      if (a.balls < yMinBalls) return;
      const [p, y] = k.split('|');
      out.bowlyears.push({fmt, player: ML.players[+p], year: +y, rs100: r2(100 * a.v / a.balls), wkts: a.wkts, balls: a.balls});
    });
    return out;
  }
  // Same shape as dash.data: computed sets come from the filtered rows; the rest pass through.
  WB.get = function (id, base) {
    if (!['bat', 'bowl', 'batyears', 'bowlyears', 'matchPairs'].includes(id)) return dash.data(id);
    const g = ml();
    if (g.status !== 'ok') return {status: g.status, data: []};
    const key = WB.fmt + (base ? '|base' : '|' + JSON.stringify(F));
    if (!cache[key]) cache[key] = build(g.ML, !base);
    return {status: 'ok', data: cache[key][id], n: cache[key].nMatches};
  };
  const MODEL = ['l_fmt', 'l_bat', 'l_batv', 'l_bowl', 'l_bowlv', 'l_rate', 'l_ratev', 'b_rows', 'w_rows', 'bat_scatter', 'bowl_scatter',
    'bt_pick', 'bt_chart', 'wt_pick', 'wt_chart', 'f_summary', 'phase_pick', 'phase_profile', 'phase_waterfall', 'matchup_chord'];
  WB.more = [];  // drawings added by other scripts that must follow the filters too
  WB.redraw = () => MODEL.concat(WB.more).forEach((n) => dash.draw(n));

  const opts = (sel, list, value, allLabel) => { sel.replaceChildren(new Option(allLabel, ''), ...list.map(([v, l]) => new Option(l, v))); sel.value = value; };
  // One entry per franchise: a renamed IPL side is listed once, under its current name.
  const teamList = (ML) => ML.teams.map((t, i) => [String(i), t]).filter(([i]) => ML.fr[+i] === +i).sort((a, b) => a[1].localeCompare(b[1]));
  const withML = (fn) => (sel) => { const M = WB.ml(); if (!M) { sel.replaceChildren(new Option('Loading…', '')); return; } fn(sel, M); };
  dash.draw('f_team', withML((sel, M) => { opts(sel, teamList(M), F.team, 'All teams'); sel.onchange = () => { F.team = sel.value; WB.redraw(); }; }));
  dash.draw('f_opp', withML((sel, M) => { opts(sel, teamList(M), F.opp, 'Any opposition'); sel.onchange = () => { F.opp = sel.value; WB.redraw(); }; }));
  dash.draw('f_country', withML((sel, M) => {
    const cs = [...new Set(M.M.map((m) => m[M.mc.country]))].filter((x) => x && x !== 'Other').sort();
    opts(sel, cs.map((x) => [x, x]), F.country, 'Any country');
    sel.onchange = () => { F.country = sel.value; WB.redraw(); };
  }));
  dash.draw('f_kind', withML((sel, M) => {
    const ks = [...new Set(M.M.map((m) => m[M.mc.kind]))].sort();
    opts(sel, ks.map((x) => [x, x]), F.kind, 'Any competition');
    sel.disabled = ks.length < 2;
    sel.onchange = () => { F.kind = sel.value; WB.redraw(); };
  }));
  const yearSel = (key, first) => withML((sel, M) => {
    if (first ? F.y0 < M.yMin || F.y0 > M.yMax : F.y1 > M.yMax || F.y1 < M.yMin) F[key] = first ? M.yMin : M.yMax;
    const ys = []; for (let y = M.yMin; y <= M.yMax; y++) ys.push(y);
    sel.replaceChildren(...ys.map((y) => new Option(String(y), String(y))));
    sel.value = String(F[key]);
    sel.onchange = () => { F[key] = +sel.value; WB.redraw(); };
  });
  dash.draw('f_y0', yearSel('y0', true));
  dash.draw('f_y1', yearSel('y1', false));
  dash.draw('f_summary', (el) => {
    const g = WB.get('bat');
    if (g.status !== 'ok') { el.textContent = g.status === 'error' ? 'Match data unavailable.' : 'Loading match data…'; return; }
    const unit = WB.fmt === 'IPL' ? 'IPL matches' : WB.fmt === 'T20I' ? 'T20Is' : 'ODIs';
    el.textContent = `${g.n} ${unit} match these filters: ${g.data.length} batters and ${WB.get('bowl').data.length} bowlers qualify.` + (WB.filtersOn() ? '' : ' No filters on.');
  });
  const setVal = (sel, v) => document.querySelectorAll(sel).forEach((e) => { e.value = String(v); });
  function resetFilters(keepMins) {
    const d = DEF[WB.fmt], M = WB.ml();
    Object.assign(F, {team: '', opp: '', side: '', country: '', y0: M ? M.yMin : 0, y1: M ? M.yMax : 9999, kind: '', series: '', inn: ''});
    if (!keepMins) { Object.assign(F, {bMin: d.bMin, bRuns: 0, wMin: d.wMin, wWk: 0, wMat: 0}); setVal('#b-min', d.bMin); setVal('#w-min', d.wMin); setVal('#b-runs', 0); setVal('#w-wk', 0); setVal('#w-mat', 0); }
    setVal('#f-side', ''); setVal('#f-inn', ''); setVal('#f-series', '');
    ['f_team', 'f_opp', 'f_country', 'f_kind', 'f_y0', 'f_y1'].forEach((n) => dash.draw(n));
    WB.redraw();
  }
  const on = (sel, ev, fn) => document.querySelectorAll(sel).forEach((e) => e.addEventListener(ev, () => fn(e)));
  on('[data-fmt]', 'click', () => resetFilters(false));
  on('#f-reset', 'click', () => resetFilters(true));
  on('#f-side', 'change', (e) => { F.side = e.value; WB.redraw(); });
  on('#f-inn', 'change', (e) => { F.inn = e.value; WB.redraw(); });
  let tmr = null;
  on('#f-series', 'input', (e) => { clearTimeout(tmr); tmr = setTimeout(() => { F.series = e.value.trim().toLowerCase(); WB.redraw(); }, 250); });
  on('#b-min', 'change', (e) => { F.bMin = +e.value; WB.redraw(); });
  on('#b-runs', 'change', (e) => { F.bRuns = +e.value; WB.redraw(); });
  on('#w-min', 'change', (e) => { F.wMin = +e.value; WB.redraw(); });
  on('#w-wk', 'change', (e) => { F.wWk = +e.value; WB.redraw(); });
  on('#w-mat', 'change', (e) => { F.wMat = +e.value; WB.redraw(); });
})();
