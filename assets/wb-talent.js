// True Talent for the white-ball page: the joint ridge ratings (data/white-ball/wb_ridge_<fmt>.json, from
// scripts/wb_ridge_model.py) drawn as the Tests page's range plot, plus the flattest and toughest grounds.
// Only the active format's file is fetched, and only once the section is close to the screen.
// The ratings use every match in the format, so the page's match filters don't change them. The card's own Team,
// Role and Style menus only choose who is listed.
(function () {
  const $ = (s) => document.querySelector(s);
  const card = $('#wb-tt'), form = $('#wb-tt-controls'), status = $('#wb-tt-status'), filterNote = $('#wb-tt-filtered');
  const TOP = 20;
  const one = d3.format('+.1f'), plain = d3.format('.1f'), int = d3.format(',d'), raa = d3.format('+,.0f');
  const MINS = {T20: [250, 500, 1000, 2000, 3000], ODI: [500, 1200, 2500, 5000, 8000]};
  const minBy = {IPL: 500, T20I: 500, ODI: 1200};
  const SHORT = {IPL: 1200, T20I: 1200, ODI: 3000};   // fewer balls: say the record is short
  const DRAWS = ['tt_sub', 'tt_chart', 'tt_grounds', 'tt_foot'];
  const redraw = () => DRAWS.forEach((n) => dash.draw(n));
  const span = (cls, text) => { const e = document.createElement('span'); e.className = cls; if (text != null) e.textContent = text; return e; };
  const picked = (role) => WB.pick[role === 'bat' ? 'bt' : 'wt'][WB.fmt];

  // Fetch nothing until the reader gets near the card.
  let seen = !('IntersectionObserver' in window);
  if (!seen) {
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      seen = true; io.disconnect(); redraw();
    }, {rootMargin: '600px 0px'});
    io.observe($('#true-talent'));
  }
  const data = () => (seen ? dash.data('ridge_' + WB.fmt) : {status: 'waiting', data: []});
  function ready(el, g) {
    if (g.status === 'ok') { el.classList.remove('dash-skeleton'); return true; }
    if (g.status === 'error') { el.classList.remove('dash-skeleton'); el.textContent = "Couldn't load the True Talent ratings."; return false; }
    el.classList.add('dash-skeleton'); el.replaceChildren(); return false;
  }

  // Minimum balls: format-aware options, remembering the choice per format.
  function syncMin() {
    const sel = form.elements.min, list = MINS[WB.fmt === 'ODI' ? 'ODI' : 'T20'];
    sel.replaceChildren(...list.map((v) => new Option(int(v), String(v))));
    sel.value = String(minBy[WB.fmt]);
  }
  syncMin();
  form.addEventListener('change', (event) => {
    if (event.target.name === 'min') minBy[WB.fmt] = +event.target.value;
    if (event.target.name in who) who[event.target.name] = event.target.value;
    redraw();
  });
  form.addEventListener('submit', (event) => event.preventDefault());
  document.querySelectorAll('[data-fmt]').forEach((b) => b.addEventListener('click', () => { syncMin(); status.textContent = ''; redraw(); }));

  // ---------- who is listed: team, batting role, bowling style ----------
  const ROLES = ['Opener (1–2)', 'Top order (3–4)', 'Middle / Finisher (5–7)', 'Lower order (8–11)'];
  const STYLES = [['Pace', 'All pace'], ['Spin', 'All spin']];
  const TYPES = {Pace: [['RAP', 'Right-arm pace'], ['LAP', 'Left-arm pace']], Spin: [['Off', 'Off-spin'], ['Leg', 'Leg-spin / wrist spin'], ['SLA', 'Left-arm orthodox']]};
  const who = {team: '', batrole: '', style: ''};
  function syncFilters(rows, bat) {
    const {team, batrole, style} = form.elements;
    const teams = [...new Set(rows.flatMap((r) => r.teams || []))].sort((a, b) => a.localeCompare(b));
    if (who.team && !teams.includes(who.team)) who.team = '';
    team.replaceChildren(new Option('All teams', ''), ...teams.map((t) => new Option(t, t)));
    team.value = who.team;
    if (!batrole.options.length) {
      batrole.replaceChildren(new Option('Any role', ''), ...ROLES.map((r) => new Option(r, r)));
      style.replaceChildren(new Option('Any style', ''), ...STYLES.map(([v, l]) => new Option(l, v)),
        ...Object.entries(TYPES).map(([family, list]) => {
          const group = document.createElement('optgroup'); group.label = family;
          group.append(...list.map(([v, l]) => new Option(l, v)));
          return group;
        }));
    }
    batrole.value = who.batrole; style.value = who.style;
    batrole.closest('label').hidden = !bat; style.closest('label').hidden = bat;
  }
  const matches = (r, bat) => (!who.team || (r.teams || []).includes(who.team))
    && (bat ? !who.batrole || r.bat_role === who.batrole : !who.style || r.bowl_style === who.style || r.bowl_type === who.style);
  const filtering = (bat) => !!(who.team || (bat ? who.batrole : who.style));
  function groupName(bat) {
    const label = bat ? who.batrole && who.batrole.replace(/ \(.*/, '').toLowerCase()
      : who.style && form.elements.style.selectedOptions[0].text.replace(/^All /, '').toLowerCase();
    const name = [who.team, label, bat ? 'batters' : 'bowlers'].filter(Boolean).join(' · ');
    return name[0].toUpperCase() + name.slice(1);
  }
  filterNote.querySelector('button').addEventListener('click', () => { Object.assign(who, {team: '', batrole: '', style: ''}); redraw(); });

  // A player picked anywhere on the page is highlighted here (and pinned if outside the top 20).
  const select0 = WB.selectPlayer;
  WB.selectPlayer = (role, name) => { select0(role, name); redraw(); };
  document.addEventListener('change', (event) => {
    if (event.target.matches('[data-draw="bt_pick"], [data-draw="wt_pick"]')) redraw();
  });

  // ---------- plain-English explainers ----------
  const TERMS = {
    true: 'Runs Above Average per 100 balls, once conditions are evened out: what a player adds with the bat, or saves with the ball, compared with an average player in this format on an average ground, in an average season, against average opposition and in the same match situations. +10 means about 10 runs better than average every 100 balls, or roughly 17 overs.',
    raw: 'The same runs-per-ball value before anything is evened out, shown as the hollow ring. The gap to the solid dot is how much the grounds, seasons, opponents and match situations flattered or hurt the player, plus extra caution for short records, which are pulled toward average. It can differ a little from the Runs Added tables, which already scale each match to its pitch.',
    range: 'How sure we are. The player’s real level sits inside the shaded bar 9 times out of 10. Someone with 5,000 balls has a tight bar; a one-season wonder with 600 balls has a wide one, because we haven’t seen enough cricket yet.',
    floor: 'The cautious end of the realistic range. Ranking by it puts a long-proven player with a tight bar ahead of a short hot streak. Example: +18 (range +14 to +22) ranks ahead of +24 (range +10 to +38).',
    career: 'True RAA per 100 balls multiplied by the balls faced or bowled: how many runs a player was worth over an average player across everything here, once conditions are evened out.'
  };
  const pop = document.createElement('div');
  pop.className = 'tt-pop'; pop.id = 'tt-pop'; pop.setAttribute('role', 'tooltip'); pop.hidden = true;
  document.body.append(pop);
  let active = null;
  const hide = () => { pop.hidden = true; if (active) { active.setAttribute('aria-expanded', 'false'); active.removeAttribute('aria-describedby'); } active = null; };
  const show = (button) => {
    hide(); active = button;
    pop.textContent = TERMS[button.dataset.term]; pop.hidden = false;
    button.setAttribute('aria-expanded', 'true'); button.setAttribute('aria-describedby', pop.id);
    const r = button.getBoundingClientRect();
    pop.style.left = Math.max(8, Math.min(innerWidth - pop.offsetWidth - 8, r.left)) + 'px';
    pop.style.top = Math.max(8, Math.min(innerHeight - pop.offsetHeight - 8, r.bottom + 8)) + 'px';
  };
  function decorate() {
    card.querySelectorAll('.tt-term[data-term]').forEach((label) => {
      if (label.querySelector('.tt-info') || !TERMS[label.dataset.term]) return;
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'tt-info'; b.dataset.term = label.dataset.term; b.textContent = '?';
      b.setAttribute('aria-label', 'Explain ' + label.textContent.trim()); b.setAttribute('aria-expanded', 'false');
      let openOnPress = false;
      b.onpointerdown = () => { openOnPress = active === b; };
      b.onclick = (e) => { e.stopPropagation(); e.preventDefault(); if (openOnPress && e.pointerType !== 'mouse') hide(); else show(b); openOnPress = false; };
      b.onpointerenter = (e) => { if (e.pointerType === 'mouse') show(b); };
      b.onpointerleave = (e) => { if (e.pointerType === 'mouse' && document.activeElement !== b) hide(); };
      b.onfocus = () => show(b); b.onblur = hide;
      label.append(b);
    });
  }
  document.addEventListener('click', (e) => { if (!e.target.closest('.tt-info')) hide(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hide(); });
  window.addEventListener('scroll', hide, true);
  decorate();

  // ---------- subtitle ----------
  dash.draw('tt_sub', (el) => {
    const bat = form.elements.role.value === 'bat';
    el.textContent = (bat
      ? 'How many runs a batter adds per 100 balls compared with an average batter, once the ground, the season, the bowlers faced and the match situation are evened out.'
      : 'How many runs a bowler saves per 100 balls compared with an average bowler, once the ground, the season, the batters faced and the match situation are evened out.')
      + ' The shaded bar shows how sure we can be. Select a player to follow them through the charts below.';
  });

  // ---------- range plot ----------
  dash.draw('tt_chart', (el) => {
    const g = data();
    const role = form.elements.role.value, sort = form.elements.sort.value, min = +form.elements.min.value;
    card.dataset.ttRole = role;
    const bat = role === 'bat';
    filterNote.hidden = true;
    form.elements.batrole.closest('label').hidden = !bat; form.elements.style.closest('label').hidden = bat;
    if (!ready(el, g)) return;
    el.replaceChildren();
    const everyone = g.data.filter((r) => r.role === role);
    syncFilters(everyone, bat);
    const all = everyone.filter((r) => matches(r, bat));
    const ranked = all.filter((r) => r.balls >= min).sort((a, b) => b[sort] - a[sort]);
    const shown = ranked.slice(0, TOP);
    const pick = picked(role);
    const pinned = pick && !shown.some((r) => r.name === pick) ? all.find((r) => r.name === pick) : null;
    if (filtering(bat)) {
      filterNote.hidden = false;
      filterNote.querySelector('span').textContent = `${groupName(bat)}: ${ranked.length} with ${int(min)}+ balls` +
        (ranked.length > TOP ? `, top ${TOP} shown` : '') + '. Ranks are within this group; ratings are unchanged.';
    }
    if (!shown.length) {
      el.textContent = !filtering(bat) ? 'No players meet this minimum.'
        : all.length ? `No one in this group has ${int(min)} balls. Lower Min balls to see them.` : 'No players match these filters.';
      return;
    }
    const rows = pinned ? [...shown, pinned] : shown;

    // The axis covers every range, every raw value and 0, so each ring and the average line land on the track.
    const values = rows.flatMap((r) => [r.ci_low, r.ci_high, r.raw_raa_100]).concat(0);
    const narrow = el.clientWidth < 640;
    const x = d3.scaleLinear().domain(d3.extent(values)).nice(narrow ? 4 : 6);
    const pct = (v) => 100 * (v - x.domain()[0]) / (x.domain()[1] - x.domain()[0]);
    const ticks = x.ticks(narrow ? 4 : 6);
    const second = sort === 'career_true_raa'
      ? {label: 'Career True RAA', term: 'career', value: (r) => raa(r.career_true_raa)}
      : {label: 'Proven floor', term: 'floor', value: (r) => one(r.proven_floor)};

    // Raw → True in words. Short records are pulled toward 0 on purpose, so say that rather than blame conditions.
    const shift = (r) => {
      const d = r.true_raa_100 - r.raw_raa_100;
      if (Math.abs(d) < 1) return 'Context barely moves it';
      const towardZero = Math.abs(r.true_raa_100) < Math.abs(r.raw_raa_100) && r.true_raa_100 * r.raw_raa_100 >= 0;
      if (r.balls < SHORT[WB.fmt] && towardZero) return 'Pulled toward average: a short record, so we hold back until there is more cricket';
      const who = bat ? 'bowling' : 'batters';
      return d > 0 ? `Lifted: tougher grounds, seasons, ${who} or match situations than average`
        : `Pulled down: friendlier grounds, seasons, ${who} or match situations than average`;
    };
    const lines = (r, rank) => [
      r.name + (rank ? '  ·  #' + rank : ''),
      'Raw ' + one(r.raw_raa_100) + '  →  True ' + one(r.true_raa_100) + ' per 100 balls',
      shift(r),
      'Realistic range ' + one(r.ci_low) + ' to ' + one(r.ci_high) + ' · Proven floor ' + one(r.proven_floor),
      int(r.balls) + (bat ? ' balls faced' : ' balls bowled') + ' · Career True RAA ' + raa(r.career_true_raa) + ' runs',
      r.partial_pre2002 ? '† First seen in the archive’s opening year: earlier ODIs, if any, aren’t counted' : null
    ].filter(Boolean);

    const list = document.createElement('div');
    list.className = 'tt-list';
    list.setAttribute('role', 'list');
    list.setAttribute('aria-label', (bat ? 'Batters' : 'Bowlers') + ' by ' + form.elements.sort.selectedOptions[0].text);
    const head = document.createElement('div');
    head.className = 'tt-head';
    const axis = span('tt-axis');
    axis.setAttribute('aria-hidden', 'true');
    ticks.forEach((t) => {
      const p = pct(t), lab = span('tt-tick', t > 0 ? '+' + t : String(t));
      lab.style.left = p + '%';
      if (p < 4) lab.classList.add('tt-tick-start'); else if (p > 96) lab.classList.add('tt-tick-end');
      axis.append(lab);
    });
    const v1 = span('tt-val'), v2 = span('tt-val2');
    const t1 = span('tt-term', 'True / 100b'); t1.dataset.term = 'true';
    const t2 = span('tt-term', second.label); t2.dataset.term = second.term;
    v1.append(t1); v2.append(t2);
    head.append(span('tt-rank', '#'), span('tt-name', 'Player'), axis, v1, v2);
    list.append(head);

    const tip = WB.tip(el);
    const addRow = (r, rank) => {
      // A div, not a <button>: the player's name inside can be highlighted and copied.
      const row = document.createElement('div');
      dash.pressable(row, () => open());
      row.className = 'tt-row' + (r.name === pick ? ' is-selected' : '');
      row.setAttribute('role', 'listitem');
      row.setAttribute('aria-label', `${r.name}, rank ${rank || 'unranked'}. Raw ${one(r.raw_raa_100)}, True ${one(r.true_raa_100)} runs per 100 balls, ` +
        `realistic range ${one(r.ci_low)} to ${one(r.ci_high)}, proven floor ${one(r.proven_floor)}. Select to follow this player through the charts.`);
      const track = span('tt-track');
      ticks.forEach((t) => { const line = span('tt-grid'); line.style.left = pct(t) + '%'; track.append(line); });
      const ref = span('tt-ref'); ref.style.left = pct(0) + '%'; track.append(ref);
      // Capsule = realistic range; link = how far context moved the raw value; ring = raw; dot = true; tick = floor.
      const bar = span('tt-ci');
      bar.style.left = pct(r.ci_low) + '%';
      bar.style.width = Math.max(0.5, pct(r.ci_high) - pct(r.ci_low)) + '%';
      const a = pct(Math.min(r.raw_raa_100, r.true_raa_100)), b = pct(Math.max(r.raw_raa_100, r.true_raa_100));
      const link = span('tt-link'); link.style.left = a + '%'; link.style.width = (b - a) + '%';
      const ring = span('tt-raw'); ring.style.left = pct(r.raw_raa_100) + '%';
      const cons = span('tt-cons'); cons.style.left = pct(r.proven_floor) + '%';
      const dot = span('tt-dot'); dot.style.left = pct(r.true_raa_100) + '%';
      track.append(bar, link, ring, cons, dot);
      const name = span('tt-name', r.name);
      if (r.partial_pre2002) { const sup = document.createElement('sup'); sup.textContent = '†'; sup.title = 'First seen in the ODI archive’s opening year (from mid-2002)'; name.append(sup); }
      row.append(span('tt-rank', rank ? String(rank) : '–'), name, track, span('tt-val', one(r.true_raa_100)), span('tt-val2', second.value(r)));
      const showTip = (cx, cy) => WB.showTip(el, tip, lines(r, rank), cx, cy);
      row.addEventListener('pointermove', (event) => { const box = el.getBoundingClientRect(); showTip(event.clientX - box.left, event.clientY - box.top); });
      row.addEventListener('pointerleave', () => { tip.hidden = true; });
      row.addEventListener('focus', () => { const box = el.getBoundingClientRect(), own = row.getBoundingClientRect(); showTip(own.left - box.left + own.width / 2, own.top - box.top); });
      row.addEventListener('blur', () => { tip.hidden = true; });
      const open = () => {
        tip.hidden = true;
        WB.selectPlayer(role, r.name);
        status.replaceChildren(`${r.name} is now selected in the phase profile, the season-by-season chart` +
          (bat ? ' and the pace and spin strip. ' : '. '));
        const go = document.createElement('a');
        go.href = '#phase-profiles'; go.textContent = 'Go to the phase profile ↓';
        status.append(go);
      };
      row.addEventListener('click', () => {
        if (window.getSelection && window.getSelection().toString().trim()) return;
        open();
      });
      list.append(row);
    };
    shown.forEach((r, i) => addRow(r, i + 1));
    if (pinned) {
      const rank = ranked.indexOf(pinned) + 1;
      const label = span('tt-pin-label', 'Selected player' + (rank ? '' : ' · below the ' + int(min) + '-ball minimum'));
      label.setAttribute('role', 'presentation');
      list.append(label);
      addRow(pinned, rank || null);
    }
    el.append(list);
    decorate();
  });

  // ---------- flattest vs toughest grounds ----------
  dash.draw('tt_grounds', (el) => {
    const g = data();
    if (g.status !== 'ok') { el.replaceChildren(); return; }
    const venues = ((g.meta || []).find((m) => m.label === 'Venues') || {}).venues || [];
    if (venues.length < 4) { el.replaceChildren(); return; }
    const n = Math.min(5, Math.floor(venues.length / 2));
    const flat = venues.slice(0, n), tough = venues.slice(-n).reverse();
    const max = d3.max(venues, (v) => Math.abs(v.runs_100)) || 1;
    const block = (title, list, cls) => {
      const wrap = document.createElement('div');
      const h = document.createElement('h4'); h.textContent = title;
      const ol = document.createElement('ol');
      list.forEach((v) => {
        const li = document.createElement('li'); li.className = 'tt-ground ' + cls;
        const name = span('tt-ground-name', v.venue);
        const where = v.city && !v.venue.includes(v.city) ? v.city : '';
        if (where) { const s = document.createElement('small'); s.textContent = ' · ' + where; name.append(s); }
        name.title = v.venue + (where ? ', ' + where : '') + ' · ' + v.matches + ' matches';
        const bar = span('tt-ground-bar'), fill = document.createElement('i');
        fill.style.width = (100 * Math.abs(v.runs_100) / max) + '%';
        bar.append(fill); bar.setAttribute('aria-hidden', 'true');
        li.append(name, bar, span('tt-ground-val', one(v.runs_100)));
        ol.append(li);
      });
      wrap.append(h, ol);
      return wrap;
    };
    const note = document.createElement('p');
    note.className = 'wb-note';
    note.textContent = 'Runs per 100 balls compared with an average ground, once the players, season and match situation are allowed for. Grounds with at least 15 matches in ' + WB.names[WB.fmt] + '. True Talent takes these out of every rating above.';
    el.replaceChildren(block('Flattest grounds', flat, 'tt-flat'), block('Toughest grounds', tough, 'tt-tough'), note);
  });

  // ---------- footer ----------
  dash.draw('tt_foot', (el) => {
    const scope = {IPL: 'every IPL match since 2008', T20I: 'every men’s T20I between full members, and in World Cups, since 2005', ODI: 'every men’s ODI between full members, and in World Cups, since mid-2002'}[WB.fmt];
    let text = `True Talent uses ${scope}, so the filters at the top of the page don't change it. Players need ${int(+form.elements.min.value)} balls to be ranked.`;
    text += ` Team, Role and Style only choose who is listed: a rating covers the player's whole record here, not just the games for that team. Team means any ${WB.fmt === 'IPL' ? 'franchise (renamed franchises count as one)' : 'side'} they have played for; Role is the batting positions they have filled most often.`;
    if (WB.fmt !== 'IPL') text += ' Cricsheet withholds Afghanistan’s matches; only 47 of them (World Cups, the 2025 Champions Trophy and three 2024 series) are added, so Afghan players’ careers here are partial.';
    if (WB.fmt === 'ODI') text += ' The ODI archive starts in mid-2002: players marked † first appear in its opening year, and for most of them earlier ODIs aren’t counted.';
    el.textContent = text;
  });
})();
