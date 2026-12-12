// Single-Match Impact: what one performance was worth (batting Runs Added + bowling runs saved), the greatest
// single matches, and the selected player's match-by-match record. Three measures: Balanced Match Impact (Runs Added
// scaled up by how much the match was on the line), Runs Added, and win probability added (the `wpa` column, written
// by scripts/wb_wpa.py). Everything comes from the one-row-per-player-per-match data already loaded for the page,
// through WB.pass, so every filter at the top applies.
// Loaded by src/white_ball_page_v2.html after wb-engine.js, wb-tactics.js and wb-talent.js.
(function () {
  const $ = (s) => document.querySelector(s);
  const status = $('#si-status');
  const TOP = 25, FEW = 10;
  // Balanced Match Impact: Runs Added times a capped pressure multiplier, so a big score needs a close match behind it
  // to rank at the top, and a chaotic cameo can't climb on WPA alone. WPA of +100% (or more) earns the full +60%;
  // a match that cost the team 50 points or more of win probability is scaled down by 30%. A negative Runs Added flips
  // the sign of WPA, so a bad knock in a match that slipped away is made worse and one in a match won anyway is softened.
  const LEVERAGE = 0.6, WPA_FLOOR = -0.5, WPA_CEIL = 1;
  const balanced = (ra, wpa) => ra * (1 + LEVERAGE * Math.max(WPA_FLOOR, Math.min(WPA_CEIL, (ra < 0 ? -wpa : wpa) / 100)));
  // `big`: impact that counts as a match-winning performance. WPA is in percentage points of win probability.
  const METRICS = {
    bal: {unit: '', big: {IPL: 25, T20I: 25, ODI: 40},
      noun: 'Balanced Match Impact', label: 'Greatest Matches (Balanced)', better: 'with a positive balanced impact',
      intro: "The greatest matches, weighing both volume and pressure: a player's Runs Added (batting runs added plus bowling runs saved, against an average player) scaled up to 60% by how far their balls moved their team's chance of winning. A big score in a match that was never in the balance, or a quick cameo that swung the odds but added few runs, ranks below one that did both. Fielding isn't counted, and matches without a result are left out. Everything here follows the filters at the top."},
    wpa: {unit: '%', big: {IPL: 25, T20I: 25, ODI: 25},
      noun: 'win probability added', label: 'Thrillers (WPA)', better: "where they raised their team's chances",
      intro: "What one performance did to the result: how far a player's balls, batting and bowling together, moved their team's chance of winning that match. +30% means those balls raised it by 30 percentage points in all. Fielding isn't counted, and matches without a result are left out. Everything here follows the filters at the top."},
    ra: {unit: '', big: {IPL: 20, T20I: 20, ODI: 30},
      noun: 'Runs Added', label: 'Runs Added', better: 'above 0, better than an average player',
      intro: "What one performance was worth: the runs a player added with the bat plus the runs they saved with the ball in that match, compared with an average player in the same situations. +30 means their side was about 30 runs better off than with an average player doing the same jobs. Fielding isn't counted. Everything here follows the filters at the top."},
  };
  const HELPS = {
    bal: "Greatest Matches (Balanced) starts from Runs Added (runs against an average player, batting plus bowling) and scales it up by as much as 60% when the player's balls also moved their team's win probability a lot, and down by up to 30% when the match went the other way. So a player needs both big volume and real match pressure: a hundred in a one-sided game and a 25-ball cameo that swung the odds each fall short of a long innings that won a close match. Below-average performances work in reverse, so a poor knock in a match that slipped away is marked down the most. Runs Added and WPA are both shown on every row.",
    wpa: "Thrillers (WPA) is how much this player's balls actually moved their team's chances of winning the match. We estimate that chance before and after every ball from the score, balls left and wickets in hand; the batter gets the change and the bowler gets the reverse. A total can pass +100%: if partners keep falling and dragging win odds back down while one player repeatedly pulls the team back into the game, their individual swings can add up past +100%. It reads the state of the game, not the size of the occasion, so a final counts like any other match. Runs Added instead counts runs against an average player, whether or not they affected the result.",
    ra: "Runs Added counts the runs a player added with the bat and saved with the ball against an average player in the same situations, whether or not they affected the result. Thrillers (WPA) instead measures how far a player moved their team's chance of winning, and Greatest Matches (Balanced) blends the two.",
  };
  const MODES = {combined: 'Combined', bat: 'Batting', bowl: 'Bowling'};
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const signed = (v) => WB.signed(Math.abs(v) < 0.05 ? 0 : v, 1) + METRICS[metric].unit;
  const tone = (v) => v >= 0.05 ? 'si-up' : v <= -0.05 ? 'si-down' : '';
  const int = d3.format(',d');
  const day = (s) => { const [y, m, d] = s.split('-'); return `${+d} ${MONTHS[m - 1]} ${y}`; };
  const DRAWS = ['si_board', 'si_pick', 'si_profile'];
  const redraw = () => DRAWS.forEach((n) => dash.draw(n));
  WB.more.push(...DRAWS);

  let mode = 'combined', metric = 'bal', tab = 'best';
  const chosen = {};   // format -> the player picked for the match-by-match record
  let marked = null;   // a match clicked in the leaderboard, flagged on that player's strip

  // ---------- data ----------
  let cache = null;
  // One entry per player per match under the filters, holding the batting and/or bowling row.
  function appearances(ML) {
    const key = WB.fmt + '|' + JSON.stringify(WB.F);
    if (cache && cache.key === key) return cache.list;
    const all = new Map();
    const add = (rows, c, side) => rows.forEach((r) => {
      if (!WB.pass(ML, r, c)) return;
      const id = r[c.p] * 100000 + r[c.m];
      let a = all.get(id);
      if (!a) { a = {id, p: r[c.p], m: r[c.m], t: r[c.t], o: r[c.o], bat: null, bowl: null}; all.set(id, a); }
      a[side] = r;
    });
    add(ML.bat, ML.bc, 'bat');
    add(ML.bowl, ML.wc, 'bowl');
    const date = (a) => ML.M[a.m][ML.mc.date];
    const list = [...all.values()].sort((a, b) => date(a).localeCompare(date(b)) || a.m - b.m);
    cache = {key, list};
    return list;
  }
  // The matches that count in this mode, oldest first, each with its Match Impact in the chosen measure (`v`) and, on
  // every row, the Runs Added (`ra`) and WPA (`wpa`, null when the match had no result) behind it.
  function entries(ML) {
    const list = appearances(ML), view = mode + '|' + metric;
    if (cache.view !== view) {
      cache.view = view;
      // One side's (batting or bowling) value in the chosen measure, or null if it doesn't count. Balanced and WPA need a
      // result; Runs Added doesn't.
      const side = (row, c) => {
        const ra = row[c.v], w = row[c.wpa] === undefined ? null : row[c.wpa];
        if (ra == null || (metric !== 'ra' && w == null)) return null;
        return {v: metric === 'bal' ? balanced(ra, w) : metric === 'wpa' ? w : ra, ra, w};
      };
      cache.entries = list.filter((a) => mode === 'combined' || a[mode]).map((a) => {
        const b = mode !== 'bowl' && a.bat ? side(a.bat, ML.bc) : null, w = mode !== 'bat' && a.bowl ? side(a.bowl, ML.wc) : null;
        const sides = [b, w].filter(Boolean);
        if (!sides.length) return null;   // a match with no result has no WPA
        const sum = (k) => sides.reduce((t, x) => t + (x[k] || 0), 0);
        return {a, bat: b ? b.v : null, bowl: w ? w.v : null, v: sum('v'), ra: sum('ra'),
          wpa: sides.some((x) => x.w != null) ? sum('w') : null};
      }).filter(Boolean);
    }
    return cache.entries;
  }
  function state() {
    const g = dash.data('ml_' + WB.fmt), ML = WB.ml();
    if (g.status === 'error') return {error: true};
    if (!ML) return {};
    // data exported without WPA falls back to Runs Added
    const missing = ML.bc.wpa === undefined || ML.wc.wpa === undefined;
    $('#si-metric-row').hidden = missing;
    if (missing) metric = 'ra';
    $('#si-intro').textContent = METRICS[metric].intro;
    const rows = entries(ML);
    return {ML, rows};
  }
  function ready(el, s) {
    if (s.ML) { el.classList.remove('dash-skeleton'); return true; }
    if (s.error) { el.classList.remove('dash-skeleton'); el.textContent = "Couldn't load the match data."; return false; }
    el.classList.add('dash-skeleton'); el.replaceChildren(); return false;
  }
  // The player whose record is shown: the one picked, else Kohli (Bumrah for bowling), else whoever tops the list.
  function current(s) {
    if (chosen[WB.fmt]) return chosen[WB.fmt];
    const want = mode === 'bowl' ? 'JJ Bumrah' : 'V Kohli';
    const p = s.ML.players.indexOf(want);
    if (s.rows.some((e) => e.a.p === p)) return want;
    const best = d3.greatest(s.rows, (e) => e.v);
    return best ? s.ML.players[best.a.p] : null;
  }

  // ---------- words for one match ----------
  function facts(ML, e) {
    const a = e.a, m = ML.M[a.m], mc = ML.mc, parts = [];
    if (e.bat !== null) parts.push(`${a.bat[ML.bc.runs]}${a.bat[ML.bc.outs] ? '' : '*'} (${a.bat[ML.bc.balls]})`);
    if (e.bowl !== null) parts.push(`${a.bowl[ML.wc.wkts]}/${a.bowl[ML.wc.conc]}`);
    return {player: ML.players[a.p], team: ML.teams[a.t] || '', opp: ML.teams[a.o] || 'unknown', date: day(m[mc.date]),
      place: m[mc.place], event: m[mc.event], figures: parts.join(' · ')};
  }
  const split = (e) => e.bat !== null && e.bowl !== null ? `Bat ${signed(e.bat)} · Ball ${signed(e.bowl)}` : '';
  // Both ingredients of a match, whichever measure ranks it, so it's clear why it sits where it does.
  const num = (v, unit) => WB.signed(Math.abs(v) < 0.05 ? 0 : v, 1) + unit;
  const both = (e) => `Runs Added ${num(e.ra, '')}` + (e.wpa !== null ? ` · WPA ${num(e.wpa, '%')}` : '');

  // ---------- list rows (leaderboard and the player's best / toughest) ----------
  const span = (cls, text) => { const x = document.createElement('span'); x.className = cls; if (text != null) x.textContent = text; return x; };
  function scaleFor(list) {
    const [lo, hi] = d3.extent([0, ...list.map((e) => e.v)]);
    const x = d3.scaleLinear().domain([lo, hi === lo ? lo + 1 : hi]);
    return (v) => 100 * x(v);
  }
  function lollipop(e, pct) {
    const track = span('si-lolli');
    track.setAttribute('aria-hidden', 'true');
    const zero = pct(0), end = pct(e.v);
    const axis = span('si-zero'); axis.style.left = zero + '%';
    const stem = span('si-stem ' + tone(e.v)); stem.style.left = Math.min(zero, end) + '%'; stem.style.width = Math.abs(end - zero) + '%';
    const dot = span('si-head ' + tone(e.v)); dot.style.left = end + '%';
    track.append(axis, stem, dot);
    return track;
  }
  function matchRow(ML, e, rank, pct, withName, row) {
    const f = facts(ML, e);
    const who = span('si-who'), top = document.createElement('strong'), meta = document.createElement('small');
    top.textContent = withName ? f.player : 'v ' + f.opp;
    meta.textContent = (withName ? `v ${f.opp} · ` : '') + `${f.place} · ${f.date}`;
    who.append(top, meta);
    const fig = span('si-fig', f.figures);
    [both(e), split(e)].filter(Boolean).forEach((t) => fig.append(Object.assign(document.createElement('small'), {textContent: t})));
    row.append(span('si-rank', String(rank)), who, fig, lollipop(e, pct), span('si-val ' + tone(e.v), signed(e.v)));
    row.title = [`${f.team} v ${f.opp}${f.event ? ' · ' + f.event : ''}`, `${METRICS[metric].noun} ${signed(e.v)}`, both(e), split(e)].filter(Boolean).join('\n');
    return row;
  }

  // ---------- greatest single matches ----------
  dash.draw('si_board', (el) => {
    const s = state();
    $('#si-board-title').textContent = {combined: 'Greatest single matches', bat: 'Greatest single innings', bowl: 'Greatest bowling spells'}[mode];
    if (!ready(el, s)) return;
    el.replaceChildren();
    const best = s.rows.slice().sort((a, b) => b.v - a.v).slice(0, TOP);
    if (!best.length) { el.textContent = 'No matches fit these filters.'; return; }
    const pct = scaleFor(best), who = current(s);
    el.append(...best.map((e, i) => {
      // A div, not a <button>: the player's name inside can be highlighted and copied.
      const li = document.createElement('li'), button = document.createElement('div');
      const name = s.ML.players[e.a.p];
      button.className = 'si-row si-named' + (name === who ? ' is-selected' : '');
      matchRow(s.ML, e, i + 1, pct, true, button);
      const open = () => {
        // the side of the game that earned most of it decides which of the page's charts follow
        const side = mode !== 'combined' ? mode : (e.bowl ?? -Infinity) > (e.bat ?? -Infinity) ? 'bowl' : 'bat';
        marked = e.a.id;
        WB.selectPlayer(side, name);
        el.children[i]?.firstChild.focus({preventScroll: true});
        status.replaceChildren(`${name} is selected. `);
        const go = document.createElement('a');
        go.href = '#si-profile'; go.textContent = 'See their match-by-match record in Player Lab →';
        status.append(go);
      };
      dash.pressable(button, open, 'button');
      button.addEventListener('click', () => {
        if (window.getSelection && window.getSelection().toString().trim()) return;
        open();
      });
      li.append(button);
      return li;
    }));
  });

  // ---------- player menu ----------
  dash.draw('si_pick', (sel) => {
    const s = state();
    if (!s.ML) { sel.disabled = true; sel.replaceChildren(new Option(s.error ? 'Data unavailable' : 'Loading…', '')); return; }
    const who = current(s);
    const names = [...new Set(s.rows.map((e) => s.ML.players[e.a.p]))];
    if (who && !names.includes(who)) names.push(who);
    names.sort((a, b) => a.localeCompare(b));
    sel.disabled = !names.length;
    sel.replaceChildren(...names.map((n) => new Option(n, n)));
    if (who) sel.value = who;
  });

  // ---------- one player, match by match ----------
  function tile(label, value, note, cls) {
    const box = document.createElement('div');
    box.className = 'si-stat';
    const v = document.createElement('strong'); v.textContent = value; if (cls) v.className = cls;
    box.append(span('si-stat-label', label), v, span('si-stat-note', note));
    return box;
  }

  function strip(el, ML, mine, who) {
    const W = el.clientWidth, H = 170, big = METRICS[metric].big[WB.fmt], unit = METRICS[metric].unit;
    const svg = d3.select(el).append('svg').attr('width', W).attr('height', H).attr('tabindex', 0).attr('role', 'img')
      .attr('aria-label', `${who}: ${METRICS[metric].noun} in ${mine.length} matches, oldest to newest. Left and right arrow keys step through them.`);
    const m = {t: 12, r: 4, b: 22, l: WB.marginFor(svg, ['+100' + unit]) + 8};
    const [lo, hi] = d3.extent(mine, (e) => e.v);
    const y = d3.scaleLinear().domain([Math.min(lo, -big / 2), Math.max(hi, big * 1.15)]).nice(8).range([H - m.b, m.t]);
    // A short record keeps slim bars from the left instead of stretching across the card.
    const step = Math.min(16, (W - m.l - m.r) / mine.length);
    const width = step > 3 ? step - 1 : Math.max(1, step * 0.85);
    const x = (i) => m.l + i * step;
    const plotW = step * mine.length;
    svg.append('g').attr('class', 'tc-grid').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickSize(-(W - m.l - m.r)).tickFormat(''));
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat((v) => (v > 0 ? '+' + v : String(v)) + unit));
    svg.append('g').selectAll('rect').data(mine).join('rect')
      .attr('x', (_, i) => x(i)).attr('width', width)
      .attr('y', (e) => Math.min(y(0), y(e.v))).attr('height', (e) => Math.max(1, Math.abs(y(e.v) - y(0))))
      .attr('class', (e) => e.v >= 0 ? 'si-bar-up' : 'si-bar-down');
    svg.append('line').attr('class', 'wb-ref').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(0)).attr('y2', y(0));
    svg.append('line').attr('class', 'wb-diag').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(big)).attr('y2', y(big));
    // a year label under each season's first match, where it has room
    let edge = -Infinity;
    mine.forEach((e, i) => {
      const year = ML.M[e.a.m][ML.mc.year];
      if (i && ML.M[mine[i - 1].a.m][ML.mc.year] === year) return;
      const left = Math.min(x(i), W - 34);
      if (left < edge) return;
      edge = left + 40;
      svg.append('text').attr('class', 'tc-axlab').attr('x', left).attr('y', H - 6).text(year);
    });
    const flag = mine.findIndex((e) => e.a.id === marked);
    if (flag >= 0) svg.append('path').attr('class', 'si-flag').attr('d', `M${x(flag) + width / 2 - 5},1h10l-5,8z`);

    const cursor = svg.append('rect').attr('class', 'si-cursor').attr('y', m.t).attr('height', H - m.t - m.b)
      .attr('width', Math.max(2, width)).style('display', 'none');
    const tip = WB.tip(el);
    let at = -1;
    const show = (i) => {
      at = Math.max(0, Math.min(mine.length - 1, i));
      const e = mine[at], f = facts(ML, e);
      cursor.attr('x', x(at)).style('display', null);
      WB.showTip(el, tip, [`${signed(e.v)} · ${f.figures}`, `v ${f.opp} · ${f.date}`, f.place, both(e), split(e),
        `Match ${at + 1} of ${mine.length}`].filter(Boolean), x(at), y(Math.max(0, e.v)));
    };
    const hide = () => { tip.hidden = true; cursor.style('display', 'none'); };
    const point = (ev) => { const [px] = d3.pointer(ev); if (px >= m.l && px <= m.l + plotW + 2) show(Math.floor((px - m.l) / step)); };
    svg.on('pointermove', point).on('pointerdown', point)
      .on('pointerleave', (ev) => { if (ev.pointerType === 'mouse') hide(); })
      .on('blur', hide)
      .on('keydown', (ev) => {
        const jump = {ArrowLeft: -1, ArrowRight: 1, Home: -Infinity, End: Infinity}[ev.key];
        if (ev.key === 'Escape') { hide(); return; }
        if (jump === undefined) return;
        ev.preventDefault();
        show(at < 0 && Number.isFinite(jump) ? (jump < 0 ? mine.length - 1 : 0) : at + jump);
      });
  }

  dash.draw('si_profile', (el) => {
    const s = state();
    if (!ready(el, s)) return;
    el.replaceChildren();
    const who = current(s);
    if (!who) { el.textContent = 'No matches fit these filters.'; return; }
    const p = s.ML.players.indexOf(who), mine = s.rows.filter((e) => e.a.p === p);
    const kind = mode === 'bat' ? 'batting' : mode === 'bowl' ? 'bowling' : '';
    if (!mine.length) { el.textContent = `No ${kind ? kind + ' ' : ''}matches for ${who} under these filters. Pick another player above.`; return; }

    const big = METRICS[metric].big[WB.fmt], unit = METRICS[metric].unit, n = mine.length;
    const up = mine.filter((e) => e.v > 0).length, won = mine.filter((e) => e.v >= big).length;
    const top = d3.greatest(mine, (e) => e.v), tf = facts(s.ML, top);
    const stats = document.createElement('div');
    stats.className = 'si-stats';
    stats.append(
      tile('Positive Impact %', Math.round(100 * up / n) + '%', `${int(up)} of ${int(n)} ${n === 1 ? 'match' : 'matches'} ${METRICS[metric].better}`),
      tile('Match-Winner %', Math.round(100 * won / n) + '%', `${int(won)} ${won === 1 ? 'match' : 'matches'} worth +${big}${unit === '%' ? unit : metric === 'ra' ? ' runs' : ''} or more`),
      tile('Best Match', signed(top.v), `${tf.figures} v ${tf.opp}, ${tf.date}`, tone(top.v)));
    el.append(stats);
    if (n < FEW) el.append(Object.assign(document.createElement('p'), {className: 'tc-note', textContent: `Only ${n} ${n === 1 ? 'match' : 'matches'} here, so read these percentages with care.`}));

    const h = document.createElement('h4');
    h.className = 'wb-h4'; h.textContent = 'Every match, oldest to newest';
    const key = document.createElement('p');
    key.className = 'tc-note';
    key.textContent = `${metric === 'ra' ? 'Green bars are above average, red below.' : metric === 'wpa' ? "Green bars raised their team's chances, red lowered them." : 'Green bars are matches that helped their team, red matches that hurt it.'} The dashed line is +${big}${unit}. Hover or tap a bar for the match.`;
    const chart = document.createElement('div');
    chart.className = 'tc-chart si-strip';
    el.append(h, key, chart);
    strip(chart, s.ML, mine, who);

    // best five and toughest five
    const tabs = document.createElement('div');
    tabs.className = 'tc-seg si-tabs si-five'; tabs.setAttribute('role', 'group'); tabs.setAttribute('aria-label', 'Which matches to list');
    const sorted = mine.slice().sort((a, b) => b.v - a.v), show = Math.min(5, n);
    const lists = {best: sorted.slice(0, show), worst: sorted.slice(-show).reverse()};
    const pct = scaleFor(lists[tab]);
    [['best', 'Top 5 greatest'], ['worst', '5 toughest']].forEach(([id, label]) => {
      const b = document.createElement('button');
      b.type = 'button'; b.textContent = label; b.setAttribute('aria-pressed', String(tab === id));
      b.addEventListener('click', () => {
        tab = id; dash.draw('si_profile');
        $('.si-five [aria-pressed="true"]')?.focus({preventScroll: true});
      });
      tabs.append(b);
    });
    const list = document.createElement('ol');
    list.className = 'si-list';
    list.append(...lists[tab].map((e, i) => {
      const li = document.createElement('li'), row = document.createElement('div');
      row.className = 'si-row';
      li.append(matchRow(s.ML, e, i + 1, pct, false, row));
      return li;
    }));
    el.append(tabs, list);
  });

  // ---------- the "?" beside the measure ----------
  const help = $('#si-help'), pop = document.createElement('div');
  pop.className = 'metric-popover'; pop.id = 'si-pop'; pop.setAttribute('role', 'tooltip'); pop.hidden = true;
  document.body.append(pop);
  const hide = () => { pop.hidden = true; help.setAttribute('aria-expanded', 'false'); help.removeAttribute('aria-describedby'); };
  const show = () => {
    pop.textContent = HELPS[metric];
    pop.hidden = false;
    help.setAttribute('aria-expanded', 'true'); help.setAttribute('aria-describedby', pop.id);
    const r = help.getBoundingClientRect();
    pop.style.left = Math.max(8, Math.min(innerWidth - pop.offsetWidth - 8, r.left)) + 'px';
    pop.style.top = Math.max(8, Math.min(innerHeight - pop.offsetHeight - 8, r.bottom + 8)) + 'px';
  };
  let openOnPress = false;
  help.onpointerdown = () => { openOnPress = !pop.hidden; };
  help.onclick = (e) => { e.preventDefault(); if (openOnPress && e.pointerType !== 'mouse') hide(); else show(); openOnPress = false; };
  help.onpointerenter = (e) => { if (e.pointerType === 'mouse') show(); };
  help.onpointerleave = (e) => { if (e.pointerType === 'mouse' && document.activeElement !== help) hide(); };
  help.onfocus = show; help.onblur = hide;
  document.addEventListener('click', (e) => { if (e.target !== help) hide(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hide(); });
  window.addEventListener('scroll', hide, true);

  // ---------- controls ----------
  // The measure and batting/bowling toggles sit with the greatest matches and again on the match-by-match card;
  // pressing either set updates both.
  document.querySelectorAll('[data-si-metric]').forEach((b) => b.addEventListener('click', () => {
    metric = b.dataset.siMetric;
    help.setAttribute('aria-label', 'Explain ' + METRICS[metric].label);
    document.querySelectorAll('[data-si-metric]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    status.textContent = '';
    redraw();
  }));
  document.querySelectorAll('[data-si-mode]').forEach((b) => b.addEventListener('click', () => {
    mode = b.dataset.siMode;
    document.querySelectorAll('[data-si-mode]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    $('#si-board-card').dataset.mode = MODES[mode];
    status.textContent = '';
    redraw();
  }));
  $('#si-player').addEventListener('change', (e) => { chosen[WB.fmt] = e.target.value; marked = null; redraw(); });
  document.querySelectorAll('[data-fmt]').forEach((b) => b.addEventListener('click', () => { marked = null; status.textContent = ''; }));
  // Follow a player picked anywhere else on the page.
  const follow = (name) => { chosen[WB.fmt] = name; redraw(); };
  const select0 = WB.selectPlayer;
  WB.selectPlayer = (role, name) => { select0(role, name); follow(name); };
  document.addEventListener('change', (e) => {
    if (e.target.matches('[data-draw="bt_pick"], [data-draw="wt_pick"], #phase-player')) { marked = null; follow(e.target.value); }
  });
})();
