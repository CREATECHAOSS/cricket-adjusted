// The T20 Leagues page. t20_global.json (ladder and ratings) loads with the page; a league's lg_<CODE>.json is fetched
// only when its pill is clicked. All three are written by scripts/t20_global_ridge.py --export.
(function () {
  const $ = (s) => document.querySelector(s);
  const make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const minus = (s) => s.replace('-', '−');
  const signed = (v, d = 1) => (v == null ? '–' : Math.abs(v) < 0.5 / 10 ** d ? (0).toFixed(d) : minus(d3.format(`+,.${d}f`)(v)));
  const int = d3.format(',d'), fixed = (d) => (v) => (v == null ? '–' : v.toFixed(d));
  const FULL = {BBL: 'Big Bash League', PSL: 'Pakistan Super League', CPL: 'Caribbean Premier League', SA20: 'SA20', ILT20: 'International League T20',
    MLC: 'Major League Cricket', Blast: 'T20 Blast', BPL: 'Bangladesh Premier League', LPL: 'Lanka Premier League', SMAT: 'Syed Mushtaq Ali Trophy', IPL: 'Indian Premier League'};
  const years = (a, b) => (a === b ? String(a) : `${a}–${String(b).slice(2)}`);
  const day = (iso) => new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'});

  // ---------- a sortable table ----------
  // cols: {k, label, get, show(row) -> text or node, num, asc (first click sorts low to high)}. Missing values always sort last.
  function Table(sel, onSort) {
    const table = $(sel), head = table.createTHead(), body = table.createTBody();
    let cols = [], rows = [], sort = null, dir = -1, ranks = null;
    const col = () => cols.find((c) => c.k === sort);
    const value = (c, r) => (c.get ? c.get(r) : r[c.k]);
    function order(list) {
      const c = col();
      return list.slice().sort((a, b) => {
        const x = value(c, a), y = value(c, b);
        if (x == null || y == null) return (x == null) - (y == null);
        return dir * (typeof x === 'string' ? x.localeCompare(y) : x - y);
      });
    }
    function mark() {
      head.querySelectorAll('th[data-field]').forEach((th) => {
        if (th.dataset.field === sort) th.setAttribute('aria-sort', dir < 0 ? 'descending' : 'ascending'); else th.removeAttribute('aria-sort');
      });
    }
    function paint() {
      body.replaceChildren(...rows.map((r, i) => {
        const tr = make('tr');
        tr.append(make('td', 'tc-num', String(ranks ? ranks.get(r) : i + 1)));
        cols.forEach((c) => {
          const td = make('td', (c.num ? 'tc-num' : '') + (c.k === sort ? ' tc-hi' : ''));
          const out = c.show ? c.show(r) : value(c, r);
          td.append(out == null ? '–' : out);
          tr.append(td);
        });
        return tr;
      }));
    }
    function press(th) {
      const c = cols.find((x) => x.k === th.dataset.field);
      if (sort === c.k) dir = -dir; else { sort = c.k; dir = c.asc ? 1 : -1; }
      mark(); onSort();
    }
    head.addEventListener('click', (e) => { const th = e.target.closest('th[data-field]'); if (th) press(th); });
    head.addEventListener('keydown', (e) => {
      if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('th[data-field]')) { e.preventDefault(); press(e.target); }
    });
    return {
      get sort() { return sort; },
      get label() { return col().label; },
      columns(list, first) {
        cols = list; sort = first; dir = col().asc ? 1 : -1;
        const tr = make('tr');
        tr.append(make('th', 'tc-num', '#'), ...cols.map((c) => {
          const th = make('th', c.num ? 'tc-num' : '', c.label); th.dataset.field = c.k; th.tabIndex = 0; th.scope = 'col'; return th;
        }));
        head.replaceChildren(tr); mark();
      },
      order,
      // rankMap: row -> rank to print (a search keeps each player's rank in the full list)
      draw(list, rankMap) { rows = list; ranks = rankMap || null; paint(); }
    };
  }

  // ---------- one tooltip per chart ----------
  function tipFor(host) {
    const tip = make('div', 'tc-tip'); tip.hidden = true; host.append(tip);
    const show = (lines, cx, cy) => {
      tip.replaceChildren(make('strong', '', lines[0]), ...lines.slice(1).flatMap((l, i) => (i ? [make('br'), make('span', '', l)] : [make('span', '', l)])));
      tip.hidden = false;
      const w = tip.offsetWidth, h = tip.offsetHeight, box = host.getBoundingClientRect();
      tip.style.left = Math.max(0, Math.min(host.clientWidth - w, cx - box.left + 14)) + 'px';
      const y = cy - box.top;
      tip.style.top = (y + 18 + h > host.clientHeight ? Math.max(0, y - h - 12) : y + 18) + 'px';
    };
    return (row, lines) => {
      row.tabIndex = 0;
      row.addEventListener('pointermove', (e) => show(lines, e.clientX, e.clientY));
      row.addEventListener('pointerleave', () => { tip.hidden = true; });
      row.addEventListener('focus', () => { const b = row.getBoundingClientRect(); show(lines, b.left + b.width / 3, b.bottom - 14); });
      row.addEventListener('blur', () => { tip.hidden = true; });
    };
  }
  const at = (e, left, width) => { e.style.left = left + '%'; if (width != null) e.style.width = width + '%'; return e; };
  function ready(el, g) {
    el.classList.toggle('dash-skeleton', g.status === 'loading');
    if (g.status === 'error') el.textContent = "Couldn't load the league data.";
    return g.status === 'ok';
  }
  const pressed = (group, role) => group.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.role === role)));
  const debounce = (fn) => { let t; return () => { clearTimeout(t); t = setTimeout(fn, 120); }; };
  const fold = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

  // ---------- 01 ladder ----------
  const withMoe = (k) => (r) => {
    const f = document.createDocumentFragment();
    f.append(signed(r[k]));
    if (r.code !== 'IPL') f.append(' ', make('small', '', '±' + r[k + '_moe'].toFixed(1)));
    return f;
  };
  const ladder = Table('#ladder-table', () => drawLadderTable());
  ladder.columns([
    {k: 'code', label: 'League', asc: true}, {k: 'matches', label: 'Matches', num: true, show: (r) => int(r.matches)},
    {k: 'first', label: 'Years', asc: true, show: (r) => years(r.first, r.last)},
    {k: 'strength', label: 'Strength', num: true, show: withMoe('strength')}, {k: 'bat', label: 'Batters', num: true, show: withMoe('bat')},
    {k: 'bowl', label: 'Bowlers', num: true, show: withMoe('bowl')}, {k: 'conditions', label: 'Conditions', num: true, show: withMoe('conditions')},
    {k: 'rpo', label: 'Runs / over', num: true, show: (r) => r.rpo.toFixed(2)}], 'strength');
  function drawLadderTable() { const g = dash.data('global'); if (g.status === 'ok') ladder.draw(ladder.order(g.data.ladder)); }

  dash.draw('lg_ladder', (el) => {
    const g = dash.data('global');
    if (!ready(el, g)) return;
    const rows = g.data.ladder.slice().sort((a, b) => b.strength - a.strength);
    drawLadderTable();
    el.replaceChildren();
    const ends = (keys) => d3.extent(rows.flatMap((r) => keys.flatMap((k) => [r[k] - r[k + '_moe'], r[k] + r[k + '_moe']])).concat(0));
    const scale = (keys, n) => {
      const x = d3.scaleLinear().domain(ends(keys)).nice(n), [a, b] = x.domain();
      return {pct: (v) => 100 * (v - a) / (b - a), ticks: x.ticks(n)};
    };
    const talent = scale(['bat', 'bowl'], 6), cond = scale(['conditions'], 4);
    const axis = (s) => { const a = make('div', 'ld-axis'); a.setAttribute('aria-hidden', 'true'); s.ticks.forEach((t) => a.append(at(make('span', '', t > 0 ? '+' + t : minus(String(t))), s.pct(t)))); return a; };
    const track = (s) => {
      const t = make('div', 'ld-track');
      s.ticks.forEach((v) => t.append(at(make('i', 'ld-grid'), s.pct(v))));
      t.append(at(make('i', 'ld-zero'), s.pct(0)));
      return t;
    };
    const head = make('div', 'ld-head'), side = (text, s) => { const d = make('div'); d.append(make('span', 'ld-side', text), axis(s)); return d; };
    head.append(make('span', '', 'League'), side('Players: weaker ← → stronger', talent), make('span', 'ld-num', 'Strength'), side('Conditions: tougher ← → flatter', cond), make('span'));
    el.append(head);
    const hover = tipFor(el);
    rows.forEach((r) => {
      const row = make('div', 'ld-row'), t = track(talent), c = track(cond);
      [['bat', '32%'], ['bowl', '68%']].forEach(([k, y]) => {
        const lo = talent.pct(r[k] - r[k + '_moe']), hi = talent.pct(r[k] + r[k + '_moe']);
        const moe = at(make('i', 'ld-moe ld-' + k), lo, hi - lo), dot = at(make('i', 'ld-dot ld-' + k), talent.pct(r[k]));
        moe.style.top = dot.style.top = y;
        t.append(moe, dot);
      });
      const a = cond.pct(Math.min(0, r.conditions)), b = cond.pct(Math.max(0, r.conditions));
      c.append(at(make('i', 'ld-bar ' + (r.conditions >= 0 ? 'is-pos' : 'is-neg')), a, b - a));
      if (r.conditions_moe) c.append(at(make('i', 'ld-cap'), cond.pct(r.conditions - r.conditions_moe), cond.pct(r.conditions + r.conditions_moe) - cond.pct(r.conditions - r.conditions_moe)));
      row.append(make('b', '', r.code), t, make('span', 'ld-num', signed(r.strength)), c, make('span', 'ld-num', signed(r.conditions)));
      const pm = (k) => signed(r[k]) + (r.code === 'IPL' ? '' : ' ±' + r[k + '_moe'].toFixed(1));
      const lines = [`${FULL[r.code]} · ${years(r.first, r.last)}`, `Strength ${pm('strength')}`, `Batters ${pm('bat')} · Bowlers ${pm('bowl')}`,
        `Conditions ${pm('conditions')} · ${r.rpo.toFixed(2)} runs an over`, `${int(r.matches)} matches`];
      row.setAttribute('role', 'img'); row.setAttribute('aria-label', lines.join('. '));
      hover(row, lines);
      el.append(row);
    });
  });

  // ---------- 02 global True Talent ----------
  const gt = {role: 'bat', gems: false, before: '500'};
  const form = $('#gt-controls'), min = form.elements.min, pick = form.elements.league;
  const top3 = (r, names) => r.lg.slice(0, 3).map(([g]) => names[g]).join(', ') + (r.lg.length > 3 ? ` +${r.lg.length - 3}` : '');
  const talent = Table('#gt-table', () => dash.draw('lg_talent'));
  let leagueNames = [];
  talent.columns([
    {k: 'name', label: 'Player', asc: true},
    {k: 'floor', label: 'Proven Floor', num: true, show: (r) => signed(r.floor)}, {k: 'true', label: 'True Talent', num: true, show: (r) => signed(r.true)},
    {k: 'range', label: '90% range', num: true, get: (r) => r.hi - r.lo, asc: true, show: (r) => `${signed(r.lo)} to ${signed(r.hi)}`},
    {k: 'raw', label: 'Raw / 100b', num: true, show: (r) => signed(r.raw)}, {k: 'balls', label: 'Balls', num: true, show: (r) => int(r.balls)},
    {k: 'ipl_balls', label: 'IPL balls', num: true, show: (r) => int(r.ipl_balls)}, {k: 'last', label: 'Last seen', num: true},
    {k: 'lg', label: 'Main leagues', asc: true, get: (r) => top3(r, leagueNames), show: (r) => {
      const s = make('span', '', top3(r, leagueNames)); s.title = r.lg.map(([g, b]) => `${leagueNames[g]} ${int(b)}`).join(', ') + ' balls'; return s; }}], 'floor');

  $('#gt-role').addEventListener('click', (e) => { const b = e.target.closest('button[data-role]'); if (b) { gt.role = b.dataset.role; pressed($('#gt-role'), gt.role); dash.draw('lg_talent'); } });
  $('#gt-gems').addEventListener('click', () => {
    gt.gems = !gt.gems;
    if (gt.gems) { gt.before = min.value; min.value = '300'; } else min.value = gt.before;
    $('#gt-gems').setAttribute('aria-pressed', String(gt.gems));
    dash.draw('lg_talent');
  });
  form.addEventListener('submit', (e) => e.preventDefault());
  form.addEventListener('change', (e) => { if (e.target !== form.elements.q) dash.draw('lg_talent'); });
  form.elements.q.addEventListener('input', debounce(() => dash.draw('lg_talent')));

  dash.draw('lg_talent', (el) => {
    const g = dash.data('global'), bat = gt.role === 'bat';
    $('#gt').dataset.ttRole = gt.role;
    $('#gt-sub').textContent = (bat ? 'Runs a batter adds per 100 balls' : 'Runs a bowler saves per 100 balls')
      + ' compared with the average player in these 11 leagues, once the league, ground, season and opposition are evened out.';
    if (!ready(el, g)) return;
    leagueNames = g.data.leagues;
    if (pick.options.length === 1) pick.append(...leagueNames.map((n, i) => new Option(FULL[n] === n ? n : `${n} · ${FULL[n]}`, String(i))));
    const need = +min.value, lg = pick.value === '' ? -1 : +pick.value, q = fold(form.elements.q.value.trim());
    const pool = g.data.players.filter((r) => r.role === gt.role && r.balls >= need && (!gt.gems || r.ipl_balls < 300) && (lg < 0 || r.lg.some(([i]) => i === lg)));
    const order = talent.order(pool), rank = new Map(order.map((r, i) => [r, i + 1]));
    const list = q ? order.filter((r) => fold(r.name).includes(q)) : order, shown = list.slice(0, 20);
    talent.draw(list, rank);
    const who = bat ? 'batters' : 'bowlers';
    $('#gt-status').textContent = `${int(list.length)} ${who} with ${int(need)}+ balls` + (gt.gems ? ' and under 300 in the IPL' : '')
      + (lg >= 0 ? `, who have played in the ${FULL[leagueNames[lg]].replace(/^The /, '')}` : '') + (q ? ', matching the search' : '') + '.'
      + (list.length > 20 ? ` The chart shows the first 20, in the table’s order (${talent.label}).` : '')
      + (lg >= 0 ? ' Ratings still cover every league they played in.' : '');
    el.replaceChildren();
    if (!shown.length) { el.append(make('p', 'lg-empty', 'No players match. Try a lower minimum or clear the search.')); return; }
    const x = d3.scaleLinear().domain(d3.extent(shown.flatMap((r) => [r.lo, r.hi, r.raw]).concat(0))).nice(6), [a, b] = x.domain();
    const pct = (v) => 100 * (v - a) / (b - a), ticks = x.ticks(el.clientWidth < 640 ? 4 : 6);
    const head = make('div', 'tt-head'), axis = make('span', 'tt-axis');
    axis.setAttribute('aria-hidden', 'true');
    ticks.forEach((t) => axis.append(at(make('span', 'tt-tick', t > 0 ? '+' + t : minus(String(t))), pct(t))));
    head.append(make('span', 'tt-rank', '#'), make('span', 'tt-name', 'Player'), axis, make('span', 'tt-val', 'True'), make('span', 'tt-val2', 'Floor'));
    el.append(head);
    const hover = tipFor(el);
    shown.forEach((r) => {
      const row = make('div', 'tt-row'), t = make('span', 'tt-track');
      ticks.forEach((v) => t.append(at(make('span', 'tt-grid'), pct(v))));
      const lo = Math.min(r.raw, r.true), hi = Math.max(r.raw, r.true);
      t.append(at(make('span', 'tt-ref'), pct(0)), at(make('span', 'tt-ci'), pct(r.lo), pct(r.hi) - pct(r.lo)), at(make('span', 'tt-link'), pct(lo), pct(hi) - pct(lo)),
        at(make('span', 'tt-raw'), pct(r.raw)), at(make('span', 'tt-cons'), pct(r.floor)), at(make('span', 'tt-dot'), pct(r.true)));
      row.append(make('span', 'tt-rank', String(rank.get(r))), make('span', 'tt-name', r.name), t, make('span', 'tt-val', signed(r.true)), make('span', 'tt-val2', signed(r.floor)));
      const lines = [`${r.name}  ·  #${rank.get(r)}`, `Raw ${signed(r.raw)} → True ${signed(r.true)} per 100 balls`, `90% range ${signed(r.lo)} to ${signed(r.hi)}`,
        `${int(r.balls)} balls, ${int(r.ipl_balls)} in the IPL`, top3(r, leagueNames)];
      row.setAttribute('role', 'img'); row.setAttribute('aria-label', lines.join('. '));
      hover(row, lines);
      el.append(row);
    });
  });

  // ---------- 03 league explorer ----------
  const CODES = ['BBL', 'PSL', 'CPL', 'SA20', 'ILT20', 'MLC', 'Blast', 'BPL', 'LPL', 'SMAT'];
  const lx = {code: null, role: 'bat', painted: ''};
  const pills = $('#lg-pills');
  CODES.forEach((c) => {
    const b = make('button', 'tc-btn', c); b.type = 'button'; b.dataset.league = c; b.title = FULL[c]; b.setAttribute('aria-pressed', 'false');
    pills.append(b);
  });
  const ipl = make('span', 'tc-note', 'Looking for the IPL? '), go = make('a', '', 'See White-Ball →');
  go.href = '../white-ball/'; ipl.append(go); pills.append(ipl);
  pills.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-league]');
    if (!b) return;
    lx.code = b.dataset.league;
    pills.querySelectorAll('button').forEach((p) => p.setAttribute('aria-pressed', String(p === b)));
    lform.elements.q.value = '';
    dash.draw('lg_league');   // asks for the file, which redraws when it lands
  });
  const lform = $('#lg-controls');
  const board = Table('#lg-table', () => dash.draw('lg_league'));
  const teams = (r) => { const s = make('span', '', r.teams[0]); if (r.teams.length > 1) { s.append(' ', make('small', '', `+${r.teams.length - 1}`)); s.title = r.teams.join(', '); } return s; };
  const boardCols = (bat) => {
    const n = (k, label, show, asc) => ({k, label, num: true, show: (r) => show(r[k]), asc});
    return [{k: 'name', label: 'Player', asc: true}, {k: 'teams', label: 'Teams', asc: true, get: (r) => r.teams[0], show: teams},
      {k: 'first', label: 'Years', asc: true, show: (r) => years(r.first, r.last)}, n('balls', 'Balls', int),
      ...(bat ? [n('runs', 'Runs', int), n('avg', 'Avg', fixed(1)), n('sr', 'SR', fixed(1))] : [n('wkts', 'Wkts', int), n('avg', 'Avg', fixed(1), true), n('econ', 'Econ', fixed(2), true)]),
      n('ra', bat ? 'Runs Added' : 'Runs Saved', signed), n('ra100', 'RAA / 100b', signed), n('pp', 'Powerplay', signed), n('mid', 'Middle', signed), n('death', 'Death', signed)];
  };
  board.columns(boardCols(true), 'ra');
  const best = Table('#lg-top-table', () => dash.draw('lg_league'));
  const batting = (r) => (r.bat ? `${r.bat[0]}${r.bat[2] ? '' : '*'} (${r.bat[1]})` : null);
  const bowling = (r) => (r.bowl ? `${r.bowl[0]}/${r.bowl[1]} (${Math.floor(r.bowl[2] / 6)}${r.bowl[2] % 6 ? '.' + r.bowl[2] % 6 : ''})` : null);
  best.columns([{k: 'name', label: 'Player', asc: true}, {k: 'ra', label: 'Runs Added', num: true, show: (r) => signed(r.ra)},
    {k: 'bat', label: 'Batting', num: true, get: (r) => (r.bat ? r.bat[0] : null), show: batting}, {k: 'bowl', label: 'Bowling', num: true, get: (r) => (r.bowl ? r.bowl[0] - r.bowl[1] / 1000 : null), show: bowling},
    {k: 'team', label: 'For', asc: true}, {k: 'opp', label: 'Against', asc: true}, {k: 'date', label: 'Date', show: (r) => day(r.date)}, {k: 'venue', label: 'Ground', asc: true}], 'ra');
  $('#lg-role').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-role]');
    if (!b || b.dataset.role === lx.role) return;
    lx.role = b.dataset.role; pressed($('#lg-role'), lx.role);
    board.columns(boardCols(lx.role === 'bat'), 'ra');
    dash.draw('lg_league');
  });
  lform.addEventListener('submit', (e) => e.preventDefault());
  lform.addEventListener('change', (e) => { if (e.target === lform.elements.min) dash.draw('lg_league'); });
  lform.elements.q.addEventListener('input', debounce(() => dash.draw('lg_league')));

  const unpacked = new Map();   // code -> {bat: [row objects], bowl: [...]}
  dash.draw('lg_league', () => {
    if (!lx.code) return;
    const g = dash.data('lg_' + lx.code.toUpperCase()), ok = g.status === 'ok', empty = $('#lg-empty');
    $('#lg-board').hidden = $('#lg-top').hidden = !ok;
    empty.hidden = ok;
    empty.textContent = g.status === 'error' ? `Couldn't load the ${FULL[lx.code]} data.` : `Loading the ${FULL[lx.code]}…`;
    if (!ok) return;
    const D = g.data;
    if (!unpacked.has(lx.code)) {
      const open = (role) => D[role].map((r) => Object.fromEntries(D[role + '_cols'].map((c, i) => [c, r[i]])));
      unpacked.set(lx.code, {bat: open('bat'), bowl: open('bowl')});
    }
    const bat = lx.role === 'bat', need = +lform.elements.min.value, q = fold(lform.elements.q.value.trim());
    $('#lg-title').querySelector('span').textContent = `${FULL[lx.code]}: ${bat ? 'batters by Runs Added' : 'bowlers by Runs Saved'}`;
    $('#lg-top-title').querySelector('span').textContent = `Top 25 single matches: ${FULL[lx.code]}`;
    $('#lg-sub').textContent = `${int(D.meta.matches)} matches, ${day(D.meta.first)} to ${day(D.meta.last)}. 0 is the average ${lx.code} player in each phase.`
      + (lx.code === 'SMAT' ? ' Cricsheet has no SMAT matches dated 2017, 2020 or 2025, and only 8 in 2024.' : '');
    const order = board.order(unpacked.get(lx.code)[lx.role].filter((r) => r.balls >= need)), rank = new Map(order.map((r, i) => [r, i + 1]));
    const list = q ? order.filter((r) => fold(r.name).includes(q) || r.teams.some((t) => fold(t).includes(q))) : order;
    board.draw(list, rank);
    $('#lg-status').textContent = list.length ? `${int(list.length)} ${bat ? 'batters' : 'bowlers'} with ${int(need)}+ balls${q ? ', matching the search' : ''}.` : 'No players match. Try a lower minimum or clear the search.';
    best.draw(best.order(D.top));
  });

  // ---------- plain-English explainers (assets/explain.js) ----------
  // Benchmarks are the 90th percentile of players with 500+ balls in t20_global.json, December 2026.
  const X = window.Explain;
  if (!X) return;
  const isBat = () => gt.role === 'bat', lxBat = () => lx.role === 'bat';
  X.cards([
    ['#ladder-title', 'c:ladder', ['Each row is a league, strongest first. On the left, the circle is its average batter and the diamond its average bowler, compared with the IPL’s: further left means weaker. On the right, the bar shows how much the conditions there help scoring.',
      'Reading the two together separates a weak league from a flat one. The PSL scores at the IPL’s rate because its pitches are kind to batters, not because its bowlers are poor. The Blast is both flat and weaker.']],
    ['#gt-title', 'c:gt', () => `One row per player, best first. The hollow ring is the raw record, the solid dot is what is left once leagues, grounds, seasons and opponents are evened out, and the shaded bar is how sure we can be. 0 is the average player in these 11 leagues; ${isBat() ? '+15' : '+10'} is top-10%.`],
    ['#lg-title', 'c:lg', () => `Everyone in this league, ranked by ${lxBat() ? 'runs added beyond what its average batter would have made' : 'runs saved beyond what its average bowler would have'} from the same balls in the same situations. It adds up over a career, so long servants rise; RAA / 100b is the per-ball rate.`],
    ['#lg-top-title', 'c:lgtop', 'The 25 biggest individual matches in this league. Each player’s batting and bowling in the match are added together, against the league’s average and scaled to how high-scoring that match was. It doesn’t know what was at stake or who won.']
  ]);
  const set = (o) => Object.entries(o).forEach(([k, t]) => X.set(k, t));
  set({
    'l:strength': 'The average of the batters and bowlers columns: how good the players on the field are compared with the IPL’s, in runs per 100 balls. −5 means the typical contest involves players about 5 runs per 100 balls below IPL level.',
    'l:bat': 'How good the league’s average batter is compared with the IPL’s average batter, in runs per 100 balls. It comes from players who appear in both places, or are linked through a third league.',
    'l:bowl': 'How good the league’s average bowler is compared with the IPL’s, in runs saved per 100 balls. Above 0 is better than the IPL, below 0 weaker.',
    'l:cond': 'How much easier (+) or harder (−) scoring is than in the IPL for the same players. It is mostly pitches and boundaries, but it also picks up the years a league was played in and its rules, such as the IPL’s Impact Player.',
    'l:rpo': 'Runs an over, counting the bat, wides and no-balls. On its own it can’t tell a strong batting league from a flat one.',
    'l:moe': 'The true figure is inside this margin 9 times out of 10. When two leagues’ margins overlap, treat them as level.',
    'g:raw': 'Runs per 100 balls above average, before anything is evened out. It flatters players in flat or weak leagues.',
    'g:true': () => `The best estimate of what a player ${isBat() ? 'adds' : 'saves'} per 100 balls against average opposition on an average ground. 0 is the average player in these 11 leagues; ${isBat() ? '+15 is top-10% and +23' : '+10 is top-10% and +15'} is elite. Short records are pulled toward the average of the leagues they came in.`,
    'g:range': 'How sure we are. The player’s real level is inside this range 9 times out of 10. More balls make it narrower.',
    'g:floor': () => `The cautious end of the 90% range, and the default ranking. A long, proven record beats a short hot streak. Above 0 means very likely better than average; ${isBat() ? '+8' : '+3'} is top-10%.`,
    'g:ipl': () => `Balls ${isBat() ? 'faced' : 'bowled'} in the IPL. Under 300 counts as a Non-IPL Gem.`,
    'g:last': 'The latest year the player appears in any of the 11 leagues. An old year means they have probably retired.',
    'g:lg': 'The three leagues where the player has the most balls. Hover the cell for all of them.',
    'g:gems': () => `Shows only players with fewer than 300 balls ${isBat() ? 'faced' : 'bowled'} in the IPL, and lowers the minimum to 300 balls overall. Some are internationals or retired: the data doesn’t say who is capped or available.`,
    'x:ra': () => (lxBat() ? 'Runs above what this league’s average batter would have made from the same balls. A dot costs a little, a wicket costs what it was worth at that moment. 0 is average.' : 'Runs kept off compared with this league’s average bowler in the same situations, wickets included. 0 is average.'),
    'x:ra100': () => `The same measure per 100 balls ${lxBat() ? 'faced' : 'bowled'}, so short and long careers compare fairly. 0 is average for this league; roughly +20 is top-10%.`,
    'x:pp': 'Per 100 balls in overs 1–6, against the league’s average in those overs.',
    'x:mid': 'Per 100 balls in overs 7–15, against the league’s average in those overs.',
    'x:death': 'Per 100 balls in overs 16–20, against the league’s average in those overs. Few balls, so it swings a lot.',
    'x:topra': 'Batting and bowling added together: runs above what an average player in this league would have produced from the same balls in that match.'
  });
  const G = {Raw: 'g:raw', 'Raw / 100b': 'g:raw', 'True Talent': 'g:true', '90% range': 'g:range', 'Proven Floor': 'g:floor', 'IPL balls': 'g:ipl', 'Last seen': 'g:last', 'Main leagues': 'g:lg'};
  X.terms('#ladder-table th', {Strength: 'l:strength', Batters: 'l:bat', Bowlers: 'l:bowl', Conditions: 'l:cond', 'Runs / over': 'l:rpo'});
  X.terms('#ladder-legend .ld-term', {Batters: 'l:bat', Bowlers: 'l:bowl', '90% margin': 'l:moe', 'Pitch conditions': 'l:cond'});
  X.terms('#gt-table th', G);
  X.terms('#gt-legend .tt-term', G);
  X.terms('#gt-gems', () => 'g:gems');
  X.terms('#lg-table th', {'Runs Added': 'x:ra', 'Runs Saved': 'x:ra', 'RAA / 100b': 'x:ra100', Powerplay: 'x:pp', Middle: 'x:mid', Death: 'x:death'});
  X.terms('#lg-top-table th', {'Runs Added': 'x:topra'});
})();
