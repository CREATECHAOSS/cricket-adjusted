// Ground Stories: how a venue's scoring changed over time, who ruled it, and a short plain-English profile.
// Two halves, so the first can be reused on the Tests page:
//   1. GroundStory: pure functions over plain match records (no DOM, no page globals).
//   2. The white-ball adapter and drawing, from wb_ml_<fmt>.json, wb_style_<fmt>.json and wb_ridge_<fmt>.json.
// Loaded by src/white_ball_page_v2.html after wb-engine.js and wb-match.js.

// ====================================================================================================
// 1. Core. A match is {id, ground, year, inns: [first, second], result}, each innings {runs, balls, wkts};
//    result is 'chase' (side batting second won), 'set' (side batting first won) or null (unknown).
// ====================================================================================================
(function (root) {
  const add = (to, runs, balls) => { to.runs += runs; to.balls += balls; return to; };
  const matchTotals = (m) => m.inns.reduce((t, i) => add(t, i.runs, i.balls), {runs: 0, balls: 0});
  const rpo = (t) => (t.balls ? 6 * t.runs / t.balls : null);

  // Every match in the format, by year.
  function parByYear(matches) {
    const out = new Map();
    matches.forEach((m) => {
      const t = matchTotals(m);
      add(out.get(m.year) || out.set(m.year, {runs: 0, balls: 0}).get(m.year), t.runs, t.balls);
    });
    return out;
  }
  // Scoring in a set of matches, with the format's average over the same years in the same proportions.
  function summary(matches, par) {
    if (!matches.length) return null;
    const t = {runs: 0, balls: 0};
    let expected = 0, y0 = Infinity, y1 = -Infinity;
    matches.forEach((m) => {
      const own = matchTotals(m);
      add(t, own.runs, own.balls);
      expected += own.balls * rpo(par.get(m.year));
      y0 = Math.min(y0, m.year); y1 = Math.max(y1, m.year);
    });
    const value = rpo(t), average = t.balls ? expected / t.balls : null;
    return {n: matches.length, rpo: value, par: average, diff: value - average, y0, y1};
  }
  const between = (matches, a, b) => matches.filter((m) => m.year >= a && m.year <= b);
  // One point per year the ground hosted: that season alone, and the rolling window ending in it.
  function timeline(matches, par, span = 3) {
    return [...new Set(matches.map((m) => m.year))].sort((a, b) => a - b).map((year) => ({
      year, season: summary(between(matches, year, year), par), window: summary(between(matches, year - span + 1, year), par)
    }));
  }
  const meanVar = (values) => {
    const mean = values.reduce((a, b) => a + b, 0) / values.length;
    const variance = values.reduce((a, b) => a + (b - mean) ** 2, 0) / Math.max(1, values.length - 1);
    return {mean, se2: variance / values.length};
  };
  // The sharpest move between one block of years and the next. metric: 'rpo' (raw) or 'diff' (against the
  // format's average in the same years). `clear` says whether it stands out from match-to-match noise.
  function shift(matches, par, {metric = 'rpo', spans = [3, 5], minSide = 8, minDelta = 0.5} = {}) {
    const one = (m) => rpo(matchTotals(m)) - (metric === 'diff' ? rpo(par.get(m.year)) : 0);
    const years = [...new Set(matches.map((m) => m.year))].sort((a, b) => a - b);
    for (const span of spans) {
      let best = null;
      years.slice(1).forEach((year) => {
        const a = between(matches, year - span, year - 1), b = between(matches, year, year + span - 1);
        if (a.length < minSide || b.length < minSide) return;
        const before = summary(a, par), after = summary(b, par), delta = after[metric] - before[metric];
        if (best && Math.abs(delta) <= Math.abs(best.delta)) return;
        const va = meanVar(a.map(one)), vb = meanVar(b.map(one)), se = Math.sqrt(va.se2 + vb.se2);
        best = {year, span, before, after, delta, parDelta: after.par - before.par,
          clear: Math.abs(delta) >= minDelta && se > 0 && Math.abs(delta) / se >= 2};
      });
      if (best) return best;
    }
    return null;
  }
  // Highest- and lowest-scoring rolling windows that don't overlap, widening them where a ground hosts rarely.
  function eras(matches, par, {spans = [3, 5], minMatches = 8} = {}) {
    let found = {high: null, low: null};
    for (const span of spans) {
      const windows = timeline(matches, par, span).filter((p) => p.window.n >= minMatches);
      if (!windows.length) continue;
      const high = windows.reduce((a, b) => (b.window.rpo > a.window.rpo ? b : a));
      const rest = windows.filter((p) => Math.abs(p.year - high.year) >= span);
      const low = rest.length ? rest.reduce((a, b) => (b.window.rpo < a.window.rpo ? b : a)) : null;
      found = {high: high.window, low: low && low.window};
      if (low) break;
    }
    return found;
  }
  // Limited overs only, for files that carry no result. `runs` leave out byes and leg byes, so a chase that
  // stopped early may look a few runs short. null = rain-hit, abandoned, level or otherwise unreadable.
  function inferResult(first, second, quota, slack = 12) {
    if (first.balls < quota && first.wkts < 10) return null;
    const gap = second.runs - first.runs;
    if (second.wkts >= 10 || second.balls >= quota) return gap > 0 ? 'chase' : gap < 0 ? 'set' : null;
    return gap >= -slack ? 'chase' : null;
  }
  function chase(matches) {
    const read = matches.filter((m) => m.result);
    const first = {runs: 0, balls: 0}, second = {runs: 0, balls: 0};
    read.forEach((m) => { add(first, m.inns[0].runs, m.inns[0].balls); add(second, m.inns[1].runs, m.inns[1].balls); });
    const won = read.filter((m) => m.result === 'chase').length;
    const share = read.length ? won / read.length : 0;
    return {n: read.length, left: matches.length - read.length, won, pct: read.length ? 100 * share : null,
      se: read.length ? 100 * Math.sqrt(share * (1 - share) / read.length) : null,
      delta: read.length ? rpo(second) - rpo(first) : null};
  }
  // Pace against spin. rows: {match, year, type: 'pace' | 'spin', balls, runs, v} with v the batter's runs added.
  // The baseline is every ground in the same years, weighted as this ground's balls are.
  const blank = () => ({balls: 0, runs: 0, v: 0});
  const sumInto = (a, r) => { a.balls += r.balls; a.runs += r.runs; a.v += r.v; return a; };
  function typeByYear(rows) {
    const out = new Map();
    rows.forEach((r) => {
      const y = out.get(r.year) || out.set(r.year, {pace: blank(), spin: blank()}).get(r.year);
      sumInto(y[r.type], r);
    });
    return out;
  }
  function paceSpin(rows, base) {
    const own = {pace: blank(), spin: blank()};
    const usual = {pace: {saved: 0, rpo: 0, share: 0}, spin: {saved: 0, rpo: 0, share: 0}};
    rows.forEach((r) => sumInto(own[r.type], r));
    if (!own.pace.balls || !own.spin.balls) return null;
    for (const [year, mine] of typeByYear(rows)) {
      const all = base.get(year);
      ['pace', 'spin'].forEach((k) => {
        const w = mine[k].balls / own[k].balls;
        if (!all[k].balls) return;
        usual[k].saved += w * (-100 * all[k].v / all[k].balls);
        usual[k].rpo += w * (6 * all[k].runs / all[k].balls);
      });
      const w = (mine.pace.balls + mine.spin.balls) / (own.pace.balls + own.spin.balls);
      usual.spin.share += w * all.spin.balls / (all.pace.balls + all.spin.balls);
    }
    const here = (k) => ({balls: own[k].balls, saved: -100 * own[k].v / own[k].balls, rpo: 6 * own[k].runs / own[k].balls,
      usualSaved: usual[k].saved, usualRpo: usual[k].rpo});
    const pace = here('pace'), spin = here('spin');
    // Scatter of the pace-spin gap from match to match: one match's balls move together, so they count as one.
    const byMatch = new Map();
    rows.forEach((r) => sumInto((byMatch.get(r.match) || byMatch.set(r.match, {pace: blank(), spin: blank()}).get(r.match))[r.type], r));
    const lean = (a, k) => (a[k].v - a[k].balls * own[k].v / own[k].balls) / own[k].balls;
    const n = byMatch.size;
    const se = n > 1 ? 100 * Math.sqrt([...byMatch.values()].reduce((t, a) => t + (lean(a, 'pace') - lean(a, 'spin')) ** 2, 0) * n / (n - 1)) : Infinity;
    return {pace, spin, se, spinShare: own.spin.balls / (own.pace.balls + own.spin.balls), usualSpinShare: usual.spin.share,
      // runs per 100 balls: how much better spin does here, relative to pace, than it usually does
      edge: (spin.saved - spin.usualSaved) - (pace.saved - pace.usualSaved)};
  }
  // Top players by total runs added or saved. rows: {player, team, v, ...counting fields}.
  function leaders(rows, {minBalls, top = 5}) {
    const by = new Map();
    rows.forEach((r) => {
      let a = by.get(r.player);
      if (!a) { a = {player: r.player, v: 0, balls: 0, runs: 0, wkts: 0, apps: 0, teams: new Map()}; by.set(r.player, a); }
      a.v += r.v; a.balls += r.balls; a.runs += r.runs || 0; a.wkts += r.wkts || 0; a.apps++;
      a.teams.set(r.team, (a.teams.get(r.team) || 0) + 1);
    });
    return [...by.values()].filter((a) => a.balls >= minBalls && a.v > 0).sort((a, b) => b.v - a.v).slice(0, top)
      .map((a) => Object.assign(a, {team: [...a.teams].sort((x, y) => y[1] - x[1])[0][0]}));
  }

  // ---------- words ----------
  const ordinal = (n) => n + (n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');
  const sign = (v, d = 1) => (v > 0.0001 && +v.toFixed(d) !== 0 ? '+' : v < 0 && +v.toFixed(d) !== 0 ? '−' : '') + Math.abs(v).toFixed(d);
  const years = (s) => (s.y0 === s.y1 ? String(s.y0) : `${s.y0}–${String(s.y1).slice(2)}`);
  // rating: {runs100, rank, of} for one rated ground, {parts: [{name, runs100}]} for several, null if unrated.
  function standing(rating) {
    const flat = rating.runs100 >= 0;
    const place = flat ? rating.rank : rating.of - rating.rank + 1;
    return {flat, text: (place === 1 ? '' : ordinal(place) + '-') + (flat ? 'flattest' : 'toughest')};
  }
  // Name pace or spin only when the gap is twice its match-to-match scatter; otherwise 'even'.
  const tilt = (dna) => (!dna ? null : Math.abs(dna.edge) < 2 * dna.se ? 'even' : dna.edge > 0 ? 'spin' : 'pace');
  // Two or three sentences from the numbers. f: {name, short, format, overall, rating, eras, chase, usualChase, dna}.
  function story(f) {
    const out = [];
    if (f.rating && f.rating.rank) {
      const s = standing(f.rating);
      out.push(`${f.name} is the ${s.text} of the ${f.rating.of} ${f.format} grounds the model rates, ` +
        (Math.abs(f.rating.runs100) < 0.3 ? 'playing about level with an average ground.'
          : `${f.rating.runs100 > 0 ? 'adding' : 'costing'} ${Math.abs(f.rating.runs100).toFixed(1)} runs per 100 balls against an average ground.`));
    } else {
      const gap = f.overall.diff;
      out.push(`${f.name} has scored ${Math.abs(gap) < 0.15 ? 'about level with' : Math.abs(gap).toFixed(1) + ' an over ' + (gap > 0 ? 'above' : 'below')}` +
        ` the ${f.format} average of the years it has hosted` +
        (f.rating && f.rating.parts ? `; its rated grounds run from ${sign(Math.min(...f.rating.parts.map((p) => p.runs100)))} to ${sign(Math.max(...f.rating.parts.map((p) => p.runs100)))} runs per 100 balls.` : '.'));
    }
    const {high, low} = f.eras;
    if (high && low && high.rpo - low.rpo < 0.4) out.push(`Its scoring has held steady across eras, between ${low.rpo.toFixed(1)} and ${high.rpo.toFixed(1)} an over.`);
    else if (high && low) out.push(`Scoring peaked in ${years(high)} at ${high.rpo.toFixed(1)} an over and was hardest in ${years(low)} at ${low.rpo.toFixed(1)}.`);
    const bits = [];
    if (f.chase.n >= 10) {
      const p = Math.round(f.chase.pct), gap = f.chase.pct - f.usualChase, usual = Math.round(f.usualChase);
      bits.push(`chasing sides have won ${p}% of ${f.chase.n} results` +
        (Math.abs(gap) >= 2 * f.chase.se ? `, ${gap > 0 ? 'more' : 'less'} often than the ${usual}% across ${f.format}s`
          : `, not clearly different from the ${f.format} norm of ${usual}%`));
    }
    const t = tilt(f.dna);
    if (t) bits.push(t === 'even' ? 'neither pace nor spin gets clearly more help than usual' : `${t} does better here than it usually does`);
    if (bits.length) { const s = bits.join(', and '); out.push(s[0].toUpperCase() + s.slice(1) + '.'); }
    return out;
  }

  root.GroundStory = {rpo, parByYear, summary, timeline, shift, eras, inferResult, chase, typeByYear, paceSpin, leaders,
    story, standing, tilt, ordinal, sign, years};
  if (typeof module === 'object' && module.exports) module.exports = root.GroundStory;
})(typeof window === 'object' ? window : globalThis);

// ====================================================================================================
// 2. White-ball adapter and drawing. These files record each match's city (or the venue name where there is
//    no city), so a "ground" here is a city, named after its stadium when the model's ratings confirm that
//    nearly all of its matches were played there.
// ====================================================================================================
(function (root) {
  // Different spellings of one place, and venue names that stand in for a city.
  const ALIAS = {
    Bengaluru: 'Bangalore', Chittagong: 'Chattogram', Mirpur: 'Dhaka', 'Gros Islet': 'St Lucia', Bridgetown: 'Barbados',
    Kingston: 'Jamaica', 'Port of Spain': 'Trinidad', Providence: 'Guyana', 'North Sound': 'Antigua', Basseterre: 'St Kitts',
    "St George's": 'Grenada', Gqeberha: 'Port Elizabeth', 'Navi Mumbai': 'Mumbai', 'New Chandigarh': 'Mohali',
    'Dubai International Cricket Stadium': 'Dubai', 'Sharjah Cricket Stadium': 'Sharjah', 'Harare Sports Club': 'Harare',
    'Melbourne Cricket Ground': 'Melbourne', MCG: 'Melbourne', 'Sydney Cricket Ground': 'Sydney', SCG: 'Sydney',
    'Adelaide Oval': 'Adelaide', 'Pallekele International Cricket Stadium': 'Kandy',
    'Rangiri Dambulla International Stadium': 'Dambulla', 'Rawalpindi Cricket Stadium': 'Rawalpindi', 'Multan Cricket Stadium': 'Multan'
  };
  const CITY_NAME = {Bangalore: 'Bengaluru'};
  const SHORT = {
    'M Chinnaswamy Stadium': 'Chinnaswamy', 'MA Chidambaram Stadium': 'Chepauk', 'Arun Jaitley Stadium': 'Arun Jaitley',
    'Rajiv Gandhi International Stadium': 'Hyderabad', 'Sawai Mansingh Stadium': 'Jaipur', 'Punjab Cricket Association Stadium': 'Mohali (PCA)',
    'Narendra Modi Stadium': 'Ahmedabad', 'MCA Stadium': 'Pune', 'R Premadasa Stadium': 'Premadasa', 'Shere Bangla National Stadium': 'Mirpur',
    'Dubai International Cricket Stadium': 'Dubai', 'Sharjah Cricket Stadium': 'Sharjah', 'Harare Sports Club': 'Harare',
    'Zayed Cricket Stadium': 'Abu Dhabi', 'Wanderers Stadium': 'Wanderers', 'SuperSport Park': 'Centurion',
    'Gaddafi Stadium': 'Lahore', 'National Stadium': 'Karachi', 'Queens Sports Club': 'Bulawayo', 'Brisbane Cricket Ground': 'Gabba',
    'Rangiri Dambulla International Stadium': 'Dambulla', 'Eden Park': 'Eden Park', 'Adelaide Oval': 'Adelaide'
  };
  // Names people search by that the data may not spell out.
  const KNOWN_AS = {London: "lord's lords the oval", Mumbai: 'wankhede brabourne dy patil', Melbourne: 'mcg', Sydney: 'scg', Chennai: 'chepauk', Kolkata: 'eden gardens'};
  const DEFAULT = {IPL: 'Bangalore', T20I: 'Melbourne', ODI: 'Melbourne'};
  const QUOTA = {IPL: 120, T20I: 120, ODI: 300};
  const WORD = {IPL: 'IPL', T20I: 'T20I', ODI: 'ODI'};
  const MIN_MATCHES = 10, PILLS = 10, SPAN = 3;

  if (typeof document !== 'object' || !root.WB) return;
  const $ = (s) => document.querySelector(s);
  const section = $('#ground-stories');
  if (!section) return;

  const G = root.GroundStory, WB = root.WB;
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const int = d3.format(',d');
  const DRAWS = ['gs_pick', 'gs_story', 'gs_chart', 'gs_leaders'];
  const redraw = () => DRAWS.forEach((n) => dash.draw(n));
  const chosen = {};
  let metric = 'rpo';

  // Fetch the ratings and bowling types only once the reader gets near the section.
  let seen = !('IntersectionObserver' in window);
  if (!seen) {
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      seen = true; io.disconnect(); redraw();
    }, {rootMargin: '700px 0px'});
    io.observe(section);
  }

  // ---------- adapter ----------
  const models = {}, styles = {};
  function buildModel(ML, ridge) {
    const F = WB.fmt, mc = ML.mc, bc = ML.bc, wc = ML.wc, quota = QUOTA[F];
    const innings = () => ({runs: 0, balls: 0, wkts: 0});
    const matches = ML.M.map((m, id) => ({id, ground: ALIAS[m[mc.place]] || m[mc.place], year: m[mc.year], inns: [innings(), innings()]}));
    const slot = (matchId, team) => (ML.M[matchId][mc.bat1] === team ? 0 : 1);
    // Runs are those charged to bowlers (bat, wides, no-balls); byes and leg byes aren't in these files.
    ML.bowl.forEach((r) => { const i = matches[r[wc.m]].inns[slot(r[wc.m], r[wc.o])]; i.runs += r[wc.conc]; i.balls += r[wc.balls]; });
    ML.bat.forEach((r) => { matches[r[bc.m]].inns[slot(r[bc.m], r[bc.t])].wkts += r[bc.outs]; });
    matches.forEach((m) => { m.result = G.inferResult(m.inns[0], m.inns[1], quota); });
    const played = matches.filter((m) => m.inns[0].balls || m.inns[1].balls);
    const byGround = d3.group(played, (m) => m.ground);

    const rated = ((ridge.find((x) => x.label === 'Venues') || {}).venues || []).slice().sort((a, b) => b.runs_100 - a.runs_100)
      .map((v, i, all) => ({name: v.venue, runs100: v.runs_100, matches: v.matches, rank: i + 1, of: all.length,
        key: ALIAS[v.city || v.venue] || v.city || v.venue}));
    const ratedBy = d3.group(rated, (v) => v.key);
    const grounds = [...byGround].filter(([, list]) => list.length >= MIN_MATCHES).map(([key, list]) => {
      const here = ratedBy.get(key) || [], city = CITY_NAME[key] || key, n = list.length;
      const single = here.length === 1 && here[0].matches >= 0.8 * n ? here[0] : null;
      const name = single ? single.name : city;
      let note = '';
      if (single && single.matches < n) note = `${single.matches} of these ${n} matches are logged at this ground; the rest are at another ${city} ground or name, which the match file can't separate.`;
      else if (here.length > 1) note = `${city} has had several grounds (${here.map((v) => v.name).join(', ')}). The match file records only the city, so they are shown together.`;
      else if (here.length === 1 && !single) note = `All ${city} matches together: ${here[0].matches} of ${n} are logged at ${here[0].name}.`;
      return {key, name, city, note, short: single ? SHORT[name] || name.replace(/ (International )?(Cricket )?(Stadium|Ground)$/, '') : city,
        matches: list, rated: here, single,
        search: [name, city, key, ...here.map((v) => v.name), ...Object.keys(ALIAS).filter((a) => ALIAS[a] === key), KNOWN_AS[key] || ''].join(' ').toLowerCase()};
    }).sort((a, b) => b.matches.length - a.matches.length || a.name.localeCompare(b.name));
    const chaseAll = G.chase(played);
    return {matches, played, par: G.parByYear(played), grounds, byKey: new Map(grounds.map((g) => [g.key, g])), usualChase: chaseAll.pct};
  }
  // {ML, M} once the match rows and ratings are in; {status} otherwise. A failed ratings file leaves city names.
  function model() {
    if (!seen) return {status: 'loading'};
    const g = dash.data('ml_' + WB.fmt), ML = WB.ml();
    if (g.status === 'error') return {status: 'error'};
    const r = dash.data('ridge_' + WB.fmt);
    if (!ML || r.status === 'loading') return {status: 'loading'};
    const key = WB.fmt + '|' + r.status;
    if (!models[key]) models[key] = buildModel(ML, r.status === 'ok' ? r.meta || [] : []);
    return {status: 'ok', ML, M: models[key]};
  }
  function ready(box, s) {
    if (s.status === 'ok') { box.classList.remove('dash-skeleton'); return true; }
    if (s.status === 'error') { box.classList.remove('dash-skeleton'); box.textContent = "Couldn't load the match data."; return false; }
    box.classList.add('dash-skeleton'); box.replaceChildren(); return false;
  }
  const ground = (s) => s.M.byKey.get(chosen[WB.fmt]) || s.M.byKey.get(DEFAULT[WB.fmt]) || s.M.grounds[0];
  // Pace or spin for every ball bowled, once the bowling-type file arrives.
  function styleRows(ML, M) {
    const d = dash.data('style_' + WB.fmt);
    if (d.status !== 'ok') return {status: d.status};
    if (!styles[WB.fmt]) {
      const c = Object.fromEntries(d.data.bat_cols.map((k, i) => [k, i]));
      const type = d.data.subtypes.map((s) => ({RAP: 'pace', LAP: 'pace', Off: 'spin', Leg: 'spin', SLA: 'spin'}[s]));
      const rows = [];
      d.data.bat.forEach((r) => {
        const t = type[r[c.s]], m = M.matches[r[c.m]];
        if (t) rows.push({ground: m.ground, match: m.id, year: m.year, type: t, balls: r[c.balls], runs: r[c.runs], v: r[c.v]});
      });
      styles[WB.fmt] = {base: G.typeByYear(rows), byGround: d3.group(rows, (r) => r.ground)};
    }
    return {status: 'ok', S: styles[WB.fmt]};
  }
  // Minimum balls at the ground for the leaderboards: higher where there has been more cricket.
  const floor = (g) => (WB.fmt === 'ODI' ? (g.matches.length >= 30 ? 150 : 90) : (g.matches.length >= 50 ? 100 : g.matches.length >= 20 ? 60 : 40));

  const facts = (s, g) => {
    const dna = styleRows(s.ML, s.M);
    const points = G.timeline(g.matches, s.M.par, SPAN);
    return {
      g, points, name: g.name, format: WORD[WB.fmt], overall: G.summary(g.matches, s.M.par),
      rating: g.single ? g.single : g.rated.length > 1 ? {parts: g.rated} : null,
      eras: G.eras(g.matches, s.M.par, {minMatches: Math.min(8, Math.max(4, Math.floor(g.matches.length / 4)))}),
      chase: G.chase(g.matches), usualChase: s.M.usualChase,
      dnaStatus: dna.status, dna: dna.status === 'ok' ? G.paceSpin(dna.S.byGround.get(g.key) || [], dna.S.base) : null
    };
  };

  // ---------- picker: quick pills and a searchable list ----------
  const input = $('#gs-search'), list = $('#gs-listbox');
  let options = [], active = -1;
  const close = () => { list.hidden = true; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); active = -1; };
  function choose(key) {
    chosen[WB.fmt] = key; input.value = ''; close(); redraw();
  }
  function highlight(i) {
    const items = [...list.querySelectorAll('[role="option"]')];
    if (!items.length) return;
    active = (i + items.length) % items.length;
    items.forEach((x, k) => x.setAttribute('aria-selected', String(k === active)));
    input.setAttribute('aria-activedescendant', items[active].id);
    items[active].scrollIntoView({block: 'nearest'});
  }
  function openList() {
    const s = model();
    if (s.status !== 'ok') return;
    const q = input.value.trim().toLowerCase();
    options = s.M.grounds.filter((g) => !q || g.search.includes(q));
    list.replaceChildren(...options.map((g, i) => {
      const li = el('li', 'gs-option');
      li.id = 'gs-opt-' + i; li.setAttribute('role', 'option'); li.setAttribute('aria-selected', 'false');
      const where = g.name !== g.city ? g.city : g.rated.length > 1 ? g.rated.map((v) => SHORT[v.name] || v.name.replace(/ (Cricket )?Stadium$/, '')).join(', ') : '';
      li.append(el('span', null, g.name), el('small', null, (where ? where + ' · ' : '') + g.matches.length + ' matches'));
      li.addEventListener('click', () => choose(g.key));
      return li;
    }));
    if (!options.length) list.append(el('li', 'gs-none', `No ground with ${MIN_MATCHES}+ matches fits.`));
    list.hidden = false; input.setAttribute('aria-expanded', 'true'); active = -1;
  }
  input.addEventListener('focus', openList);
  input.addEventListener('click', openList);
  input.addEventListener('input', () => { openList(); highlight(0); });
  input.addEventListener('blur', close);
  list.addEventListener('pointerdown', (e) => e.preventDefault());   // keep focus while choosing
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (list.hidden) openList();
      highlight(active < 0 ? (e.key === 'ArrowDown' ? 0 : -1) : active + (e.key === 'ArrowDown' ? 1 : -1));
    } else if (e.key === 'Enter' && !list.hidden && options.length) {
      e.preventDefault(); choose(options[Math.max(0, active)].key);
    } else if (e.key === 'Escape') close();
  });

  dash.draw('gs_pick', (box) => {
    const s = model();
    if (!ready(box, s)) return;
    const g = ground(s), top = s.M.grounds.slice(0, PILLS), preset = s.M.byKey.get(DEFAULT[WB.fmt]);
    if (preset && !top.includes(preset)) top.splice(PILLS - 1, 1, preset);
    const focused = box.contains(document.activeElement) ? document.activeElement.dataset.ground : null;
    box.replaceChildren(...top.map((x) => {
      const b = el('button', 'gs-pill', x.short);
      b.type = 'button'; b.dataset.ground = x.key; b.title = `${x.name} · ${x.matches.length} matches`;
      b.setAttribute('aria-pressed', String(x === g));
      b.addEventListener('click', () => choose(x.key));
      return b;
    }));
    if (focused) box.querySelector(`[data-ground="${CSS.escape(focused)}"]`)?.focus({preventScroll: true});
    input.placeholder = `Search all ${s.M.grounds.length} grounds…`;
  });

  // ---------- story card ----------
  function tile(label, value, note, cls) {
    const box = el('div', 'si-stat');
    box.append(el('span', 'si-stat-label', label), el('strong', cls, value), el('span', 'si-stat-note', note));
    return box;
  }
  function tiles(f) {
    const wrap = el('div', 'si-stats gs-tiles');
    const {rating, overall, eras, chase, dna} = f;
    if (rating && rating.rank) {
      const s = G.standing(rating);
      wrap.append(tile('Ground effect', G.sign(rating.runs100), `runs per 100 balls · ${s.text} of ${rating.of} rated grounds`, s.flat ? 'gs-flat' : 'gs-tough'));
    } else {
      wrap.append(tile('Scoring vs average', G.sign(overall.diff), rating && rating.parts
        ? 'an over. Ground effects, runs per 100 balls: ' + rating.parts.map((p) => `${SHORT[p.name] || p.name.replace(/ (Cricket )?Stadium$/, '')} ${G.sign(p.runs100)}`).join(', ')
        : 'runs an over against the same years. Too few matches for a model rating (needs 15)', overall.diff >= 0 ? 'gs-flat' : 'gs-tough'));
    }
    const {high, low} = eras;
    if (high && low) {
      wrap.append(tile('Flattest era', G.years(high), `${high.rpo.toFixed(2)} an over · format then ${high.par.toFixed(2)}`, 'gs-flat'),
        tile('Hardest era', G.years(low), `${low.rpo.toFixed(2)} an over · format then ${low.par.toFixed(2)}`, 'gs-tough'));
    } else if (high) {
      wrap.append(tile('Highest-scoring era', G.years(high), `${high.rpo.toFixed(2)} an over. Too few seasons to compare eras`));
    }
    wrap.append(chase.n >= 10
      ? tile('Chasing wins', Math.round(chase.pct) + '%', `setting ${100 - Math.round(chase.pct)}% · ${chase.n} results · format chasing ${Math.round(f.usualChase)}% · 2nd innings ${G.sign(chase.delta)} an over`)
      : tile('Chasing wins', '—', `only ${chase.n} readable results`));
    const t = G.tilt(dna);
    if (dna) {
      const ahead = dna.edge > 0 ? 'spin' : 'pace', size = Math.abs(dna.edge).toFixed(1);
      wrap.append(tile('Pace or spin', t === 'even' ? 'Even' : t === 'spin' ? 'Spin' : 'Pace', t === 'even'
        ? `${ahead} is ${size} runs per 100 balls better off than usual, within match-to-match noise`
        : `gains ${size} runs per 100 balls on ${t === 'spin' ? 'pace' : 'spin'}, against usual`));
    } else {
      wrap.append(tile('Pace or spin', f.dnaStatus === 'ok' ? '—' : '…', f.dnaStatus === 'error' ? "bowling types didn't load" : f.dnaStatus === 'ok' ? 'not enough balls of each' : 'loading bowling types'));
    }
    return wrap;
  }
  function dnaTable(dna) {
    const table = el('table', 'gs-dna');
    table.append(el('caption', null, 'Pace and spin here, against every ground in the same years'));
    const head = el('tr');
    ['', 'Runs an over off the bat', 'Runs saved per 100 balls', 'Share of balls'].forEach((h) => { const th = el('th', null, h); th.scope = 'col'; head.append(th); });
    table.append(head);
    [['Pace', dna.pace, 1 - dna.spinShare, 1 - dna.usualSpinShare], ['Spin', dna.spin, dna.spinShare, dna.usualSpinShare]].forEach(([label, x, share, usualShare]) => {
      const tr = el('tr'), th = el('th', null, label); th.scope = 'row'; tr.append(th);
      [[x.rpo.toFixed(2), x.usualRpo.toFixed(2)], [G.sign(x.saved), G.sign(x.usualSaved)], [Math.round(100 * share) + '%', Math.round(100 * usualShare) + '%']].forEach(([here, usual]) => {
        const td = el('td');
        td.append(el('strong', null, here), el('small', null, 'usual ' + usual));
        tr.append(td);
      });
      table.append(tr);
    });
    return table;
  }
  dash.draw('gs_story', (box) => {
    const s = model();
    if (!ready(box, s)) return;
    box.replaceChildren();
    const g = ground(s), f = facts(s, g);
    const head = el('div', 'gs-head');
    head.append(el('h3', 'gs-name', g.name), el('p', 'tc-note', `${g.name === g.city ? '' : g.city + ' · '}${int(g.matches.length)} ${WORD[WB.fmt]} matches, ${G.years({y0: f.overall.y0, y1: f.overall.y1})} · ${f.overall.rpo.toFixed(2)} runs an over`));
    box.append(head, el('p', 'gs-story', G.story(f).join(' ')), tiles(f));
    if (f.dna) box.append(dnaTable(f.dna));
    if (g.note) box.append(el('p', 'tc-note', g.note));
  });

  // ---------- timeline ----------
  const shiftWords = (move, f) => {
    if (!move) return 'Too few matches on either side of any season to look for a shift.';
    const a = move.before, b = move.after, up = move.delta > 0;
    const lead = move.clear ? 'Sharpest shift' : 'Biggest move, though within match-to-match noise';
    if (metric === 'rpo') {
      return `${lead}: scoring ${up ? 'rose' : 'fell'} ${Math.abs(move.delta).toFixed(1)} an over, from ${a.rpo.toFixed(1)} in ${G.years(a)} to ${b.rpo.toFixed(1)} in ${G.years(b)}. ` +
        `The ${f.format} average for those years moved ${G.sign(move.parDelta)}.`;
    }
    return `${lead}: against the ${f.format} average, the ground went from ${G.sign(a.diff)} an over in ${G.years(a)} to ${G.sign(b.diff)} in ${G.years(b)}, ` +
      `${up ? 'turning friendlier' : 'turning harder'} for batting by ${Math.abs(move.delta).toFixed(1)}.`;
  };
  function drawChart(box, f, move) {
    const raw = metric === 'rpo';
    const seasonV = (p) => (raw ? p.season.rpo : p.season.diff), windowV = (p) => (raw ? p.window.rpo : p.window.diff);
    const points = f.points, W = box.clientWidth, H = W < 520 ? 270 : 320;
    const svg = d3.select(box).append('svg').attr('width', W).attr('height', H).attr('role', 'img')
      .attr('aria-label', `${f.name}: ${raw ? 'runs per over' : 'runs per over against the format average'} by season, ${points[0].year} to ${points[points.length - 1].year}`);
    const m = {t: 30, r: 10, b: 26, l: WB.marginFor(svg, ['+10.0']) + 8};
    const y0 = points[0].year, y1 = points[points.length - 1].year;
    const x = d3.scaleLinear().domain([y0 - 0.5, y1 + 0.5]).range([m.l, W - m.r]);
    const values = points.flatMap((p) => [seasonV(p), windowV(p), raw ? p.window.par : 0]);
    const [lo, hi] = d3.extent(values), pad = Math.max(0.3, (hi - lo) * 0.08);
    const y = d3.scaleLinear().domain([lo - pad, hi + pad]).nice(5).range([H - m.b, m.t]);
    const fmtY = raw ? (v) => String(v) : (v) => (v > 0 ? '+' + v : String(v).replace('-', '−'));
    svg.append('g').attr('class', 'tc-grid').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickSize(-(W - m.l - m.r)).tickFormat(''));
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat(fmtY));
    // every nth year, so labels never touch
    const every = Math.max(1, Math.ceil((y1 - y0 + 1) / Math.max(2, Math.floor((W - m.l - m.r) / 44))));
    const ticks = d3.range(y0, y1 + 1).filter((v) => (y1 - v) % every === 0);
    svg.append('g').attr('transform', `translate(0,${H - m.b})`).call(d3.axisBottom(x).tickValues(ticks).tickFormat(d3.format('d')));

    // the shift: a shaded "after" block, with its label in the empty strip above the plot
    if (move && move.clear) {
      const left = x(move.year - 0.5), right = x(Math.min(y1, move.after.y1) + 0.5);
      svg.append('rect').attr('class', 'gs-band').attr('x', left).attr('y', m.t).attr('width', Math.max(0, right - left)).attr('height', H - m.t - m.b);
      svg.append('line').attr('class', 'gs-cut').attr('x1', left).attr('x2', left).attr('y1', 8).attr('y2', H - m.b);
      const text = `${move.delta > 0 ? '▲' : '▼'} ${G.sign(move.delta)} an over from ${move.year}`;
      const label = svg.append('text').attr('class', 'gs-callout').attr('y', 18).text(text);
      const width = label.node().getComputedTextLength();
      const after = left + 6 + width <= W - m.r, before = left - 6 - width;
      label.attr('x', after ? left + 6 : Math.max(0, before));
      if (!after && before < 0) svg.select('.gs-cut').attr('y1', 24);   // no room on either side: the line starts under the words
    }

    if (raw) {
      svg.append('path').datum(points).attr('class', 'gs-par').attr('d', d3.line().x((p) => x(p.year)).y((p) => y(p.window.par)));
    } else {
      svg.append('line').attr('class', 'gs-par').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(0)).attr('y2', y(0));
    }
    const maxN = d3.max(points, (p) => p.season.n);
    const r = d3.scaleSqrt().domain([0, maxN]).range([1.5, W < 520 ? 4.5 : 6]);
    svg.append('g').selectAll('circle').data(points).join('circle').attr('class', 'gs-season')
      .attr('cx', (p) => x(p.year)).attr('cy', (p) => y(seasonV(p))).attr('r', (p) => Math.max(2.5, r(p.season.n)));
    svg.append('path').datum(points).attr('class', 'gs-line').attr('d', d3.line().x((p) => x(p.year)).y((p) => y(windowV(p))));
    if (points.length === 1) svg.append('circle').attr('class', 'gs-dot').attr('cx', x(y0)).attr('cy', y(windowV(points[0]))).attr('r', 4);

    const marker = svg.append('circle').attr('class', 'gs-dot').attr('r', 4.5).style('display', 'none');
    const tip = WB.tip(box);
    const show = (ev) => {
      const [px] = d3.pointer(ev);
      const p = points.reduce((a, b) => (Math.abs(x(b.year) - px) < Math.abs(x(a.year) - px) ? b : a));
      const v = (n) => (raw ? n.toFixed(2) : G.sign(n, 2));
      marker.attr('cx', x(p.year)).attr('cy', y(windowV(p))).style('display', null);
      WB.showTip(box, tip, [String(p.year),
        `That season ${v(seasonV(p))} · ${p.season.n} ${p.season.n === 1 ? 'match' : 'matches'}`,
        `${G.years(p.window)}: ${v(windowV(p))} · ${p.window.n} matches`,
        raw ? `Format, same years ${p.window.par.toFixed(2)}` : `Format scored ${p.window.par.toFixed(2)} an over`], x(p.year), y(windowV(p)));
    };
    svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W - m.l - m.r).attr('height', H - m.t - m.b).attr('fill', 'transparent')
      .style('touch-action', 'pan-y')
      .on('pointermove', show).on('pointerdown', show)
      .on('pointerleave', (ev) => { if (ev.pointerType === 'mouse') { tip.hidden = true; marker.style('display', 'none'); } });
  }
  dash.draw('gs_chart', (box) => {
    const s = model(), caption = $('#gs-shift'), key = $('#gs-par-key');
    if (!ready(box, s)) { caption.textContent = ''; return; }
    box.replaceChildren();
    const g = ground(s), points = G.timeline(g.matches, s.M.par, SPAN);
    const odi = WB.fmt === 'ODI';
    const move = G.shift(g.matches, s.M.par, {metric, minSide: Math.min(8, Math.max(5, Math.floor(g.matches.length / 4))), minDelta: odi ? 0.3 : 0.5});
    const f = {name: g.name, format: WORD[WB.fmt], points};
    key.textContent = metric === 'rpo' ? `${WORD[WB.fmt]} average, same years` : `0 = ${WORD[WB.fmt]} average, same years`;
    drawChart(box, f, move);
    caption.textContent = shiftWords(move, f);
  });
  section.querySelectorAll('[data-gs-metric]').forEach((b) => b.addEventListener('click', () => {
    metric = b.dataset.gsMetric;
    section.querySelectorAll('[data-gs-metric]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    dash.draw('gs_chart');
  }));

  // ---------- ground conquerors ----------
  function follow(role, name) {
    const both = $('[data-si-mode="combined"]');
    if (both && both.getAttribute('aria-pressed') !== 'true') both.click();
    WB.selectPlayer(role, name);   // redraws the career story and the match-by-match record for this player
    WB.setTab?.('player');         // draws Player Lab now, so the check below sees whether a story was drawn
    // A career story needs a long enough record; without one, the match-by-match record is the better landing.
    const story = !!$('#career-story .cs-chart');
    const target = $(story ? '#career-story' : '#si-profile');
    // Both live in Player Lab: WB.reveal opens that tab and scrolls there.
    if (WB.reveal) WB.reveal(target);
    else target.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
    $(story ? '#cs-player' : '#si-player')?.focus({preventScroll: true});
  }
  function board(title, role, rows, ML, line) {
    const wrap = el('div', 'gs-board');
    wrap.append(el('h4', 'wb-h4', title));
    if (!rows.length) { wrap.append(el('p', 'tc-note', 'No one has the minimum balls and a positive total here yet.')); return wrap; }
    const ol = el('ol');
    rows.forEach((a, i) => {
      const li = el('li'), b = el('div', 'gs-row'), who = el('span', 'gs-who'), value = el('span', 'gs-val', G.sign(a.v));
      dash.pressable(b, () => follow(role, a.player), 'button');   // a div, not a <button>: the name can be highlighted and copied
      who.append(el('strong', null, a.player), el('small', null, `${ML.teams[a.team] || ''} · ${line(a)}`));
      b.append(el('span', 'gs-rank', String(i + 1)), who, value);
      b.setAttribute('aria-label', `${i + 1}. ${a.player}, ${G.sign(a.v)} runs ${role === 'bat' ? 'added' : 'saved'}. Open their career story.`);
      b.addEventListener('click', () => { if (window.getSelection && window.getSelection().toString().trim()) return; follow(role, a.player); });
      li.append(b); ol.append(li);
    });
    wrap.append(ol);
    return wrap;
  }
  dash.draw('gs_leaders', (box) => {
    const s = model();
    if (!ready(box, s)) return;
    box.replaceChildren();
    const g = ground(s), ML = s.ML, bc = ML.bc, wc = ML.wc, min = floor(g);
    const here = new Set(g.matches.map((m) => m.id));
    const bats = ML.bat.filter((r) => here.has(r[bc.m])).map((r) => ({player: ML.players[r[bc.p]], team: r[bc.t], v: r[bc.v], balls: r[bc.balls], runs: r[bc.runs]}));
    const bowls = ML.bowl.filter((r) => here.has(r[wc.m])).map((r) => ({player: ML.players[r[wc.p]], team: r[wc.t], v: r[wc.v], balls: r[wc.balls], wkts: r[wc.wkts], runs: r[wc.conc]}));
    const grid = el('div', 'gs-boards');
    grid.append(
      board('Batters: runs added here', 'bat', G.leaders(bats, {minBalls: min}), ML, (a) => `${int(a.runs)} runs, SR ${(100 * a.runs / a.balls).toFixed(0)}, ${int(a.balls)} balls`),
      board('Bowlers: runs saved here', 'bowl', G.leaders(bowls, {minBalls: min}), ML, (a) => `${a.wkts} wkts, econ ${(6 * a.runs / a.balls).toFixed(2)}, ${int(a.balls)} balls`));
    box.append(grid, el('p', 'tc-note', `Minimum ${min} balls at this ground. Select a player to open their career story, or their match-by-match record if they haven't played enough for one.`));
  });

  document.querySelectorAll('[data-fmt]').forEach((b) => b.addEventListener('click', () => { input.value = ''; close(); redraw(); }));
})(typeof window === 'object' ? window : globalThis);
