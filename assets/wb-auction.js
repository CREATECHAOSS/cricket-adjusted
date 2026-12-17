// Auction Value (2008–2026) for the white-ball page's Rankings tab: what each IPL franchise paid for a player-season,
// as a share of that season's purse, against the live Runs Added it got back (scripts/ipl_value.py ->
// data/white-ball/wb_ipl_value.json).
// Shown only in IPL mode. Nothing is fetched until the IPL is picked and the group is near the screen, so T20I and ODI
// readers never download it. The file holds one row per priced player-season; careers and franchises are summed here,
// so the era, team and Budget Buys filters reach every view. The page's match filters don't apply to it.
(function () {
  const $ = (s) => document.querySelector(s);
  const group = $('#auction-value'), form = $('#av-controls'), table = $('#av-table');
  if (!group) return;
  const DRAWS = ['av_callout', 'av_sc_sub', 'av_scatter', 'av_head', 'av_rows', 'av_foot'];
  const redraw = () => DRAWS.forEach((n) => dash.draw(n));
  const TEAMS = {CSK: 'Chennai Super Kings', DC: 'Delhi Capitals (Daredevils)', DCH: 'Deccan Chargers', GL: 'Gujarat Lions',
    GT: 'Gujarat Titans', KKR: 'Kolkata Knight Riders', KTK: 'Kochi Tuskers Kerala', LSG: 'Lucknow Super Giants',
    MI: 'Mumbai Indians', PBKS: 'Punjab Kings (Kings XI)', PWI: 'Pune Warriors India', RCB: 'Royal Challengers Bengaluru',
    RPS: 'Rising Pune Supergiant', RR: 'Rajasthan Royals', SRH: 'Sunrisers Hyderabad'};
  const ERAS = [['', 'All seasons (2008–2026)'], ['2008-2013', 'Dollar era (2008–13)'], ['2014-2026', 'Rupee era (2014–26)'],
    ['2008-2010', 'Cycle 2008–10'], ['2011-2013', 'Cycle 2011–13'], ['2014-2017', 'Cycle 2014–17'], ['2018-2021', 'Cycle 2018–21'],
    ['2022-2024', 'Cycle 2022–24'], ['2025-2026', 'Cycle 2025–26']];
  for (let y = 2026; y >= 2008; y--) ERAS.push([`${y}-${y}`, String(y)]);
  const VIEWS = {season: 'Single seasons', career: 'Careers (3+ yrs)', team: 'Franchises (Moneyball)'};
  const st = {view: 'season', sort: 'surplus', dir: -1, era: '', team: '', budget: false, q: '', shown: 25};
  const f1 = d3.format('.1f'), int = d3.format(',d');
  const sgn = (v, d = 1) => (v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d));
  const pct = (v) => (v == null ? '—' : f1(v) + '%');
  const fold = (s) => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

  // ---------- show in IPL mode only, fetch only when near ----------
  const isIPL = () => WB.fmt === 'IPL';
  function syncMode() {
    document.querySelectorAll('[data-ipl-only]').forEach((e) => { e.hidden = !isIPL(); });
    if (isIPL()) redraw();
  }
  document.querySelectorAll('[data-fmt]').forEach((b) => b.addEventListener('click', syncMode));
  let near = !('IntersectionObserver' in window);
  if (!near) {
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      near = true; io.disconnect(); redraw();
    }, {rootMargin: '600px 0px'});
    io.observe(group);
  }
  const got = () => (near && isIPL() ? dash.data('ipl_value') : {status: 'waiting', data: null});
  const file = () => { const g = got(); return g.status === 'ok' ? g.data : null; };
  const meta = () => file()?.meta || null;
  const waitText = () => (got().status === 'error' ? "Couldn't load the auction data." : 'Loading every IPL contract since 2008…');

  // ---------- rows: one object per priced player-season, decoded once ----------
  let decoded = null;
  function seasons() {
    const f = file();
    if (!f) return null;
    if (decoded) return decoded;
    const ix = Object.fromEntries(f.cols.map((c, i) => [c, i]));
    decoded = f.seasons.map((r) => ({name: f.players[r[ix.p]], season: r[ix.season], fr: r[ix.fr], paid_by: r[ix.paid_by] || null,
      carried: r[ix.src] === 1, price: r[ix.price], pct: r[ix.pct], ra: r[ix.ra], bat: r[ix.bat], bowl: r[ix.bowl],
      balls: r[ix.balls], exp: r[ix.exp], surplus: r[ix.surplus]}));
    return decoded;
  }
  const yearsOf = () => (st.era ? st.era.split('-').map(Number) : [0, 9999]);
  const cut = () => meta()?.budget_cut_pct ?? 4;
  // the filters every view shares: era, team, Budget Buys (a season bought at or under 4% of the purse)
  function inScope() {
    const all = seasons();
    if (!all) return null;
    const [y0, y1] = yearsOf(), c = cut();
    return all.filter((r) => r.season >= y0 && r.season <= y1 && (!st.team || r.fr === st.team) && (!st.budget || r.pct <= c));
  }
  function careers(rows) {
    const acc = new Map();
    for (const r of rows) {
      let a = acc.get(r.name);
      if (!a) acc.set(r.name, a = {name: r.name, n: 0, first: 9999, last: 0, pct: 0, ra: 0, bat: 0, bowl: 0, exp: 0, surplus: 0, teams: new Set()});
      a.n += 1; a.pct += r.pct; a.ra += r.ra; a.bat += r.bat; a.bowl += r.bowl; a.exp += r.exp; a.surplus += r.surplus;
      a.first = Math.min(a.first, r.season); a.last = Math.max(a.last, r.season); a.teams.add(r.fr);
    }
    return [...acc.values()].filter((a) => a.n >= 3).map((a) => Object.assign(a, {teams: [...a.teams], per: a.surplus / a.n}));
  }
  function franchises(rows) {
    const acc = new Map();
    for (const r of rows) {
      let a = acc.get(r.fr);
      if (!a) acc.set(r.fr, a = {name: r.fr, years: new Set(), n: 0, pct: 0, ra: 0, exp: 0, surplus: 0});
      a.years.add(r.season); a.n += 1; a.pct += r.pct; a.ra += r.ra; a.exp += r.exp; a.surplus += r.surplus;
    }
    return [...acc.values()].map((a) => Object.assign(a, {seasons: a.years.size, per: a.surplus / a.years.size,
      purses: a.pct / 100, ra_purse: a.pct ? a.ra / (a.pct / 100) : null}));
  }

  // ---------- leaderboard columns per view: [label, field, sortable, title] ----------
  const COLS = {
    season: [['#'], ['Player', 'name', 1], ['Season', 'season', 1], ['Team', 'fr', 1], ['Price', null, 0, 'The contract: US dollars to 2013, rupees (crore) from 2014'],
      ['% of purse', 'pct', 1, 'The contract as a share of that season\'s official team purse'], ['Live RA', 'ra', 1, 'Batting plus bowling live Runs Added in the season: runs and wickets in a chase already decided count 0.2×'],
      ['Price Par', 'exp', 1, 'The live Runs Added a contract of this size is expected to buy: replacement level plus the league\'s market rate × % of purse'],
      ['Surplus Value', 'surplus', 1, 'Live RA minus Price Par']],
    career: [['#'], ['Player', 'name', 1], ['Span', 'first', 1], ['Seasons', 'n', 1, 'Priced seasons inside the filters'], ['Teams', null, 0],
      ['Purses used', 'pct', 1, 'Each season\'s share of the purse, added up in whole purses: 3.2 = about three full team budgets over the career. Hover a row for the average per season.'], ['Live RA', 'ra', 1], ['Price Par', 'exp', 1],
      ['Surplus Value', 'surplus', 1], ['Per season', 'per', 1, 'Surplus Value per priced season']],
    team: [['#'], ['Franchise', 'name', 1], ['Seasons', 'seasons', 1], ['Player-seasons', 'n', 1, 'Priced player-seasons inside the filters'],
      ['Purses spent', 'pct', 1, 'Sum of its players\' % of purse, in whole purses (1.0 = one season\'s full purse)'], ['Live RA', 'ra', 1],
      ['Live RA per purse', 'ra_purse', 1, 'Live Runs Added bought for each full purse spent'], ['Surplus Value', 'surplus', 1], ['Per season', 'per', 1, 'Surplus Value per season']]
  };
  const SORTS = {surplus: 'Surplus Value', ra: 'Live RA', pct: 'Purse %'};
  const lowFirst = (key) => ['name', 'fr', 'first'].includes(key);

  function board() {
    const rows = inScope();
    if (!rows) return null;
    let out = st.view === 'season' ? rows : st.view === 'career' ? careers(rows) : franchises(rows);
    const q = fold(st.q);
    if (q) out = out.filter((r) => fold(r.name).includes(q) || (st.view === 'team' && fold(TEAMS[r.name] || '').includes(q)));
    const k = st.sort, dir = st.dir;
    const cmp = (x, y) => (typeof x === 'string' ? x.localeCompare(y) : x - y);
    return out.slice().sort((x, y) => (x[k] == null) - (y[k] == null) || (x[k] == null ? 0 : dir * cmp(x[k], y[k])) || y.surplus - x.surplus);
  }

  // ---------- controls ----------
  function fillControls() {
    const {era, team, sort} = form.elements;
    if (!era.options.length) era.replaceChildren(...ERAS.map(([v, l]) => new Option(l, v)));
    if (team.options.length < 2) {
      team.replaceChildren(new Option('All franchises', ''), ...Object.entries(TEAMS).sort((a, b) => a[1].localeCompare(b[1])).map(([c, l]) => new Option(l, c)));
    }
    const opts = Object.entries(SORTS).map(([k, l]) => new Option(l, k));
    if (!(st.sort in SORTS)) opts.push(new Option('Column: ' + (COLS[st.view].find((c) => c[1] === st.sort) || [st.sort])[0], st.sort));
    sort.replaceChildren(...opts);
    sort.value = st.sort; era.value = st.era; team.value = st.team;
  }
  form.addEventListener('submit', (e) => e.preventDefault());
  form.addEventListener('input', (e) => {
    const n = e.target.name;
    if (n === 'q') st.q = e.target.value.trim();
    else if (n === 'sort') { st.sort = e.target.value; st.dir = lowFirst(st.sort) ? 1 : -1; }
    else if (n === 'era' || n === 'team') st[n] = e.target.value;
    else return;
    st.shown = 25;
    redraw();
  });
  const chip = $('#av-budget');
  chip.addEventListener('click', () => {
    st.budget = !st.budget; st.shown = 25;
    chip.setAttribute('aria-pressed', String(st.budget));
    redraw();
  });
  document.querySelectorAll('[data-av-view]').forEach((b) => b.addEventListener('click', () => {
    st.view = b.dataset.avView; st.shown = 25;
    if (!COLS[st.view].some((c) => c[1] === st.sort && c[2])) { st.sort = 'surplus'; st.dir = -1; }
    document.querySelectorAll('[data-av-view]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    ['av_head', 'av_rows', 'av_foot'].forEach((n) => dash.draw(n));
  }));
  $('#av-more').addEventListener('click', () => { st.shown += 25; dash.draw('av_rows'); dash.draw('av_foot'); });

  // ---------- header sorting and player rows: one listener each on the table ----------
  function sortBy(key) {
    if (st.sort === key) st.dir = -st.dir; else { st.sort = key; st.dir = lowFirst(key) ? 1 : -1; }
    st.shown = 25; ['av_head', 'av_rows', 'av_foot'].forEach((n) => dash.draw(n));
  }
  // Player Lab as a batter or a bowler, whichever side of his game carried more of his live Runs Added
  function openPlayer(name, bat, bowl) {
    if (window.getSelection && window.getSelection().toString().trim()) return;
    const has = (role) => WB.rows(role, true).some((r) => r.player === name);
    const want = Math.abs(bowl) > Math.abs(bat) ? 'bowl' : 'bat', other = want === 'bat' ? 'bowl' : 'bat';
    const role = has(want) ? want : has(other) ? other : null;
    if (role) WB.selectPlayer?.(role, name);
  }
  const act = (e) => {
    const th = e.target.closest('thead th[data-field]');
    if (th) { sortBy(th.dataset.field); return true; }
    const tr = e.target.closest('tbody tr[data-name]');
    if (tr) { openPlayer(tr.dataset.name, +tr.dataset.bat, +tr.dataset.bowl); return true; }
    return false;
  };
  table.addEventListener('click', act);
  table.addEventListener('keydown', (e) => {
    if ((e.key === 'Enter' || e.key === ' ') && (e.target.matches('th[data-field]') || e.target.matches('tr[data-name]')) && act(e)) e.preventDefault();
  });

  dash.draw('av_head', (el) => {
    fillControls();
    const tr = document.createElement('tr');
    COLS[st.view].forEach(([label, field, sortable, title], i) => {
      const th = document.createElement('th');
      th.textContent = label; th.setAttribute('scope', 'col');
      if (i >= (st.view === 'team' ? 2 : 4)) th.className = 'tc-num';
      if (title) th.title = title;
      if (sortable) {
        th.dataset.field = field; th.tabIndex = 0;
        if (field === st.sort) th.setAttribute('aria-sort', st.dir > 0 ? 'ascending' : 'descending');
      }
      tr.append(th);
    });
    el.replaceChildren(tr);
  });

  function cellsFor(r, i) {
    if (st.view === 'season') {
      return [i + 1, r.name, r.season, r.fr + (r.paid_by ? ` (${r.paid_by} deal)` : ''), r.price + (r.carried ? ' ↻' : ''),
        pct(r.pct), sgn(r.ra), sgn(r.exp), sgn(r.surplus)];
    }
    if (st.view === 'career') {
      return [i + 1, r.name, r.first === r.last ? String(r.first) : `${r.first}–${r.last}`, r.n,
        r.teams.slice(0, 3).join(' / ') + (r.teams.length > 3 ? ' +' : ''), (r.pct / 100).toFixed(1), sgn(r.ra, 0), sgn(r.exp, 0), sgn(r.surplus, 0), sgn(r.per)];
    }
    return [i + 1, r.name, r.seasons, int(r.n), (r.pct / 100).toFixed(1), sgn(r.ra, 0), r.ra_purse == null ? '—' : sgn(r.ra_purse, 0), sgn(r.surplus, 0), sgn(r.per)];
  }
  dash.draw('av_rows', (el) => {
    const rows = board(), ncol = COLS[st.view].length;
    if (!rows) {
      const tr = document.createElement('tr'), td = document.createElement('td');
      td.colSpan = ncol; td.className = 'at-wait'; td.textContent = waitText();
      tr.append(td); el.replaceChildren(tr);
      return;
    }
    if (!rows.length) {
      const tr = document.createElement('tr'), td = document.createElement('td');
      td.colSpan = ncol; td.className = 'at-wait'; td.textContent = 'No priced seasons inside these filters.';
      tr.append(td); el.replaceChildren(tr);
      return;
    }
    const sIdx = COLS[st.view].findIndex((c) => c[1] === 'surplus'), firstNum = st.view === 'team' ? 2 : 4;
    el.replaceChildren(...rows.slice(0, st.shown).map((r, i) => {
      const tr = document.createElement('tr');
      if (st.view !== 'team') {
        Object.assign(tr.dataset, {name: r.name, bat: r.bat, bowl: r.bowl});
        tr.tabIndex = 0; tr.className = 'at-link'; tr.title = `Open ${r.name} in Player Lab`;
      } else tr.title = TEAMS[r.name] || r.name;
      cellsFor(r, i).forEach((c, j) => {
        const td = document.createElement('td');
        td.textContent = c;
        if (j >= firstNum) td.className = 'tc-num';
        if (j === 1) td.classList.add('at-name');
        if (j === sIdx) td.classList.add(r.surplus >= 0 ? 'wb-pos' : 'wb-neg');
        if (st.view === 'career' && j === 5) td.title = `${pct(r.pct / r.n)} of the purse a season, on average, over ${r.n} seasons`;
        if (st.view === 'season' && j === 4 && r.carried) td.title = `Contract signed in an earlier season of the same auction cycle${r.paid_by ? ', with ' + r.paid_by : ''}`;
        tr.append(td);
      });
      return tr;
    }));
  });

  function scopeText() {
    return [st.era && ERAS.find((e) => e[0] === st.era)[1], st.team && TEAMS[st.team], st.budget && `Budget Buys (≤ ${cut()}% of purse)`]
      .filter(Boolean).join(' · ');
  }
  dash.draw('av_foot', (el) => {
    const rows = board();
    $('#av-more').hidden = !rows || rows.length <= st.shown;
    if (!rows) { el.textContent = ''; return; }
    const what = {season: 'player-seasons', career: 'players with 3+ priced seasons', team: 'franchises'}[st.view];
    const s = scopeText();
    el.textContent = `${int(rows.length)} ${what}${s ? ' (' + s + ')' : ''}; showing ${int(Math.min(st.shown, rows.length))}.` +
      (st.view === 'season' ? ' ↻ = price carried from an earlier season of the same auction cycle.' : '') +
      (st.view !== 'season' && st.budget ? ' Only the seasons bought at or under the cut are counted.' : '');
  });

  // ---------- the one-line insight and the scatter ----------
  dash.draw('av_callout', (el) => {
    const m = meta();
    const r2 = m ? m.r2 : 0.018;
    el.replaceChildren();
    const b = document.createElement('b'); b.textContent = `Purse % explains just ~${Math.max(1, Math.round(r2 * 100))}% of season impact.`;
    el.append(b, ` A straight-line fit of live Runs Added on price has R² ${r2.toFixed(3)}${m ? ` over ${int(m.n_priced)} priced player-seasons` : ''}: ` +
      'paying more buys a little more on average, but a single season is mostly about the player, not the price.');
  });
  dash.draw('av_sc_sub', (el) => {
    const m = meta(), s = scopeText();
    el.textContent = 'Each dot is one player-season. Above the Price Par line is a steal, below it a bust' +
      (m ? ` (the line: ${sgn(m.r0)} live Runs Added at the minimum price, then +${(m.market_rate / 100).toFixed(2)} per 1% of purse)` : '') +
      `. ${s ? 'Showing ' + s + '. ' : ''}Follows the era, team and Budget Buys filters below.`;
  });
  dash.draw('av_scatter', (el) => {
    const rows = inScope(), m = meta();
    if (!rows) { el.classList.remove('dash-skeleton'); el.textContent = waitText(); return; }
    el.classList.remove('dash-skeleton');
    el.replaceChildren();
    if (!rows.length) { el.textContent = 'No priced seasons inside these filters.'; return; }
    const W = el.clientWidth || 640, H = Math.max(340, Math.min(500, W * 0.62));
    const svg = d3.select(el).append('svg').attr('width', W).attr('height', H).attr('role', 'img')
      .attr('aria-label', 'Scatter of IPL player-seasons: share of the purse paid against live Runs Added, with the Price Par line');
    const mg = {t: 18, r: 18, b: 40, l: WB.marginFor(svg, ['−150']) + 30};
    const xmax = Math.max(d3.max(rows, (r) => r.pct) * 1.05, st.budget ? cut() : 5);
    const ye = d3.extent(rows, (r) => r.ra), ypad = (ye[1] - ye[0]) * 0.06 || 10;
    const x = d3.scaleLinear().domain([0, xmax]).range([mg.l, W - mg.r]);
    const y = d3.scaleLinear().domain([Math.min(ye[0], m.r0) - ypad, ye[1] + ypad]).range([H - mg.b, mg.t]);
    svg.append('g').attr('class', 'tc-grid').attr('transform', `translate(${mg.l},0)`).call(d3.axisLeft(y).ticks(6).tickSize(-(W - mg.l - mg.r)).tickFormat(''));
    svg.append('g').attr('transform', `translate(0,${H - mg.b})`).call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(W / 90))).tickFormat((v) => v + '%'));
    svg.append('g').attr('transform', `translate(${mg.l},0)`).call(d3.axisLeft(y).ticks(6).tickFormat(d3.format('+,d')));
    svg.append('text').attr('class', 'tc-axlab').attr('x', (mg.l + W - mg.r) / 2).attr('y', H - 6).attr('text-anchor', 'middle').text('% of the team purse paid (dearer →)');
    svg.append('text').attr('class', 'tc-axlab').attr('transform', `translate(12,${(mg.t + H - mg.b) / 2}) rotate(-90)`).attr('text-anchor', 'middle').text('Live Runs Added in the season');
    svg.append('line').attr('x1', mg.l).attr('x2', W - mg.r).attr('y1', y(0)).attr('y2', y(0)).style('stroke', 'var(--cds-chart-reference)');
    // the Price Par line: expected = R0 + market_rate × share of purse
    const fair = (p) => m.r0 + m.market_rate * p / 100;
    svg.append('line').attr('class', 'av-fair').attr('x1', x(0)).attr('y1', y(fair(0))).attr('x2', x(xmax)).attr('y2', y(fair(xmax)));
    const lx = x(xmax) - 4, ly = y(fair(xmax)) - 6;
    svg.append('text').attr('class', 'tc-lab av-fair-lab').attr('x', lx).attr('y', ly).attr('text-anchor', 'end').text('Price Par');
    const pos = 'var(--color-ok)', neg = 'var(--color-bad)';
    const rr = d3.scaleSqrt().domain([0, d3.max(rows, (r) => r.balls) || 1]).range([1.5, W < 500 ? 5 : 7]);
    const dots = svg.append('g').selectAll('circle').data(rows).join('circle')
      .attr('cx', (r) => x(r.pct)).attr('cy', (r) => y(r.ra)).attr('r', (r) => rr(r.balls))
      .style('fill', (r) => (r.surplus >= 0 ? pos : neg)).attr('fill-opacity', 0.35)
      .style('stroke', (r) => (r.surplus >= 0 ? pos : neg)).attr('stroke-opacity', 0.6).attr('stroke-width', 0.75);
    // callouts: the biggest steals and busts inside the filters
    const k = W < 500 ? 3 : 6, bySurplus = rows.slice().sort((a, b) => b.surplus - a.surplus);
    const labelled = bySurplus.slice(0, k).concat(bySurplus.slice(-k).reverse());
    const placed = svg.selectAll('text.tc-axlab, text.av-fair-lab').nodes().map((n) => n.getBBox());
    const hit = (a, b) => a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
    const lg = svg.append('g');
    labelled.forEach((r) => {
      const cx = x(r.pct), cy = y(r.ra), rad = rr(r.balls);
      const tx = lg.append('text').attr('class', 'tc-lab').text(`${WB.surname(r.name)} ’${String(r.season).slice(2)}`);
      let ok = false;
      for (const [px, py, anchor] of [[cx + rad + 4, cy + 4, 'start'], [cx - rad - 4, cy + 4, 'end'], [cx + rad + 4, cy - rad - 3, 'start'],
        [cx - rad - 4, cy - rad - 3, 'end'], [cx + rad + 4, cy + rad + 12, 'start'], [cx - rad - 4, cy + rad + 12, 'end'], [cx, cy - rad - 5, 'middle'], [cx, cy + rad + 15, 'middle']]) {
        tx.attr('x', px).attr('y', py).attr('text-anchor', anchor);
        const bb = tx.node().getBBox();
        if (bb.x >= mg.l && bb.x + bb.width <= W - mg.r && bb.y >= mg.t && bb.y + bb.height <= H - mg.b && !placed.some((p) => hit(p, bb))) { placed.push(bb); ok = true; break; }
      }
      if (!ok) tx.remove();
    });
    const t = WB.tip(el);
    const del = d3.Delaunay.from(rows, (r) => x(r.pct), (r) => y(r.ra));
    const tipLines = (r) => [`${r.name} · ${r.fr} ${r.season}`, `${r.price}${r.carried ? ' (carried in the cycle)' : ''} · ${pct(r.pct)} of the purse`,
      `Live RA ${sgn(r.ra)} (bat ${sgn(r.bat)}, bowl ${sgn(r.bowl)})`, `Price Par ${sgn(r.exp)} · Surplus Value ${sgn(r.surplus)}`];
    svg.append('rect').attr('x', mg.l).attr('y', mg.t).attr('width', W - mg.l - mg.r).attr('height', H - mg.t - mg.b).attr('fill', 'transparent')
      .on('pointermove', (ev) => {
        const [px, py] = d3.pointer(ev);
        const r = rows[del.find(px, py)];
        dots.attr('fill-opacity', (d) => (d === r ? 0.95 : 0.35));
        WB.showTip(el, t, tipLines(r), x(r.pct), y(r.ra));
      })
      .on('click', (ev) => { const [px, py] = d3.pointer(ev); const r = rows[del.find(px, py)]; openPlayer(r.name, r.bat, r.bowl); })
      .on('pointerleave', () => { t.hidden = true; dots.attr('fill-opacity', 0.35); });
  });

  // ---------- the "?" explainer ----------
  function helpText() {
    const m = meta();
    const r0 = m ? m.r0 : -5.4, rate = m ? m.market_rate / 100 : 1.34, r2 = m ? m.r2 : 0.017;
    const at = (p) => sgn(r0 + rate * p);
    const cov = m?.coverage || {}, span = (a, b) => {
      const v = Object.entries(cov).filter(([y]) => +y >= a && +y <= b).map(([, c]) => c[0]);
      return v.length ? `${Math.round(Math.min(...v))}–${Math.round(Math.max(...v))}%` : '';
    };
    return [
      'What a franchise paid for a player, against what it got back. Every IPL season since 2008 with a known contract.',
      '% of purse: each contract divided by that season\'s official team purse (US$5 million in 2008, ₹125 crore in 2026), so a 2008 deal and a 2026 deal sit on one scale. A contract keeps its price until the next mega auction, and a trade in between carries it to the new team.',
      'Live RA: batting plus bowling Runs Added in the season, with garbage time discounted: runs scored or saved once a chase is already decided count 0.2×, as in Balanced impact. A 75* in a chase lost by 65 runs earns little.',
      `Price Par: the live Runs Added a contract of that size is expected to buy. A cheapest-tier player gives about ${sgn(r0)} a season (replacement level), and the whole league's spending buys the league's runs above that, at ${rate.toFixed(2)} for each 1% of purse. So a cheap 2.5% squad pick has a negative par (${at(2.5)}), a 4% player ${at(4)}, and an expensive 15% star a high positive par (${at(15)}).`,
      'Surplus Value = Live RA minus Price Par. Added up over the league it comes to zero: every steal is paid for by a bust somewhere.',
      `Why not a fitted line? Price explains just ~${Math.max(1, Math.round(r2 * 100))}% of a season's live Runs Added (R² ${r2.toFixed(3)}), so a line fitted through that noise is a weak yardstick. The budget line asks instead what the money should buy, and makes steals and busts balance.`,
      `2008–13: contracts and purses in US dollars. Uncapped Indian players then signed off-auction for fees that were never published, so only ${span(2008, 2013) || 'about half'} of 2008–13 player-seasons have a price, against ${span(2014, 2026) || 'over 90%'} from 2014. Unpriced seasons are left out, never guessed. Replacement signings the auction lists miss come from a hand-checked list of ${m ? m.overrides : 27} reported fees.`
    ];
  }
  WB.explain.set('av', helpText);

  syncMode();
})();
