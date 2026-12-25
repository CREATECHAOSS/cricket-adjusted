/* Host geography from match metadata, kept separate from cricket territory and team-relative venue side. */
(() => {
  const $ = (id) => document.getElementById(id);
  const {chart, axes, line, axisText, conditionsThirds, selected} = TC.geographyCharts;
  const regions = ['SENA', 'Asia', 'Caribbean', 'Other'];
  const regionTerritories = {
    SENA: ['South Africa', 'England', 'New Zealand', 'Australia'],
    Asia: ['Afghanistan', 'Bangladesh', 'India', 'Pakistan', 'Sri Lanka', 'UAE'],
    Caribbean: ['West Indies']
  };
  const physicalPlaces = new Map(Object.entries({
    Wales: ['Cardiff', 'Sophia Gardens, Cardiff'],
    'Northern Ireland': ['Belfast'],
    'Antigua and Barbuda': ['Antigua', 'North Sound', "St John's"],
    Barbados: ['Barbados', 'Bridgetown'],
    Dominica: ['Dominica', 'Roseau'],
    Grenada: ['Grenada', "St George's"],
    Guyana: ['Guyana', 'Providence'],
    Jamaica: ['Jamaica', 'Kingston'],
    'Saint Kitts and Nevis': ['Basseterre', 'St Kitts'],
    'Saint Lucia': ['St Lucia', 'Gros Islet'],
    'Saint Vincent and the Grenadines': ['St Vincent', 'Kingstown'],
    'Trinidad and Tobago': ['Trinidad', 'Port of Spain', 'Tarouba']
  }).flatMap(([country, places]) => places.map((place) => [place, country])));

  const territory = (match, columns) => match[columns.country] === 'Other'
    ? 'Unknown host' : match[columns.country] || 'Unknown host';
  const physical = (match, columns) => physicalPlaces.get(match[columns.place]) || territory(match, columns);
  TC.hostRegion = (match, columns) => {
    const host = territory(match, columns);
    if (host === 'Unknown host') return '';
    return Object.keys(regionTerritories).find((region) => regionTerritories[region].includes(host)) || 'Other';
  };
  TC.hostFilterValue = (match, columns, value) => value.startsWith('p:')
    ? 'p:' + physical(match, columns) : territory(match, columns);

  function hostOptions(ml, region = '') {
    const matches = ml.M.filter((m) => !region || TC.hostRegion(m, ml.mc) === region);
    const groups = d3.rollup(matches, (rows) => new Set(rows.map((m) => physical(m, ml.mc))),
      (m) => territory(m, ml.mc));
    return {
      territories: [...groups.keys()].sort(d3.ascending),
      countries: [...new Set([...groups.values()].flatMap((names) => names.size > 1 ? [...names] : []))].sort(d3.ascending)
    };
  }

  TC.fillHostFilter = (select, ml, filter) => {
    const {territories, countries} = hostOptions(ml, filter.region);
    const group = (title, options) => {
      const element = document.createElement('optgroup');
      element.label = title;
      element.append(...options);
      return element;
    };
    select.replaceChildren(new Option('Any host', ''), group('Cricket territories',
      territories.map((name) => new Option(name, name))));
    if (countries.length) select.append(group('Physical countries and islands',
      countries.map((name) => new Option(name, 'p:' + name))));
    if (![...select.options].some((option) => option.value === filter.country)) filter.country = '';
    select.value = filter.country;
  };

  TC.setHostFilter = (value) => {
    TC.F.country = value;
    dash.draw('f_country');
    TC.redrawModel();
  };

  const macroView = $('geo-macro-view'), hostLevel = $('geo-host-level');
  const travelView = $('geo-player-view'), difficulty = $('geo-difficulty');
  const trendColors = [...dash.colors, 'var(--geo-series-5)'];
  const patterns = [null, '6 3', '2 3', '8 3 2 3', '12 4'];
  const whole = d3.format(',d'), one = d3.format('.1f'), two = d3.format('.2f');
  const shortMetric = {bat: 'Bat+', bowl: 'Bowl+'};
  const hardLabel = {hard: 'Hardest third', easy: 'Easiest third'};
  const regionChip = (name) => ({kind: 'region', name});
  const activeSeries = [
    regionChip('SENA'), regionChip('Asia'), regionChip('Caribbean'), null, null
  ];
  const macroFields = ['ir', 'io', 'balls'];
  const travelFields = {
    bat: ['runs', 'outs', 'balls', 'xr', 'xo'],
    bowl: ['conc', 'wkts', 'balls', 'xc', 'xw']
  };
  let filteredKey, filteredRows = {};

  // macro: host-level scoring conditions keep every player's balls, even with "Full 2001+ careers only" on.
  function rowsFor(ml, role, macro = false) {
    const key = JSON.stringify(TC.F);
    if (key !== filteredKey) {
      filteredRows = {};
      filteredKey = key;
    }
    const columns = role === 'bat' ? ml.bc : ml.wc, slot = role + (macro ? ':macro' : '');
    return filteredRows[slot] ||= ml[role].filter((row) => TC.passesMatch(row, columns, true, macro));
  }

  function pool(rows, columns, fields) {
    const matchIds = new Set();
    const totals = Object.fromEntries(fields.map((field) => [field, 0]));
    for (const row of rows) {
      matchIds.add(row[columns.m]);
      for (const field of fields) totals[field] += row[columns[field]];
    }
    return {...totals, tests: matchIds.size};
  }

  function macroPool(rows, ml) {
    const totals = pool(rows, ml.bc, macroFields);
    return {...totals, average: totals.io > 0 ? totals.ir / totals.io : null};
  }

  function macroDetails(name, totals) {
    return [name, two(totals.average) + ' batter runs per dismissal',
      whole(totals.tests) + ' Tests · ' + whole(totals.balls) + ' balls',
      whole(totals.ir) + ' batter runs · ' + whole(totals.io) + ' dismissals'];
  }

  function travelPool(rows, columns, role) {
    const totals = pool(rows, columns, travelFields[role]);
    const {runs, outs, xr, xo, conc, wkts, xc, xw} = totals;
    let value = null;
    if (role === 'bat' && outs > 0 && xr > 0 && xo > 0) value = 100 * (runs / outs) / (xr / xo);
    if (role === 'bowl' && wkts > 0 && conc > 0 && xw > 0 && xc > 0) value = 100 * (xc / xw) / (conc / wkts);
    return {...totals, value, small: totals.tests < 2 || totals.balls < (role === 'bat' ? 300 : 600)};
  }

  function travelDetails(title, role, totals) {
    const batting = role === 'bat';
    const count = batting ? totals.outs : totals.wkts;
    return [
      title,
      shortMetric[role] + (totals.value === null ? ' unavailable' : ' ' + one(totals.value)),
      whole(totals.tests) + ' Tests · ' + whole(totals.balls) + ' balls · ' +
        whole(count) + (batting ? ' dismissals' : ' wickets'),
      batting ? whole(totals.runs) + ' runs · ' + two(totals.xr) + ' expected runs · ' + two(totals.xo) + ' expected dismissals'
        : whole(totals.conc) + ' conceded · ' + two(totals.xc) + ' expected runs · ' + two(totals.xw) + ' expected wickets',
      ...(totals.small ? ['Small sample'] : []),
      ...(totals.value === null ? ['Insufficient scoring or wicket data for an index'] : [])
    ];
  }

  function showEmpty(el, message) {
    el.textContent = message;
  }

  function plotRowLabel(svg, text, x, y, width) {
    const label = axisText(svg, '', x, y, 'start');
    const words = text.split(' ');
    const lines = [];
    let part = '';
    words.forEach((word) => {
      const next = [part, word].filter(Boolean).join(' ');
      label.text(next);
      if (part && label.node().getComputedTextLength() > width) {
        lines.push(part);
        part = word;
      } else part = next;
    });
    lines.push(part);
    label.text(null).selectAll('tspan').data(lines).join('tspan').attr('x', x)
      .attr('y', (_, i) => y + (i - (lines.length - 1) / 2) * 17).text((word) => word);
  }

  function rowAxis(svg, axis, ends, width, height, caption) {
    svg.append('g').attr('transform', 'translate(0,' + (height - 39) + ')')
      .call(d3.axisBottom(axis).ticks(Math.max(2, Math.floor((ends[1] - ends[0]) / 58))));
    axisText(svg, caption, width / 2, height - 5);
  }

  function ranking(el, ml, rows) {
    const isPhysical = hostLevel.value === 'physical';
    const lookup = isPhysical ? physical : territory;
    const groups = d3.rollups(rows, (group) => macroPool(group, ml), (row) => lookup(ml.M[row[ml.bc.m]], ml.mc))
      .map(([name, stats]) => ({name, ...stats}))
      .sort((a, b) => Number(a.tests < 5 || a.average === null) - Number(b.tests < 5 || b.average === null) ||
        (a.average ?? Infinity) - (b.average ?? Infinity) || d3.ascending(a.name, b.name));
    const average = macroPool(rows, ml).average;
    if (average === null) { showEmpty(el, 'No qualifying dismissal data for these filters.'); return; }
    const w = el.clientWidth, rowHeight = 38, height = 56 + groups.length * rowHeight;
    const left = w < 490 ? 104 : 213, right = w - 57;
    const values = [average, ...groups.map((r) => r.average).filter(Number.isFinite)];
    const x = d3.scaleLinear([d3.min(values) - 1.5, d3.max(values) + 1.5], [left, right]).nice();
    const svg = chart(el, height, 'Host ranking by batter runs per dismissal');
    const tip = TC.tip(el);
    const expanded = new Set(hostOptions(ml).countries);
    line(svg, x(average), 4, x(average), height - 40, 'viz-reference viz-diagonal');
    groups.forEach((r, i) => {
      const y = rowHeight / 2 + i * rowHeight;
      const group = svg.append('g').attr('class', 'geo-rank-row').attr('data-host', r.name)
        .attr('data-tests', r.tests).attr('data-average', r.average);
      const filter = isPhysical && expanded.has(r.name) ? 'p:' + r.name : r.name;
      const point = r.average === null ? right : x(r.average);
      line(group, 0, y + rowHeight / 2, w, y + rowHeight / 2, 'viz-row-rule');
      group.append('rect').attr('x', 0).attr('y', y - rowHeight / 2).attr('width', w).attr('height', rowHeight).attr('fill', 'transparent');
      const name = w < 490 && r.name === 'Saint Vincent and the Grenadines' ? 'St Vincent & Grenadines' : r.name;
      plotRowLabel(group, name, 0, y + 4, left - 8);
      axisText(group, r.average === null ? '—' : two(r.average), w - 1, y - 3, 'end', 'tc-axlab geo-rank-value');
      axisText(group, whole(r.tests) + (r.tests === 1 ? ' Test' : ' Tests'), w - 1, y + 11, 'end', 'tc-axlab geo-rank-count');
      if (r.average !== null) {
        group.append('circle').attr('class', r.tests < 5 ? 'geo-dot geo-small' : 'geo-dot')
          .attr('cx', point).attr('cy', y).attr('r', 4);
      }
      TC.chartTarget(group, el, tip, () => r.average === null ? [r.name, 'No recorded dismissals'] : [
        ...macroDetails(r.name, r), ...(r.tests < 5 ? ['Fewer than five covered Tests'] : []),
        'Select to filter the page to this host'
      ], () => [point, y], () => {
        TC.setHostFilter(filter);
        el.querySelector('.geo-rank-row')?.focus({preventScroll: true});
      });
    });
    rowAxis(svg, x, [left, right], w, height, 'Batter runs per dismissal');
  }

  const seriesKey = ({kind, name}) => kind + ':' + name;
  function toggleSeries(series) {
    const active = activeSeries.findIndex((item) => item && seriesKey(item) === seriesKey(series));
    const empty = activeSeries.indexOf(null);
    const status = $('geo-trend-message');
    status.textContent = '';
    if (active >= 0) activeSeries[active] = null;
    else if (empty >= 0) activeSeries[empty] = series;
    else {
      status.textContent = 'Remove a series to compare up to five at a time.';
      return;
    }
    dash.draw('geo_trend_controls');
    dash.draw('geo_macro');
  }

  function seriesColor(series) {
    return trendColors[activeSeries.findIndex((item) => item && seriesKey(item) === seriesKey(series))];
  }

  function seriesLabel(series) {
    if (series.kind === 'region') return series.name;
    const differentGrouping = series.kind !== hostLevel.value ||
      activeSeries.some((item) => item && item.name === series.name && item.kind !== series.kind);
    return series.name + (differentGrouping ? ' (' + series.kind + ')' : '');
  }

  $('geo-add-host').addEventListener('submit', (event) => {
    event.preventDefault();
    const name = $('geo-trend-host').value;
    if (name) toggleSeries({kind: hostLevel.value, name});
  });
  macroView.addEventListener('change', () => {
    $('geo-trend-controls').hidden = macroView.value !== 'trend';
    dash.draw('geo_trend_controls');
    dash.draw('geo_macro_note');
    dash.draw('geo_macro');
  });
  hostLevel.addEventListener('change', () => {
    $('geo-trend-message').textContent = '';
    dash.draw('geo_trend_controls');
    dash.draw('geo_macro_note');
    dash.draw('geo_macro');
  });

  dash.draw('geo_trend_controls', (select) => {
    const ml = TC.ml();
    if (!ml) return;
    const kind = hostLevel.value;
    const host = kind === 'physical' ? physical : territory;
    const names = [...new Set(ml.M.map((m) => host(m, ml.mc)))].sort(d3.ascending);
    const picked = new Set(activeSeries.filter(Boolean).map(seriesKey));
    const value = select.value;
    select.replaceChildren(new Option('Choose a host', ''), ...names.filter((name) => !picked.has(seriesKey({kind, name})))
      .map((name) => new Option(name, name)));
    if ([...select.options].some((option) => option.value === value)) select.value = value;
    d3.select('#geo-region-chips').selectAll('button').data(regions.map(regionChip), seriesKey).join('button')
      .attr('class', 'tc-btn geo-chip').attr('type', 'button')
      .attr('aria-pressed', (series) => picked.has(seriesKey(series)))
      .style('--geo-ink', seriesColor).text((series) => series.name)
      .on('click', (_, series) => toggleSeries(series));
    d3.select('#geo-host-chips').selectAll('button').data(activeSeries.filter((item) => item && item.kind !== 'region'), seriesKey)
      .join('button').attr('type', 'button').attr('class', 'tc-btn geo-chip')
      .attr('aria-pressed', 'true')
      .attr('aria-label', (series) => 'Remove ' + series.name + ' from trends')
      .style('--geo-ink', seriesColor)
      .text((series) => seriesLabel(series) + ' ×')
      .on('click', (_, series) => {
        toggleSeries(series);
        select.focus();
      });
  });

  function seriesRows(rows, ml, {kind, name}) {
    const lookup = kind === 'region' ? TC.hostRegion : kind === 'physical' ? physical : territory;
    return rows.filter((row) => lookup(ml.M[row[ml.bc.m]], ml.mc) === name);
  }

  function trends(el, ml, rows) {
    const yearOf = (row) => ml.M[row[ml.bc.m]][ml.mc.year];
    const start = Math.max(ml.yMin, TC.F.y0), end = Math.min(ml.yMax, TC.F.y1);
    const bin = (year) => ml.yMin + 5 * Math.floor((year - ml.yMin) / 5);
    const bins = d3.range(bin(start), end + 1, 5);
    const series = activeSeries.flatMap((item, index) => {
      if (!item) return [];
      const groups = d3.group(seriesRows(rows, ml, item), (r) => bin(yearOf(r)));
      const points = bins.map((year) => ({
        year, ...macroPool(groups.get(year) || [], ml),
        from: Math.max(year, start), to: Math.min(year + 4, end),
        partial: year < start || year + 4 > end
      }));
      return [{...item, index, points}];
    });
    const live = series.flatMap((item) => item.points.filter((p) => p.average !== null));
    if (!live.length) {
      showEmpty(el, series.length ? 'No dismissal data for these series under the current filters.' : 'Select a region or add a host to compare.');
      return;
    }
    const w = el.clientWidth, h = w < 500 ? 290 : 365, m = {t: 29, r: 20, b: 43, l: 37};
    const values = live.map((p) => p.average);
    const x = d3.scalePoint(bins, [m.l, w - m.r]).padding(0.2);
    const y = d3.scaleLinear([d3.min(values) - 1.5, d3.max(values) + 1.5], [h - m.b, m.t]).nice();
    const svg = chart(el, h, 'Batter runs per dismissal by five-year period');
    axes(svg, w, h, m, x, y, ['Five-year period (start year)', 'Batter runs per dismissal']);
    const tip = TC.tip(el);
    const segment = d3.line().defined((p) => p.average !== null && p.tests >= 5 && !p.partial)
      .x((p) => x(p.year)).y((p) => y(p.average));
    series.forEach((item) => {
      const {name, index, points} = item;
      const dots = points.filter((p) => p.average !== null);
      if (!dots.length) return;
      const group = svg.append('g').style('--geo-ink', trendColors[index]).attr('data-series', name);
      group.append('path').attr('class', 'geo-trend-line').attr('d', segment(points))
        .attr('stroke-dasharray', patterns[index]);
      group.selectAll('circle').data(dots).join('circle')
        .attr('class', (p) => p.tests < 5 || p.partial ? 'geo-dot geo-small' : 'geo-dot')
        .attr('cx', (p) => x(p.year)).attr('cy', (p) => y(p.average)).attr('r', 4.6)
        .attr('data-period', (p) => p.year).attr('data-tests', (p) => p.tests)
        .each(function (p) {
          const years = p.from === p.to ? String(p.from) : p.from + '–' + p.to;
          TC.chartTarget(d3.select(this), el, tip, () => [
            ...macroDetails(seriesLabel(item) + ' · ' + years, p), ...(p.partial ? ['Partial five-year period'] : []),
            ...(p.tests < 5 ? ['Fewer than five covered Tests'] : [])
          ], () => [x(p.year), y(p.average)]);
        });
    });
    const missing = series.filter((item) => item.points.every((p) => p.average === null));
    if (missing.length) d3.select(el).append('p').attr('class', 'tc-note')
      .text('No scoring data under these filters for ' + missing.map((item) => item.name).join(', ') + '.');
  }

  const leaderHost = $('geo-leader-host'), leaderRole = $('geo-leader-role');
  [leaderHost, leaderRole].forEach(control => control.addEventListener('change', () => dash.draw('geo_macro')));
  function leaderboard(el, ml) {
    const lookup = hostLevel.value === 'physical' ? physical : territory;
    const macro = rowsFor(ml, 'bat', true);
    const hosts = d3.rollups(macro, rs => macroPool(rs, ml), r => lookup(ml.M[r[ml.bc.m]], ml.mc)).sort((a,b)=>d3.ascending(a[0],b[0]));
    const previous = leaderHost.value;
    leaderHost.replaceChildren(...hosts.map(([name, stats]) => new Option(name + ' · ' + (stats.average === null ? '—' : two(stats.average)) + ' runs/wkt', name)));
    if(hosts.some(([name])=>name===previous)) leaderHost.value=previous;
    const role=leaderRole.value, columns=role==='bat'?ml.bc:ml.wc;
    const rows=rowsFor(ml,role).filter(r=>lookup(ml.M[r[columns.m]],ml.mc)===leaderHost.value);
    const leaders=d3.rollups(rows,rs=>travelPool(rs,columns,role),r=>ml.players[r[columns.p]])
      .map(([player,stats])=>({player,...stats})).filter(r=>Number.isFinite(r.value)&&!r.small).sort((a,b)=>b.value-a.value).slice(0,15);
    el.replaceChildren();
    const note=document.createElement('p');note.className='tc-note';note.textContent='Top 15 · At least 2 Tests and '+(role==='bat'?'300 balls faced':'600 balls bowled')+'. Select a player to carry them to Player Lab. Uses the current match filters.';el.append(note);
    if(!leaders.length){const empty=document.createElement('p');empty.textContent='No qualifying players for this host and filter selection.';el.append(empty);return;}
    const table=document.createElement('table');table.className='tc-table geo-leader-table';
    const head=table.createTHead().insertRow();['Player',shortMetric[role],'Balls','Tests'].forEach((label,i)=>{const th=document.createElement('th');if(i)th.className='tc-num';th.textContent=label;head.append(th);});
    const body=table.createTBody();leaders.forEach((r,i)=>{const row=body.insertRow();const button=document.createElement('span');button.className='viz-player-button';button.textContent=(i+1)+'. '+r.player;const open=()=>{TC.selectPlayer(role,r.player);document.getElementById('player-spotlight').scrollIntoView({block:'start'});};dash.pressable(button,open,'button');button.onclick=()=>{if(window.getSelection&&window.getSelection().toString().trim())return;open();};row.insertCell().append(button);[one(r.value),whole(r.balls),whole(r.tests)].forEach(value=>{const cell=row.insertCell();cell.className='tc-num';cell.textContent=value;});});el.append(table);
  }

  dash.draw('geo_macro_note', (el) => {
    const ml = TC.ml();
    if (!ml) return;
    if (macroView.value === 'players') { el.textContent = 'Compare players in the same host country. Higher Bat+ and Bowl+ are better; the host selector retains scoring difficulty in runs per wicket.'; return; }
    const baseline = macroPool(rowsFor(ml, 'bat', true), ml);
    if (macroView.value === 'trend') {
      el.textContent = 'Lines connect consecutive full periods with at least five Tests. Hollow dots mark smaller samples or partial periods. Coverage is patchy before 2006.';
      return;
    }
    const scope = baseline.average === null ? '' : ' Dashed line shows the current sample at ' + two(baseline.average) + '.';
    el.textContent = 'Lower means fewer runs off the bat per dismissal across all batting positions. Hosts with fewer than five Tests appear last with hollow dots.' +
      scope + ' Select a host to apply it as a page filter.';
  });
  dash.draw('geo_macro', (el) => {
    if (!TC.ready(el, TC.get('ml'))) return;
    const ml = TC.ml();
    const rows = rowsFor(ml, 'bat', true);
    $('geo-leader-controls').hidden = macroView.value !== 'players';
    if (macroView.value === 'players') leaderboard(el, ml);
    else if (macroView.value === 'trend') trends(el, ml, rows);
    else ranking(el, ml, rows);
  });

  function travelGroups(ml, role, players, band) {
    const columns = role === 'bat' ? ml.bc : ml.wc;
    const playerIds = new Set(players.map((name) => ml.players.indexOf(name)));
    const bands = band ? conditionsThirds(ml).buckets : null;
    const rows = rowsFor(ml, role).filter((row) => playerIds.has(row[columns.p]) &&
      (!bands || bands.get(row[columns.m]) === band));
    const byPlayer = d3.group(rows, (row) => ml.players[row[columns.p]]);
    const hostForRow = (row) => territory(ml.M[row[columns.m]], ml.mc);
    const regionsForHost = new Map(rows.map((row) => [hostForRow(row), TC.hostRegion(ml.M[row[columns.m]], ml.mc)]));
    const hosts = [...regionsForHost.keys()].sort(d3.ascending);
    const sideRows = ['Home', 'Away', 'Neutral'].map((name, index) => ({
      name, kind: 'side', pick: (row) => TC.matchSide(ml.M[row[columns.m]], row[columns.t], ml.mc) === index
    }));
    const regionRows = ['SENA', 'Asia'].map((name) => ({
      name, kind: 'region', pick: (row) => regionsForHost.get(hostForRow(row)) === name
    }));
    const groups = [{title: 'Home, away and neutral', rows: sideRows}, {title: 'SENA and Asia', rows: regionRows}];
    for (const region of [...regions, '']) {
      const members = hosts.filter((host) => regionsForHost.get(host) === region);
      if (members.length) groups.push({
        title: region ? region + ' hosts' : 'Unclassified hosts',
        rows: members.map((name) => ({name, kind: 'host', pick: (row) => hostForRow(row) === name}))
      });
    }
    return groups.map(({title, rows: groupRows}) => ({
      title,
      rows: groupRows.map(({name, kind, pick}) => ({
        name, kind, points: players.map((player) => ({player, ...travelPool((byPlayer.get(player) || []).filter(pick), columns, role)}))
      }))
    }));
  }

  function travelLegend(players, role, comparing) {
    const list = d3.select('#geo-player-key');
    // Spans, not <buttons>, so each player's name can be highlighted and copied.
    list.selectAll('.geo-chip').data(players, (player) => player).join('span')
      .attr('class', 'tc-btn geo-chip').attr('role', 'button').attr('tabindex', 0).style('cursor', 'pointer')
      .style('--geo-ink', (_, i) => TC.comparisonColors[i]).text((player) => player)
      .each(function (player) {
        TC.playerMark(this, role, player);
        if (comparing) TC.comparisonMark(this, player);
        else delete this.dataset.focusPlayer;
      })
      .on('keydown', (event, player) => {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        TC.selectPlayer(role, player);
      }).on('click', (_, player) => { if (window.getSelection && window.getSelection().toString().trim()) return; TC.selectPlayer(role, player); });
  }

  function drawTravel(el, groups, role, players, comparing) {
    const w = el.clientWidth, left = w < 490 ? 104 : 169, right = w - 48;
    const step = 12;
    const rowHeight = Math.max(32, 12 + step * players.length);
    const h = 45 + d3.sum(groups, (g) => 23 + g.rows.length * rowHeight);
    const values = groups.flatMap((group) => group.rows.flatMap((row) => row.points.map((p) => p.value))).filter(Number.isFinite);
    const x = d3.scaleLinear([Math.max(0, Math.min(80, d3.min(values) - 8 || 80)),
      Math.max(120, d3.max(values) + 8 || 120)], [left, right]).nice();
    const svg = chart(el, h, shortMetric[role] + ' by venue side, cricket region and host territory');
    line(svg, x(100), 6, x(100), h - 39, 'viz-reference viz-diagonal');
    const tip = TC.tip(el);
    let y = 0;
    for (const group of groups) {
      axisText(svg, group.title, 0, y + 15, 'start', 'tc-axlab geo-section-label');
      y += 23;
      for (const {name, kind, points} of group.rows) {
        const middle = y + rowHeight / 2;
        const row = svg.append('g').attr('data-geo-split', name).attr('data-split-kind', kind);
        plotRowLabel(row, name, 7, middle + 4, left - 15);
        line(row, 0, y + rowHeight, w, y + rowHeight, 'viz-row-rule');
        if (points.every((p) => p.tests === 0)) axisText(row, 'No data', w - 1, middle + 4, 'end');
        points.forEach((p, i) => {
          if (!p.tests) return;
          const py = middle + (i - (points.length - 1) / 2) * step;
          const px = p.value === null ? w - 21 : x(p.value);
          const color = TC.comparisonColors[i];
          const mark = row.append('g').style('--geo-ink', color).attr('data-tests', p.tests).attr('data-rating', p.value);
          TC.playerMark(mark.node(), role, p.player);
          if (comparing) TC.comparisonMark(mark.node(), p.player);
          const hitHeight = points.length === 1 ? rowHeight : step;
          const hitLeft = points.length === 1 ? 0 : left;
          mark.append('rect').attr('x', hitLeft).attr('y', py - hitHeight / 2)
            .attr('width', w - hitLeft).attr('height', hitHeight).attr('fill', 'transparent');
          mark.append('circle').attr('class', p.small ? 'geo-dot geo-small' : 'geo-dot')
            .attr('cx', px).attr('cy', py).attr('r', p.value === null ? 0 : 4.4);
          if (p.value === null) axisText(mark, '—', px, py + 4, 'middle', 'tc-axlab geo-unavailable');
          if (points.length === 1 && p.value !== null) axisText(mark, one(p.value), w - 1, py + 4, 'end');
          TC.chartTarget(mark, el, tip, () => travelDetails(p.player + ' · ' + name, role, p),
            () => [px, py], points.length > 1 ? () => TC.selectPlayer(role, p.player) : null);
        });
        y += rowHeight;
      }
    }
    rowAxis(svg, x, [left, right], w, h, shortMetric[role] + ' (100 = expected)');
    TC.refreshComparisonFocus();
  }

  for (const field of [travelView, difficulty]) {
    field.addEventListener('change', () => {
      dash.draw('geo_travel');
      dash.draw('geo_travel_note');
    });
  }
  dash.draw('geo_travel_note', (el) => {
    const range = difficulty.value;
    const comparing = travelView.value === 'comparison';
    el.textContent = 'Hollow dots flag one-Test splits, fewer than 300 balls faced, or fewer than 600 balls bowled. A dash means the sample has no usable index.' +
      (range ? ' ' + hardLabel[range] + ' uses the same fixed cutoffs as the conditions scatter.' : '') +
      (comparing ? ' This view follows the players and discipline in your career comparison.' : '');
  });
  dash.draw('geo_travel', (el) => {
    if (!TC.ready(el, TC.get('ml'))) return;
    const comparing = travelView.value === 'comparison';
    const {role, players} = selected(comparing);
    travelLegend(players, role, comparing);
    if (!players.length) { showEmpty(el, 'Select a spotlight player or add players to the career comparison.'); return; }
    const groups = travelGroups(TC.ml(), role, players, difficulty.value);
    if (groups.every((group) => group.rows.every((row) => row.points.every((p) => !p.tests)))) {
      showEmpty(el, players.join(', ') + ' · No recorded Tests in this view and filter selection.');
      return;
    }
    drawTravel(el, groups, role, players, comparing);
  });
})();
