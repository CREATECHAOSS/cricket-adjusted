// Tactical splits for the white-ball page: batting against pace and spin (from the lazy wb_style_<fmt>.json),
// setting a target vs chasing, and how runs come (dot balls vs boundaries). Every view rebuilds from the
// one-row-per-player-per-match data under the page's filters, through WB.pass from wb-engine.js.
(function () {
  const $ = (s) => document.querySelector(s);
  const GROUPS = [
    {k: 'pace', label: 'Pace', short: 'Pace', subs: ['RAP', 'LAP']},
    {k: 'spin', label: 'Spin', short: 'Spin', subs: ['Off', 'Leg', 'SLA']},
    {k: 'RAP', label: 'Right-arm pace', short: 'Right-arm pace', subs: ['RAP'], sub: true},
    {k: 'LAP', label: 'Left-arm pace', short: 'Left-arm pace', subs: ['LAP'], sub: true},
    {k: 'Off', label: 'Off-spin', short: 'Off-spin', subs: ['Off'], sub: true},
    {k: 'Leg', label: 'Leg-spin / wrist spin', short: 'Leg / wrist spin', subs: ['Leg'], sub: true},
    {k: 'SLA', label: 'Left-arm orthodox', short: 'Left-arm orthodox', subs: ['SLA'], sub: true}
  ];
  const DEF_MIN = {IPL: 250, T20I: 250, ODI: 500};
  const SHOWN = 60;               // fewer balls than this against a type: shown faded
  const int = d3.format(',d');
  const one = (v) => v == null ? '—' : v.toFixed(1);
  const signed = (v) => WB.signed(v, 1);
  const pinnedName = (role) => WB.pick[role === 'bat' ? 'bt' : 'wt'][WB.fmt];
  const fkey = () => WB.fmt + '|' + JSON.stringify(WB.F);
  const minSel = $('#ps-min'), groupSel = $('#ps-group'), innRole = $('#inn-role'), howRole = $('#how-role');
  minSel.value = String(DEF_MIN[WB.fmt]);

  const DRAWS = ['ps_scatter', 'ps_pick', 'ps_strip', 'ps_rows', 'ps_cov', 'inn_note', 'inn_legend', 'inn_chart', 'how_title', 'how_note', 'how_legend', 'how_scatter'];
  function redraw() { DRAWS.forEach((n) => dash.draw(n)); }
  WB.more.push(...DRAWS);
  const select0 = WB.selectPlayer;
  WB.selectPlayer = (role, name) => { select0(role, name); redraw(); };

  // The bowling-type file is fetched only once one of its views is close to the screen.
  let seen = !('IntersectionObserver' in window);
  if (!seen) {
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      seen = true; io.disconnect(); redraw();
    }, {rootMargin: '900px 0px'});
    // Scouting Maps holds most of these views; Player Lab holds the one-batter strip.
    ['#tactics', '#ps-strip'].forEach((s) => { if ($(s)) io.observe($(s)); });
  }

  function ready(el, g) {
    if (g.status === 'ok') { el.classList.remove('dash-skeleton'); return true; }
    if (g.status === 'error') { el.classList.remove('dash-skeleton'); el.textContent = "Couldn't load this data."; return false; }
    el.classList.add('dash-skeleton'); el.replaceChildren(); return false;
  }

  // ---------- batting by bowling type ----------
  const ST = {}, styleCache = {};
  const zero = () => ({balls: 0, runs: 0, outs: 0, v: 0, bd: 0, dot: 0});
  function stat(a) {
    const b = a.balls;
    return {balls: b, runs: a.runs, outs: a.outs, v: a.v, ra100: b ? 100 * a.v / b : null, sr: b ? 100 * a.runs / b : null,
      avg: a.outs ? a.runs / a.outs : null, dotp: b ? 100 * a.dot / b : null, bdry: b ? 100 * a.bd / b : null};
  }
  function teamName(ML, teams) {
    const ts = [...teams.entries()].sort((a, b) => b[1] - a[1]).map(([t]) => ML.teams[t]);
    return WB.fmt === 'IPL' ? ts[0] : ts.slice().sort().join('/');
  }
  function aggStyle(ML, S) {
    const {rows, c, subs} = S, idx = Object.fromEntries(subs.map((s, i) => [s, i]));
    const players = new Map(), field = subs.map(zero);
    for (const r of rows) {
      if (!WB.pass(ML, r, c)) continue;
      let p = players.get(r[c.p]);
      if (!p) { p = {by: subs.map(zero), teams: new Map()}; players.set(r[c.p], p); }
      const s = r[c.s];
      for (const a of [p.by[s], field[s]]) {
        a.balls += r[c.balls]; a.runs += r[c.runs]; a.outs += r[c.outs]; a.v += r[c.v]; a.bd += r[c.f4] + r[c.f6]; a.dot += r[c.dot];
      }
      p.teams.set(r[c.t], (p.teams.get(r[c.t]) || 0) + r[c.balls] + 1);
    }
    const group = (by, g) => g.subs.reduce((a, s) => { const b = by[idx[s]]; Object.keys(a).forEach((k) => { a[k] += b[k]; }); return a; }, zero());
    const out = [];
    players.forEach((p, pi) => {
      const o = {player: ML.players[pi], team: teamName(ML, p.teams), unknown: p.by[idx.Unknown].balls};
      GROUPS.forEach((g) => { o[g.k] = stat(group(p.by, g)); });
      out.push(o);
    });
    return {players: out, byName: new Map(out.map((o) => [o.player, o])),
      field: Object.fromEntries(GROUPS.map((g) => [g.k, stat(group(field, g))])),
      unknown: field[idx.Unknown].balls, total: field.reduce((t, a) => t + a.balls, 0)};
  }
  function style() {
    if (!seen) return {status: 'waiting'};
    const g = dash.data('style_' + WB.fmt);
    if (g.status !== 'ok') return {status: g.status};
    const ML = WB.ml();
    if (!ML) return {status: 'loading'};
    if (!ST[WB.fmt]) {
      const d = g.data;
      ST[WB.fmt] = {rows: d.bat, c: Object.fromEntries(d.bat_cols.map((k, i) => [k, i])), subs: d.subtypes};
    }
    const key = fkey();
    if (!styleCache[key]) styleCache[key] = aggStyle(ML, ST[WB.fmt]);
    return {status: 'ok', ML, S: styleCache[key]};
  }

  // ---------- shared chart pieces ----------
  function svgFor(el, W, H, aria) {
    el.replaceChildren();
    return d3.select(el).append('svg').attr('width', W).attr('height', H).attr('role', 'img').attr('aria-label', aria);
  }
  function frame(svg, W, H, m, x, y, xlab, ylab, xTicks) {
    svg.append('g').attr('class', 'tc-grid').attr('transform', `translate(${m.l},0)`)
      .call(d3.axisLeft(y).ticks(5).tickSize(-(x.range()[1] - m.l)).tickFormat(''));
    svg.append('g').attr('transform', `translate(0,${y.range()[0]})`).call(d3.axisBottom(x).ticks(xTicks || Math.max(3, Math.floor((x.range()[1] - m.l) / 70))));
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5));
    svg.append('text').attr('class', 'tc-axlab').attr('x', (m.l + x.range()[1]) / 2).attr('y', H - 6).attr('text-anchor', 'middle').text(xlab);
    svg.append('text').attr('class', 'tc-axlab').attr('transform', `translate(12,${(y.range()[0] + y.range()[1]) / 2}) rotate(-90)`).attr('text-anchor', 'middle').text(ylab);
  }
  const line = (g, x1, y1, x2, y2, cls) => g.append('line').attr('class', cls).attr('x1', x1).attr('y1', y1).attr('x2', x2).attr('y2', y2);
  // Short names: surname with initials dropped ("AB de Villiers" -> "de Villiers"), full name when two players share it.
  function namer(names) {
    const n = d3.rollup(names, (v) => v.length, WB.surname);
    return (name) => n.get(WB.surname(name)) > 1 ? name : WB.surname(name);
  }
  const places = (px, py, r) => {
    const s = r + 5;
    return [[px + s, py + 4, 'start'], [px - s, py + 4, 'end'], [px, py - s - 2, 'middle'], [px, py + s + 10, 'middle'],
      [px + s + 4, py - s - 2, 'start'], [px - s - 4, py - s - 2, 'end'], [px + s + 4, py + s + 10, 'start'], [px - s - 4, py + s + 10, 'end'],
      [px + s + 18, py + 4, 'start'], [px - s - 18, py + 4, 'end'], [px, py - s - 16, 'middle'], [px, py + s + 24, 'middle']];
  };
  // Places each label in the first free spot around its dot: never off the plot, over another label or over a dot.
  // A forced label (the selected player) may sit over other dots, never over another label, if nothing else is free.
  function labeler(svg, bounds, dots, occupied) {
    const layer = svg.append('g');
    const hit = (a, b) => a.x < b.x + b.width + 3 && a.x + a.width + 3 > b.x && a.y < b.y + b.height + 1 && a.y + a.height + 1 > b.y;
    const touches = (b, d) => Math.hypot(Math.max(b.x - d.x, 0, d.x - b.x - b.width), Math.max(b.y - d.y, 0, d.y - b.y - b.height)) < d.r + 1.5;
    return (text, px, py, r, cls, force) => {
      const t = layer.append('text').attr('class', cls).text(text);
      for (const [x, y, anchor, overDots] of places(px, py, r).concat(force ? places(px, py, r).map((q) => q.concat(true)) : [])) {
        t.attr('x', x).attr('y', y).attr('text-anchor', anchor);
        const b = t.node().getBBox();
        if (b.x < bounds.left || b.x + b.width > bounds.right || b.y < bounds.top || b.y + b.height > bounds.bottom) continue;
        if (occupied.some((o) => hit(b, o)) || (!overDots && dots.some((d) => touches(b, d)))) continue;
        if (overDots) t.style('paint-order', 'stroke').style('stroke', 'var(--color-panel)').style('stroke-width', 3);
        occupied.push(b);
        const tx = Math.max(b.x, Math.min(b.x + b.width, px)), ty = b.y + b.height / 2;
        if (Math.hypot(tx - px, ty - py) > r + 9) line(layer, px, py, tx, ty, 'wb-leader').lower();
        return true;
      }
      t.remove();
      return false;
    };
  }
  // Quadrant names in the plot corners; their boxes are reserved so player labels avoid them.
  function quadrants(svg, x, y, names) {
    const [x0, x1] = x.range(), [y1, y0] = y.range(), boxes = [];
    [[names[0], x0 + 6, y0 + 14, 'start'], [names[1], x1 - 6, y0 + 14, 'end'], [names[2], x0 + 6, y1 - 7, 'start'], [names[3], x1 - 6, y1 - 7, 'end']]
      .forEach(([text, px, py, anchor]) => {
        const t = svg.append('text').attr('class', 'wb-quad').attr('x', px).attr('y', py).attr('text-anchor', anchor).text(text);
        boxes.push(t.node().getBBox());
      });
    return boxes;
  }
  // Scatter with hover tooltips (nearest dot) and click-to-select.
  function scatter(el, o) {
    const {rows, x, y, W, H, m} = o;
    const svg = o.svg, tip = WB.tip(el), pin = rows.find((r) => r.player === o.pinned);
    const rad = o.radius || (() => 3.5);
    const ordered = rows.filter((r) => r !== pin).concat(pin ? [pin] : []);
    const dots = svg.append('g').selectAll('circle').data(ordered).join('circle')
      .attr('cx', (r) => x(r.x)).attr('cy', (r) => y(r.y)).attr('r', (r) => r === pin ? Math.max(5.5, rad(r)) : rad(r))
      .style('fill', o.fill || dash.colors[0]).attr('fill-opacity', (r) => r === pin ? 0.95 : 0.5)
      .style('stroke', (r) => r === pin ? 'var(--color-fg)' : (o.fill ? o.fill(r) : dash.colors[0])).attr('stroke-width', (r) => r === pin ? 1.6 : 0.8);
    const bubbles = ordered.map((r) => ({x: x(r.x), y: y(r.y), r: r === pin ? Math.max(5.5, rad(r)) : rad(r)}));
    const label = labeler(svg, {left: m.l + 2, right: x.range()[1] - 2, top: y.range()[1] + 2, bottom: y.range()[0] - 2}, bubbles, o.reserved || []);
    const short = namer(rows.map((r) => r.player));
    const picks = [pin, ...o.labelFirst].filter(Boolean);
    [...new Set(picks)].slice(0, o.maxLabels + (pin ? 1 : 0)).forEach((r) => {
      label(short(r.player), x(r.x), y(r.y), r === pin ? Math.max(5.5, rad(r)) : rad(r), r === pin ? 'wb-lab-pin' : 'tc-lab', r === pin);
    });
    const del = d3.Delaunay.from(rows, (r) => x(r.x), (r) => y(r.y));
    const near = (ev) => { const [px, py] = d3.pointer(ev); return rows[del.find(px, py)]; };
    svg.append('rect').attr('x', m.l).attr('y', y.range()[1]).attr('width', x.range()[1] - m.l).attr('height', y.range()[0] - y.range()[1])
      .attr('fill', 'transparent').style('cursor', 'pointer')
      .on('pointermove', (ev) => {
        const r = near(ev);
        dots.attr('fill-opacity', (d) => d === r || d === pin ? 0.95 : 0.5);
        WB.showTip(el, tip, o.tip(r), x(r.x), y(r.y));
      })
      .on('pointerleave', () => { tip.hidden = true; dots.attr('fill-opacity', (d) => d === pin ? 0.95 : 0.5); })
      .on('click', (ev) => WB.selectPlayer(o.role, near(ev).player));
  }

  // ---------- Against pace and spin: scatter ----------
  dash.draw('ps_scatter', (el) => {
    const g = style();
    if (!ready(el, g)) return;
    const min = +minSel.value;
    const rows = g.S.players.filter((p) => p.pace.balls >= min && p.spin.balls >= min)
      .map((p) => ({player: p.player, team: p.team, x: p.pace.ra100, y: p.spin.ra100, p: p.pace, s: p.spin}));
    if (!rows.length) { el.replaceChildren(); el.textContent = 'No batter has that many balls against both pace and spin under these filters.'; return; }
    const W = el.clientWidth, narrow = W < 480;
    const m = {t: 10, r: 10, b: 40, l: 46};
    const side = Math.max(200, Math.min(W - m.l - m.r, 520));
    const H = side + m.t + m.b;
    const [lo, hi] = d3.extent([0, ...rows.flatMap((r) => [r.x, r.y])]);
    const pad = Math.max(2, (hi - lo) * 0.06);
    // One domain for both axes, so the "same against both" diagonal sits at 45 degrees.
    const x = d3.scaleLinear([lo - pad, hi + pad], [m.l, m.l + side]).nice();
    const y = d3.scaleLinear(x.domain(), [m.t + side, m.t]);
    const svg = svgFor(el, W, H, `Runs Added per 100 balls against pace and against spin, ${rows.length} batters`);
    frame(svg, W, H, m, x, y, 'Runs Added per 100 balls against pace →', 'Against spin →');
    const [d0, d1] = x.domain();
    line(svg, x(0), m.t, x(0), m.t + side, 'wb-ref');
    line(svg, m.l, y(0), m.l + side, y(0), 'wb-ref');
    line(svg, x(d0), y(d0), x(d1), y(d1), 'wb-diag');
    const reserved = quadrants(svg, x, y, ['Spin basher', 'Complete', 'Below average', 'Pace hitter']);
    const top = (f) => rows.slice().sort((a, b) => f(b) - f(a));
    const labelFirst = [top((r) => r.x)[0], top((r) => r.y)[0], top((r) => -r.x)[0], top((r) => -r.y)[0],
      ...top((r) => r.p.v + r.s.v).slice(0, narrow ? 3 : 8), ...top((r) => r.p.balls + r.s.balls).slice(0, narrow ? 2 : 5)];
    scatter(el, {svg, rows, x, y, W, H, m, role: 'bat', pinned: pinnedName('bat'), reserved, labelFirst, maxLabels: narrow ? 6 : 14,
      tip: (r) => [`${r.player} (${r.team})`, `Against pace: ${signed(r.x)} per 100 balls · ${int(r.p.balls)} balls`,
        `Against spin: ${signed(r.y)} per 100 balls · ${int(r.s.balls)} balls`, 'Select to see every bowling type']});
  });

  // ---------- One batter by bowling type ----------
  function stripPlayer(S) {
    const list = S.players.filter((p) => p.pace.balls + p.spin.balls >= 120);
    const cur = pinnedName('bat');
    if (list.some((p) => p.player === cur)) return {list, name: cur};
    // The strip follows the page's selected batter; it falls back to the busiest batter only when there is none.
    if (cur) return {list, name: null, missing: cur};
    const best = d3.greatest(list, (p) => p.pace.balls + p.spin.balls);
    return {list, name: best ? best.player : null};
  }
  dash.draw('ps_pick', (sel) => {
    const g = style();
    if (g.status !== 'ok') { sel.replaceChildren(new Option(g.status === 'error' ? 'Unavailable' : 'Loading…', '')); sel.disabled = true; return; }
    const {list, name} = stripPlayer(g.S);
    sel.replaceChildren(...list.map((p) => p.player).sort((a, b) => a.localeCompare(b)).map((n) => new Option(n, n)));
    sel.disabled = !list.length;
    if (name) sel.value = name;
    sel.onchange = () => WB.selectPlayer('bat', sel.value);
  });
  dash.draw('ps_strip', (el) => {
    const g = style();
    if (!ready(el, g)) return;
    const {name, missing} = stripPlayer(g.S);
    const p = name && g.S.byName.get(name);
    if (!p) {
      el.replaceChildren();
      el.textContent = missing ? `${missing} has fewer than 120 balls against known bowling types under these filters.` : 'No batter has 120 balls against known bowling types under these filters.';
      return;
    }
    const F = g.S.field, W = el.clientWidth, narrow = W < 420;
    const rowH = 30, gapAfter = 1, n = GROUPS.length;
    const svg = svgFor(el, W, 0, '');
    const m = {t: 8, r: narrow ? 46 : 112, b: p.unknown ? 44 : 26, l: WB.marginFor(svg, GROUPS.map((d) => d.short)) + 12};
    const H = m.t + m.b + rowH * n + 10;
    svg.attr('height', H).attr('aria-label', `${p.player}: Runs Added per 100 balls by bowling type. ` +
      GROUPS.map((d) => `${d.label} ${p[d.k].balls ? signed(p[d.k].ra100) : 'no balls'}`).join('. '));
    const vals = GROUPS.flatMap((d) => [p[d.k].balls ? p[d.k].ra100 : 0, F[d.k].ra100 || 0]);
    const ext = d3.extent([0, ...vals]), pad = Math.max(2, (ext[1] - ext[0]) * 0.08);
    const x = d3.scaleLinear([ext[0] - pad, ext[1] + pad], [m.l, W - m.r]).nice();
    const yOf = (i) => m.t + rowH * i + rowH / 2 + (i > gapAfter ? 10 : 0);
    svg.append('g').attr('class', 'tc-grid').attr('transform', `translate(0,${H - m.b})`)
      .call(d3.axisBottom(x).ticks(Math.max(3, Math.floor((W - m.l - m.r) / 70))).tickSize(-(H - m.b - m.t)).tickFormat(''));
    svg.append('g').attr('transform', `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(Math.max(3, Math.floor((W - m.l - m.r) / 70))));
    line(svg, x(0), m.t, x(0), H - m.b, 'wb-ref');
    const tip = WB.tip(el);
    GROUPS.forEach((d, i) => {
      const s = p[d.k], f = F[d.k], cy = yOf(i), thin = s.balls < SHOWN;
      const gRow = svg.append('g').attr('class', thin ? 'wb-dim' : null);
      gRow.append('text').attr('class', 'tc-axlab').attr('x', m.l - 10).attr('y', cy + 4).attr('text-anchor', 'end')
        .style('font-weight', d.sub ? null : 'var(--cds-font-weight-medium)').style('fill', d.sub ? null : 'var(--color-fg)').text(d.short);
      if (f.ra100 != null) line(gRow, x(f.ra100), cy - 8, x(f.ra100), cy + 8, 'wb-ref').style('stroke-width', 2.5).style('stroke', 'var(--color-fg-muted)');
      if (s.balls) {
        line(gRow, x(0), cy, x(s.ra100), cy, 'wb-ref').style('stroke', s.ra100 >= 0 ? 'var(--color-ok)' : 'var(--color-bad)').style('stroke-width', 2);
        gRow.append('circle').attr('cx', x(s.ra100)).attr('cy', cy).attr('r', 5.5)
          .style('fill', s.ra100 >= 0 ? 'var(--color-ok)' : 'var(--color-bad)');
      }
      gRow.append('text').attr('class', 'tc-lab').attr('x', W - 2).attr('y', cy + 4).attr('text-anchor', 'end')
        .text(!s.balls ? 'no balls' : narrow ? signed(s.ra100) : `${signed(s.ra100)} · ${int(s.balls)} balls`);
      svg.append('rect').attr('class', 'wb-row-hit').attr('x', 0).attr('y', cy - rowH / 2).attr('width', W).attr('height', rowH)
        .on('pointermove', (ev) => {
          const [px, py] = d3.pointer(ev, el);
          WB.showTip(el, tip, [`${p.player} against ${d.label.toLowerCase()}`,
            s.balls ? `${signed(s.ra100)} Runs Added per 100 balls · ${int(s.balls)} balls${thin ? ' (too few to read much into)' : ''}` : 'No balls faced',
            `Average batter: ${signed(f.ra100)} per 100 balls`,
            s.balls ? `${int(s.runs)} runs · SR ${one(s.sr)} · ${s.outs} out · Dot ${one(s.dotp)}% · Bdry ${one(s.bdry)}%` : ''].filter(Boolean), px, py);
        })
        .on('pointerleave', () => { tip.hidden = true; });
    });
    if (p.unknown) svg.append('text').attr('class', 'tc-axlab').attr('x', narrow ? 2 : m.l).attr('y', H - 2)
      .text(narrow ? `Plus ${int(p.unknown)} balls of unknown type` : `Plus ${int(p.unknown)} balls from bowlers of unknown type`);
  });

  // ---------- Ranked against one type ----------
  const T = {sort: 'ra100', dir: -1, all: false, q: ''};
  const PS_COLS = [{rank: 1}, {k: 'player', hi: 1}, {k: 'team'}, {k: 'balls', n: 1}, {k: 'runs', n: 1}, {k: 'sr', n: 1, d: 1},
    {k: 'outs', n: 1}, {k: 'avg', n: 1, d: 1}, {k: 'dotp', n: 1, d: 1}, {k: 'bdry', n: 1, d: 1},
    {k: 'ra100', n: 1, d: 1, sign: 1, hi: 1}, {k: 'gap', n: 1, d: 1, sign: 1}];
  const cell = (tr, text, cls) => { const td = document.createElement('td'); td.textContent = text; if (cls) td.className = cls; tr.append(td); return td; };
  dash.draw('ps_rows', (tb) => {
    const g = style();
    const msg = (text) => { const tr = document.createElement('tr'); cell(tr, text).colSpan = PS_COLS.length; tb.replaceChildren(tr); };
    if (g.status !== 'ok') { msg(g.status === 'error' ? "Couldn't load this data." : 'Loading…'); return; }
    const gk = groupSel.value, min = +minSel.value, f = g.S.field[gk];
    let rows = g.S.players.filter((p) => p[gk].balls >= min && (!T.q || p.player.toLowerCase().includes(T.q)))
      .map((p) => Object.assign({player: p.player, team: p.team}, p[gk], {gap: p[gk].ra100 - f.ra100}));
    rows.sort((a, b) => {
      const x = a[T.sort], y = b[T.sort];
      if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1;
      return (typeof x === 'string' ? x.localeCompare(y) : x - y) * T.dir;
    });
    const avg = document.createElement('tr');
    avg.style.fontStyle = 'italic';
    PS_COLS.forEach((c) => {
      const v = c.rank ? '' : c.k === 'player' ? 'Average batter' : c.k === 'team' || c.k === 'gap' ? '' : f[c.k];
      cell(avg, v == null ? '—' : typeof v === 'number' ? (c.d != null ? v.toFixed(c.d) : int(v)) : v, c.n ? 'tc-num' : '');
    });
    if (!rows.length) { msg(`No batter has ${int(min)} balls against ${GROUPS.find((d) => d.k === gk).label.toLowerCase()} under these filters. Lower the minimum above.`); tb.prepend(avg); return; }
    const shown = T.all ? rows : rows.slice(0, 25);
    $('#ps-more').hidden = rows.length <= 25;
    $('#ps-more').textContent = T.all ? 'Show top 25' : `Show all ${rows.length} rows`;
    tb.replaceChildren(avg, ...shown.map((r, i) => {
      const tr = document.createElement('tr');
      tr.dataset.key = r.player;
      PS_COLS.forEach((c) => {
        const v = c.rank ? i + 1 : r[c.k];
        const td = cell(tr, v == null ? '—' : c.d != null ? (c.sign ? signed(v) : v.toFixed(c.d)) : typeof v === 'number' ? int(v) : String(v),
          [c.n || c.rank ? 'tc-num' : '', c.hi ? 'tc-hi' : '', c.sign && v != null ? (v > 0 ? 'wb-pos' : v < 0 ? 'wb-neg' : '') : ''].filter(Boolean).join(' '));
        if (c.k === 'ra100' && r.balls < SHOWN) td.title = 'Fewer than 60 balls';
      });
      return tr;
    }));
  });
  $('#ps-table').addEventListener('click', (ev) => {
    if (window.getSelection && window.getSelection().toString().trim()) return;
    const row = ev.target.closest('tbody tr[data-key]');
    if (row) WB.selectPlayer('bat', row.dataset.key);
  });
  $('#ps-table').querySelectorAll('th[data-field]').forEach((th) => th.addEventListener('click', () => {
    const f = th.dataset.field;
    if (T.sort === f) T.dir = -T.dir; else { T.sort = f; T.dir = ['player', 'team', 'dotp'].includes(f) ? 1 : -1; }
    $('#ps-table').querySelectorAll('th[data-field]').forEach((h) => h.removeAttribute('aria-sort'));
    th.setAttribute('aria-sort', T.dir < 0 ? 'descending' : 'ascending');
    dash.draw('ps_rows');
  }));
  $('#ps-more').addEventListener('click', () => { T.all = !T.all; dash.draw('ps_rows'); });
  $('#ps-q').addEventListener('input', (e) => { T.q = e.target.value.trim().toLowerCase(); dash.draw('ps_rows'); });
  groupSel.addEventListener('change', () => dash.draw('ps_rows'));
  minSel.addEventListener('change', () => ['ps_scatter', 'ps_rows'].forEach((n) => dash.draw(n)));
  dash.draw('ps_cov', (el) => {
    const g = style();
    if (g.status !== 'ok') { el.textContent = g.status === 'error' ? 'Bowling types are unavailable.' : 'Bowling types load when you reach this section.'; return; }
    const {unknown, total} = g.S;
    el.textContent = total ? `Bowling type is known for ${(100 * (1 - unknown / total)).toFixed(1)}% of the ${int(total)} balls faced under these filters. ` +
      'Left-arm wrist spin counts with leg-spin. A bowler listed as both pace and spin, or with no listed style, is left out of these splits.' : 'No balls under these filters.';
  });

  // ---------- Setting a target or chasing one ----------
  const innCache = {};
  function innAgg(ML, role) {
    const key = role + '|' + fkey();
    if (innCache[key]) return innCache[key];
    const src = role === 'bat' ? ML.bat : ML.bowl, c = role === 'bat' ? ML.bc : ML.wc, by = new Map();
    for (const r of src) {
      if (!WB.pass(ML, r, c, true)) continue;
      const k = ML.M[r[c.m]][ML.mc.bat1] === r[c.t] ? 0 : 1;
      let a = by.get(r[c.p]);
      if (!a) { a = [{v: 0, b: 0, n: 0}, {v: 0, b: 0, n: 0}]; by.set(r[c.p], a); }
      a[k].v += r[c.v]; a[k].b += r[c.balls]; a[k].n++;
    }
    return (innCache[key] = by);
  }
  const INN = {bat: ['Batting first (setting)', 'Chasing'], bowl: ['Defending a total', 'Bowling first']};
  const innMin = () => (WB.fmt === 'ODI' ? 300 : 120);
  dash.draw('inn_legend', (ul) => {
    const [a, b] = INN[innRole.value];
    ul.innerHTML = `<li><i style="background:${dash.colors[0]}"></i>${a}</li><li><i style="background:${dash.colors[1]}"></i>${b}</li>`;
  });
  dash.draw('inn_note', (el) => {
    const bat = innRole.value === 'bat';
    el.textContent = (bat ? 'Runs Added per 100 balls when the batter\'s side batted first and when it chased'
      : 'Runs saved per 100 balls when the bowler\'s side batted first (so they were defending a total) and when it chased (bowling first)') +
      `, for the players with the most balls under these filters and at least ${innMin()} balls each way. Rows run from those who do best chasing at the top to those who do best setting at the bottom.` +
      (WB.F.inn ? ' The Innings filter is set aside here so both sides show.' : '');
  });
  dash.draw('inn_chart', (el) => {
    const role = innRole.value, g = WB.get(role);
    if (!ready(el, g)) return;
    const ML = WB.ml(), by = innAgg(ML, role), min = innMin();
    const all = [...by].filter(([, a]) => a[0].b >= min && a[1].b >= min).map(([p, a]) => ({
      player: ML.players[p], set: 100 * a[0].v / a[0].b, chase: 100 * a[1].v / a[1].b, sb: a[0].b, cb: a[1].b, sn: a[0].n, cn: a[1].n}));
    if (!all.length) { el.replaceChildren(); el.textContent = `No player has ${min} balls both ways under these filters.`; return; }
    const W = el.clientWidth, narrow = W < 520, N = narrow ? 12 : 20;
    all.sort((a, b) => (b.sb + b.cb) - (a.sb + a.cb));
    let rows = all.slice(0, N);
    const pin = all.find((r) => r.player === pinnedName(role));
    if (pin && !rows.includes(pin)) rows = rows.slice(0, N - 1).concat(pin);
    rows.sort((a, b) => (b.chase - b.set) - (a.chase - a.set));
    const rowH = 26, short = namer(all.map((r) => r.player));
    const svg = svgFor(el, W, 0, '');
    const m = {t: 8, r: narrow ? 44 : 64, b: 36, l: WB.marginFor(svg, rows.map((r) => short(r.player))) + 12};
    const H = m.t + m.b + rowH * rows.length;
    const [a, b] = INN[role];
    svg.attr('height', H).attr('aria-label', `${role === 'bat' ? 'Runs Added' : 'Runs saved'} per 100 balls, ${a.toLowerCase()} and ${b.toLowerCase()}. ` +
      rows.map((r) => `${r.player}: ${signed(r.set)} and ${signed(r.chase)}`).join('. '));
    const ext = d3.extent([0, ...rows.flatMap((r) => [r.set, r.chase])]), pad = Math.max(2, (ext[1] - ext[0]) * 0.06);
    const x = d3.scaleLinear([ext[0] - pad, ext[1] + pad], [m.l, W - m.r]).nice();
    const ticks = Math.max(3, Math.floor((W - m.l - m.r) / 70));
    svg.append('g').attr('class', 'tc-grid').attr('transform', `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(ticks).tickSize(-(H - m.b - m.t)).tickFormat(''));
    svg.append('g').attr('transform', `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(ticks));
    svg.append('text').attr('class', 'tc-axlab').attr('x', (m.l + W - m.r) / 2).attr('y', H - 4).attr('text-anchor', 'middle')
      .text(`${role === 'bat' ? 'Runs Added' : 'Runs saved'} per 100 balls`);
    line(svg, x(0), m.t, x(0), H - m.b, 'wb-ref');
    const tip = WB.tip(el);
    rows.forEach((r, i) => {
      const cy = m.t + rowH * i + rowH / 2, isPin = r === pin;
      svg.append('text').attr('class', isPin ? 'wb-lab-pin' : 'tc-axlab').attr('x', m.l - 10).attr('y', cy + 4).attr('text-anchor', 'end').text(short(r.player));
      line(svg, x(r.set), cy, x(r.chase), cy, 'wb-ref').style('stroke-width', 2.5).style('stroke', 'var(--color-fg-muted)').style('opacity', 0.45);
      svg.append('circle').attr('cx', x(r.set)).attr('cy', cy).attr('r', 5).style('fill', dash.colors[0]);
      svg.append('circle').attr('cx', x(r.chase)).attr('cy', cy).attr('r', 5).style('fill', dash.colors[1]);
      const gap = r.chase - r.set;
      svg.append('text').attr('class', 'tc-lab').attr('x', W - 2).attr('y', cy + 4).attr('text-anchor', 'end')
        .style('fill', gap >= 0 ? dash.colors[1] : dash.colors[0]).text(signed(gap));
      svg.append('rect').attr('class', 'wb-row-hit' + (isPin ? ' is-pinned' : '')).attr('x', 0).attr('y', cy - rowH / 2).attr('width', W).attr('height', rowH)
        .on('pointermove', (ev) => {
          const [px, py] = d3.pointer(ev, el);
          WB.showTip(el, tip, [r.player, `${a}: ${signed(r.set)} per 100 balls · ${int(r.sb)} balls in ${r.sn} matches`,
            `${b}: ${signed(r.chase)} per 100 balls · ${int(r.cb)} balls in ${r.cn} matches`,
            `${Math.abs(gap) < 0.05 ? 'No difference' : `${one(Math.abs(gap))} better ${gap > 0 ? b.toLowerCase() : a.toLowerCase()}`} (right-hand number)`], px, py);
        })
        .on('pointerleave', () => { tip.hidden = true; })
        .on('click', () => WB.selectPlayer(role, r.player));
    });
  });
  innRole.addEventListener('change', () => ['inn_legend', 'inn_note', 'inn_chart'].forEach((n) => dash.draw(n)));

  // ---------- How the runs come: dot balls vs boundaries (batters) or wickets (bowlers) ----------
  const howCache = {};
  function fieldHow(ML, role) {
    const key = role + '|' + fkey();
    if (howCache[key]) return howCache[key];
    const bat = role === 'bat', src = bat ? ML.bat : ML.bowl, c = bat ? ML.bc : ML.wc;
    let balls = 0, dot = 0, y = 0;
    for (const r of src) {
      if (!WB.pass(ML, r, c)) continue;
      balls += r[c.balls]; dot += r[c.dot]; y += bat ? r[c.f4] + r[c.f6] : r[c.wkts];
    }
    return (howCache[key] = balls ? {x: 100 * dot / balls, y: 100 * y / balls} : null);
  }
  const HOW = {
    bat: {title: 'How batters score: rotating the strike or finding the rope', y: 'bdry', ylab: 'Boundary % (fours and sixes per ball) →', ylabShort: 'Boundary % →',
      legend: 'Above average (Runs Added per 100 balls)',
      quads: ['Scores all round', 'Boundary or nothing', 'Strike rotator', 'Gets stuck'], rate: 'ra100', total: 'ra',
      note: 'Each dot is a batter who meets the Batting table\'s minimums. Further right means more dot balls (nothing off the bat); higher means more of the balls faced go for four or six. The grey lines mark the average under these filters, so each corner is a style of batting. Green dots add runs over an average batter in the same situations; red dots cost runs.'},
    bowl: {title: 'How bowlers save runs: dot-ball pressure or wickets', y: 'wk100', ylab: 'Wickets per 100 balls →', ylabShort: 'Wickets per 100 balls →',
      legend: 'Above average (runs saved per 100 balls)',
      quads: ['Wickets, but leaks', 'Pressure and wickets', 'Hittable', 'Holds an end'], rate: 'rs100', total: 'rs',
      note: 'Each dot is a bowler who meets the Bowling table\'s minimums. Further right means more dot balls; higher means more wickets per 100 balls. The grey lines mark the average under these filters. Green dots save runs against an average bowler in the same situations; red dots cost runs.'}
  };
  dash.draw('how_title', (el) => { el.textContent = HOW[howRole.value].title; });
  dash.draw('how_note', (el) => { el.textContent = HOW[howRole.value].note; });
  dash.draw('how_legend', (ul) => {
    ul.innerHTML = `<li><i style="background:var(--color-ok)"></i>${HOW[howRole.value].legend}</li><li><i style="background:var(--color-bad)"></i>Below average</li><li>Dot size: balls</li>`;
  });
  dash.draw('how_scatter', (el) => {
    const role = howRole.value, o = HOW[role], g = WB.get(role);
    if (!ready(el, g)) return;
    const ML = WB.ml(), avg = fieldHow(ML, role);
    const rows = g.data.filter((r) => r.dotp != null && r[o.y] != null).map((r) => Object.assign({}, r, {x: r.dotp, y: r[o.y]}));
    if (!rows.length || !avg) { el.replaceChildren(); el.textContent = 'No players qualify under these filters.'; return; }
    const W = el.clientWidth, narrow = W < 480, H = Math.max(340, Math.min(540, W * 0.68));
    const m = {t: 10, r: 12, b: 40, l: 46};
    const padded = (vals) => { const e = d3.extent(vals), p = Math.max(0.5, (e[1] - e[0]) * 0.07); return [e[0] - p, e[1] + p]; };
    const x = d3.scaleLinear(padded([avg.x, ...rows.map((r) => r.x)]), [m.l, W - m.r]).nice();
    const y = d3.scaleLinear(padded([avg.y, ...rows.map((r) => r.y)]), [H - m.b, m.t]).nice();
    const svg = svgFor(el, W, H, `${o.title}: ${rows.length} players`);
    frame(svg, W, H, m, x, y, 'Dot-ball % →', narrow ? o.ylabShort : o.ylab);
    line(svg, x(avg.x), m.t, x(avg.x), H - m.b, 'wb-ref');
    line(svg, m.l, y(avg.y), W - m.r, y(avg.y), 'wb-ref');
    const reserved = quadrants(svg, x, y, o.quads);
    const size = d3.scaleSqrt([0, d3.max(rows, (r) => r.balls)], [0, narrow ? 7 : 9.5]);
    const top = (f) => rows.slice().sort((a, b) => f(b) - f(a));
    const labelFirst = [...top((r) => r[o.total]).slice(0, narrow ? 3 : 7), top((r) => r.x)[0], top((r) => -r.x)[0], top((r) => r.y)[0], top((r) => -r.y)[0],
      ...top((r) => -r[o.total]).slice(0, narrow ? 1 : 2)];
    scatter(el, {svg, rows, x, y, W, H, m, role, pinned: pinnedName(role), reserved, labelFirst, maxLabels: narrow ? 6 : 13,
      radius: (r) => Math.max(2.5, size(r.balls)), fill: (r) => r[o.rate] >= 0 ? 'var(--color-ok)' : 'var(--color-bad)',
      tip: (r) => role === 'bat'
        ? [`${r.player} (${r.team})`, `Dot balls ${one(r.dotp)}% · Boundaries ${one(r.bdry)}% (${int(r.f4)} fours, ${int(r.f6)} sixes)`,
          `SR ${one(r.sr)} · Runs Added ${signed(r.ra100)} per 100 balls`, `${int(r.runs)} runs off ${int(r.balls)} balls`]
        : [`${r.player} (${r.team})`, `Dot balls ${one(r.dotp)}% · ${r.wk100.toFixed(2)} wickets per 100 balls`,
          `Econ ${r.econ.toFixed(2)} · Boundaries conceded ${one(r.bdry)}% of balls`, `Runs saved ${signed(r.rs100)} per 100 balls · ${int(r.wkts)} wkts in ${int(r.balls)} balls`]});
  });
  howRole.addEventListener('change', () => ['how_title', 'how_note', 'how_legend', 'how_scatter'].forEach((n) => dash.draw(n)));

  // A new format starts from its own default minimum.
  document.querySelectorAll('[data-fmt]').forEach((btn) => btn.addEventListener('click', () => {
    minSel.value = String(DEF_MIN[WB.fmt]);
    redraw();
  }));
})();
