/* Interactive graphics for the Tests page. The match filters and tables live in the page template. */
(() => {
  const $ = (selector) => document.querySelector(selector);
  const roles = {
    bat: {source: 'xbat', years: 'xyears', min: 300, plus: 'Bat+', key: 'bat_plus',
      x: 'survival_plus', y: 'scoring_plus', xLabel: 'Survival+', yLabel: 'Scoring+',
      count: 'outs', countLabel: 'dismissals', top: 'top7_ball_pct', topLabel: 'Balls faced in top seven',
      quadrants: ['Destroyers', 'Complete greats', 'Below expectation', 'Walls']},
    bowl: {source: 'xbowl', years: 'xbowlyears', min: 600, plus: 'Bowl+', key: 'bowl_plus',
      x: 'wkts_plus', y: 'econ_plus', xLabel: 'Wkts+', yLabel: 'Econ+',
      count: 'wkts', countLabel: 'wickets', top: 'top7_wkt_pct', topLabel: 'Wickets of top-seven batters',
      quadrants: ['Containers', 'Unplayable', 'Below expectation', 'Strike bowlers']}
  };
  const defaults = {
    bat: ['JE Root', 'SPD Smith', 'V Kohli', 'KS Williamson'],
    bowl: ['JJ Bumrah', 'DW Steyn', 'PJ Cummins', 'R Ashwin']
  };
  const comparison = {bat: [...defaults.bat], bowl: [...defaults.bowl]};
  const comparisonLimit = 8;
  const comparisonColors = d3.range(comparisonLimit).map((i) => 'var(--cmp-' + (i + 1) + ')');
  const comparisonPatterns = [null, '7 3', '2 3', '10 4', '7 3 2 3', '12 3 2 3', '4 4', '10 4 2 4 2 4'];
  const partialLabel = 'Partial career (2001+ only)';
  const spotlight = $('#spotlight-search');
  const career = $('#career-controls');
  let selection = {role: 'bat', player: 'JE Root'};
  const int = d3.format(',d');
  const one = d3.format('.1f');
  const two = d3.format('.2f');
  const surname = (name) => name.replace(/^(?:Sir\s+)?(?:[A-Z]{1,4}\.?\s+)+(?=\S)/, '');
  const historicalNames = {
    'Mehidy Hasan Miraz': 'Mehedi Hasan Miraz', 'Noman Ali': 'Nauman Ali',
    'INT Seales': 'JNT Seales', 'Taskin Anmed': 'Taskin Ahmed', 'M Muralidaran': 'M Muralitharan'
  };
  const canonicalName = (name) => historicalNames[name] || name;
  const commonNames = {
    bradman: 'DG Bradman', 'don bradman': 'DG Bradman', 'donald bradman': 'DG Bradman',
    sobers: 'GS Sobers', 'garfield sobers': 'GS Sobers', 'garry sobers': 'GS Sobers',
    marshall: 'MD Marshall', 'malcolm marshall': 'MD Marshall',
    hadlee: 'Sir RJ Hadlee', 'richard hadlee': 'Sir RJ Hadlee', barnes: 'SF Barnes', 'sydney barnes': 'SF Barnes',
    'sachin tendulkar': 'SR Tendulkar', 'brian lara': 'BC Lara', warne: 'SK Warne', 'shane warne': 'SK Warne',
    'glenn mcgrath': 'GD McGrath', muralitharan: 'M Muralitharan', muralidaran: 'M Muralitharan',
    'muttiah muralitharan': 'M Muralitharan'
  };
  const cohort = (role) => TC.get(roles[role].source);
  const sample = (r, role) => int(r.balls) + ' balls · ' + int(r[roles[role].count]) + ' ' +
    roles[role].countLabel + ' · ' + int(r.tests) + ' Tests';
  const playerDetails = (r, role) => {
    const metric = roles[role];
    return [r.player, metric.plus + ' ' + one(r[metric.key]), sample(r, role)];
  };

  function chart(el, height, label) {
    el.replaceChildren();
    return d3.select(el).append('svg').attr('width', el.clientWidth).attr('height', height)
      .attr('role', 'group').attr('aria-label', label)
      .attr('aria-description', 'Use arrow keys to move between marks.');
  }

  function axisText(svg, value, x, y, anchor = 'middle', className = 'tc-axlab') {
    return svg.append('text').attr('class', className).attr('x', x).attr('y', y)
      .attr('text-anchor', anchor).text(value);
  }

  function axes(svg, width, height, m, x, y, labels, tickX, tickY) {
    const horizontal = d3.axisBottom(x).ticks(Math.max(2, Math.floor(width / 78)));
    const vertical = d3.axisLeft(y).ticks(5);
    if (tickX) horizontal.tickFormat(tickX);
    if (tickY) vertical.tickFormat(tickY);
    svg.append('g').attr('class', 'tc-grid').attr('transform', 'translate(' + m.l + ',0)')
      .call(d3.axisLeft(y).ticks(5).tickSize(-(width - m.l - m.r)).tickFormat(''));
    svg.append('g').attr('transform', 'translate(' + m.l + ',0)').call(vertical);
    svg.append('g').attr('transform', 'translate(0,' + (height - m.b) + ')').call(horizontal);
    axisText(svg, labels[0], (m.l + width - m.r) / 2, height - 4);
    axisText(svg, labels[1], m.l, 13, 'start');
  }

  function line(svg, x1, y1, x2, y2, className) {
    return svg.append('line').attr('class', className).attr('x1', x1).attr('y1', y1)
      .attr('x2', x2).attr('y2', y2);
  }

  TC.chartTarget = (mark, el, tip, details, point, activate) => {
    const svg = mark.node().ownerSVGElement;
    const show = () => TC.showTip(el, tip, details(), ...point());
    mark.attr('tabindex', svg.querySelector('[tabindex="0"]') ? -1 : 0)
      .attr('role', activate ? 'button' : 'img')
      .attr('aria-label', details(false).join('. '))
      .on('pointerenter', show).on('focus', function () {
        svg.querySelector('[tabindex="0"]')?.setAttribute('tabindex', -1);
        this.setAttribute('tabindex', 0);
        show();
      })
      .on('pointerleave blur', () => { tip.hidden = true; })
      .on('keydown', (event) => {
        if (event.key === 'Escape') tip.hidden = true;
        const step = {ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1}[event.key];
        if (step) {
          event.preventDefault();
          const targets = [...svg.querySelectorAll('[tabindex]')];
          const index = targets.indexOf(mark.node());
          targets[(index + step + targets.length) % targets.length]?.focus({preventScroll: true});
        }
        if (activate && ['Enter', ' '].includes(event.key)) {
          event.preventDefault();
          activate();
        }
      }).on('click', () => {
        show();
        if (activate) activate();
      });
  };

  const redrawSelection = ['spotlight', 'bat_average', 'bowl_average', 'model_distribution', 'bat_scatter',
    'bowl_scatter', 'pace_spin', 'innings_scatter', 'career_chart', 'conditions_chart', 'conditions_note', 'era_movement', 'era_volume', 'geo_travel', 'geo_travel_note'];
  TC.selectionFor = (role) => selection?.role === role ? selection.player : null;
  TC.playerMark = (node, role, player) => {
    node.dataset.vizPlayer = canonicalName(player);
    node.dataset.vizRole = role;
    node.classList.toggle('viz-selected', TC.selectionFor(role) === node.dataset.vizPlayer);
  };

  let hoveredSeries, focusedSeries;
  const seriesNode = (node) => node?.closest?.('[data-focus-player]');
  TC.comparisonColors = comparisonColors;
  TC.comparisonMark = (node, player) => { node.dataset.focusPlayer = player; };
  TC.refreshComparisonFocus = () => {
    const active = [hoveredSeries, focusedSeries].find((node) => node?.isConnected)?.dataset.focusPlayer;
    document.querySelectorAll('[data-focus-player]').forEach((node) => {
      const matches = active && node.dataset.focusPlayer === active;
      node.classList.toggle('viz-series-focused', Boolean(matches));
      node.classList.toggle('viz-series-muted', Boolean(active && !matches));
    });
  };
  for (const [eventName, incoming] of [['pointerover', true], ['pointerout', false], ['focusin', true], ['focusout', false]]) {
    document.addEventListener(eventName, (event) => {
      const node = seriesNode(event.target), other = seriesNode(event.relatedTarget);
      if (node === other) return;
      const next = incoming ? node : other;
      if (eventName.startsWith('pointer')) hoveredSeries = next;
      else focusedSeries = next;
      TC.refreshComparisonFocus();
    });
  }
  function updateSelection() {
    document.querySelectorAll('.viz-map-search').forEach((form) => {
      form.elements.player.value = '';
      form.querySelector('[role="status"]').textContent = '';
    });
    document.querySelectorAll('[data-viz-player]').forEach((node) => {
      node.classList.toggle('viz-selected', TC.selectionFor(node.dataset.vizRole) === node.dataset.vizPlayer);
    });
    redrawSelection.forEach((name) => dash.draw(name));
  }

  TC.selectPlayer = (role, player) => {
    const name = canonicalName(player);
    if (selection?.role === role && selection.player === name) return;
    const focused = document.activeElement;
    const drawing = focused?.closest('[data-draw]');
    const focusMark = focused?.closest('[data-viz-player]');
    selection = {role, player: name};
    spotlight.elements.discipline.value = role;
    spotlight.elements.player.value = name;
    $('#spotlight-feedback').textContent = name + ' selected.';
    updateSelection();
    if (!focused?.isConnected && drawing && focusMark) {
      const marks = [...drawing.querySelectorAll('[data-viz-player]')].filter((node) =>
        node.dataset.vizPlayer === focusMark.dataset.vizPlayer && node.dataset.vizRole === focusMark.dataset.vizRole);
      const match = marks.find((node) => node.getAttribute('aria-label') === focusMark.getAttribute('aria-label')) || marks[0];
      const target = match?.matches('[tabindex]') ? match : match?.querySelector('button');
      target?.focus({preventScroll: true});
    }
  };

  function findName(names, query) {
    const text = query.trim().toLowerCase().replace(/\s+/g, ' ');
    if (!text) return null;
    const exact = names.find((name) => name.toLowerCase() === text);
    if (exact) return exact;
    const common = Object.hasOwn(commonNames, text) ? commonNames[text] : null;
    if (common) return names.find((name) => canonicalName(name) === common) || null;
    const partial = names.filter((name) => name.toLowerCase().includes(text));
    return partial.length === 1 ? partial[0] : null;
  }
  TC.findPlayer = findName;

  let historySources, history;
  function historicalCareers() {
    const sources = ['alltime', 'alltimebowl'].map((source) => TC.get(source).data);
    if (!historySources || sources.some((source, i) => source !== historySources[i])) {
      historySources = sources;
      history = d3.rollup(sources.flat(),
        (rows) => ({first: d3.min(rows, (r) => r.first), last: d3.max(rows, (r) => r.last)}),
        (r) => canonicalName(r.player));
    }
    return history;
  }
  function partialCareer(player) {
    const row = historicalCareers().get(player);
    return row?.first < 2006 && row.last >= 2001;
  }
  TC.coverageHint = (query) => {
    if (query.trim().length < 3) return '';
    const records = historicalCareers();
    const name = findName([...records.keys()], query);
    const years = records.get(name);
    return years?.last < 2001
      ? name + ' (' + years.first + '–' + years.last + ') falls outside the 2001–2026 ball-by-ball window. Explore this career in the All-Time player map above.'
      : '';
  };

  TC.followTableSearch = (id, query) => {
    const sources = {at: 'alltime', ab: 'alltimebowl', xb: 'xbat', xw: 'xbowl'};
    if (id === 'xb' || id === 'xw') $('#' + id + '-search-note').textContent = TC.coverageHint(query);
    const player = findName(TC.get(sources[id]).data.map((r) => r.player), query);
    if (player) TC.selectPlayer(id === 'at' || id === 'xb' ? 'bat' : 'bowl', player);
  };

  const percentile = (rows, key, value) => {
    const peers = rows.filter((r) => Number.isFinite(r[key]));
    const lower = peers.filter((r) => r[key] < value).length;
    const tied = peers.filter((r) => r[key] === value).length;
    return {rank: Math.round(100 * (lower + 0.5 * tied) / peers.length), size: peers.length};
  };
  const ordinal = (n) => {
    const tens = n % 100;
    return n + (tens >= 11 && tens <= 13 ? 'th' : ({1: 'st', 2: 'nd', 3: 'rd'}[n % 10] || 'th'));
  };

  function refreshSpotlightNames() {
    const role = spotlight.elements.discipline.value;
    d3.select('#test-player-names').selectAll('option').data(careerNames(role), (d) => d)
      .join('option').attr('value', (d) => d);
  }

  spotlight.elements.player.value = selection.player;
  spotlight.elements.discipline.addEventListener('change', () => {
    refreshSpotlightNames();
    const role = spotlight.elements.discipline.value;
    const name = findName(careerNames(role), spotlight.elements.player.value);
    if (name) TC.selectPlayer(role, name);
  });
  spotlight.elements.player.addEventListener('input', () => {
    $('#spotlight-feedback').textContent = TC.coverageHint(spotlight.elements.player.value);
  });
  spotlight.addEventListener('submit', (event) => {
    event.preventDefault();
    const role = spotlight.elements.discipline.value;
    const player = findName(careerNames(role), spotlight.elements.player.value);
    if (player) TC.selectPlayer(role, player);
    else $('#spotlight-feedback').textContent = TC.coverageHint(spotlight.elements.player.value) || 'Choose a player from the search suggestions.';
  });
  $('#spotlight-clear').addEventListener('click', () => {
    selection = null;
    spotlight.elements.player.value = '';
    $('#spotlight-feedback').textContent = 'Spotlight cleared.';
    updateSelection();
    spotlight.elements.player.focus();
  });

  dash.draw('intro_state', (el) => {
    const states = ['alltime', 'alltimebowl', 'ml'].map((id) => TC.get(id).status);
    const loaded = states.every((state) => state === 'ok');
    el.hidden = loaded || states.includes('error');
    $('.tc-lede').hidden = !loaded;
  });

  dash.draw('spotlight', (el) => {
    refreshSpotlightNames();
    const add = $('#spotlight-add');
    const clear = $('#spotlight-clear');
    clear.disabled = !selection;
    add.disabled = true;
    if (!TC.ready(el, TC.get('ml'))) return;
    el.replaceChildren();
    if (!selection) { el.textContent = 'Select a player from a chart, table or search.'; return; }
    const {role, player} = selection;
    const metric = roles[role];
    const peers = cohort(role).data;
    const row = peers.find((r) => r.player === player);
    const hasRecords = TC.get(metric.years, true).data.some((r) => r.player === player);
    const output = d3.select(el);
    add.disabled = !hasRecords;
    output.append('p').attr('class', 'viz-spotlight-name').text(player);
    if (hasRecords && partialCareer(player)) output.append('span').attr('class', 'viz-coverage-badge').text(partialLabel);
    output.append('p').attr('class', 'tc-note').text(row
      ? row.team + ' · ' + row.span + ' · ' + sample(row, role)
      : hasRecords ? 'Ball-by-ball records are available. This player is outside the current qualifying cohort.'
        : TC.coverageHint(player) || 'No ball-by-ball record for this player in the selected discipline.');
    // KPI tiles on the left, the pace/spin breakdown on the right (stacked on narrow screens).
    const body = output.append('div').attr('class', 'viz-spotlight-body');
    if (row) {
      const metrics = [[metric.key, metric.plus], [metric.x, metric.xLabel], [metric.y, metric.yLabel],
        ['match_factor', 'Match factor'], [metric.top, metric.topLabel]];
      const grid = body.append('dl').attr('class', 'viz-percentiles');
      metrics.forEach(([key, label]) => {
        const share = key === metric.top;
        const tile = grid.append('div').classed('viz-share', share);
        const value = row[key];
        tile.append('dt').text(label);
        const card = tile.append('dd');
        if (!Number.isFinite(value)) { card.text('Unavailable'); return; }
        const display = key === 'match_factor' ? two(value) + '×' : one(value) + (share ? '%' : '');
        card.append('strong').text(display);
        if (key === 'top7_ball_pct' && one(value) === '100.0') {
          card.append('small').text('All balls in top 7');
          return;
        }
        const rank = percentile(peers, key, value);
        // A share is already a percentage, so a percentile bar beside it would contradict the headline.
        if (!share) {
          card.append('span').attr('class', 'viz-percentile-track').attr('aria-hidden', 'true')
            .append('i').style('width', rank.rank + '%');
        }
        card.append('small').text(ordinal(rank.rank) + ' pct · ' + rank.size + ' players');
      });
    }
    if (role === 'bat') drawStyleSplit(body, battingStyles().get(player));
    if (row) output.append('p').attr('class', 'tc-note').text(
      'Percentiles (pct) use the current qualifying cohort. Top-seven share describes role or opposition faced.');
    drawSpotlightSplits(output, role, player);
  });

  dash.draw('era_chart', (el) => {
    const data = TC.get('era');
    if (!TC.ready(el, data)) return;
    const years = d3.index(data.data, (r) => r.year);
    const domain = d3.extent(data.data, (r) => r.year);
    const rows = d3.range(domain[0], domain[1] + 1).map((year) => years.get(year) || {year});
    const w = el.clientWidth, h = 244, m = {t: 45, r: 16, b: 39, l: 38};
    const x = d3.scaleLinear(domain, [m.l, w - m.r]);
    const y = d3.scaleLinear([10, d3.max(data.data, (r) => Math.max(r.raw, r.runs_per_wicket)) + 2],
      [h - m.b, m.t]).nice();
    const svg = chart(el, h, 'Runs per wicket by calendar year, 1877–2026');
    axes(svg, w, h, m, x, y, ['Calendar year', 'Runs per wicket'], d3.format('d'));
    for (const [start, end, label] of [[1914, 1920, 'WWI'], [1939, 1946, 'WWII']]) {
      svg.append('rect').attr('class', 'viz-baseline-band').attr('x', x(start)).attr('y', m.t)
        .attr('width', x(end) - x(start)).attr('height', h - m.t - m.b);
      axisText(svg, label, x((start + end) / 2), m.t - 5);
    }
    const path = d3.line().defined((r) => Number.isFinite(r.runs_per_wicket))
      .x((r) => x(r.year)).y((r) => y(r.runs_per_wicket));
    svg.append('path').attr('class', 'viz-era-line').attr('d', path(rows));
    const tip = TC.tip(el);
    svg.selectAll('circle').data(data.data).join('circle').attr('class', 'viz-era-dot')
      .attr('cx', (r) => x(r.year)).attr('cy', (r) => y(r.raw)).attr('r', 2.4)
      .each(function (r) {
        TC.chartTarget(d3.select(this), el, tip, () => [
          String(r.year), 'Annual average ' + two(r.raw) + ' runs per wicket',
          'Five-year par ' + two(r.runs_per_wicket), 'Annual sample count unavailable'
        ], () => [x(r.year), y(r.raw)]);
      });
  });

  for (const id of ['era-role', 'era-mode']) {
    $('#' + id).addEventListener('change', () => dash.draw('era_movement'));
  }
  dash.draw('era_movement', (el) => {
    const role = $('#era-role').value, mode = $('#era-mode').value;
    TC.syncEraControls?.();
    const data = mode === 'custom' ? TC.get(role === 'bat' ? 'alltime' : 'alltimebowl') : TC.historicalPlayers(role);
    if (!TC.ready(el, data)) return;
    const eligible = data.data.filter((r) => Number.isFinite(r.avg) && Number.isFinite(r.adj_avg));
    const direction = role === 'bat' ? 1 : -1;
    const gain = (r) => direction * (r.adj_avg - r.avg);
    const directionFilter = mode === 'rise' ? (r) => gain(r) > 0 : (r) => gain(r) < 0;
    const candidates = mode === 'legend' ? [...eligible] : eligible.filter(directionFilter);
    const rank = mode === 'legend' ? (r) => direction * r.adj_avg : mode === 'rise' ? gain : (r) => -gain(r);
    const rows = mode === 'custom' ? (TC.customEra?.[role] || []).map(name => eligible.find(r => r.player === name)).filter(Boolean) : candidates.sort((a, b) => rank(b) - rank(a)).slice(0, 10);
    const pinned = eligible.find((r) => canonicalName(r.player) === TC.selectionFor(role));
    if (mode !== 'custom' && pinned && !rows.includes(pinned)) rows.push(pinned);
    if (!rows.length) { el.textContent = mode === 'custom' ? 'Add up to 10 players to compare their raw and adjusted averages.' : 'No players match this view and qualification.'; return; }

    const w = el.clientWidth, rowHeight = 30, h = 63 + rowHeight * rows.length;
    const svg = chart(el, h, 'Raw and era-adjusted ' + (role === 'bat' ? 'batting' : 'bowling') + ' averages');
    const left = Math.min(w * 0.49, TC.marginFor(svg, rows.map((r) => r.player)) + 18);
    const right = w - 53;
    const values = rows.flatMap((r) => [r.avg, r.adj_avg]);
    const padding = Math.max(1, (d3.max(values) - d3.min(values)) * 0.06);
    const x = d3.scaleLinear([d3.min(values) - padding, d3.max(values) + padding], [left, right]).nice();
    const y = (i) => 18 + i * rowHeight;
    svg.append('g').attr('transform', 'translate(0,' + (h - 50) + ')')
      .call(d3.axisBottom(x).ticks(Math.max(2, Math.floor((right - left) / 50))));
    axisText(svg, role === 'bat' ? 'Runs per dismissal' : 'Runs per wicket', (left + right) / 2, h - 6);
    const tip = TC.tip(el);
    rows.forEach((r, i) => {
      const group = svg.append('g').attr('class', 'viz-dumbbell');
      TC.playerMark(group.node(), role, r.player);
      const at = y(i);
      line(group, 0, at + 15, w, at + 15, 'viz-row-rule');
      group.append('rect').attr('x', 0).attr('y', at - 14).attr('width', w).attr('height', 28).attr('fill', 'transparent');
      const short = TC.marginFor(svg, [r.player]) > left - 10 ? surname(r.player) : r.player;
      axisText(group, short, 0, at + 4, 'start', 'tc-lab');
      line(group, x(r.avg), at, x(r.adj_avg), at, gain(r) < 0 ? 'viz-loss-stroke' : 'viz-gain-stroke');
      group.append('circle').attr('class', 'viz-raw').attr('cx', x(r.avg)).attr('cy', at).attr('r', 4);
      group.append('circle').attr('class', gain(r) < 0 ? 'viz-loss-fill' : 'viz-gain-fill')
        .attr('cx', x(r.adj_avg)).attr('cy', at).attr('r', 4.5);
      axisText(group, d3.format('+.2f')(gain(r)), w - 1, at + 4, 'end');
      const count = role === 'bat' ? int(r.inns) + ' innings' : int(r.wkts) + ' wickets · ' + int(r.balls) + ' balls';
      TC.chartTarget(group, el, tip, () => [
        r.player + ' · ' + r.span, 'Raw ' + two(r.avg) + ' · adjusted ' + two(r.adj_avg),
        'Era adjustment ' + (role === 'bat' ? d3.format('+.2f')(gain(r)) + ' runs per dismissal' : two(Math.abs(gain(r))) + (gain(r) >= 0 ? ' runs/wkt saved (better)' : ' runs/wkt added (worse)')),
        'Era par ' + two(r.era_par) + ' · era index ' + one(r.era_index),
        count + ' · ' + int(r.mat) + ' Tests'
      ], () => [x(r.adj_avg), at], () => TC.selectPlayer(role, r.player));
    });
  });

  function density(values, x, width) {
    const [lo, hi] = d3.extent(values);
    if (values.length < 5 || lo === hi) return [];
    const bandwidth = Math.max(2, 1.06 * d3.deviation(values) * values.length ** -0.2);
    const steps = Math.max(24, Math.floor(width / 7));
    return d3.range(steps + 1).map((i) => {
      const score = i === steps ? hi : lo + i * (hi - lo) / steps;
      return [x(score), d3.mean(values, (value) => Math.exp(-0.5 * ((score - value) / bandwidth) ** 2))];
    });
  }

  function swarm(rows, x, key) {
    const lanes = Array(11).fill(-Infinity);
    const order = [5, 4, 6, 3, 7, 2, 8, 1, 9, 0, 10];
    return [...rows].sort((a, b) => a[key] - b[key] || d3.ascending(a.player, b.player)).map((r) => {
      const px = x(r[key]);
      const lane = order.find((j) => px - lanes[j] >= 6) ?? d3.minIndex(lanes);
      lanes[lane] = px;
      return {r, px, lane};
    });
  }

  dash.draw('model_distribution', (el) => {
    const bat = cohort('bat'), bowl = cohort('bowl');
    if (!TC.ready(el, bat)) return;
    const groups = Object.entries({bat: bat.data, bowl: bowl.data}).map(([role, rows]) => {
      const key = roles[role].key;
      return {role, key, rows: rows.filter((r) => Number.isFinite(r[key]))};
    });
    if (!groups.some((g) => g.rows.length)) { el.textContent = 'No players qualify under these filters.'; return; }
    const w = el.clientWidth, h = 290;
    const scores = groups.flatMap(({rows, key}) => rows.map((r) => r[key]));
    const x = d3.scaleLinear([Math.min(100, d3.min(scores)) - 4, Math.max(100, d3.max(scores)) + 4],
      [20, w - 18]).nice();
    const svg = chart(el, h, 'Distribution of Bat+ and Bowl+ across qualifying players');
    line(svg, x(100), 24, x(100), h - 38, 'viz-reference');
    const plot = svg.append('g');
    const tip = TC.tip(el);
    groups.forEach(({role, key, rows}, index) => {
      const y = 35 + index * 115;
      const values = rows.map((r) => r[key]);
      axisText(plot, roles[role].plus + ' · ' + rows.length + ' players', 2, y - 19, 'start');
      if (!rows.length) return;
      const shape = density(values, x, w);
      if (shape.length) {
        const thickness = d3.scaleLinear([0, d3.max(shape, (d) => d[1])], [0, 23]);
        plot.append('path').attr('class', 'viz-density viz-' + role).attr('d',
          d3.area().x((d) => d[0]).y0(y + 30).y1((d) => y + 30 - thickness(d[1]))
            .curve(d3.curveMonotoneX)(shape));
      }
      const median = x(d3.median(values));
      line(plot, median, y + 25, median, y + 38, 'viz-median');
      plot.selectAll('circle.viz-' + role).data(swarm(rows, x, key)).join('circle')
        .attr('class', 'viz-dot viz-' + role).attr('cx', (d) => d.px).attr('cy', (d) => y + 40 + 5 * d.lane)
        .attr('r', (d) => d.r.player === TC.selectionFor(role) ? 5 : 3)
        .each(function ({r, px, lane}) {
          TC.playerMark(this, role, r.player);
          const rank = percentile(rows, key, r[key]);
          TC.chartTarget(d3.select(this), el, tip, () => [...playerDetails(r, role),
            'Percentile ' + rank.rank + ' of ' + rank.size + ' players'
          ], () => [px, y + 40 + 5 * lane], () => TC.selectPlayer(role, r.player));
        }).sort((a, b) => Number(a.r.player === TC.selectionFor(role)) - Number(b.r.player === TC.selectionFor(role)));
    });
    svg.append('g').attr('transform', 'translate(0,' + (h - 38) + ')').call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(w / 78))));
    axisText(svg, 'Performance index (100 = expected)', w / 2, h - 4);
  });

  function labelsInside(svg, bounds, bubbles = []) {
    const layer = svg.append('g').attr('class', 'viz-callouts');
    const occupied = [];
    const overlaps = (a, b) => a.x < b.x + b.width + 4 && a.x + a.width + 4 > b.x &&
      a.y < b.y + b.height + 3 && a.y + a.height + 3 > b.y;
    const touchesBubble = (box, bubble) => {
      const dx = Math.max(box.x - bubble.x, 0, bubble.x - box.x - box.width);
      const dy = Math.max(box.y - bubble.y, 0, bubble.y - box.y - box.height);
      return Math.hypot(dx, dy) < bubble.r + 3;
    };
    return (value, places, kind, from) => {
      const label = axisText(layer, value, 0, 0, 'start', 'viz-callout ' + kind);
      for (const [x, y, anchor = 'start'] of places) {
        label.attr('x', x).attr('y', y).attr('text-anchor', anchor);
        const box = label.node().getBBox();
        if (box.x < bounds.left || box.x + box.width > bounds.right || box.y < bounds.top ||
            box.y + box.height > bounds.bottom || occupied.some((other) => overlaps(box, other))) continue;
        if (from && bubbles.some((bubble) => touchesBubble(box, bubble))) continue;
        occupied.push(box);
        if (from) {
          const tx = Math.max(box.x, Math.min(box.x + box.width, from[0]));
          const ty = box.y + box.height / 2;
          if (Math.hypot(tx - from[0], ty - from[1]) > 13) {
            line(layer, from[0], from[1], tx, ty, 'viz-leader').lower();
          }
        }
        return true;
      }
      label.remove();
      return false;
    };
  }

  function pointPlaces(px, py, radius) {
    const step = radius + 7;
    return [[px + step, py + 4], [px - step, py + 4, 'end'], [px, py - step, 'middle'],
      [px, py + step + 9, 'middle'], [px + step + 8, py - step - 3], [px - step - 8, py - step - 3, 'end'],
      [px + step + 10, py + step + 10], [px - step - 10, py + step + 10, 'end'],
      [px + step + 21, py + 2], [px - step - 21, py + 2, 'end'],
      [px, py - step - 19, 'middle'], [px, py + step + 24, 'middle']];
  }

  const eraExplorer = $('#era-volume-controls');
  const eraFeedback = $('#era-volume-feedback');
  const volumeLabels = {inns: 'Innings', runs: 'Runs', wkts: 'Wickets'};
  const historicalSource = (role) => role === 'bat' ? 'alltime' : 'alltimebowl';
  const roleForEraExplorer = () => eraExplorer.elements.discipline.value;
  eraExplorer.elements.discipline.addEventListener('change', () => {
    $('#era-volume-metric').hidden = roleForEraExplorer() === 'bowl';
    eraExplorer.elements.player.value = '';
    eraFeedback.textContent = '';
    dash.draw('era_volume');
  });
  eraExplorer.elements.volume.addEventListener('change', () => dash.draw('era_volume'));
  eraExplorer.elements.player.addEventListener('input', () => { eraFeedback.textContent = ''; });
  eraExplorer.addEventListener('submit', (event) => {
    event.preventDefault();
    const role = roleForEraExplorer();
    const query = eraExplorer.elements.player.value;
    const player = findName(TC.get(historicalSource(role)).data.map((r) => r.player), query);
    if (!player) { eraFeedback.textContent = 'Choose a player from the all-time suggestions for this discipline.'; return; }
    eraExplorer.elements.player.value = player;
    TC.selectPlayer(role, player);
    const visible = TC.historicalPlayers(role).data.some((r) => r.player === player && Number.isFinite(r.era_index));
    eraFeedback.textContent = visible ? player + ' pinned.' : player + ' is outside the historical filters for this view.';
  });

  dash.draw('era_volume', (el) => {
    const role = roleForEraExplorer();
    const historical = TC.historicalPlayers(role);
    const allNames = [...new Set(TC.get(historicalSource(role)).data.map((r) => r.player))].sort(d3.ascending);
    d3.select('#era-volume-names').selectAll('option').data(allNames, (name) => name)
      .join('option').attr('value', (name) => name);
    if (!TC.ready(el, historical)) return;
    const key = role === 'bat' ? eraExplorer.elements.volume.value : 'wkts';
    const rows = historical.data.filter((r) => Number.isFinite(r.era_index) && Number.isFinite(r[key]));
    if (!rows.length) { el.textContent = 'No players qualify under these historical filters.'; return; }
    const w = el.clientWidth, h = w < 480 ? 332 : 420, m = {t: 31, r: 25, b: 43, l: 40};
    const maxIndex = d3.max(rows, (r) => r.era_index);
    // Start the volume axis at the table's active qualifying minimum rather than 0, so there is no empty band.
    const floor = role === 'bowl' ? TC.st.ab.min : key === 'inns' ? TC.st.at.min : TC.st.at.minRuns;
    const lo = Math.max(0, floor || d3.min(rows, (r) => r[key]) || 0);
    const x = d3.scaleLinear([lo, Math.max(lo + 1, d3.max(rows, (r) => r[key]) * 1.05)], [m.l + 8, w - m.r]).nice();
    x.domain([lo, x.domain()[1]]);
    const y = d3.scaleLinear([Math.max(0, Math.min(90, d3.min(rows, (r) => r.era_index) - 8)),
      Math.max(115, maxIndex * 1.08)], [h - m.b, m.t]).nice();
    const svg = chart(el, h, 'All-time era index by career ' + volumeLabels[key].toLowerCase());
    axes(svg, w, h, m, x, y, [volumeLabels[key], 'Era index'], int);
    line(svg, m.l, y(100), w - m.r, y(100), 'viz-reference viz-diagonal');
    const pinned = rows.find((r) => canonicalName(r.player) === TC.selectionFor(role));
    const ordered = [...rows].sort((a, b) => Number(a === pinned) - Number(b === pinned));
    const point = (r) => [x(r[key]), y(r.era_index)];
    const radius = (r) => r === pinned ? 5.5 : 3.4;
    const tip = TC.tip(el);
    svg.append('g').selectAll('circle').data(ordered).join('circle')
      .attr('class', 'viz-dot viz-' + role).attr('cx', (r) => point(r)[0]).attr('cy', (r) => point(r)[1])
      .attr('r', radius).each(function (r) {
        TC.playerMark(this, role, r.player);
        const volume = role === 'bat' ? int(r.inns) + ' innings · ' + int(r.runs) + ' runs' : int(r.wkts) + ' wickets';
        TC.chartTarget(d3.select(this), el, tip, () => [
          r.player + ' · ' + r.team + ' · ' + r.span,
          'Era index ' + one(r.era_index) + ' · era par ' + two(r.era_par),
          'Raw average ' + two(r.avg) + ' · adjusted ' + two(r.adj_avg), volume + ' · ' + int(r.mat) + ' Tests'
        ], () => point(r), () => TC.selectPlayer(role, r.player));
      });
    const bubbles = rows.map((r) => ({x: point(r)[0], y: point(r)[1], r: radius(r)}));
    const label = labelsInside(svg, {left: m.l + 1, right: w - m.r - 1, top: m.t, bottom: h - m.b - 1}, bubbles);
    const count = w < 480 ? 2 : 4;
    const landmarks = [...rows].sort((a, b) => b.era_index - a.era_index).slice(0, count);
    const mostVolume = [...rows].sort((a, b) => b[key] - a[key]).slice(0, count - 1);
    for (const r of new Set([pinned, ...landmarks, ...mostVolume])) {
      if (!r) continue;
      const [px, py] = point(r);
      const places = pointPlaces(px, py, radius(r));
      if (r === pinned) places.push([m.l + 7, m.t + 16], [w - m.r - 7, m.t + 16, 'end']);
      label(surname(r.player), places, r === pinned ? 'viz-lab-pinned' : 'viz-lab-player', [px, py]);
    }
  });

  function drawMap(el, role) {
    const data = cohort(role), metric = roles[role];
    const search = $('.viz-map-search[data-map-role="' + role + '"]');
    d3.select(search.querySelector('datalist')).selectAll('option')
      .data(data.data.map((r) => r.player).sort(d3.ascending), (d) => d)
      .join('option').attr('value', (d) => d);
    if (!TC.ready(el, data)) return;
    const rows = data.data.filter((r) => Number.isFinite(r[metric.x]) && Number.isFinite(r[metric.y]));
    if (!rows.length) { el.textContent = 'No players qualify under these filters.'; return; }
    const w = el.clientWidth, narrow = w < 520, h = narrow ? 356 : 442;
    const m = {t: 32, r: 20, b: 44, l: 34};
    const pad = (key) => [Math.min(83, d3.min(rows, (r) => r[key]) - 7),
      Math.max(117, d3.max(rows, (r) => r[key]) + 9)];
    const x = d3.scaleLinear(pad(metric.x), [m.l, w - m.r]);
    const y = d3.scaleLinear(pad(metric.y), [h - m.b, m.t]);
    const svg = chart(el, h, metric.xLabel + ' versus ' + metric.yLabel + ' among qualifying players');
    svg.append('rect').attr('class', 'viz-quadrant-fill').attr('x', x(100)).attr('y', m.t)
      .attr('width', w - m.r - x(100)).attr('height', y(100) - m.t);
    axes(svg, w, h, m, x, y, [metric.xLabel, metric.yLabel]);
    line(svg, x(100), m.t, x(100), h - m.b, 'viz-reference');
    line(svg, m.l, y(100), w - m.r, y(100), 'viz-reference');
    const curves = [100, 130, 160].map((value) => {
      const lo = Math.max(x.domain()[0], 100 * value / y.domain()[1]);
      const hi = Math.min(x.domain()[1], 100 * value / y.domain()[0]);
      const positions = hi > lo ? d3.range(41).map((i) => {
        const xx = lo + (hi - lo) * i / 40;
        return [x(xx), y(100 * value / xx)];
      }) : [];
      if (positions.length) {
        svg.append('path').attr('class', 'viz-contour')
          .attr('d', d3.line()(positions));
      }
      return {value, positions};
    });
    const maxBalls = d3.max(TC.get(metric.source, true).data, (r) => r.balls) || 1;
    const radius = d3.scaleSqrt([0, maxBalls], [0, narrow ? 8 : 12]);
    const pinned = rows.find((r) => r.player === TC.selectionFor(role));
    const dotX = (r) => x(r[metric.x]), dotY = (r) => y(r[metric.y]);
    const layer = svg.append('g');
    const tip = TC.tip(el);
    const sorted = [...rows].sort((a, b) => Number(a === pinned) - Number(b === pinned) || b.balls - a.balls);
    layer.selectAll('circle').data(sorted).join('circle').attr('class', 'viz-dot viz-' + role)
      .attr('cx', dotX).attr('cy', dotY).attr('r', (r) => radius(r.balls))
      .each(function (r) {
        TC.playerMark(this, role, r.player);
        TC.chartTarget(d3.select(this), el, tip, () => [...playerDetails(r, role),
          metric.xLabel + ' ' + one(r[metric.x]) + ' · ' + metric.yLabel + ' ' + one(r[metric.y])
        ], () => [dotX(r), dotY(r)], () => TC.selectPlayer(role, r.player));
      });
    const bubbles = rows.map((r) => ({x: dotX(r), y: dotY(r), r: radius(r.balls)}));
    const label = labelsInside(svg, {left: m.l + 3, right: w - m.r - 3, top: m.t + 2, bottom: h - m.b - 2}, bubbles);
    const pointLabel = (r, priority) => {
      const px = dotX(r), py = dotY(r);
      const places = pointPlaces(px, py, radius(r.balls));
      if (priority) places.push([m.l + 7, m.t + 17], [w - m.r - 8, m.t + 17, 'end']);
      label(surname(r.player), places, priority ? 'viz-lab-pinned' : 'viz-lab-player', [px, py]);
    };
    if (pinned) pointLabel(pinned, true);
    const quadrants = [
      [m.l + 8, x(100) - 6, m.t + 17, y(100) - 9],
      [x(100) + 7, w - m.r - 8, m.t + 17, y(100) - 9],
      [m.l + 8, x(100) - 6, h - m.b - 10, y(100) + 18],
      [x(100) + 7, w - m.r - 8, h - m.b - 10, y(100) + 18]
    ];
    quadrants.forEach(([lo, hi, edge, alternate], i) => {
      if (hi - lo >= TC.marginFor(svg, [metric.quadrants[i]]) + 5) {
        label(metric.quadrants[i], [[(lo + hi) / 2, edge, 'middle'], [(lo + hi) / 2, alternate, 'middle']], 'viz-lab-region');
      }
    });
    const labelledCurves = [];
    curves.forEach(({value, positions}) => {
      if (!positions.length) return;
      const places = [27, 34, 18, 10, 23, 5, 38].flatMap((i) => {
        const [px, py] = positions[i];
        return [[px, py - 12, 'middle'], [px, py + 17, 'middle']];
      });
      if (label(metric.plus + ' ' + value, places, 'viz-lab-contour')) labelledCurves.push(value);
    });
    const topVolume = [...rows].sort((a, b) => b.balls - a.balls).slice(0, narrow ? 2 : 5);
    const topRating = [...rows].sort((a, b) => b[metric.key] - a[metric.key]).slice(0, narrow ? 2 : 4);
    const specialists = [metric.x, metric.y].map((key) => d3.greatest(rows, (r) => r[key]));
    const candidates = [...new Set([...topRating, ...topVolume, ...specialists])].filter((r) => r && r !== pinned);
    candidates.forEach((r) => pointLabel(r, false));

    const legend = d3.select(el).append('div').attr('class', 'viz-map-legend');
    const size = legend.append('span').text(role === 'bat' ? 'Balls faced ' : 'Balls bowled ');
    const sizeSvg = size.append('svg').attr('width', 154).attr('height', 27).attr('aria-hidden', 'true');
    const exemplars = [3000, 10000, 25000];
    exemplars.forEach((value, i) => {
      const px = 17 + i * 49;
      sizeSvg.append('circle').attr('class', 'viz-dot viz-' + role)
        .attr('cx', px).attr('cy', 12).attr('r', radius(value));
      axisText(sizeSvg, value / 1000 + 'k', px + radius(value) + 2, 16, 'start');
    });
    const unlabelled = curves.filter((c) => c.positions.length && !labelledCurves.includes(c.value));
    if (unlabelled.length) legend.append('span').text('Other ' + metric.plus + ' contours: ' +
      unlabelled.map((c) => c.value).join(', '));
  }
  for (const form of document.querySelectorAll('.viz-map-search')) {
    const role = form.dataset.mapRole;
    const feedback = form.querySelector('[role="status"]');
    form.addEventListener('submit', (event) => {
      event.preventDefault();
      const player = findName(cohort(role).data.map((r) => r.player), form.elements.player.value);
      if (!player) {
        feedback.textContent = TC.coverageHint(form.elements.player.value) || 'Choose a qualifying player from the suggestions.';
        return;
      }
      TC.selectPlayer(role, player);
      form.elements.player.value = player;
      feedback.textContent = player + ' pinned.';
    });
    form.elements.player.addEventListener('input', () => { feedback.textContent = TC.coverageHint(form.elements.player.value); });
  }
  dash.draw('bat_scatter', (el) => drawMap(el, 'bat'));
  dash.draw('bowl_scatter', (el) => drawMap(el, 'bowl'));

  const styleKeys = ['pace', 'spin', 'unknown'];
  const splitFields = ['balls', 'runs', 'outs', 'xr', 'xo'];
  const minimumSplit = $('#pace-spin-min');
  const styleBatPlus = ({runs, outs, xr, xo}) => outs > 0 && xr > 0 && xo > 0 ? 100 * (runs / outs) / (xr / xo) : null;
  const subtypeLabels = {RAP: 'Right-arm pace', LAP: 'Left-arm pace', Off: 'Off-spin', Leg: 'Leg-spin', SLA: 'Left-arm orthodox'};
  const inningsLabels = {inn12: 'Innings 1–2', inn34: 'Innings 3–4', inn4: '4th innings'};
  const inningsRole = $('#innings-split-role');
  const inningsMinimum = $('#innings-split-min');
  const styleMode = $('#pace-spin-mode');
  const styleX = $('#pace-spin-x');
  const styleY = $('#pace-spin-y');
  let splitsVisible = !('IntersectionObserver' in window);
  if (!splitsVisible) {
    const observer = new IntersectionObserver((entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      splitsVisible = true;
      observer.disconnect();
      for (const name of ['spotlight', 'innings_scatter', 'pace_spin']) dash.draw(name);
    }, {rootMargin: '200px'});
    observer.observe($('#player-spotlight'));
    observer.observe($('#innings-split-card'));
  }

  function splitSource() {
    const ml = TC.ml();
    if (!ml || !splitsVisible) return {status: 'loading'};
    const source = dash.data('testSplits');
    if (source.status !== 'ok') return source;
    const data = source.data;
    return data.match_version === window.DASH_SOURCES.testSplits.matchVersion &&
      data.bat.length === ml.bat.length && data.bowl.length === ml.bowl.length ? source : {status: 'error'};
  }

  const splitCache = {};
  function playerSplits(role, data) {
    const filter = JSON.stringify(TC.F);
    const cached = splitCache[role];
    if (cached?.filter === filter && cached.data === data) return cached.players;
    const ml = TC.ml();
    const columns = role === 'bat' ? ml.bc : ml.wc;
    const keys = data[role + '_cols'];
    const players = new Map();
    ml[role].forEach((row, index) => {
      if (!TC.passesMatch(row, columns, true)) return;
      const player = canonicalName(ml.players[row[columns.p]]);
      if (!players.has(player)) players.set(player, {});
      const totals = players.get(player);
      data[role][index].forEach((bucket, i) => {
        if (!bucket) return;
        const target = totals[keys[i]] ||= [0, 0, 0, 0, 0];
        bucket.forEach((value, j) => { target[j] += value; });
      });
    });
    splitCache[role] = {filter, data, players};
    return players;
  }

  function splitMetric(bucket, role) {
    const [balls = 0, runs = 0, outs = 0, xr = 0, xo = 0] = bucket || [];
    const average = outs > 0 ? runs / outs : null;
    const expected = xo > 0 ? xr / xo : null;
    const plus = average !== null && expected > 0 && (role === 'bat' || average > 0)
      ? 100 * (role === 'bat' ? average / expected : expected / average) : null;
    return {balls, runs, outs, average, expected, plus};
  }

  const displaySplit = (value, format) => Number.isFinite(value) ? format(value) : '—';
  function splitDetails(label, metric, role) {
    return [label + ' · ' + roles[role].plus + ' ' + displaySplit(metric.plus, one),
      'Avg ' + displaySplit(metric.average, two) + ' · xAvg ' + displaySplit(metric.expected, two),
      int(metric.balls) + ' balls · ' + int(metric.runs) + (role === 'bat' ? ' runs · ' : ' conceded · ') +
      int(metric.outs) + (role === 'bat' ? ' outs' : ' wkts')];
  }

  function drawSpotlightSplits(output, role, player) {
    const source = splitSource();
    if (source.status !== 'ok') return;
    const totals = playerSplits(role, source.data).get(player);
    if (!totals) return;
    const grid = output.append('div').attr('class', 'viz-spotlight-splits');
    const innings = grid.append('section').attr('class', 'viz-style-split');
    innings.append('h4').attr('class', 'viz-split-heading').text('3rd/4th innings');
    const cards = innings.append('div').attr('class', 'viz-innings-summary');
    for (const [key, label] of [['inn34', '3rd & 4th combined'], ['inn4', inningsLabels.inn4]]) {
      const metric = splitMetric(totals[key], role);
      const card = cards.append('div');
      card.append('span').text(label);
      card.append('strong').text(metric.balls ? roles[role].plus + ' ' + displaySplit(metric.plus, one) : 'No balls');
      if (metric.balls) {
        card.append('small').text('Avg ' + displaySplit(metric.average, two) + ' · xAvg ' + displaySplit(metric.expected, two));
        card.append('small').text(int(metric.balls) + ' balls');
      }
    }
    if (role !== 'bat') return;
    const section = grid.append('section').attr('class', 'viz-style-split viz-subtypes');
    section.append('h4').text('Batting vs. bowling subtypes');
    const metrics = Object.entries(subtypeLabels).map(([key, label]) => [label, splitMetric(totals[key], role)]);
    const spread = Math.max(30, ...metrics.map(([, metric]) => Math.abs((metric.plus ?? 100) - 100)));
    const track = section.append('div').attr('class', 'viz-subtype-strip');
    const head = track.append('div').attr('class', 'viz-subtype-row viz-subtype-scale').attr('aria-hidden', 'true');
    head.append('span');
    head.append('span').text('100');
    head.append('span').text('Bat+');
    const tip = TC.tip(section.node());
    for (const [label, metric] of metrics) {
      const row = track.append('div').attr('class', 'viz-subtype-row');
      row.append('span').text(label);
      const rail = row.append('span').attr('class', 'viz-subtype-rail');
      const score = row.append('strong');
      if (metric.plus !== null || !metric.balls) score.text(displaySplit(metric.plus, one));
      if (!metric.balls) continue;
      const mark = metric.plus === null
        ? score.append('button').attr('class', 'viz-subtype-unrated').text('—')
        : rail.append('button').attr('class', 'viz-subtype-mark').classed('viz-hollow', metric.balls < 150)
          .classed('viz-pos', metric.plus > 100).classed('viz-neg', metric.plus < 100)
          .style('--mark-fraction', 0.5 + 0.5 * (metric.plus - 100) / spread);
      const details = splitDetails(label, metric, role);
      const show = () => {
        const point = mark.node().getBoundingClientRect(), panel = section.node().getBoundingClientRect();
        TC.showTip(section.node(), tip, details, point.left + point.width / 2 - panel.left, point.top - panel.top);
      };
      mark.attr('type', 'button').attr('aria-label', details.join('. ')).on('pointerenter focus click', show)
        .on('pointerleave blur', () => { tip.hidden = true; })
        .on('keydown', (event) => { if (event.key === 'Escape') tip.hidden = true; });
    }
    const unknown = totals.Unknown?.[0] || 0;
    section.append('p').attr('class', 'tc-note').text('Hollow marks show fewer than 150 balls.' +
      (unknown ? ' ' + int(unknown) + ' balls with unknown subtype.' : ''));
  }
  let styleFilterKey, styleTotals;

  function battingStyles() {
    const key = JSON.stringify(TC.F);
    if (key === styleFilterKey) return styleTotals;
    const {bat, bc, players} = TC.ml();
    styleFilterKey = key;
    styleTotals = new Map();
    for (const row of bat) {
      if (!TC.passesMatch(row, bc, true) || !styleKeys.some((style) => row[bc[style]])) continue;
      const player = canonicalName(players[row[bc.p]]);
      if (!styleTotals.has(player)) {
        styleTotals.set(player, Object.fromEntries(styleKeys.map((style) =>
          [style, Object.fromEntries(splitFields.map((field) => [field, 0]))])));
      }
      const totals = styleTotals.get(player);
      styleKeys.forEach((style) => {
        const bucket = row[bc[style]];
        if (bucket) splitFields.forEach((field, i) => { totals[style][field] += bucket[i]; });
      });
    }
    return styleTotals;
  }

  function drawStyleSplit(output, totals) {
    if (!totals) return;
    const split = output.append('div').attr('class', 'viz-style-split');
    split.append('h4').text('Batting vs. Pace and Spin');
    const table = split.append('table');
    const head = table.append('thead').append('tr');
    ['Style', 'Bat+', 'Balls', 'Runs', 'Outs'].forEach((label) => head.append('th').attr('scope', 'col').text(label));
    const body = table.append('tbody');
    for (const [key, label] of [['pace', 'Pace'], ['spin', 'Spin']]) {
      const {balls, runs, outs, xr, xo} = totals[key];
      const rating = styleBatPlus(totals[key]);
      const row = body.append('tr');
      row.append('th').attr('scope', 'row').text(label);
      [rating === null ? '—' : one(rating), int(balls),
        balls ? int(runs) + ' / ' + int(Math.round(xr)) : '—',
        balls ? int(outs) + ' / ' + one(xo) : '—'].forEach((value) => row.append('td').text(value));
      if (rating !== null) row.select('td').classed('viz-pos', rating >= 100).classed('viz-neg', rating < 100);
    }
    const unknown = totals.unknown.balls;
    const balls = unknown + totals.pace.balls + totals.spin.balls;
    split.append('p').attr('class', 'tc-note').text('Runs and outs are actual / expected. Unknown style: ' +
      int(unknown) + ' balls (' + d3.format('.1%')(unknown / balls) + ').');
  }

  function drawSplitScatter(el, role, pairs, labels, minimum, annotateInnings = false) {
    const rows = [];
    for (const [player, [first, second]] of pairs) {
      if (first.balls < minimum || second.balls < minimum || first.plus === null || second.plus === null) continue;
      rows.push({player, x: first.plus, y: second.plus, first, second});
    }
    if (!rows.length) { el.textContent = 'No players qualify under these filters.'; return; }
    const w = el.clientWidth, narrow = w < 480;
    const m = {t: 30, r: 24, b: 40, l: 49};
    const h = w - m.l - m.r + m.t + m.b;
    const [lo, hi] = d3.extent([100, ...rows.flatMap((r) => [r.x, r.y])]);
    const pad = Math.max(6, (hi - lo) * .06);
    const x = d3.scaleLinear([Math.max(0, lo - pad), hi + pad], [m.l, w - m.r]).nice();
    const y = d3.scaleLinear(x.domain(), [h - m.b, m.t]);
    const plus = roles[role].plus;
    const axisLabels = labels.map((label) => plus + (annotateInnings ? ' · ' : ' vs. ') + label);
    const svg = chart(el, h, axisLabels[0] + ' compared with ' + axisLabels[1]);
    axes(svg, w, h, m, x, y, axisLabels);
    line(svg, m.l, y(100), w - m.r, y(100), 'viz-reference');
    line(svg, x(100), m.t, x(100), h - m.b, 'viz-reference');
    line(svg, m.l, h - m.b, w - m.r, m.t, 'viz-diagonal');

    const pinned = rows.find((r) => r.player === TC.selectionFor(role));
    const volume = (r) => r.first.balls + r.second.balls;
    const radius = (r) => r === pinned ? 5.5 : 3.5;
    const point = (r) => [x(r.x), y(r.y)];
    const tip = TC.tip(el);
    const ordered = rows.filter((r) => r !== pinned);
    if (pinned) ordered.push(pinned);
    svg.append('g').selectAll('circle').data(ordered).join('circle')
      .attr('class', 'viz-dot viz-' + role).attr('cx', (r) => x(r.x)).attr('cy', (r) => y(r.y)).attr('r', radius)
      .each(function (r) {
        TC.playerMark(this, role, r.player);
        TC.chartTarget(d3.select(this), el, tip, () => [r.player, ...splitDetails(labels[0], r.first, role),
          ...splitDetails(labels[1], r.second, role)], () => point(r), () => TC.selectPlayer(role, r.player));
      });
    const bubbles = rows.map((r) => ({x: x(r.x), y: y(r.y), r: radius(r)}));
    const label = labelsInside(svg, {left: m.l + 1, right: w - m.r - 1, top: m.t, bottom: h - m.b - 1}, bubbles);
    if (annotateInnings) {
      label('Rises in 3rd/4th innings', [[m.l + 9, m.t + 15]], 'viz-split-gain');
      label('Front-runner', [[w - m.r - 9, h - m.b - 10, 'end']], 'viz-split-loss');
    }
    const surnames = d3.rollup(rows, (group) => group.length, (r) => surname(r.player).toLowerCase());
    const mostFaced = [...rows].sort((a, b) => volume(b) - volume(a)).slice(0, narrow ? 2 : 5);
    for (const r of new Set([pinned, d3.greatest(rows, (r) => r.x), d3.greatest(rows, (r) => r.y), ...mostFaced])) {
      if (!r) continue;
      const [px, py] = point(r);
      const shortName = surname(r.player);
      label(surnames.get(shortName.toLowerCase()) > 1 ? r.player : shortName,
        pointPlaces(px, py, radius(r)), r === pinned ? 'viz-lab-pinned' : 'viz-lab-player', [px, py]);
    }
  }

  for (const select of [inningsRole, inningsMinimum]) select.addEventListener('change', () => dash.draw('innings_scatter'));
  dash.draw('innings_scatter', (el) => {
    const source = splitSource();
    if (!TC.ready(el, source)) return;
    const role = inningsRole.value;
    const pairs = Array.from(playerSplits(role, source.data), ([player, totals]) =>
      [player, [splitMetric(totals.inn12, role), splitMetric(totals.inn34, role)]]);
    drawSplitScatter(el, role, pairs, [inningsLabels.inn12, inningsLabels.inn34], +inningsMinimum.value, true);
  });

  for (const select of [styleX, styleY]) {
    select.replaceChildren(...Object.entries(subtypeLabels).map(([key, label]) => new Option(label, key)));
  }
  styleX.value = 'LAP';
  styleY.value = 'RAP';
  function updateStyleAxes() {
    const subtype = styleMode.value === 'subtype';
    if (subtype) splitsVisible = true;
    for (const [select, other] of [[styleX, styleY], [styleY, styleX]]) {
      select.parentElement.hidden = !subtype;
      for (const option of select.options) option.disabled = option.value === other.value;
    }
    $('#pace-spin-title').textContent = subtype ? 'Bat+ vs. Bowling Subtypes' : 'Bat+ vs. Pace and Spin';
    dash.draw('pace_spin');
  }
  for (const select of [styleMode, styleX, styleY, minimumSplit]) select.addEventListener('change', updateStyleAxes);
  updateStyleAxes();
  dash.draw('pace_spin', (el) => {
    if (!TC.ready(el, TC.get('ml'))) return;
    if (styleMode.value === 'subtype') {
      const source = splitSource();
      if (!TC.ready(el, source)) return;
      const keys = [styleX.value, styleY.value];
      const pairs = Array.from(playerSplits('bat', source.data), ([player, totals]) =>
        [player, keys.map((key) => splitMetric(totals[key], 'bat'))]);
      drawSplitScatter(el, 'bat', pairs, keys.map((key) => subtypeLabels[key]), +minimumSplit.value);
      return;
    }
    const pairs = Array.from(battingStyles(), ([player, totals]) => [player,
      ['pace', 'spin'].map((key) => splitMetric(splitFields.map((field) => totals[key][field]), 'bat'))]);
    drawSplitScatter(el, 'bat', pairs, ['Pace', 'Spin'], +minimumSplit.value);
  });

  function careerNames(role) {
    return [...new Set(TC.get(roles[role].years, true).data.map((r) => r.player))].sort(d3.ascending);
  }

  function redrawCareer() {
    dash.draw('career_roster');
    dash.draw('career_chart');
    dash.draw('geo_travel');
    dash.draw('geo_travel_note');
  }

  function addCareer(role, player, replaceLast) {
    const list = comparison[role];
    career.elements.discipline.value = role;
    let message = player + ' is already in the comparison.';
    if (!list.includes(player)) {
      if (list.length === comparisonLimit && !replaceLast) return 'Remove a player to free one of the eight places.';
      const replaced = list.length === comparisonLimit ? list.pop() : null;
      list.push(player);
      message = replaced ? player + ' replaced ' + replaced + ' in the comparison.' : player + ' added to the comparison.';
    }
    redrawCareer();
    return message;
  }

  career.elements.discipline.addEventListener('change', () => {
    $('#career-feedback').textContent = '';
    redrawCareer();
  });
  career.elements.view.addEventListener('change', () => dash.draw('career_chart'));
  career.elements.player.addEventListener('input', () => {
    $('#career-feedback').textContent = TC.coverageHint(career.elements.player.value);
  });
  career.addEventListener('submit', (event) => {
    event.preventDefault();
    const role = career.elements.discipline.value;
    const player = findName(careerNames(role), career.elements.player.value);
    $('#career-feedback').textContent = player ? addCareer(role, player, false)
      : TC.coverageHint(career.elements.player.value) || 'Choose a player from the suggestions.';
    if (player && comparison[role].includes(player)) {
      career.elements.player.value = '';
      TC.selectPlayer(role, player);
    }
  });
  $('#career-reset').addEventListener('click', () => {
    const role = career.elements.discipline.value;
    comparison[role] = [...defaults[role]];
    $('#career-feedback').textContent = 'Default comparison restored.';
    redrawCareer();
  });
  $('#spotlight-add').addEventListener('click', () => {
    if (!selection) return;
    const feedback = $('#spotlight-feedback');
    feedback.textContent = addCareer(selection.role, selection.player, true) + ' ';
    const link = document.createElement('a');
    link.href = '#career-compare';
    link.textContent = 'View comparison';
    feedback.append(link);
  });

  dash.draw('career_roster', (el) => {
    const role = career.elements.discipline.value;
    const names = careerNames(role);
    const players = comparison[role];
    d3.select('#career-player-names').selectAll('option').data(names.filter((name) => !players.includes(name)), (d) => d)
      .join('option').attr('value', (d) => d);
    const roster = d3.select(el);
    const chips = roster.selectAll('.viz-chip').data(players, (d) => d).join((enter) => {
      const chip = enter.append('span').attr('class', 'viz-chip');
      const swatch = chip.append('svg').attr('class', 'viz-chip-swatch').attr('width', 21).attr('height', 8)
        .attr('aria-hidden', 'true');
      line(swatch, 1, 4, 20, 4, 'viz-chip-stroke');
      chip.append('button').attr('type', 'button').attr('class', 'viz-player-button');
      chip.append('span').attr('class', 'viz-coverage-badge').attr('hidden', '');
      chip.append('button').attr('type', 'button').attr('class', 'viz-chip-remove').text('×');
      return chip;
    });
    chips.each(function (player) {
      TC.playerMark(this, role, player);
      TC.comparisonMark(this, player);
    }).style('--viz-player-color', (_, i) => comparisonColors[i]);
    chips.select('line').attr('stroke-dasharray', (_, i) => comparisonPatterns[i]);
    chips.select('.viz-coverage-badge').attr('hidden', (player) => partialCareer(player) ? null : '')
      .text((player) => partialCareer(player) ? partialLabel : '');
    chips.select('.viz-player-button').text((d) => d).on('click', (_, player) => TC.selectPlayer(role, player));
    chips.select('.viz-chip-remove').attr('aria-label', (d) => 'Remove ' + d).on('click', (_, player) => {
      comparison[role] = players.filter((name) => name !== player);
      $('#career-feedback').textContent = player + ' removed from the comparison.';
      redrawCareer();
      career.elements.player.focus();
    });
    TC.refreshComparisonFocus();
  });

  function yearlyIndex(row, role) {
    if (role === 'bat') {
      const expected = row.xr / row.xo;
      return expected > 0 ? 100 * (row.runs / expected + 3) / (row.outs + 3) : NaN;
    }
    const expected = row.xc / row.xw;
    return expected > 0 ? 100 * (row.wkts + 3) / (row.conc / expected + 3) : NaN;
  }

  function careerSeries(player, role, current, baseline, rolling) {
    const metric = roles[role];
    const record = baseline.get(player) || [];
    const first = d3.min(record, (r) => r.year);
    const last = d3.max(record, (r) => r.year);
    if (first === undefined) return {player, points: [], gaps: []};
    const active = new Map((current.get(player) || []).map((r) => [r.year, r]));
    const allYears = new Set(record.map((r) => r.year));
    const within = d3.range(Math.max(first, TC.F.y0), Math.min(last, TC.F.y1) + 1);
    const gaps = [];
    const annual = within.map((year) => {
      const a = active.get(year);
      if (!a) {
        gaps.push({year, reason: allYears.has(year) ? 'No matches under these filters' : 'No recorded appearance'});
        return null;
      }
      if (a.balls < metric.min) {
        gaps.push({year, reason: int(a.balls) + ' balls; below the ' + metric.min + '-ball minimum'});
        return null;
      }
      return a;
    });
    const points = within.map((year, i) => {
      const axis = year - first + 1;
      const point = {player, year, axis, value: NaN};
      if (!rolling) {
        const a = annual[i];
        return a ? {...point, ...a, value: yearlyIndex(a, role)} : point;
      }
      if (i < 2) return point;
      const window = annual.slice(i - 2, i + 1);
      if (!window.every(Boolean)) return point;
      const fields = role === 'bat' ? ['xr', 'xo', 'runs', 'outs'] : ['xc', 'xw', 'conc', 'wkts'];
      for (const key of ['balls', 'tests', ...fields]) point[key] = d3.sum(window, (r) => r[key]);
      point.value = yearlyIndex(point, role);
      return point;
    });
    return {player, points, gaps, first};
  }

  dash.draw('career_chart', (el) => {
    const role = career.elements.discipline.value;
    const mode = career.elements.view.value;
    const isCalendar = mode === 'calendar', rolling = mode === 'rolling';
    const metric = roles[role], data = TC.get(metric.years);
    if (!TC.ready(el, data)) return;
    const current = d3.group(data.data, (r) => r.player);
    const baseline = d3.group(TC.get(metric.years, true).data, (r) => r.player);
    const series = comparison[role].map((p) => careerSeries(p, role, current, baseline, rolling));
    const all = series.flatMap((d) => d.points);
    const eligible = all.filter((d) => Number.isFinite(d.value));
    if (!eligible.length) {
      el.textContent = series.length ? 'No qualifying seasons in this view and filter selection.' : 'Add players to compare their careers.';
      return;
    }
    const w = el.clientWidth, h = w < 500 ? 312 : 365, m = {t: 30, r: 19, b: 42, l: 41};
    const unit = isCalendar ? 'Calendar year' : 'Career year' + (rolling ? ' (window end)' : '');
    const date = (d) => isCalendar ? d.year : d.axis;
    const lo = d3.min(all, date), hi = d3.max(all, date);
    const x = d3.scaleLinear([lo - 0.18, hi + (lo === hi ? 0.82 : 0.18)], [m.l, w - m.r]);
    const y = d3.scaleLinear([Math.min(85, d3.min(eligible, (r) => r.value) - 8),
      Math.max(115, d3.max(eligible, (r) => r.value) + 8)], [h - m.b, m.t]).nice();
    const svg = chart(el, h, metric.plus + ' comparison by ' + unit.toLowerCase());
    svg.append('rect').attr('class', 'viz-baseline-band').attr('x', m.l).attr('y', y(102))
      .attr('width', w - m.r - m.l).attr('height', y(98) - y(102));
    axes(svg, w, h, m, x, y, [unit, metric.plus], (tick) => Number.isInteger(tick) ? String(tick) : '');
    line(svg, m.l, y(100), w - m.r, y(100), 'viz-reference');
    const trend = d3.line().defined((d) => Number.isFinite(d.value)).x((d) => x(date(d))).y((d) => y(d.value));
    const lines = svg.append('g'), dots = svg.append('g');
    const tip = TC.tip(el);
    series.forEach(({player, points}, i) => {
      const color = comparisonColors[i];
      const observed = points.filter((d) => Number.isFinite(d.value));
      if (!observed.length) return;
      const path = trend(points);
      const seriesLine = lines.append('g').attr('data-series', player);
      TC.comparisonMark(seriesLine.node(), player);
      seriesLine.append('path').attr('class', 'viz-career-line').attr('data-player', player)
        .attr('d', path).style('stroke', color).attr('stroke-dasharray', comparisonPatterns[i]);
      seriesLine.append('path').attr('class', 'viz-career-hit').attr('d', path).attr('aria-hidden', 'true');
      const group = dots.append('g').style('--viz-dot-color', color);
      TC.comparisonMark(group.node(), player);
      group.selectAll('circle').data(observed).join('circle').attr('class', 'viz-dot viz-career-dot')
        .attr('cx', (d) => x(date(d))).attr('cy', (d) => y(d.value)).attr('r', player === TC.selectionFor(role) ? 4.4 : 3.2)
        .each(function (d) {
          TC.playerMark(this, role, player);
          const season = rolling ? (d.year - 2) + '–' + d.year : String(d.year);
          TC.chartTarget(d3.select(this), el, tip, () => [
            player + ' · ' + season + (partialCareer(player) ? ' · ' + partialLabel : ''),
            metric.plus + ' ' + one(d.value) + (isCalendar ? '' : ' · career year ' + d.axis),
            sample(d, role)
          ], () => [x(date(d)), y(d.value)], () => TC.selectPlayer(role, player));
        });
    });
    const legend = d3.select(el);
    const gaps = series.filter((player) => player.gaps.length);
    if (gaps.length) {
      const notes = legend.append('details').attr('class', 'viz-gap-details');
      notes.append('summary').text('Why lines break');
      gaps.forEach(({player, gaps: years}) => notes.append('p').attr('class', 'tc-note')
        .text(player + ' · ' + years.map(({year, reason}) => year + ': ' + reason).join(' · ')));
    }
    const missing = series.filter((d) => !d.points.some((p) => Number.isFinite(p.value)));
    if (missing.length) legend.append('p').attr('class', 'tc-note')
      .text('No qualifying data in this view: ' + missing.map((d) => d.player).join(', ') + '.');
    TC.refreshComparisonFocus();
  });

  let matchBands;
  const conditionsCache = {};
  function conditionsThirds(ml) {
    if (matchBands) return matchBands;
    const fields = ['xrc', 'xoc', 'xrb', 'xob'];
    const byMatch = d3.rollups(ml.bat, (rows) => fields.map((key) => d3.sum(rows, (r) => r[ml.bc[key]])),
      (r) => r[ml.bc.m]);
    const ordered = byMatch.map(([id, [runs, outs, phaseRuns, phaseOuts]]) =>
      ({id, score: (runs / outs) / (phaseRuns / phaseOuts)}))
      .filter((r) => Number.isFinite(r.score)).sort((a, b) => a.score - b.score || a.id - b.id);
    const third = Math.floor(ordered.length / 3);
    const hardest = ordered.slice(0, third), easiest = ordered.slice(-third);
    matchBands = {
      buckets: new Map([...hardest.map((r) => [r.id, 'hard']), ...easiest.map((r) => [r.id, 'easy'])]),
      thresholds: [hardest.at(-1)?.score, easiest[0]?.score]
    };
    return matchBands;
  }
  TC.geographyCharts = {
    chart, axes, line, axisText, conditionsThirds,
    selected(comparing) {
      const role = comparing ? career.elements.discipline.value : selection?.role;
      return {role, players: comparing ? comparison[role] : selection ? [selection.player] : []};
    }
  };

  function conditionTotals(rows, fields) {
    return Object.fromEntries(fields.map((key) => [key, d3.sum(rows, (r) => r[key])]));
  }

  function matchFactor(totals, role) {
    const {ir, io, oR, oO, conc, wkts, oC, oW} = totals;
    if (role === 'bat') return io > 0 && oR > 0 && oO > 0 ? (ir / io) / (oR / oO) : NaN;
    return wkts > 0 && conc > 0 && oW > 0 ? (oC / oW) / (conc / wkts) : NaN;
  }

  function conditions(role) {
    const ml = TC.ml();
    if (!ml) return [];
    const key = JSON.stringify(TC.F);
    if (conditionsCache[role]?.key === key) return conditionsCache[role].rows;
    const bands = conditionsThirds(ml).buckets;
    const metric = roles[role], batting = role === 'bat';
    const columns = batting ? ml.bc : ml.wc;
    const fields = batting ? ['balls', 'outs', 'runs', 'xr', 'xo', 'ir', 'io', 'oR', 'oO']
      : ['balls', 'wkts', 'conc', 'xc', 'xw', 'oC', 'oW'];
    const available = new Set(cohort(role).data.map((r) => r.player));
    const perPlayer = d3.group(ml[role].filter((r) => bands.has(r[columns.m]) &&
      available.has(ml.players[r[columns.p]]) && TC.passesMatch(r, columns, true)), (r) => ml.players[r[columns.p]]);
    const results = [];
    for (const [player, rows] of perPlayer) {
      const grouped = d3.group(rows, (r) => bands.get(r[columns.m]), (r) => r[columns.m]);
      const split = (band) => {
        const matches = [...(grouped.get(band)?.values() || [])].map((match) => Object.fromEntries(
          fields.map((field) => [field, d3.sum(match, (r) => r[columns[field]])])));
        const totals = conditionTotals(matches, fields);
        const factor = matchFactor(totals, role);
        const rating = batting ? 100 * (totals.runs * totals.xo) / (totals.outs * totals.xr)
          : 100 * (totals.xc * totals.wkts) / (totals.xw * totals.conc);
        return {...totals, factor, rating, tests: matches.length, matches};
      };
      const hard = split('hard'), easy = split('easy');
      if ([hard, easy].every((r) => r.tests >= 5 && r.balls >= metric.min && Number.isFinite(r.factor))) {
        results.push({player, hard, easy, balls: hard.balls + easy.balls});
      }
    }
    conditionsCache[role] = {key, rows: results};
    return results;
  }

  function matchInterval(split, role) {
    if (split.tests < 10) return null;
    if (split.interval !== undefined) return split.interval;
    const fields = role === 'bat' ? ['ir', 'io', 'oR', 'oO'] : ['conc', 'wkts', 'oC', 'oW'];
    const random = d3.randomLcg(0.71);
    const samples = [];
    for (let i = 0; i < 800; i++) {
      const totals = Object.fromEntries(fields.map((key) => [key, 0]));
      for (let j = 0; j < split.tests; j++) {
        const match = split.matches[Math.floor(random() * split.tests)];
        fields.forEach((key) => { totals[key] += match[key]; });
      }
      const estimate = matchFactor(totals, role);
      if (Number.isFinite(estimate)) samples.push(estimate);
    }
    samples.sort(d3.ascending);
    split.interval = samples.length >= 760 ? [d3.quantileSorted(samples, 0.025), d3.quantileSorted(samples, 0.975)] : null;
    return split.interval;
  }

  const conditionsRole = $('#conditions-role');
  conditionsRole.addEventListener('change', () => {
    dash.draw('conditions_chart');
    dash.draw('conditions_note');
  });
  dash.draw('conditions_chart', (el) => {
    const role = conditionsRole.value;
    const metric = roles[role], data = cohort(role);
    if (!TC.ready(el, data)) return;
    const rows = conditions(role);
    if (!rows.length) { el.textContent = 'No players have enough data in both scoring environments.'; return; }
    const w = el.clientWidth, m = {t: 42, r: 19, b: 43, l: 45}, h = w - m.r - m.l + m.t + m.b;
    const values = rows.flatMap((r) => [r.easy.factor, r.hard.factor]);
    const domain = [Math.max(0, Math.min(0.8, d3.min(values) - 0.08)), Math.max(1.25, d3.max(values) + 0.08)];
    const x = d3.scaleLinear(domain, [m.l, w - m.r]).nice();
    const y = d3.scaleLinear(x.domain(), [h - m.b, m.t]);
    const svg = chart(el, h, 'Match factor in high-scoring and hard-scoring Tests');
    const tick = d3.format('.2~f');
    axes(svg, w, h, m, x, y, ['High-scoring Tests · Match factor', 'Hard-scoring Tests · Match factor'], tick, tick);
    line(svg, m.l, h - m.b, w - m.r, m.t, 'viz-diagonal');
    line(svg, x(1), m.t, x(1), h - m.b, 'viz-soft-reference');
    line(svg, m.l, y(1), w - m.r, y(1), 'viz-soft-reference');
    const tip = TC.tip(el);
    const pinned = rows.find((r) => r.player === TC.selectionFor(role));
    const px = (r) => x(r.easy.factor), py = (r) => y(r.hard.factor);
    const size = d3.scaleSqrt([0, d3.max(rows, (r) => r.balls)], [2.5, w < 480 ? 6.5 : 9]);
    const splitDetails = (label, d, full) => {
      const lines = [label + ' ' + two(d.factor) + '×' + (Number.isFinite(d.rating) ? ' · ' + metric.plus + ' ' + one(d.rating) : ''),
        sample(d, role)];
      if (!full) return lines;
      const interval = matchInterval(d, role);
      lines.push(interval ? '95% match interval ' + interval.map(two).join('–') + '×' : '95% match interval unavailable');
      return lines;
    };
    svg.append('g').selectAll('circle').data([...rows].sort((a, b) => Number(a === pinned) - Number(b === pinned) || b.balls - a.balls))
      .join('circle').attr('class', 'viz-dot viz-' + role).attr('cx', px).attr('cy', py).attr('r', (r) => size(r.balls))
      .each(function (r) {
        TC.playerMark(this, role, r.player);
        TC.chartTarget(d3.select(this), el, tip, (full = true) => [
          r.player, ...splitDetails('High-scoring', r.easy, full), ...splitDetails('Hard-scoring', r.hard, full)
        ], () => [px(r), py(r)], () => TC.selectPlayer(role, r.player));
      });
    const label = labelsInside(svg, {left: m.l + 2, right: w - m.r - 3, top: m.t + 3, bottom: h - m.b - 3});
    if (pinned) label(surname(pinned.player), [
      ...pointPlaces(px(pinned), py(pinned), size(pinned.balls)),
      [m.l + 8, m.t + 34], [w - m.r - 8, h - m.b - 28, 'end']
    ], 'viz-lab-pinned', [px(pinned), py(pinned)]);
    label('Better when scoring is hard', [[m.l + 7, m.t + 18], [m.l + 7, m.t + 32]], 'viz-lab-region');
    label('Better when scoring is easy', [[w - m.r - 7, h - m.b - 10, 'end'],
      [w - m.r - 7, h - m.b - 26, 'end']], 'viz-lab-region');
  });

  dash.draw('conditions_note', (el) => {
    const role = conditionsRole.value;
    const model = TC.ml();
    if (!model) { el.textContent = ''; return; }
    const rows = conditions(role);
    const [hard, easy] = conditionsThirds(model).thresholds;
    const active = TC.selectionFor(role);
    const unavailable = active && !rows.some((r) => r.player === active);
    el.textContent = rows.length + ' qualifying players. Relative to the model’s phase baseline, the hardest third is at or below ' +
      two(hard) + '× and the easiest at or above ' + two(easy) + '×. Hover, tap or focus a dot for the 95% match-bootstrap interval ' +
      'when both denominators are stable and the split has at least 10 Tests.' +
      (unavailable ? ' ' + active + ' lacks a qualifying split under these filters.' : '');
  });
})();
