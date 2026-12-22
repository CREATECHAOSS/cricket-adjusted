// All-Time ODIs (Box-score · 1971–2026) for the white-ball page's Rankings tab: the scorecard layer made by
// scripts/hist_odi.py. It is a separate measure from Runs Added and WPA and never mixes with them: its own card group,
// its own filters (the page's match filters don't reach it) and its own badge.
// Shown only in ODI mode. Nothing is fetched until ODIs are picked and the group is near the screen, so the IPL and
// T20I views never download it. hist_odi_box.json (one row per player per match) backs the leaderboard, its filters and
// the single-match list. Matches between two full members is the default, so associate games don't crowd the Top 25;
// with every filter cleared, hist_odi_careers.json (small) can paint the leaderboard before the box file arrives.
(function () {
  const $ = (s) => document.querySelector(s);
  const group = $('#alltime-odi'), form = $('#at-controls'), table = $('#at-table');
  if (!group) return;
  const DRAWS = ['at_sub', 'at_head', 'at_rows', 'at_foot', 'at_top', 'at_top_note'];
  const redraw = () => DRAWS.forEach((n) => dash.draw(n));
  const FULL = new Set(['Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan',
    'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe']);
  const LAST_YEAR = window.DATA_YEARS?.odi || 2026;   // set by build.py from data/refresh.json
  const ERAS = [['', `All eras (1971–${LAST_YEAR})`], ['1971-2002', 'Before ball-by-ball (1971–2002)'], [`2003-${LAST_YEAR}`, `Ball-by-ball era (2003–${LAST_YEAR})`],
    ['1971-1979', '1970s'], ['1980-1989', '1980s'], ['1990-1999', '1990s'], ['2000-2009', '2000s'], ['2010-2019', '2010s'], [`2020-${Math.min(LAST_YEAR, 2029)}`, '2020s']];
  const SORTS = {pni: 'Career PNI', mf_avg: 'Match Factor (Avg)', mf_rate: null, avg: 'Raw Avg'};
  const RATE = {bat: 'Match Factor (SR)', bowl: 'Match Factor (Econ)'};
  // Names, teams and span read A to Z and oldest first; so do a bowler's average and economy, where lower is better.
  const lowFirst = (key) => ['name', 'team', 'first'].includes(key) || (st.role === 'bowl' && (key === 'avg' || key === 'rate'));
  const int = d3.format(',d'), f2 = d3.format('.2f'), f1 = d3.format('.1f');
  const sgn = (v) => (v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + int(Math.round(Math.abs(v))));
  const sgn1 = (v) => (v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + f1(Math.abs(v)));
  const fold = (s) => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const st = {role: 'bat', top: 'bat', sort: 'pni', era: '', team: '', scope: 'full', min: 50, q: '', shown: 50, dir: -1};

  // ---------- show in ODI mode only, fetch only when near ----------
  const isODI = () => WB.fmt === 'ODI';
  function syncMode() {
    document.querySelectorAll('[data-odi-only]').forEach((e) => { e.hidden = !isODI(); });
    if (isODI()) redraw();
  }
  document.querySelectorAll('[data-fmt]').forEach((b) => b.addEventListener('click', syncMode));
  // A link straight to the group (#alltime-odi) switches to ODIs.
  if (location.hash === '#alltime-odi') document.querySelector('[data-fmt="ODI"]')?.click();
  let near = !('IntersectionObserver' in window);
  if (!near) {
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      near = true; io.disconnect(); redraw();
    }, {rootMargin: '600px 0px'});
    io.observe(group);
  }
  const want = (id) => (near && isODI() ? dash.data(id) : {status: 'waiting', data: []});
  const careers = () => want('hist_careers');
  const box = () => want('hist_box');
  const boxData = () => { const g = box(); return g.status === 'ok' ? g.data : null; };
  const meta = () => careers().meta || box().meta || null;

  // ---------- controls ----------
  function fillControls() {
    const {era, team, sort} = form.elements;
    if (!era.options.length) era.replaceChildren(...ERAS.map(([v, l]) => new Option(l, v)));
    const opts = Object.keys(SORTS).map((k) => new Option(k === 'mf_rate' ? RATE[st.role] : SORTS[k], k));
    if (!(st.sort in SORTS)) opts.push(new Option('Column: ' + (COLS[st.role].find((c) => c[2] === st.sort) || [st.sort])[0], st.sort));
    sort.replaceChildren(...opts);
    sort.value = st.sort;
    const b = boxData(), c = careers();
    const teams = b ? b.teams : c.status === 'ok' ? [...new Set(c.data.flatMap((r) => r.teams || []))] : [];
    if (team.options.length !== teams.length + 1) {
      team.replaceChildren(new Option('All teams', ''), ...[...teams].sort((x, y) => x.localeCompare(y)).map((t) => new Option(t, t)));
      team.value = st.team;
    }
  }
  form.addEventListener('submit', (e) => e.preventDefault());
  form.addEventListener('input', (e) => {
    const n = e.target.name;
    if (n === 'q') st.q = e.target.value.trim();
    else if (n === 'min') st.min = +e.target.value;
    else if (n === 'sort') { st.sort = e.target.value; st.dir = lowFirst(st.sort) ? 1 : -1; }
    else if (n in st) st[n] = e.target.value;
    st.shown = 50;
    redraw();
  });
  document.querySelectorAll('[data-at-role]').forEach((b) => b.addEventListener('click', () => {
    st.role = b.dataset.atRole; st.shown = 50; st.dir = lowFirst(st.sort) ? 1 : -1;
    document.querySelectorAll('[data-at-role]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    redraw();
  }));
  document.querySelectorAll('[data-atg-role]').forEach((b) => b.addEventListener('click', () => {
    st.top = b.dataset.atgRole;
    document.querySelectorAll('[data-atg-role]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    dash.draw('at_top'); dash.draw('at_top_note');
  }));
  $('#at-more').addEventListener('click', () => { st.shown += 50; dash.draw('at_rows'); dash.draw('at_foot'); });

  // ---------- the leaderboard rows ----------
  const filtered = () => !!(st.era || st.team || st.scope);
  const yearsOf = () => (st.era ? st.era.split('-').map(Number) : [0, 9999]);
  function matchOk(b) {
    const [y0, y1] = yearsOf(), T = b.teams;
    return b.matches.map((m) => m[1] >= y0 && m[1] <= y1 && (!st.scope || (FULL.has(T[m[2]]) && FULL.has(T[m[3]]))));
  }
  // Same sums as hist_odi.careers(): Match Factors are ratios of career sums, PNI is the sum of the innings.
  function aggregate(b, role) {
    const ok = matchOk(b), bat = role === 'bat';
    const rows = bat ? b.bat : b.bowl, cols = bat ? b.bat_cols : b.bowl_cols, ix = Object.fromEntries(cols.map((c, i) => [c, i]));
    const tIdx = st.team ? b.teams.indexOf(st.team) : -1;
    const acc = new Map();
    for (const r of rows) {
      if (!ok[r[ix.m]] || (tIdx >= 0 && r[ix.t] !== tIdx)) continue;
      let a = acc.get(r[ix.p]);
      if (!a) acc.set(r[ix.p], a = {p: r[ix.p], inns: 0, x: 0, balls: 0, y: 0, oX: 0, oB: 0, oY: 0, pni: 0, first: 9999, last: 0, teams: new Set()});
      const yr = b.matches[r[ix.m]][1];
      a.inns += 1; a.pni += r[ix.pni]; a.balls += r[ix.balls]; a.oB += r[ix.oB];
      a.first = Math.min(a.first, yr); a.last = Math.max(a.last, yr); a.teams.add(b.teams[r[ix.t]]);
      if (bat) { a.x += r[ix.runs]; a.y += r[ix.outs]; a.oX += r[ix.oR]; a.oY += r[ix.oO]; }
      else { a.x += r[ix.wkts]; a.y += r[ix.conc]; a.oX += r[ix.oW]; a.oY += r[ix.oC]; }
    }
    return [...acc.values()].map((a) => {
      const o = {id: b.player_ids[a.p], cs: b.cs ? b.cs[a.p] : null, name: b.players[a.p], inns: a.inns, first: a.first, last: a.last, teams: [...a.teams].sort(), pni: a.pni, pni_inn: a.pni / a.inns};
      if (bat) {
        Object.assign(o, {runs: a.x, outs: a.y, balls: a.balls, avg: a.y ? a.x / a.y : null, rate: a.balls ? 100 * a.x / a.balls : null,
          mf_avg: a.y && a.oY && a.oX ? (a.x / a.y) / (a.oX / a.oY) : null,
          mf_rate: a.balls && a.oB && a.oX ? (a.x / a.balls) / (a.oX / a.oB) : null});
      } else {
        const wk = a.x, conc = a.y, oW = a.oX, oC = a.oY;
        Object.assign(o, {wkts: wk, conc, balls: a.balls, avg: wk ? conc / wk : null, rate: a.balls ? 6 * conc / a.balls : null,
          mf_avg: wk && oW && conc ? (oC / oW) / (conc / wk) : null,
          mf_rate: a.balls && a.oB && conc ? (oC / a.oB) / (conc / a.balls) : null});
      }
      return o;
    });
  }
  function fromCareers(rows, role) {
    const bat = role === 'bat';
    return rows.filter((r) => (bat ? r.bat_inns : r.bowl_inns)).map((r) => bat
      ? {id: r.id, cs: r.cs, name: r.name, inns: r.bat_inns, first: r.first, last: r.last, teams: r.teams, pni: r.bat_pni, pni_inn: r.bat_pni_inn,
        runs: r.runs, outs: r.outs, balls: r.balls_faced, avg: r.avg, rate: r.sr, mf_avg: r.mf_avg, mf_rate: r.mf_sr}
      : {id: r.id, cs: r.cs, name: r.name, inns: r.bowl_inns, first: r.first, last: r.last, teams: r.teams, pni: r.bowl_pni, pni_inn: r.bowl_pni_inn,
        wkts: r.wkts, conc: r.conceded, balls: r.balls_bowled, avg: r.bowl_avg, rate: r.econ, mf_avg: r.bmf_avg, mf_rate: r.bmf_econ});
  }
  // null while the data it needs is still on its way
  let cache = {key: null, rows: null};
  function board() {
    const b = boxData();
    let all = null;
    const key = [st.role, st.era, st.team, st.scope, !!b].join('|');
    if (cache.key === key) all = cache.rows;
    else if (b) all = aggregate(b, st.role);
    else if (!filtered() && careers().status === 'ok') all = fromCareers(careers().data, st.role);
    if (!all) return null;
    cache = {key, rows: all};
    const q = fold(st.q), dir = st.dir;
    const rows = all.filter((r) => r.inns >= st.min && (!q || fold(r.name).includes(q)));
    const v = st.sort === 'team' ? (r) => r.teams[0] : (r) => r[st.sort];
    const cmp = (x, y) => (typeof x === 'string' ? x.localeCompare(y) : x - y);
    // Empty values go last either way; ties keep career PNI order.
    rows.sort((x, y) => (v(x) == null) - (v(y) == null) || (v(x) == null ? 0 : dir * cmp(v(x), v(y))) || y.pni - x.pni);
    return rows;
  }
  const status = () => {
    const c = careers(), b = box();
    if (c.status === 'error' && b.status === 'error') return 'error';
    return 'loading';
  };

  dash.draw('at_sub', (el) => {
    const b = boxData();
    const n = b ? int(b.matches.length) + ' men\'s ODIs' : 'Every men\'s ODI';
    el.textContent = `${n} since 1971, ranked by ${st.sort === 'mf_rate' ? RATE[st.role] : SORTS[st.sort]}. ` +
      (st.role === 'bat' ? 'Runs, balls and dismissals' : 'Balls, runs conceded and wickets') +
      ' from every scorecard, each measured against the rest of the same match.';
  });

  const COLS = {
    bat: [['#'], ['Player', 'name', 'name'], ['Team', 'team', 'team'], ['Span', 'first', 'first'], ['Inns', 'inns', 'inns'],
      ['Runs', 'runs', 'runs'], ['Avg', 'avg', 'avg'], ['SR', 'rate', 'rate'], ['MF Avg', 'mf_avg', 'mf_avg'],
      ['MF SR', 'mf_rate', 'mf_rate'], ['Career PNI', 'pni', 'pni'], ['PNI / inns', 'pni_inn', 'pni_inn']],
    bowl: [['#'], ['Player', 'name', 'name'], ['Team', 'team', 'team'], ['Span', 'first', 'first'], ['Inns', 'inns', 'inns'],
      ['Wkts', 'wkts', 'wkts'], ['Avg', 'avg', 'avg'], ['Econ', 'rate', 'rate'], ['MF Avg', 'mf_avg', 'mf_avg'],
      ['MF Econ', 'mf_rate', 'mf_rate'], ['Career PNI', 'pni', 'pni'], ['PNI / inns', 'pni_inn', 'pni_inn']]
  };
  const TITLES = {mf_avg: 'Average divided by everyone else\'s in the same matches (bowling: theirs divided by yours). 1.20 = 20% better.',
    mf_rate: 'Strike rate (bowling: economy) against everyone else\'s in the same matches.',
    pni: 'Career Pitch-Normalized Impact: runs above the match\'s own par, scaled to a standard pitch.',
    pni_inn: 'Pitch-Normalized Impact per innings.'};
  dash.draw('at_head', (el) => {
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
  // Players in the ball-by-ball ODI file (2002–2026), by their Cricsheet name.
  const ballByBall = () => new Set(WB.rows(st.role, true).map((r) => r.player));
  function sortBy(key) {
    if (st.sort === key) st.dir = -st.dir; else { st.sort = key; st.dir = lowFirst(key) ? 1 : -1; }
    st.shown = 50; redraw();
  }
  function openPlayer(tr) {
    if (window.getSelection && window.getSelection().toString().trim()) return;   // highlighting a name to copy it
    const known = ballByBall();
    if (known.size && !known.has(tr.dataset.cs)) return;
    WB.selectPlayer?.(st.role, tr.dataset.cs);
  }
  const act = (e) => {
    const th = e.target.closest('thead th[data-field]');
    if (th) { sortBy(th.dataset.field); return true; }
    const tr = e.target.closest('tbody tr[data-cs]');
    if (tr) { openPlayer(tr); return true; }
    return false;
  };
  table.addEventListener('click', act);
  table.addEventListener('keydown', (e) => {
    if ((e.key === 'Enter' || e.key === ' ') && (e.target.matches('th[data-field]') || e.target.matches('tr[data-cs]')) && act(e)) e.preventDefault();
  });

  dash.draw('at_rows', (el) => {
    const rows = board();
    if (!rows) {
      el.replaceChildren();
      const tr = document.createElement('tr'), td = document.createElement('td');
      td.colSpan = 12; td.className = 'at-wait';
      td.textContent = status() === 'error' ? "Couldn't load the All-Time ODI data." : 'Loading every ODI scorecard since 1971…';
      tr.append(td); el.append(tr);
      return;
    }
    const bat = st.role === 'bat', known = ballByBall();
    el.replaceChildren(...rows.slice(0, st.shown).map((r, i) => {
      const tr = document.createElement('tr');
      if (r.cs && (!known.size || known.has(r.cs))) {
        tr.dataset.cs = r.cs; tr.tabIndex = 0; tr.className = 'at-link';
        tr.title = `Open ${r.cs} in Player Lab (ball-by-ball, 2002–${LAST_YEAR})`;
      }
      const cells = [i + 1, r.name, r.teams.slice(0, 2).join(' / ') + (r.teams.length > 2 ? ' +' : ''),
        r.first === r.last ? String(r.first) : `${r.first}–${r.last}`, int(r.inns), int(bat ? r.runs : r.wkts),
        r.avg == null ? '—' : f2(r.avg), r.rate == null ? '—' : bat ? f1(r.rate) : f2(r.rate),
        r.mf_avg == null ? '—' : f2(r.mf_avg), r.mf_rate == null ? '—' : f2(r.mf_rate), sgn(r.pni), sgn1(r.pni_inn)];
      cells.forEach((c, j) => {
        const td = document.createElement('td');
        td.textContent = c;
        if (j >= 4) td.className = 'tc-num';
        if (j === 1) td.className = 'at-name';
        if (j === 10) td.classList.add(r.pni >= 0 ? 'wb-pos' : 'wb-neg');
        tr.append(td);
      });
      return tr;
    }));
  });

  dash.draw('at_foot', (el) => {
    const rows = board();
    $('#at-more').hidden = !rows || rows.length <= st.shown;
    if (!rows) { el.textContent = ''; return; }
    const what = st.role === 'bat' ? 'batters' : 'bowlers';
    const scope = [st.era && ERAS.find((e) => e[0] === st.era)[1], st.team, st.scope && 'full members only'].filter(Boolean).join(' · ');
    el.textContent = `${int(rows.length)} ${what} with ${st.min}+ innings${scope ? ' (' + scope + ')' : ''}; showing ${int(Math.min(st.shown, rows.length))}.`;
  });

  // ---------- greatest single performances ----------
  const overs = (b) => Math.floor(b / 6) + (b % 6 ? '.' + (b % 6) : '');
  const dateFmt = (s) => { const [y, m, d] = s.split('-').map(Number); return d + ' ' + ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][m - 1] + ' ' + y; };
  dash.draw('at_top', (el) => {
    const b = boxData();
    if (!b) {
      el.replaceChildren();
      const li = document.createElement('li'); li.className = 'at-wait';
      li.textContent = box().status === 'error' ? "Couldn't load the match-by-match file." : 'Loading every ODI scorecard since 1971…';
      el.append(li);
      return;
    }
    const bat = st.top === 'bat', rows = bat ? b.bat : b.bowl, cols = bat ? b.bat_cols : b.bowl_cols;
    const ix = Object.fromEntries(cols.map((c, i) => [c, i])), ok = matchOk(b), tIdx = st.team ? b.teams.indexOf(st.team) : -1;
    const top = [];
    for (const r of rows) {
      if (!ok[r[ix.m]] || (tIdx >= 0 && r[ix.t] !== tIdx)) continue;
      if (top.length < 25 || r[ix.pni] > top[top.length - 1][ix.pni]) {
        top.push(r); top.sort((x, y) => y[ix.pni] - x[ix.pni]); if (top.length > 25) top.pop();
      }
    }
    el.replaceChildren(...top.map((r, i) => {
      const m = b.matches[r[ix.m]], li = document.createElement('li');
      const fig = bat ? `${r[ix.runs]}${r[ix.outs] ? '' : '*'} (${r[ix.balls]} balls)` : `${r[ix.wkts]}/${r[ix.conc]} (${overs(r[ix.balls])} overs)`;
      const rank = document.createElement('span'); rank.className = 'at-rank'; rank.textContent = i + 1;
      const who = document.createElement('span'); who.className = 'at-who';
      const nm = document.createElement('b'); nm.textContent = b.players[r[ix.p]];
      const fg = document.createElement('span'); fg.className = 'at-fig'; fg.textContent = fig;
      const ctx = document.createElement('span'); ctx.className = 'at-ctx';
      ctx.textContent = `${b.teams[r[ix.t]]} v ${b.teams[r[ix.o]]} · ${m[4]} · ${dateFmt(m[0])}`;
      who.append(nm, ' ', fg, document.createElement('br'), ctx);
      const v = document.createElement('span'); v.className = 'at-val';
      v.textContent = sgn(r[ix.pni]);
      v.title = `PNI ${sgn1(r[ix.pni])} (Impact in match runs ${sgn1(r[ix.imp])})`;
      li.append(rank, who, v);
      return li;
    }));
  });
  dash.draw('at_top_note', (el) => {
    const scope = [st.era && ERAS.find((e) => e[0] === st.era)[1], st.team, st.scope && 'full members only'].filter(Boolean).join(' · ');
    el.textContent = `Top 25 ${st.top === 'bat' ? 'innings' : 'spells'} by single-match Pitch-Normalized Impact${scope ? ', ' + scope : ''}. ` +
      'Follows the leaderboard\'s era, team and match filters. A scorecard can\'t see the state of a chase or what rode on a match: that is what WPA is for, from 2003 on.';
  });

  // ---------- the "?" explainer ----------
  function helpText() {
    const m = meta(), cal = m?.checks?.calibration_vs_runs_added;
    const r = cal?.bat?.r_innings != null ? cal.bat.r_innings.toFixed(2) : '0.90';
    const L = m?.L_bat != null ? m.L_bat.toFixed(1) : '28.1', Lw = m?.L_bowl != null ? m.L_bowl.toFixed(1) : '32.2';
    return [
      'Box-score · 1971–' + (window.DATA_YEARS?.odi || 2026) + '. Built from full match scorecards (runs, balls and dismissals; balls, runs conceded and wickets) for every men\'s ODI since 1971: ESPNcricinfo scorecards to March 2024, Cricsheet after.',
      'There is no ball-by-ball record before 2003, so 1971–2002 has no Runs Added or WPA. This is a separate measure, shown apart from them and never mixed in.',
      'Match Factor: a player\'s average (or strike rate, or economy) against everyone else\'s in the same matches. 1.20 = 20% better than the rest of the field.',
      `Pitch-Normalized Impact (PNI): runs above what the rest of the match's average and strike rate would give for the same outs and balls, scaled to a standard pitch (${L} runs per wicket for batting, ${Lw} for bowling). A run above par in a low-scoring match counts for more.`,
      `Check: for the same player in the same ODI since 2003, Impact and Runs Added correlate at r = ${r}.`
    ];
  }
  // Opened by the page's shared explainer (assets/explain.js) through the button's data-explain="at".
  WB.explain.set('at', helpText);

  syncMode();
})();
