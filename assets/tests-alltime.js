// All-Time Tests (Box-score · 1877–2026) for the Tests page's Rankings tab: the scorecard layer made by
// scripts/hist_tests.py. It is a separate measure from the ball-by-ball figures (2001–2026) and never mixes with them:
// its own card group, its own filters (the page's match filters don't reach it) and its own badge.
// Nothing is fetched until the group is near the screen. hist_tests_careers.json (careers over every Test and over
// Tests between two classic Test nations, plus each scope's Top 25 single Tests) paints the default view on its own;
// hist_tests_box.json (one row per player per Test, 6 MB) is fetched only once an era or team filter needs it.
// The default scope is the Classic Top-8 Test nations, so mismatches against newer Test sides don't crowd the
// leaderboard; unticking it shows every Test.

// ---------- pure helpers (no DOM, no d3): also run by the Node wiring check ----------
window.HT_CORE = (function () {
  const TOP8 = new Set(['Australia', 'England', 'India', 'South Africa', 'New Zealand', 'Pakistan', 'Sri Lanka', 'West Indies']);
  // {cols, data} -> objects
  const table = (t) => t.data.map((r) => Object.fromEntries(t.cols.map((c, i) => [c, r[i]])));
  // A career row as the leaderboard needs it for one role ('bat', 'bowl' or 'all').
  function careerRows(rows, role) {
    if (role === 'bat') return rows.filter((r) => r.bat_tests).map((r) => ({id: r.id, cs: r.cs, name: r.name, teams: r.teams, first: r.first, last: r.last,
      tests: r.bat_tests, inns: r.inns, runs: r.runs, avg: r.avg, mf_avg: r.mf_avg, pni: r.bat_pni, pni_test: r.bat_pni_test}));
    if (role === 'bowl') return rows.filter((r) => r.bowl_tests).map((r) => ({id: r.id, cs: r.cs, name: r.name, teams: r.teams, first: r.first, last: r.last,
      tests: r.bowl_tests, inns: r.bowl_inns, wkts: r.wkts, avg: r.bowl_avg, mf_avg: r.bmf_avg, pni: r.bowl_pni, pni_test: r.bowl_pni_test}));
    return rows.map((r) => ({id: r.id, cs: r.cs, name: r.name, teams: r.teams, first: r.first, last: r.last, tests: r.tests, inns: r.inns || 0,
      runs: r.runs || 0, wkts: r.wkts || 0, bat_pni: r.bat_pni || 0, bowl_pni: r.bowl_pni || 0, pni: r.pni, pni_test: r.pni_test,
      mf_avg: null, avg: null}));
  }
  // Which Tests count: era years, and both sides classic Test nations when top8 is set.
  function matchOk(b, f) {
    const [y0, y1] = f.era ? f.era.split('-').map(Number) : [0, 9999], T = b.teams;
    return b.matches.map((m) => m[1] >= y0 && m[1] <= y1 && (!f.top8 || (TOP8.has(T[m[2]]) && TOP8.has(T[m[3]]))));
  }
  const ix = (cols) => Object.fromEntries(cols.map((c, i) => [c, i]));
  // Same sums as hist_tests.careers(): Match Factors are ratios of career sums, PNI is the sum over Tests.
  function aggregate(b, f, role) {
    const ok = matchOk(b, f), tIdx = f.team ? b.teams.indexOf(f.team) : -1, acc = new Map();
    const get = (p) => {
      let a = acc.get(p);
      if (!a) acc.set(p, a = {p, ms: new Set(), bt: 0, bi: 0, runs: 0, outs: 0, oR: 0, oO: 0, bp: 0, wt: 0, wi: 0, wkts: 0, conc: 0, oW: 0, oC: 0, wp: 0,
        first: 9999, last: 0, teams: new Set()});
      return a;
    };
    const touch = (a, r, I) => { const y = b.matches[r[I.m]][1]; a.ms.add(r[I.m]); a.first = Math.min(a.first, y); a.last = Math.max(a.last, y); a.teams.add(b.teams[r[I.t]]); };
    if (role !== 'bowl') {
      const I = ix(b.bat_cols);
      for (const r of b.bat) {
        if (!ok[r[I.m]] || (tIdx >= 0 && r[I.t] !== tIdx)) continue;
        const a = get(r[I.p]); touch(a, r, I);
        a.bt += 1; a.bi += r[I.inns]; a.runs += r[I.runs]; a.outs += r[I.outs]; a.oR += r[I.oR]; a.oO += r[I.oO]; a.bp += r[I.pni];
      }
    }
    if (role !== 'bat') {
      const I = ix(b.bowl_cols);
      for (const r of b.bowl) {
        if (!ok[r[I.m]] || (tIdx >= 0 && r[I.t] !== tIdx)) continue;
        const a = get(r[I.p]); touch(a, r, I);
        a.wt += 1; a.wi += r[I.inns]; a.wkts += r[I.wkts]; a.conc += r[I.conc]; a.oW += r[I.oW]; a.oC += r[I.oC]; a.wp += r[I.pni];
      }
    }
    return [...acc.values()].map((a) => {
      const o = {id: b.player_ids[a.p], cs: b.cs ? b.cs[a.p] : null, name: b.players[a.p], first: a.first, last: a.last, teams: [...a.teams].sort()};
      if (role === 'bat') return Object.assign(o, {tests: a.bt, inns: a.bi, runs: a.runs, avg: a.outs ? a.runs / a.outs : null,
        mf_avg: a.outs && a.oO && a.oR ? (a.runs / a.outs) / (a.oR / a.oO) : null, pni: a.bp, pni_test: a.bp / a.bt});
      if (role === 'bowl') return Object.assign(o, {tests: a.wt, inns: a.wi, wkts: a.wkts, avg: a.wkts ? a.conc / a.wkts : null,
        mf_avg: a.wkts && a.oW && a.conc ? (a.oC / a.oW) / (a.conc / a.wkts) : null, pni: a.wp, pni_test: a.wp / a.wt});
      const tests = a.ms.size;
      return Object.assign(o, {tests, inns: a.bi, runs: a.runs, wkts: a.wkts, bat_pni: a.bp, bowl_pni: a.wp, pni: a.bp + a.wp,
        pni_test: (a.bp + a.wp) / tests, mf_avg: null, avg: null});
    });
  }
  // Minimum: 't20' = 20 Tests (in the role), 'i50' = 50 innings (batting innings for All-Round).
  const meetsMin = (r, min) => (min[0] === 'i' ? r.inns : r.tests) >= +min.slice(1);
  // Names, teams and span read A to Z and oldest first; so does a bowler's average, where lower is better.
  const lowFirst = (key, role) => ['name', 'team', 'first'].includes(key) || (role === 'bowl' && key === 'avg');
  // dir: 1 ascending, -1 descending. Empty values go last either way; ties keep career PNI order.
  function sortRows(rows, sort, dir) {
    const v = sort === 'team' ? (r) => r.teams[0] : (r) => r[sort];
    const bare = (t) => t.replace(/^\W+/, '');                                // 'Young Jack' Hearne sorts under Y
    const cmp = (x, y) => (typeof x === 'string' ? bare(x).localeCompare(bare(y)) : x - y);
    return rows.sort((x, y) => (v(x) == null) - (v(y) == null) || (v(x) == null ? 0 : dir * cmp(v(x), v(y))) || y.pni - x.pni);
  }
  // Top n single-Test performances from the box file, in the same shape as hist_tests_careers.json rows.top.
  function singles(b, f, kind, n = 25) {
    const ok = matchOk(b, f), tIdx = f.team ? b.teams.indexOf(f.team) : -1, by = new Map();
    const IB = ix(b.bat_cols), IW = ix(b.bowl_cols);
    const add = (r, I, bat) => {
      if (!ok[r[I.m]] || (tIdx >= 0 && r[I.t] !== tIdx)) return;
      const k = r[I.p] * 4096 + r[I.m];
      let s = by.get(k);
      if (!s) by.set(k, s = {p: r[I.p], m: r[I.m], t: r[I.t], o: r[I.o], sc: null, fig: null, par: null, bat: 0, bowl: 0});
      if (bat) { s.sc = r[I.sc]; s.bat = r[I.pni]; s.par = r[I.par]; } else { s.fig = r[I.fig]; s.bowl = r[I.pni]; if (s.par == null) s.par = r[I.par]; }
    };
    if (kind !== 'bowl') b.bat.forEach((r) => add(r, IB, true));
    if (kind !== 'bat') b.bowl.forEach((r) => add(r, IW, false));
    const val = kind === 'bat' ? (s) => s.bat : kind === 'bowl' ? (s) => s.bowl : (s) => s.bat + s.bowl;
    return [...by.values()].sort((x, y) => val(y) - val(x)).slice(0, n).map((s) => {
      const m = b.matches[s.m];
      return {name: b.players[s.p], team: b.teams[s.t], opp: b.teams[s.o], date: m[0], ground: m[4], sc: s.sc, fig: s.fig,
        par: s.par, bat: s.bat, bowl: s.bowl, pni: s.bat + s.bowl};
    });
  }
  return {TOP8, table, careerRows, matchOk, aggregate, meetsMin, lowFirst, sortRows, singles};
})();

