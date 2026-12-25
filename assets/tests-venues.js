// Ground Stories for Tests: how a ground's scoring changed over time against the Test average, its pace and spin
// make-up, how much it wears, and who ruled it. Mirrors assets/wb-venues.js in two halves:
//   1. TestGround: pure functions over plain match records (no DOM, no page globals), checkable in Node.
//   2. The page: match records from tests_matchlevel.json (batting rows, summed per Test) with ground names and
//      3rd/4th-innings splits from tests_meta.json (through TC.testsMeta in tests-stories.js).
// Loaded by src/tests_page_v2.html after tests-stories.js.

// ====================================================================================================
// 1. Core. A match is {id, ground, year, runs, outs, balls, pace: {runs, outs, balls}, spin: {...}, early: {runs, outs},
//    late: {runs, outs}}: batters' runs off the bat and dismissals, by bowling type and by innings pair.
// ====================================================================================================
(function (root) {
  const rpw = (t) => (t && t.outs > 0 ? t.runs / t.outs : null);
  const blank = () => ({runs: 0, outs: 0, balls: 0});
  const addTo = (a, t) => { if (t) { a.runs += t.runs; a.outs += t.outs; a.balls += t.balls || 0; } return a; };
  const KEYS = ['all', 'pace', 'spin', 'early', 'late'];
  const part = (m, k) => (k === 'all' ? m : m[k]);

  // Every Test, by year: the Test average to set each ground against.
  function parByYear(matches) {
    const out = new Map();
    matches.forEach((m) => {
      let y = out.get(m.year);
      if (!y) { y = Object.fromEntries(KEYS.map((k) => [k, blank()])); out.set(m.year, y); }
      KEYS.forEach((k) => addTo(y[k], part(m, k)));
    });
    return out;
  }
  // Runs per wicket in a set of Tests, with the Test average over the same years, weighted by this ground's wickets.
  function summary(matches, par, k = 'all') {
    if (!matches.length) return null;
    const t = blank();
    let expected = 0, y0 = Infinity, y1 = -Infinity;
    matches.forEach((m) => {
      const own = part(m, k);
      addTo(t, own);
      if (own && own.outs) expected += own.outs * rpw(par.get(m.year)[k]);
      y0 = Math.min(y0, m.year); y1 = Math.max(y1, m.year);
    });
    const value = rpw(t), average = t.outs ? expected / t.outs : null;
    return {n: matches.length, rpw: value, par: average, diff: value == null ? null : value - average,
      ratio: value == null ? null : value / average, outs: t.outs, runs: t.runs, balls: t.balls, y0, y1};
  }
  const between = (matches, a, b) => matches.filter((m) => m.year >= a && m.year <= b);
  // One point per year the ground hosted: that season alone, and the rolling window ending in it.
  function timeline(matches, par, span = 5) {
    return [...new Set(matches.map((m) => m.year))].sort((a, b) => a - b).map((year) => ({
      year, season: summary(between(matches, year, year), par), window: summary(between(matches, year - span + 1, year), par)
    }));
  }
  const meanVar = (values) => {
    const mean = values.reduce((a, b) => a + b, 0) / values.length;
    const variance = values.reduce((a, b) => a + (b - mean) ** 2, 0) / Math.max(1, values.length - 1);
    return {mean, se2: variance / values.length};
  };
  // The sharpest move between one block of years and the next. metric: 'rpw' (raw) or 'diff' (against the Test
  // average in the same years). `clear` says whether it stands out from Test-to-Test noise.
  function shift(matches, par, {metric = 'rpw', spans = [5, 8], minSide = 4, minDelta = 4} = {}) {
    const one = (m) => rpw(m) - (metric === 'diff' ? rpw(par.get(m.year).all) : 0);
    const years = [...new Set(matches.map((m) => m.year))].sort((a, b) => a - b);
    for (const span of spans) {
      let best = null;
      years.slice(1).forEach((year) => {
        const a = between(matches, year - span, year - 1).filter((m) => m.outs), b = between(matches, year, year + span - 1).filter((m) => m.outs);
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
  // Highest- and lowest-scoring rolling windows that don't overlap, judged against the Test average of the time so
  // a ground isn't called hard just for hosting in a low-scoring decade.
  function eras(matches, par, {spans = [5, 8], minMatches = 4} = {}) {
    let found = {high: null, low: null};
    for (const span of spans) {
      const windows = timeline(matches, par, span).filter((p) => p.window.n >= minMatches && p.window.rpw != null);
      if (!windows.length) continue;
      const high = windows.reduce((a, b) => (b.window.diff > a.window.diff ? b : a));
      const rest = windows.filter((p) => Math.abs(p.year - high.year) >= span);
      const low = rest.length ? rest.reduce((a, b) => (b.window.diff < a.window.diff ? b : a)) : null;
      found = {high: high.window, low: low && low.window, span};
      if (low) break;
    }
    return found;
  }
  // Pace against spin: each type's average and strike rate here, and what the same type managed at every ground in
  // the same years (weighted as this ground's balls of that type are). edge > 0: spin does relatively better here.
  function paceSpin(matches, par) {
    const own = {pace: blank(), spin: blank()};
    const usual = {pace: {avg: 0, bpw: 0}, spin: {avg: 0, bpw: 0}, spinShare: 0};
    matches.forEach((m) => { addTo(own.pace, m.pace); addTo(own.spin, m.spin); });
    if (own.pace.outs < 10 || own.spin.outs < 10) return null;
    const byYear = d3group(matches, (m) => m.year);
    byYear.forEach((list, year) => {
      const all = par.get(year), mine = {pace: blank(), spin: blank()};
      list.forEach((m) => { addTo(mine.pace, m.pace); addTo(mine.spin, m.spin); });
      ['pace', 'spin'].forEach((k) => {
        if (!all[k].outs) return;
        const w = mine[k].balls / own[k].balls;
        usual[k].avg += w * all[k].runs / all[k].outs;
        usual[k].bpw += w * all[k].balls / all[k].outs;
      });
      const w = (mine.pace.outs + mine.spin.outs) / (own.pace.outs + own.spin.outs);
      usual.spinShare += w * all.spin.outs / (all.pace.outs + all.spin.outs);
    });
    const here = (k) => ({outs: own[k].outs, balls: own[k].balls, avg: own[k].runs / own[k].outs, bpw: own[k].balls / own[k].outs,
      usualAvg: usual[k].avg, usualBpw: usual[k].bpw});
    const pace = here('pace'), spin = here('spin');
    const edge = Math.log(pace.avg / pace.usualAvg) - Math.log(spin.avg / spin.usualAvg);
    return {pace, spin, edge, se: Math.sqrt(1 / pace.outs + 1 / spin.outs),
      spinShare: spin.outs / (pace.outs + spin.outs), usualSpinShare: usual.spinShare};
  }
  function d3group(list, key) {
    const out = new Map();
    list.forEach((x) => { const k = key(x); (out.get(k) || out.set(k, []).get(k)).push(x); });
    return out;
  }
  // How much harder batting gets in the 3rd and 4th innings here, against every ground in the same years.
  function wear(matches, par) {
    const early = summary(matches.filter((m) => m.early && m.late), par, 'early'), late = summary(matches.filter((m) => m.early && m.late), par, 'late');
    if (!early || !late || early.outs < 20 || late.outs < 20 || !early.rpw || !late.rpw) return null;
    const drop = 1 - late.rpw / early.rpw, usualDrop = 1 - late.par / early.par;
    return {early, late, drop, usualDrop, gap: drop - usualDrop, se: Math.sqrt(1 / early.outs + 1 / late.outs)};
  }
  // Each player's totals here, for those with enough Tests and balls; the caller ranks them.
  // rows: {player, team, match, balls, runs, outs, x, xo, top?} (x and xo: expected runs and dismissals or wickets;
  // top: balls faced in the top seven, for batters).
  function leaders(rows, {min}) {
    const by = new Map();
    rows.forEach((r) => {
      let a = by.get(r.player);
      if (!a) { a = {player: r.player, balls: 0, top: 0, runs: 0, outs: 0, x: 0, xo: 0, tests: new Set(), teams: new Map()}; by.set(r.player, a); }
      a.balls += r.balls; a.top += r.top || 0; a.runs += r.runs; a.outs += r.outs; a.x += r.x; a.xo += r.xo; a.tests.add(r.match);
      a.teams.set(r.team, (a.teams.get(r.team) || 0) + 1);
    });
    return [...by.values()].filter((a) => a.balls >= min.balls && a.tests.size >= min.tests);
  }

  // ---------- words ----------
  const ordinal = (n) => n + (n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');
  const sign = (v, d = 1) => (v > 0.0001 && +v.toFixed(d) !== 0 ? '+' : v < 0 && +v.toFixed(d) !== 0 ? '−' : '') + Math.abs(v).toFixed(d);
  const years = (s) => (s.y0 === s.y1 ? String(s.y0) : `${s.y0}–${String(s.y1).slice(2)}`);
  // Name pace or spin only when the gap is twice its scatter; otherwise 'even'.
  const tilt = (dna) => (!dna ? null : Math.abs(dna.edge) < 2 * dna.se ? 'even' : dna.edge > 0 ? 'spin' : 'pace');
  // rank: 1 = flattest of `of` grounds, by runs per wicket against the Test average of the same years.
  function standing(rank, of) {
    const flat = rank <= of / 2, place = flat ? rank : of - rank + 1;
    return {flat, text: (place === 1 ? '' : ordinal(place) + '-') + (flat ? 'flattest' : 'toughest')};
  }
  // Two or three sentences from the numbers. f: {name, overall, rank, of, eras, dna, wear}.
  function story(f) {
    const out = [], o = f.overall, pct = Math.round(100 * (o.ratio - 1));
    const s = standing(f.rank, f.of);
    out.push(`Batters have averaged ${o.rpw.toFixed(1)} runs per wicket at ${f.name}, ` +
      (Math.abs(pct) < 3 ? 'about level with' : `${Math.abs(pct)}% ${pct > 0 ? 'above' : 'below'}`) +
      ` the Test average of the years it has hosted, which makes it the ${s.text} of the ${f.of} grounds with ${f.min}+ Tests since 2001.`);
    const {high, low} = f.eras;
    if (high && low && high.diff - low.diff < 4) out.push(`Its scoring has held steady against the Test average across eras.`);
    else if (high && low) {
      out.push(`Batting was easiest in ${years(high)} (${high.rpw.toFixed(1)} per wicket, Tests then ${high.par.toFixed(1)}) and hardest in ${years(low)} (${low.rpw.toFixed(1)}, Tests then ${low.par.toFixed(1)}).`);
    }
    const bits = [];
    const t = tilt(f.dna);
    if (t) bits.push(t === 'even' ? 'neither pace nor spin gets clearly more help than usual' : `${t} does better here than it usually does`);
    if (f.wear) {
      const w = f.wear, clear = Math.abs(w.gap) >= 2 * w.se;
      bits.push(`runs per wicket ${w.drop >= 0 ? 'fall' : 'rise'} from ${w.early.rpw.toFixed(1)} in the first two innings to ${w.late.rpw.toFixed(1)} in the last two` +
        (clear ? `, ${w.gap > 0 ? 'more' : 'less'} wear than a typical Test pitch` : ', much like a typical Test pitch'));
    }
    if (bits.length) { const x = bits.join(', and '); out.push(x[0].toUpperCase() + x.slice(1) + '.'); }
    return out;
  }

  root.TestGround = {rpw, parByYear, summary, timeline, shift, eras, paceSpin, wear, leaders, story, standing, tilt, ordinal, sign, years};
  if (typeof module === 'object' && module.exports) module.exports = root.TestGround;
})(typeof window === 'object' ? window : globalThis);

// ====================================================================================================
// 2. The page.
// ====================================================================================================
(function (root) {
  if (typeof document !== 'object' || !root.TC) return;
  const $ = (s) => document.querySelector(s);
  const section = $('#ground-stories');
  if (!section) return;
  const G = root.TestGround, TC = root.TC;
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const int = d3.format(',d');
  const MIN_TESTS = 8;
  const DEFAULT = "Lord's";
  // Quick picks, in this order, where the ground has enough Tests.
  const ICONIC = ["Lord's", 'Melbourne Cricket Ground', 'The Gabba', 'Sydney Cricket Ground', 'Newlands', 'Galle International Stadium',
    'Chepauk', 'Wankhede Stadium', 'Eden Gardens', 'Headingley', 'Sabina Park'];
  const SHORT = {'Melbourne Cricket Ground': 'MCG', 'Sydney Cricket Ground': 'SCG', 'Galle International Stadium': 'Galle',
    'Wankhede Stadium': 'Wankhede', 'Shere Bangla, Mirpur': 'Mirpur', 'SSC, Colombo': 'SSC', 'Zahur Ahmed Chowdhury Stadium, Chattogram': 'Chattogram',
    'Dubai International Stadium': 'Dubai', 'Zayed Stadium, Abu Dhabi': 'Abu Dhabi', 'Rawalpindi Cricket Stadium': 'Rawalpindi'};
  // Names people search by that the ground name may not spell out.
  const KNOWN_AS = {'Melbourne Cricket Ground': 'mcg', 'Sydney Cricket Ground': 'scg', 'The Gabba': 'woolloongabba brisbane cricket ground',
    'Chepauk': 'ma chidambaram', 'The Oval': 'kennington', 'Narendra Modi Stadium': 'motera sardar patel', 'Arun Jaitley Stadium': 'feroz shah kotla',
    'Perth Stadium': 'optus', 'WACA': 'w.a.c.a.', 'Bellerive Oval': 'blundstone', 'Rose Bowl': 'ageas utilita', 'Daren Sammy Stadium': 'beausejour darren',
    'Sir Vivian Richards Stadium': 'antigua', 'Kensington Oval': 'barbados bridgetown', "Queen's Park Oval": 'trinidad port of spain', 'Sabina Park': 'jamaica'};
  const DRAWS = ['gs_pick', 'gs_story', 'gs_chart', 'gs_leaders'];
  const redraw = () => DRAWS.forEach((n) => dash.draw(n));
  let chosen = null, metric = 'rpw', span = 5;

  // ---------- adapter ----------
  let model = null, modelSrc = null;
  function build(ML, md) {
    const mc = ML.mc, bc = ML.bc;
    const matches = ML.M.map((m, id) => ({id, ground: md.ground(id), year: m[mc.year], place: m[mc.place], country: m[mc.country],
      runs: 0, outs: 0, balls: 0, pace: {runs: 0, outs: 0, balls: 0}, spin: {runs: 0, outs: 0, balls: 0},
      early: {runs: 0, outs: 0, balls: 0}, late: {runs: 0, outs: 0, balls: 0}}));
    ML.bat.forEach((r) => {
      const m = matches[r[bc.m]];
      m.runs += r[bc.runs]; m.outs += r[bc.outs]; m.balls += r[bc.balls];
      [['pace', r[bc.pace]], ['spin', r[bc.spin]]].forEach(([k, a]) => { if (a) { m[k].balls += a[0]; m[k].runs += a[1]; m[k].outs += a[2]; } });
      const x = md.bat.get(r[bc.p] * 1024 + r[bc.m]);
      const lr = x ? x.r34 : 0, lo = x ? x.o34 : 0, lb = x ? x.b34 : 0;
      m.late.runs += lr; m.late.outs += lo; m.late.balls += lb;
      m.early.runs += r[bc.runs] - lr; m.early.outs += r[bc.outs] - lo; m.early.balls += r[bc.balls] - lb;
    });
    // A Test with no 3rd innings (an innings win, a washout) says nothing about wear; leave it out of that comparison.
    matches.forEach((m) => { if (!m.late.balls) { m.early = null; m.late = null; } });
    const par = G.parByYear(matches.map((m) => ({...m, early: m.early || {runs: 0, outs: 0}, late: m.late || {runs: 0, outs: 0}})));
    const byGround = d3.group(matches, (m) => m.ground);
    const grounds = [...byGround].filter(([, list]) => list.length >= MIN_TESTS).map(([name, list]) => {
      const where = d3.greatest(d3.rollups(list, (v) => v.length, (m) => m.place), (d) => d[1])[0];
      const country = d3.greatest(d3.rollups(list, (v) => v.length, (m) => m.country), (d) => d[1])[0];
      return {key: name, name, short: SHORT[name] || name.replace(/,.*$/, ''), city: where, country, matches: list.sort((a, b) => a.id - b.id),
        overall: G.summary(list, par),
        search: [name, where, country, SHORT[name] || '', KNOWN_AS[name] || '', ...new Set(list.map((m) => m.place))].join(' ').toLowerCase()};
    }).sort((a, b) => b.matches.length - a.matches.length || a.name.localeCompare(b.name));
    // Flattest first: runs per wicket against the Test average of the same years.
    grounds.slice().sort((a, b) => b.overall.ratio - a.overall.ratio).forEach((g, i) => { g.rank = i + 1; });
    return {matches, par, grounds, byKey: new Map(grounds.map((g) => [g.key, g]))};
  }
  // Ground names come from tests_meta.json, so the section waits for it.
  function current() {
    const ML = TC.ml(), g = dash.data('ml');
    if (g.status === 'error') return {status: 'error'};
    if (!ML) return {status: 'loading'};
    const md = TC.testsMeta ? TC.testsMeta() : {status: 'error'};
    if (md.status !== 'ok') return {status: md.status === 'error' ? 'error' : 'loading'};
    if (modelSrc !== md.grounds) { model = build(ML, md); modelSrc = md.grounds; }
    return {status: 'ok', ML, M: model};
  }
  function ready(box, s) {
    if (s.status === 'ok') { box.classList.remove('dash-skeleton'); return true; }
    if (s.status === 'error') { box.classList.remove('dash-skeleton'); box.textContent = "Couldn't load the ground data."; return false; }
    box.classList.add('dash-skeleton'); box.replaceChildren(); return false;
  }
  const ground = (s) => s.M.byKey.get(chosen) || s.M.byKey.get(DEFAULT) || s.M.grounds[0];
  const facts = (s, g) => ({
    g, name: g.name, overall: g.overall, rank: g.rank, of: s.M.grounds.length, min: MIN_TESTS,
    eras: G.eras(g.matches, s.M.par), dna: G.paceSpin(g.matches, s.M.par), wear: G.wear(g.matches, s.M.par)
  });

  // ---------- picker: quick pills and a searchable list ----------
  const input = $('#gs-search'), list = $('#gs-listbox');
  let options = [], active = -1;
  const close = () => { list.hidden = true; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); active = -1; };
  function choose(key) { chosen = key; input.value = ''; close(); redraw(); }
  function highlight(i) {
    const items = [...list.querySelectorAll('[role="option"]')];
    if (!items.length) return;
    active = (i + items.length) % items.length;
    items.forEach((x, k) => x.setAttribute('aria-selected', String(k === active)));
    input.setAttribute('aria-activedescendant', items[active].id);
    items[active].scrollIntoView({block: 'nearest'});
  }
  function openList() {
    const s = current();
    if (s.status !== 'ok') return;
    const q = input.value.trim().toLowerCase();
    options = s.M.grounds.filter((g) => !q || g.search.includes(q));
    list.replaceChildren(...options.map((g, i) => {
      const li = el('li', 'gs-option');
      li.id = 'gs-opt-' + i; li.setAttribute('role', 'option'); li.setAttribute('aria-selected', 'false');
      li.append(el('span', null, g.name), el('small', null, `${g.city === g.name ? '' : g.city + ', '}${g.country} · ${g.matches.length} Tests`));
      li.addEventListener('click', () => choose(g.key));
      return li;
    }));
    if (!options.length) list.append(el('li', 'gs-none', `No ground with ${MIN_TESTS}+ Tests in the ball-by-ball data fits.`));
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
    const s = current();
    if (!ready(box, s)) return;
    const g = ground(s);
    const top = ICONIC.map((k) => s.M.byKey.get(k)).filter(Boolean);
    if (!top.includes(g)) top.push(g);
    const focused = box.contains(document.activeElement) ? document.activeElement.dataset.ground : null;
    box.replaceChildren(...top.map((x) => {
      const b = el('button', 'gs-pill', x.short);
      b.type = 'button'; b.dataset.ground = x.key; b.title = `${x.name} · ${x.matches.length} Tests`;
      b.setAttribute('aria-pressed', String(x === g));
      b.addEventListener('click', () => choose(x.key));
      return b;
    }));
    if (focused) box.querySelector(`[data-ground="${CSS.escape(focused)}"]`)?.focus({preventScroll: true});
    input.placeholder = `Search all ${s.M.grounds.length} grounds…`;
  });

  // ---------- story card ----------
  function tile(label, value, note, cls) {
    const box = el('div', 'gs-stat');
    box.append(el('span', 'gs-stat-label', label), el('strong', cls, value), el('span', 'gs-stat-note', note));
    return box;
  }
  function tiles(f) {
    const wrap = el('div', 'gs-stats');
    const {overall, eras, dna, wear} = f;
    const s = G.standing(f.rank, f.of), pct = 100 * (overall.ratio - 1);
    wrap.append(tile('Vs Test average', G.sign(pct, 0) + '%', `${overall.rpw.toFixed(1)} runs per wicket, Tests then ${overall.par.toFixed(1)} · ${s.text} of ${f.of}`, pct >= 0 ? 'gs-flat' : 'gs-tough'));
    const {high, low} = eras;
    if (high && low) {
      wrap.append(tile('Flattest era', G.years(high), `${high.rpw.toFixed(1)} per wicket · Tests then ${high.par.toFixed(1)}`, 'gs-flat'),
        tile('Hardest era', G.years(low), `${low.rpw.toFixed(1)} per wicket · Tests then ${low.par.toFixed(1)}`, 'gs-tough'));
    } else if (high) {
      wrap.append(tile('Highest-scoring era', G.years(high), `${high.rpw.toFixed(1)} per wicket. Too few seasons to compare eras`));
    }
    if (wear) {
      const clear = Math.abs(wear.gap) >= 2 * wear.se;
      wrap.append(tile('Pitch wear', G.sign(-100 * wear.drop, 0) + '%', `runs per wicket, innings 1–2 to 3–4 (${wear.early.rpw.toFixed(1)} → ${wear.late.rpw.toFixed(1)}) · typical Test ${G.sign(-100 * wear.usualDrop, 0)}%` +
        (clear ? '' : ', within noise'), wear.gap > 0 && clear ? 'gs-tough' : wear.gap < 0 && clear ? 'gs-flat' : ''));
    }
    const t = G.tilt(dna);
    if (dna) {
      const ahead = dna.edge > 0 ? 'spin' : 'pace', size = Math.round(100 * Math.abs(Math.exp(dna.edge) - 1));
      wrap.append(tile('Pace or spin', t === 'even' ? 'Even' : t === 'spin' ? 'Spin' : 'Pace', t === 'even'
        ? `set against their usual averages, ${ahead} does ${size}% better here, within Test-to-Test noise`
        : `set against their usual averages, ${t} does ${size}% better than ${t === 'spin' ? 'pace' : 'spin'} here`));
    }
    return wrap;
  }
  function dnaTable(dna) {
    const table = el('table', 'gs-dna');
    table.append(el('caption', null, 'Pace and spin here, against every ground in the same years'));
    const head = el('tr');
    ['', 'Batting average against', 'Balls per wicket', 'Share of wickets'].forEach((h) => { const th = el('th', null, h); th.scope = 'col'; head.append(th); });
    table.append(head);
    [['Pace', dna.pace, 1 - dna.spinShare, 1 - dna.usualSpinShare], ['Spin', dna.spin, dna.spinShare, dna.usualSpinShare]].forEach(([label, x, share, usualShare]) => {
      const tr = el('tr'), th = el('th', null, label); th.scope = 'row'; tr.append(th);
      [[x.avg.toFixed(1), x.usualAvg.toFixed(1)], [Math.round(x.bpw), Math.round(x.usualBpw)], [Math.round(100 * share) + '%', Math.round(100 * usualShare) + '%']].forEach(([here, usual]) => {
        const td = el('td');
        td.append(el('strong', null, String(here)), el('small', null, 'usual ' + usual));
        tr.append(td);
      });
      table.append(tr);
    });
    return table;
  }
  dash.draw('gs_story', (box) => {
    const s = current();
    if (!ready(box, s)) return;
    box.replaceChildren();
    const g = ground(s), f = facts(s, g);
    const head = el('div', 'gs-head');
    head.append(el('h3', 'gs-name', g.name), el('p', 'tc-note', `${g.city === g.name ? '' : g.city + ', '}${g.country} · ${int(g.matches.length)} Tests in the ball-by-ball data, ${G.years(g.overall)} · ${g.overall.rpw.toFixed(1)} runs per wicket`));
    box.append(head, el('p', 'gs-story', G.story(f).join(' ')), tiles(f));
    if (f.dna) box.append(dnaTable(f.dna));
  });

  // ---------- timeline ----------
  const shiftWords = (move) => {
    if (!move) return 'Too few Tests on either side of any season to look for a shift.';
    const a = move.before, b = move.after, up = move.delta > 0;
    const lead = move.clear ? 'Sharpest shift' : 'Biggest move, though within Test-to-Test noise';
    if (metric === 'rpw') {
      return `${lead}: batters' runs per wicket ${up ? 'rose' : 'fell'} by ${Math.abs(move.delta).toFixed(1)}, from ${a.rpw.toFixed(1)} in ${G.years(a)} to ${b.rpw.toFixed(1)} in ${G.years(b)}. ` +
        `The Test average for those years moved ${G.sign(move.parDelta)}.`;
    }
    return `${lead}: against the Test average, the ground went from ${G.sign(a.diff)} runs per wicket in ${G.years(a)} to ${G.sign(b.diff)} in ${G.years(b)}, ` +
      `${up ? 'turning friendlier' : 'turning harder'} for batting by ${Math.abs(move.delta).toFixed(1)}.`;
  };
  function drawChart(box, g, points, move) {
    const raw = metric === 'rpw';
    const seasonV = (p) => (raw ? p.season.rpw : p.season.diff), windowV = (p) => (raw ? p.window.rpw : p.window.diff);
    const pts = points.filter((p) => p.window.rpw != null);
    const W = box.clientWidth, H = W < 520 ? 270 : 320;
    const svg = d3.select(box).append('svg').attr('width', W).attr('height', H).attr('role', 'img')
      .attr('aria-label', `${g.name}: ${raw ? 'batters\' runs per wicket' : 'runs per wicket against the Test average'}, ${span}-year rolling, ${pts[0].year} to ${pts[pts.length - 1].year}`);
    const m = {t: 30, r: 10, b: 26, l: TC.marginFor(svg, ['+100']) + 10};
    const y0 = pts[0].year, y1 = pts[pts.length - 1].year;
    const x = d3.scaleLinear().domain([y0 - 0.5, y1 + 0.5]).range([m.l, W - m.r]);
    const values = pts.flatMap((p) => [seasonV(p), windowV(p), raw ? p.window.par : 0]).filter((v) => v != null);
    const [lo, hi] = d3.extent(values), pad = Math.max(1, (hi - lo) * 0.08);
    const y = d3.scaleLinear().domain([raw ? Math.max(0, lo - pad) : lo - pad, hi + pad]).nice(5).range([H - m.b, m.t]);
    const fmtY = raw ? (v) => String(v) : (v) => (v > 0 ? '+' + v : String(v).replace('-', '−'));
    svg.append('g').attr('class', 'tc-grid').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickSize(-(W - m.l - m.r)).tickFormat(''));
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat(fmtY));
    const every = Math.max(1, Math.ceil((y1 - y0 + 1) / Math.max(2, Math.floor((W - m.l - m.r) / 44))));
    const ticks = d3.range(y0, y1 + 1).filter((v) => (y1 - v) % every === 0);
    svg.append('g').attr('transform', `translate(0,${H - m.b})`).call(d3.axisBottom(x).tickValues(ticks).tickFormat(d3.format('d')));

    // the shift: a shaded "after" block, with its label in the empty strip above the plot
    if (move && move.clear) {
      const left = x(move.year - 0.5), right = x(Math.min(y1, move.after.y1) + 0.5);
      svg.append('rect').attr('class', 'gs-band').attr('x', left).attr('y', m.t).attr('width', Math.max(0, right - left)).attr('height', H - m.t - m.b);
      svg.append('line').attr('class', 'gs-cut').attr('x1', left).attr('x2', left).attr('y1', 8).attr('y2', H - m.b);
      const text = `${move.delta > 0 ? '▲' : '▼'} ${G.sign(move.delta)} runs per wicket from ${move.year}`;
      const label = svg.append('text').attr('class', 'gs-callout').attr('y', 18).text(text);
      const width = label.node().getComputedTextLength();
      const after = left + 6 + width <= W - m.r, before = left - 6 - width;
      label.attr('x', after ? left + 6 : Math.max(0, before));
      if (!after && before < 0) svg.select('.gs-cut').attr('y1', 24);   // no room on either side: the line starts under the words
    }
    if (raw) svg.append('path').datum(pts).attr('class', 'gs-par').attr('d', d3.line().x((p) => x(p.year)).y((p) => y(p.window.par)));
    else svg.append('line').attr('class', 'gs-par').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(0)).attr('y2', y(0));
    const seasons = pts.filter((p) => p.season.rpw != null);
    const maxN = d3.max(seasons, (p) => p.season.n) || 1;
    const r = d3.scaleSqrt().domain([0, maxN]).range([2, W < 520 ? 4.5 : 6]);
    svg.append('g').selectAll('circle').data(seasons).join('circle').attr('class', 'gs-season')
      .attr('cx', (p) => x(p.year)).attr('cy', (p) => y(seasonV(p))).attr('r', (p) => Math.max(2.5, r(p.season.n)));
    svg.append('path').datum(pts).attr('class', 'gs-line').attr('d', d3.line().x((p) => x(p.year)).y((p) => y(windowV(p))));
    if (pts.length === 1) svg.append('circle').attr('class', 'gs-dot').attr('cx', x(y0)).attr('cy', y(windowV(pts[0]))).attr('r', 4);

    const marker = svg.append('circle').attr('class', 'gs-dot').attr('r', 4.5).style('display', 'none');
    const tip = TC.tip(box);
    const v = (n) => (n == null ? '—' : raw ? n.toFixed(1) : G.sign(n));
    const show = (ev) => {
      const [px] = d3.pointer(ev);
      const p = pts.reduce((a, b) => (Math.abs(x(b.year) - px) < Math.abs(x(a.year) - px) ? b : a));
      marker.attr('cx', x(p.year)).attr('cy', y(windowV(p))).style('display', null);
      TC.showTip(box, tip, [String(p.year),
        `That year ${v(seasonV(p))} · ${p.season.n} ${p.season.n === 1 ? 'Test' : 'Tests'}`,
        `${G.years(p.window)}: ${v(windowV(p))} · ${p.window.n} Tests`,
        raw ? `Test average, same years ${p.window.par.toFixed(1)}` : `Tests averaged ${p.window.par.toFixed(1)} per wicket`], x(p.year), y(windowV(p)));
    };
    svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W - m.l - m.r).attr('height', H - m.t - m.b).attr('fill', 'transparent')
      .style('touch-action', 'pan-y')
      .on('pointermove', show).on('pointerdown', show)
      .on('pointerleave', (ev) => { if (ev.pointerType === 'mouse') { tip.hidden = true; marker.style('display', 'none'); } });
  }
  dash.draw('gs_chart', (box) => {
    const s = current(), caption = $('#gs-shift');
    $('#gs-line-key').textContent = `This ground, ${span}-year rolling`;
    $('#gs-par-key').textContent = metric === 'rpw' ? 'Test average, same years' : '0 = Test average, same years';
    if (!ready(box, s)) { caption.textContent = ''; return; }
    box.replaceChildren();
    const g = ground(s), points = G.timeline(g.matches, s.M.par, span);
    const move = G.shift(g.matches, s.M.par, {metric, minSide: Math.max(4, Math.min(8, Math.floor(g.matches.length / 5)))});
    drawChart(box, g, points, move);
    caption.textContent = shiftWords(move);
  });
  section.querySelectorAll('[data-gs-metric]').forEach((b) => b.addEventListener('click', () => {
    metric = b.dataset.gsMetric;
    section.querySelectorAll('[data-gs-metric]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    dash.draw('gs_chart');
  }));
  section.querySelectorAll('[data-gs-span]').forEach((b) => b.addEventListener('click', () => {
    span = +b.dataset.gsSpan;
    section.querySelectorAll('[data-gs-span]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    dash.draw('gs_chart');
  }));

  // ---------- who ruled it ----------
  // Selecting a leader keeps the reader on the ground; the sticky bar's player pill opens them in Player Lab.
  function follow(role, name) {
    TC.selectPlayer(role, name);
  }
  function board(title, role, rows, ML, line) {
    const wrap = el('div', 'gs-board');
    wrap.append(el('h4', 'cs-h4', title));
    if (!rows.length) { wrap.append(el('p', 'tc-note', 'No one has the minimum here and a positive total yet.')); return wrap; }
    const ol = el('ol');
    rows.forEach((a, i) => {
      const li = el('li'), b = el('div', 'gs-row'), who = el('span', 'gs-who'), value = el('span', 'gs-val', G.sign(a.v, 0));
      dash.pressable(b, () => follow(role, a.player), 'button');   // a div, not a <button>: the name can be highlighted and copied
      who.append(el('strong', null, a.player), el('small', null, `${ML.teams[a.team] || ''} · ${line(a)}`));
      b.append(el('span', 'gs-rank', String(i + 1)), who, value);
      b.setAttribute('aria-label', `${i + 1}. ${a.player}, ${G.sign(a.v, 0)} runs ${role === 'bat' ? 'above an average batter' : 'saved against an average bowler'}. Select to carry them to Player Lab.`);
      b.addEventListener('click', () => { if (window.getSelection && window.getSelection().toString().trim()) return; follow(role, a.player); });
      li.append(b); ol.append(li);
    });
    wrap.append(ol);
    return wrap;
  }
  dash.draw('gs_leaders', (box) => {
    const s = current();
    if (!ready(box, s)) return;
    box.replaceChildren();
    const g = ground(s), ML = s.ML, bc = ML.bc, wc = ML.wc;
    const here = new Set(g.matches.map((m) => m.id));
    const min = {tests: 3, balls: g.matches.length >= 20 ? 400 : 250};
    const top = (rows, value, keep = () => true) => G.leaders(rows, {min}).filter(keep).map((a) => Object.assign(a, {v: value(a)}))
      .filter((a) => a.v > 0).sort((a, b) => b.v - a.v).slice(0, 5)
      .map((a) => Object.assign(a, {team: [...a.teams].sort((x, y) => y[1] - x[1])[0][0]}));
    // Batters (top seven): runs above what an average batter would have made for the same dismissals on the same balls
    // (runs − xAvg × outs). Bowlers: runs saved against an average bowler for the same wickets (xAvg × wkts − conceded).
    const bats = top(ML.bat.filter((r) => here.has(r[bc.m])).map((r) => ({player: ML.players[r[bc.p]], team: r[bc.t], match: r[bc.m],
      balls: r[bc.balls], top: r[bc.top], runs: r[bc.runs], outs: r[bc.outs], x: r[bc.xr], xo: r[bc.xo]})), (a) => a.runs - (a.xo ? a.x / a.xo : 0) * a.outs,
      // top-seven batters only, as in the tables: a tail-ender is measured against tail-enders
      (a) => a.top >= 0.6 * a.balls);
    const bowls = top(ML.bowl.filter((r) => here.has(r[wc.m])).map((r) => ({player: ML.players[r[wc.p]], team: r[wc.t], match: r[wc.m],
      balls: r[wc.balls], runs: r[wc.conc], outs: r[wc.wkts], x: r[wc.xc], xo: r[wc.xw]})), (a) => (a.xo ? a.x / a.xo : 0) * a.outs - a.runs);
    const avg = (a) => (a.outs ? (a.runs / a.outs).toFixed(1) : '—');
    const grid = el('div', 'gs-boards');
    grid.append(
      board('Top 5 batters here', 'bat', bats, ML, (a) => `${int(a.runs)} runs at ${avg(a)} in ${a.tests.size} Tests · Bat+ ${a.outs && a.xo ? Math.round(100 * (a.runs / a.outs) / (a.x / a.xo)) : '—'}`),
      board('Top 5 bowlers here', 'bowl', bowls, ML, (a) => `${a.outs} wkts at ${avg(a)} in ${a.tests.size} Tests · Bowl+ ${a.outs && a.runs ? Math.round(100 * (a.x / a.xo) / (a.runs / a.outs)) : '—'}`));
    box.append(grid, el('p', 'tc-note', `Ranked by runs above an average Test player in the same Tests at this ground: for top-seven batters, runs scored minus what an average batter would have made for the same dismissals on the same balls; for bowlers, runs saved for the same wickets. At least ${min.tests} Tests and ${min.balls} balls here. Select a player to carry them to Player Lab.`));
  });
})(typeof window === 'object' ? window : globalThis);
