/* UX controls use only the page's loaded TC data and filter state. */
(() => {
  const $ = s => document.querySelector(s);
  TC.customEra = {bat: [], bowl: []};
  TC.syncEraControls = () => {
    const role = $('#era-role').value, custom = $('#era-mode').value === 'custom', prefix = role === 'bat' ? 'at' : 'ab';
    $('#era-custom').hidden = $('#era-custom-chips').hidden = !custom;
    const bar = $('#era-shared-filters');
    bar.replaceChildren();
    for (const [field, label] of [['team','Team'], ['dec','Era'], ['min',role === 'bat' ? 'Min innings' : 'Min wickets']]) {
      const source = $('#' + prefix + '-' + field), wrap = document.createElement('label'), select = source.cloneNode(true);
      select.removeAttribute('data-draw'); select.removeAttribute('data-source'); select.id = 'era-filter-' + field;
      select.value = source.value; select.disabled = custom; select.setAttribute('aria-label', label);
      select.addEventListener('change', () => { source.value = select.value; source.dispatchEvent(new Event('change')); });
      wrap.append(label + ' ', select); bar.append(wrap);
    }
    const data = TC.get(role === 'bat' ? 'alltime' : 'alltimebowl');
    $('#era-custom-names').replaceChildren(...(data.data || []).map(r => new Option(r.player)));
    const chips = $('#era-custom-chips'); chips.replaceChildren();
    TC.customEra[role].forEach(name => {
      const chip = document.createElement('span'); chip.className = 'viz-chip'; chip.append(name);
      const remove = document.createElement('button'); remove.type = 'button'; remove.className = 'viz-chip-remove'; remove.textContent = '×'; remove.setAttribute('aria-label','Remove ' + name);
      remove.onclick = () => { TC.customEra[role] = TC.customEra[role].filter(n => n !== name); dash.draw('era_movement'); };
      chip.append(remove); chips.append(chip);
    });
  };
  $('#era-custom').onsubmit = event => {
    event.preventDefault(); const role = $('#era-role').value, input = event.currentTarget.elements.player, names = (TC.get(role === 'bat' ? 'alltime' : 'alltimebowl').data || []).map(r => r.player);
    const query = input.value.trim().toLowerCase(), matches = names.filter(n => n.toLowerCase().includes(query));
    const name = names.find(n => n.toLowerCase() === query) || (query && matches.length === 1 ? matches[0] : null);
    const status = $('#era-custom-status'), roster = TC.customEra[role];
    if (!name) { status.textContent = 'Choose a player from the suggestions.'; return; }
    if (roster.includes(name)) { status.textContent = 'Already selected.'; return; }
    if (roster.length >= 10) { status.textContent = '10 players selected. Remove one to add another.'; return; }
    roster.push(name); input.value = ''; status.textContent = roster.length + ' of 10 selected.'; dash.draw('era_movement'); input.focus();
  };
  $('#era-custom-clear').onclick = () => { TC.customEra[$('#era-role').value] = []; $('#era-custom-status').textContent = 'Selection cleared.'; dash.draw('era_movement'); };
  document.addEventListener('change', event => { if (/^(at|ab)-(team|dec|min)$/.test(event.target.id)) TC.syncEraControls(); });
  dash.draw('era_movement');
  document.querySelectorAll('[data-more]').forEach(button => {
    const row = document.createElement('div'); row.className = 'tc-row-actions'; button.before(row); row.append(button, document.querySelector('[data-less="' + button.dataset.more + '"]'));
  });

  // Plain cricket English: one or two sentences and a worked example each. Model details live in "Under the hood".
  const metrics = {
    'True Avg': 'What a player would average against an average Test attack on an average pitch, stripping out flat roads, minefields and weak bowling. Example: Steve Smith’s raw 55.3 becomes a True Avg of 50.4 because he batted in friendlier conditions than most; for bowlers it is runs per wicket, so lower is better.',
    '90% realistic range': 'The shaded bar shows how sure we are. Root has faced 24,600+ balls, so his bar is tight (46–56); Brook has faced about 4,100, so his is wide (42–60) because we haven’t seen enough cricket yet.',
    'Proven floor': 'The cautious end of a player’s realistic range (the low end for batters, the high end for bowlers), so a 15-year great with a tight band ranks ahead of a 30-Test hot streak. Example: a batter at 51 (range 47–56) ranks ahead of one at 53 (range 43–61).',
    'Career True RAA': 'Runs Above Average: how many more runs a player was worth than an average Test player over the same number of balls, once conditions are evened out. Root’s +5,599 means that across his 24,626 recorded balls he was worth about 5,600 more runs than an average Test batter would have been.',
    'Raw Avg': 'The plain average from the ball-by-ball years, before any adjustment. Shown as the hollow ring; the gap to the solid dot is how much the pitches, opponents and era flattered or hurt the player, plus extra caution for short records, which are pulled toward average.',
    'Bat+': 'A batter’s average compared with what an average batter would have made on exactly the same balls, where 100 is par. Example: average 42 where par was 30 gives Bat+ 140, or 40% better.',
    'Bowl+': 'A bowler’s average compared with what an average bowler would have conceded on the same balls, where 100 is par. Example: par 28 and actual 20 gives Bowl+ 140.',
    'Survival+': 'How hard a batter is to get out compared with an average batter on the same balls. Example: expected out 14 times, actually out 10 gives Survival+ 140.',
    'Scoring+': 'How fast a batter scores compared with an average batter on the same balls. Example: 600 runs where 500 were expected gives Scoring+ 120.',
    'Runs above expected': 'Runs above expected, scaled to a normal 31-par Test pitch—so tough runs on an 18-par minefield count much more than easy runs on a 45-par road. Runs above expected means runs minus dismissals × xAvg: what an average batter would have made for the same dismissals in those exact conditions. Example: 108 runs for 2 dismissals where xAvg was 28 is +52, and × 31 ÷ 28 for the pitch makes +58.',
    'Wickets above expected': 'Wickets taken minus the wickets an average Test bowler would have taken bowling the same balls to the same batters in the same conditions. Example: 6 wickets where 3.5 were expected is +2.5.',
    'Wkts+': 'How often a bowler takes wickets compared with an average bowler on the same balls. Example: 14 wickets where 10 were expected gives Wkts+ 140.',
    'Econ+': 'How well a bowler keeps runs down compared with an average bowler on the same balls. Example: conceding 250 where 300 were expected gives Econ+ 120.',
    'xAvg': 'The average an average Test player would have had on the same balls: same match, same pitch, same bowlers or batters, same stage of the innings. Example: 600 expected runs for 20 expected dismissals is an xAvg of 30.',
    'Match factor': 'A player’s average against everyone else’s in the very same Tests. Example: averaging 54 when the other top-seven batters averaged 40 is 1.35×; for bowlers, 35 ÷ 25 = 1.40×. Above 1 is better.',
    'Era par': 'How many runs a wicket cost in Tests (tail included) across the years a player played. Example: 12,000 runs for 400 wickets is a par of 30.',
    'Adj avg': 'A career average rescaled to the all-time par, so a 1950s batter and a 2000s batter can be compared directly. Example: averaging 50 when par was 25 (all-time par 30) adjusts to 60; for bowlers lower is better.',
    'Era index': 'A career average against the par of its era, where 100 is an average Test player of the time. Example: averaging 50 when par was 40 gives 125, or 25% above par.'
  };
  const underTheHood = 'True Talent comes from a Joint Ridge model: two penalised regressions fitted together on every legal ball since 2001, one for runs off the bat per ball (Poisson) and one for the chance of a bowler-credited dismissal (logistic). Each ball’s expectation includes the batter, the bowler, the match, the host country, home advantage, a year-by-year era trend, the innings and age of the ball, and pace or spin in that country and innings. Shrinkage strengths are estimated from the data, separately for top-seven batters, lower-order batters, frontline bowlers and part-timers, so short careers are pulled toward their role’s average. True Avg is the neutral scoring rate divided by the neutral dismissal rate (plus the league run-out rate for batters). The 90% ranges come from 400 draws of the Laplace (normal) approximation to the posterior, which is why fewer balls mean wider bars. Proven floor is the lower bound for batters and the upper bound for bowlers. Made by scripts/ridge_model.py.';
  const drawer = document.createElement('dialog'); drawer.className = 'metric-drawer'; drawer.setAttribute('aria-labelledby','metric-guide-title');
  drawer.innerHTML = '<header><h2 id="metric-guide-title">Metric guide</h2><button type="button" class="tc-btn">Close ×</button></header><p>For the + numbers, Era index and Match factor, 100 (or 1.00×) is an average Test player and higher is better. For bowling averages, lower is better.</p><p>The ball-by-ball numbers cover Tests from 2001. “Expected” means what an average player would have done in exactly the same situations. Short careers and careers that began before 2001 need care.</p>';
  Object.entries(metrics).forEach(([name, text]) => { const section = document.createElement('section'), heading = document.createElement('h3'), para = document.createElement('p'); heading.textContent = name; para.textContent = text; section.append(heading,para); drawer.append(section); });
  const hood = document.createElement('section'); hood.className = 'metric-hood'; hood.innerHTML = '<h3>Under the hood</h3>'; const hoodText = document.createElement('p'); hoodText.textContent = underTheHood; hood.append(hoodText); drawer.append(hood);
  document.body.append(drawer); $('#metric-guide-open').onclick = () => drawer.showModal(); drawer.querySelector('button').onclick = () => drawer.close();
  drawer.addEventListener('click', e => { if(e.target === drawer) { const r=drawer.getBoundingClientRect(); if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom) drawer.close(); } });
  const pop = document.createElement('div'); pop.className = 'metric-popover'; pop.id = 'metric-popover'; pop.setAttribute('role','tooltip'); pop.hidden = true; document.body.append(pop);
  let active;
  const hide = () => { pop.hidden = true; active?.setAttribute('aria-expanded','false'); active?.removeAttribute('aria-describedby'); active = null; };
  const show = button => { hide(); active = button; pop.textContent = metrics[button.dataset.metric]; pop.hidden = false; button.setAttribute('aria-expanded','true'); button.setAttribute('aria-describedby',pop.id); const r = button.getBoundingClientRect(); pop.style.left = Math.max(8, Math.min(innerWidth-pop.offsetWidth-8,r.left))+'px'; pop.style.top = Math.max(8,Math.min(innerHeight-pop.offsetHeight-8,r.bottom+8))+'px'; };
  function decorate() {
    document.querySelectorAll('.tc th, .tc .viz-percentiles dt, .tc .tt-term').forEach(label => {
      if(label.querySelector('.metric-info')) return;
      const name = label.textContent.trim(); if(!metrics[name]) return;
      const button = document.createElement('button'); button.type = 'button'; button.className = 'metric-info'; button.dataset.metric = name; button.textContent = '?'; button.setAttribute('aria-label','Explain '+name); button.setAttribute('aria-expanded','false');
      let openOnPress = false;
      button.onpointerdown = () => { openOnPress = active === button; };
      button.onclick = e => { e.stopPropagation(); if(openOnPress && e.pointerType !== 'mouse') hide(); else show(button); openOnPress = false; };
      button.onpointerenter = e => {if(e.pointerType==='mouse')show(button);}; button.onpointerleave = e => { if(e.pointerType==='mouse' && document.activeElement!==button) hide(); }; button.onfocus = () => show(button); button.onblur = hide; label.append(button);
    });
  }
  document.addEventListener('click', e => {if(!e.target.closest('.metric-info'))hide();}); document.addEventListener('keydown',e=>{if(e.key==='Escape')hide();}); window.addEventListener('scroll',()=>{hide();document.querySelectorAll('.tc-tip').forEach(t=>t.hidden=true);},true);
  new MutationObserver(decorate).observe($('.tc'),{childList:true,subtree:true}); decorate();
})();