(function () {
  const $ = (s) => document.querySelector(s);
  const group = $('#alltime-tests'), form = $('#ht-controls'), help = $('#ht-help'), tableEl = $('#ht-table');
  if (!group) return;
  const C = window.HT_CORE;
  const DRAWS = ['ht_sub', 'ht_head', 'ht_rows', 'ht_foot', 'ht_top', 'ht_top_note'];
  const redraw = () => DRAWS.forEach((n) => dash.draw(n));
  const ERAS = [['', 'All eras (1877–2026)'], ['1877-2000', 'Before ball-by-ball (1877–2000)'], ['2001-2026', 'Ball-by-ball era (2001–2026)'],
    ...[1870, 1880, 1890, 1900, 1910, 1920, 1930, 1940, 1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020]
      .map((d) => [`${Math.max(d, 1877)}-${Math.min(d + 9, 2026)}`, `${d}s`])];
  const SORTS = {pni: 'Career PNI', pni_test: 'PNI per Test', mf_avg: 'Match Factor (Avg)', avg: 'Raw Avg'};
  const ROLE_SORTS = {bat: ['pni', 'pni_test', 'mf_avg', 'avg'], bowl: ['pni', 'pni_test', 'mf_avg', 'avg'], all: ['pni', 'pni_test']};
  // Every column sorts; a column outside the menu shows in it as "Column: …".
  const sortable = (role, key) => ROLE_SORTS[role].includes(key) || COLS[role].some((c) => c[2] === key);
  const int = d3.format(',d'), f2 = d3.format('.2f'), f1 = d3.format('.1f');
  const sgn = (v) => (v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + int(Math.round(Math.abs(v))));
  const sgn1 = (v) => (v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + f1(Math.abs(v)));
  const fold = (s) => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const st = {role: 'bat', top: 'combined', sort: 'pni', dir: -1, era: '', team: '', top8: true, min: 't20', q: '', shown: 50};

  // ---------- fetch only when near; the box file only when an era or team filter needs it ----------
  let near = !('IntersectionObserver' in window);
  if (!near) {
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      near = true; io.disconnect(); redraw();
    }, {rootMargin: '600px 0px'});
    io.observe(group);
  }
  const waiting = {status: 'waiting', data: []};
  const careers = () => (near ? dash.data('hist_careers') : waiting);
  const needBox = () => !!(st.era || st.team);
  const box = () => (near && needBox() ? dash.data('hist_box') : waiting);
  const boxData = () => { const g = box(); return g.status === 'ok' ? g.data : null; };
  const meta = () => careers().meta || null;
  let tables = null;                                   // careers as objects, by scope, built once
  const careerTable = (scope) => {
    const c = careers();
    if (c.status !== 'ok') return null;
    if (!tables) tables = {all: C.table(c.data.all), top8: C.table(c.data.top8)};
    return tables[scope];
  };

  // ---------- controls ----------
  function fillControls() {
    const {era, team, sort} = form.elements;
    if (!era.options.length) era.replaceChildren(...ERAS.map(([v, l]) => new Option(l, v)));
    if (!sortable(st.role, st.sort)) { st.sort = 'pni'; st.dir = -1; }
    const opts = ROLE_SORTS[st.role].map((k) => new Option(SORTS[k], k));
    if (!ROLE_SORTS[st.role].includes(st.sort)) opts.push(new Option('Column: ' + COLS[st.role].find((c) => c[2] === st.sort)[0], st.sort));
    sort.replaceChildren(...opts);
    sort.value = st.sort;
    const all = careerTable('all');
    if (all && team.options.length < 2) {
      const teams = [...new Set(all.flatMap((r) => r.teams || []))].sort((x, y) => x.localeCompare(y));
      team.replaceChildren(new Option('All teams', ''), ...teams.map((t) => new Option(t, t)));
      team.value = st.team;
    }
  }
  form.addEventListener('submit', (e) => e.preventDefault());
  form.addEventListener('input', (e) => {
    const n = e.target.name;
    if (n === 'q') st.q = e.target.value.trim();
    else if (n === 'top8') st.top8 = e.target.checked;
    else if (n === 'sort') { st.sort = e.target.value; st.dir = C.lowFirst(st.sort, st.role) ? 1 : -1; }
    else if (n in st) st[n] = e.target.value;
    st.shown = 50;
    redraw();
  });
  document.querySelectorAll('[data-ht-role]').forEach((b) => b.addEventListener('click', () => {
    st.role = b.dataset.htRole; st.shown = 50;
    if (sortable(st.role, st.sort)) st.dir = C.lowFirst(st.sort, st.role) ? 1 : -1;
    document.querySelectorAll('[data-ht-role]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    redraw();
  }));
  document.querySelectorAll('[data-htg-kind]').forEach((b) => b.addEventListener('click', () => {
    st.top = b.dataset.htgKind;
    document.querySelectorAll('[data-htg-kind]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    dash.draw('ht_top'); dash.draw('ht_top_note');
  }));
  $('#ht-more').addEventListener('click', () => { st.shown += 50; dash.draw('ht_rows'); dash.draw('ht_foot'); });

  // ---------- the leaderboard rows: null while the data it needs is on its way ----------
  let cache = {key: null, rows: null};
  function board() {
    const key = [st.role, st.era, st.team, st.top8].join('|');
    let all = cache.key === key ? cache.rows : null;
    if (!all) {
      if (needBox()) { const b = boxData(); if (b) all = C.aggregate(b, st, st.role); }
      else { const t = careerTable(st.top8 ? 'top8' : 'all'); if (t) all = C.careerRows(t, st.role); }
      if (!all) return null;
      cache = {key, rows: all};
    }
    const q = fold(st.q);
    return C.sortRows(all.filter((r) => C.meetsMin(r, st.min) && (!q || fold(r.name).includes(q))), st.sort, st.dir);
  }
  const failed = () => careers().status === 'error' || box().status === 'error';
  const scopeText = () => [st.era && ERAS.find((e) => e[0] === st.era)[1], st.team,
    st.top8 ? 'Classic Top-8 Test nations' : 'every Test'].filter(Boolean).join(' · ');

  dash.draw('ht_sub', (el) => {
    const m = meta(), n = m ? int(st.top8 ? m.top8_tests : m.checks.tests) : null;
    const what = {bat: 'Runs and dismissals', bowl: 'Wickets and runs conceded', all: 'Batting and bowling'}[st.role];
    el.textContent = `${n ? n + ' men\'s Tests' : 'Every men\'s Test'} since 1877, ranked by ${SORTS[st.sort]}. ${what} from every scorecard, each measured against the rest of the same Test.`;
  });

  const LEAD = [['#'], ['Player', 'name', 'name'], ['Team', 'team', 'team'], ['Span', 'first', 'first'], ['Tests', 'tests', 'tests']];
  const COLS = {
    bat: [...LEAD, ['Inns', 'inns', 'inns'], ['Runs', 'runs', 'runs'], ['Avg', 'avg', 'avg'],
      ['MF Avg', 'mf_avg', 'mf_avg'], ['Career PNI', 'pni', 'pni'], ['PNI / Test', 'pni_test', 'pni_test']],
    bowl: [...LEAD, ['Wkts', 'wkts', 'wkts'], ['Avg', 'avg', 'avg'],
      ['MF Avg', 'mf_avg', 'mf_avg'], ['Career PNI', 'pni', 'pni'], ['PNI / Test', 'pni_test', 'pni_test']],
    all: [...LEAD, ['Runs', 'runs', 'runs'], ['Wkts', 'wkts', 'wkts'], ['Bat PNI', 'bat_pni', 'bat_pni'],
      ['Bowl PNI', 'bowl_pni', 'bowl_pni'], ['Total PNI', 'pni', 'pni'], ['PNI / Test', 'pni_test', 'pni_test']]
  };
  const TITLES = {mf_avg: 'Leave-one-out Match Factor: average divided by everyone else\'s in the same Tests (bowling: theirs divided by yours). 1.20 = 20% better.',
    pni: 'Career Pitch-Normalized Impact: runs above each Test\'s own par, on a 31-par neutral pitch.',
    pni_test: 'Pitch-Normalized Impact per Test.', bat_pni: 'Batting PNI.', bowl_pni: 'Bowling PNI.'};
  dash.draw('ht_head', (el) => {
    fillControls();
    const tr = document.createElement('tr');
    COLS[st.role].forEach(([label, field, sortKey], i) => {
      const th = document.createElement('th');
      th.textContent = label;
      if (i >= 4) th.className = 'tc-num';
      if (TITLES[field]) th.title = TITLES[field];
      if (sortKey) {
        th.dataset.field = sortKey; th.tabIndex = 0; th.setAttribute('scope', 'col');
        if (sortKey === st.sort) th.setAttribute('aria-sort', st.dir > 0 ? 'ascending' : 'descending');
      }
      tr.append(th);
    });
    el.replaceChildren(tr);
  });

  // ---------- header sorting and player rows: one listener each on the table, so redrawn rows need no wiring ----------
  // Players in the ball-by-ball Test file (2001–2026), by their Cricsheet name: those rows open in Player Lab.
  const ballByBall = () => { const m = dash.data('ml'); return new Set(m.status === 'ok' ? m.data.players || [] : []); };
  function sortBy(key) {
    if (st.sort === key) st.dir = -st.dir; else { st.sort = key; st.dir = C.lowFirst(key, st.role) ? 1 : -1; }
    st.shown = 50; redraw();
  }
  function openPlayer(tr) {
    if (window.getSelection && window.getSelection().toString().trim()) return;   // highlighting a name to copy it
    TC.selectPlayer(tr.dataset.role, tr.dataset.cs);
  }
  const act = (e) => {
    const th = e.target.closest('thead th[data-field]');
    if (th) { sortBy(th.dataset.field); return true; }
    const tr = e.target.closest('tbody tr[data-cs]');
    if (tr) { openPlayer(tr); return true; }
    return false;
  };
  tableEl.addEventListener('click', act);
  tableEl.addEventListener('keydown', (e) => {
    if ((e.key === 'Enter' || e.key === ' ') && (e.target.matches('th[data-field]') || e.target.matches('tr[data-cs]')) && act(e)) e.preventDefault();
  });

  dash.draw('ht_rows', (el) => {
    const rows = board();
    if (!rows) {
      const tr = document.createElement('tr'), td = document.createElement('td');
      td.colSpan = COLS[st.role].length; td.className = 'ht-wait';
      td.textContent = failed() ? "Couldn't load the All-Time Test data." : needBox() ? 'Loading every Test scorecard since 1877…' : 'Loading All-Time Test careers…';
      tr.append(td); el.replaceChildren(tr);
      return;
    }
    const role = st.role, known = ballByBall();
    el.replaceChildren(...rows.slice(0, st.shown).map((r, i) => {
      const tr = document.createElement('tr');
      if (r.cs && (!known.size || known.has(r.cs))) {
        tr.dataset.cs = r.cs; tr.tabIndex = 0; tr.className = 'ht-link';
        tr.dataset.role = role === 'all' ? (r.bat_pni >= r.bowl_pni ? 'bat' : 'bowl') : role;
        tr.title = `Select ${r.cs} for Player Lab (ball-by-ball, 2001–2026)`;
      }
      const head = [i + 1, r.name, r.teams.slice(0, 2).join(' / ') + (r.teams.length > 2 ? ' +' : ''),
        r.first === r.last ? String(r.first) : `${r.first}–${r.last}`, int(r.tests)];
      const tail = role === 'bat' ? [int(r.inns), int(r.runs), r.avg == null ? '—' : f2(r.avg), r.mf_avg == null ? '—' : f2(r.mf_avg), sgn(r.pni), sgn1(r.pni_test)]
        : role === 'bowl' ? [int(r.wkts), r.avg == null ? '—' : f2(r.avg), r.mf_avg == null ? '—' : f2(r.mf_avg), sgn(r.pni), sgn1(r.pni_test)]
        : [int(r.runs), int(r.wkts), sgn(r.bat_pni), sgn(r.bowl_pni), sgn(r.pni), sgn1(r.pni_test)];
      const pniAt = head.length + tail.length - 2;
      [...head, ...tail].forEach((c, j) => {
        const td = document.createElement('td');
        td.textContent = c;
        if (j >= 4) td.className = 'tc-num';
        if (j === 1) td.className = 'ht-name';
        if (j === pniAt) td.classList.add(r.pni >= 0 ? 'ht-pos' : 'ht-neg');
        tr.append(td);
      });
      return tr;
    }));
  });

  dash.draw('ht_foot', (el) => {
    const rows = board();
    $('#ht-more').hidden = !rows || rows.length <= st.shown;
    if (!rows) { el.textContent = ''; return; }
    const what = {bat: 'batters', bowl: 'bowlers', all: 'players'}[st.role];
    const min = (st.min[0] === 'i' ? ' innings' : ' Tests'), n = st.min.slice(1);
    el.textContent = `${int(rows.length)} ${what} with ${n}+${min} (${scopeText()}); showing ${int(Math.min(st.shown, rows.length))}.`;
  });

  // ---------- greatest single-Test performances ----------
  const dateFmt = (s) => { const [y, m, d] = s.split('-').map(Number); return d + ' ' + ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][m - 1] + ' ' + y; };
  let topCache = {key: null, rows: null};
  function topRows() {
    if (!needBox()) { const c = careers(); return c.status === 'ok' ? c.data.top[st.top8 ? 'top8' : 'all'][st.top] : null; }
    const key = [st.top, st.era, st.team, st.top8].join('|');
    if (topCache.key === key) return topCache.rows;
    const b = boxData();
    if (!b) return null;
    topCache = {key, rows: C.singles(b, st, st.top)};
    return topCache.rows;
  }
  dash.draw('ht_top', (el) => {
    const rows = topRows();
    if (!rows) {
      const li = document.createElement('li'); li.className = 'ht-wait';
      li.textContent = failed() ? "Couldn't load the All-Time Test data." : 'Loading every Test scorecard since 1877…';
      el.replaceChildren(li);
      return;
    }
    if (!rows.length) { const li = document.createElement('li'); li.className = 'ht-wait'; li.textContent = 'No Tests match these filters.'; el.replaceChildren(li); return; }
    el.replaceChildren(...rows.map((r, i) => {
      const li = document.createElement('li');
      const figs = (st.top === 'bat' ? [r.sc] : st.top === 'bowl' ? [r.fig] : [r.sc, r.fig]).filter(Boolean).join(' · ');
      const value = st.top === 'bat' ? r.bat : st.top === 'bowl' ? r.bowl : r.pni;
      const rank = document.createElement('span'); rank.className = 'ht-rank'; rank.textContent = i + 1;
      const who = document.createElement('span'); who.className = 'ht-who';
      const nm = document.createElement('b'); nm.textContent = r.name;
      const fg = document.createElement('span'); fg.className = 'ht-fig'; fg.textContent = figs;
      const ctx = document.createElement('span'); ctx.className = 'ht-ctx';
      ctx.textContent = `${r.team} v ${r.opp} · ${r.ground} · ${dateFmt(r.date)}${r.par != null ? ' · par ' + f1(r.par) : ''}`;
      who.append(nm, ' ', fg, document.createElement('br'), ctx);
      const v = document.createElement('span'); v.className = 'ht-val';
      v.textContent = sgn(value);
      v.title = `Batting ${sgn1(r.bat)} · Bowling ${sgn1(r.bowl)} · Total ${sgn1(r.pni)} (PNI, 31-par pitch)`;
      li.append(rank, who, v);
      return li;
    }));
  });
  dash.draw('ht_top_note', (el) => {
    const what = {combined: 'performances (batting + bowling)', bat: 'batting performances', bowl: 'bowling performances'}[st.top];
    el.textContent = `Top 25 single-Test ${what} by Pitch-Normalized Impact (${scopeText()}); follows the era, team and Top-8 filters above. ` +
      'Box scores measure dominance over the Test\'s own par, not match-situation drama such as a follow-on or a fourth-innings chase.';
  });

  // ---------- the "?" explainer ----------
  // It shares the page's one popover (#metric-popover, made by tests-polish.js for the table "?" buttons), so only one
  // explainer is ever open. It opens below the button if it fits, else above, else beside it: never on top of the "?"
  // itself (the five paragraphs are taller than the space under a button near the foot of the screen).
  function helpText() {
    const m = meta(), ck = m?.checks || {}, xc = ck.cross_check?.bat;
    const tests = ck.tests ? int(ck.tests) : '2,642', paired = ck.paired_tests ? int(ck.paired_tests) : '801';
    const agree = xc?.runs_exact != null ? (100 * xc.runs_exact).toFixed(2) + '%' : '99.99%';
    return [
      `Box-score · 1877–2026. Built from the full scorecard of all ${tests} men's Tests since 1877 (runs and dismissals; wickets and runs conceded): ESPNcricinfo scorecards to March 2024, Cricsheet after. On the ${paired} Tests both hold, ${agree} of players' match runs agree.`,
      'There is no ball-by-ball record before 2001, so this is a separate measure from the ball-by-ball figures, shown apart from them and never mixed in.',
      'Match Factor (Avg), leave-one-out: a batter\'s average divided by everyone else\'s in the same Tests (bowlers the other way round). 1.20 = 20% better than the rest of the field.',
      'Pitch-Normalized Impact (PNI): runs above the Test\'s own par (the rest of the match\'s runs per wicket), put on a neutral 31-par pitch. Each out costs 31 and each wicket earns 31; a run is worth 31 ÷ par, so a run on a 20-par pitch counts for more. A par below 16 is held at 16, so freak low-scoring Tests can\'t blow up.',
      'Classic Top-8 Test nations (the default) keeps only Tests between Australia, England, India, South Africa, New Zealand, Pakistan, Sri Lanka and West Indies, so mismatches against newer Test sides don\'t crowd the leaderboard.'
    ];
  }
  const popover = () => {
    let p = document.getElementById('metric-popover');
    if (!p) {
      p = document.createElement('div'); p.className = 'metric-popover'; p.id = 'metric-popover';
      p.setAttribute('role', 'tooltip'); p.hidden = true; document.body.append(p);
    }
    return p;
  };
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  let open = false, wasOpen = false;
  const hide = () => {
    if (open) popover().hidden = true;
    open = false; help.setAttribute('aria-expanded', 'false'); help.removeAttribute('aria-describedby');
  };
  function place(pop) {
    const r = help.getBoundingClientRect(), gap = 8, edge = 8, w = pop.offsetWidth, h = pop.offsetHeight, W = innerWidth, H = innerHeight;
    let left = clamp(r.left, edge, W - w - edge), top;
    if (H - r.bottom - gap - edge >= h) top = r.bottom + gap;
    else if (r.top - gap - edge >= h) top = r.top - gap - h;
    else {
      top = clamp(r.top + r.height / 2 - h / 2, edge, H - h - edge);
      left = W - r.right >= r.left ? Math.min(r.right + gap, W - w - edge) : Math.max(edge, r.left - gap - w);
    }
    pop.style.left = left + 'px'; pop.style.top = top + 'px';
  }
  const show = () => {
    const pop = popover(), paras = helpText();
    // a table "?" left open hands the popover over
    document.querySelectorAll('.metric-info[aria-expanded="true"]').forEach((b) => { if (b !== help) { b.setAttribute('aria-expanded', 'false'); b.removeAttribute('aria-describedby'); } });
    pop.replaceChildren(...paras.map((t) => { const p = document.createElement('p'); p.textContent = t; return p; }));
    pop.classList.add('is-wide');
    pop.hidden = false; open = true;
    help.setAttribute('aria-expanded', 'true'); help.setAttribute('aria-describedby', pop.id);
    place(pop);
  };
  // Another "?" taking the popover over closes this one's state.
  const other = (e) => { const b = e.target instanceof Element && e.target.closest('.metric-info'); if (b && b !== help && open) { open = false; help.setAttribute('aria-expanded', 'false'); help.removeAttribute('aria-describedby'); popover().classList.remove('is-wide'); } };
  document.addEventListener('pointerover', other); document.addEventListener('focusin', other);
  help.addEventListener('pointerdown', () => { wasOpen = open; });
  help.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); if (wasOpen && e.pointerType && e.pointerType !== 'mouse') hide(); else show(); wasOpen = false; });
  help.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') show(); });
  help.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse' && document.activeElement !== help) hide(); });
  help.addEventListener('focus', show); help.addEventListener('blur', hide);
  document.addEventListener('click', (e) => { if (open && !help.contains(e.target)) hide(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hide(); });
  window.addEventListener('scroll', hide, true);
  window.addEventListener('resize', hide);

  redraw();
})();
