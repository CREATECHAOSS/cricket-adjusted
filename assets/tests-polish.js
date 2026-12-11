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

  const metrics = {
    'Era index': 'Compares a career average with Test par in its era. Batting: Avg ÷ era par × 100. Example: 50 ÷ 40 × 100 = 125, or 25% above era par. Bowling: era par ÷ Avg × 100; 40 ÷ 32 × 100 = 125. Above 100 is better in either discipline.',
    'Match factor': 'Compares average with every other player in the exact same Tests. Batting: Avg ÷ other batters’ average. Example: 54 ÷ 40 = 1.35×, or 35% more runs per dismissal. Bowling reverses the ratio: other bowlers’ average ÷ Avg. Example: 35 ÷ 25 = 1.40×. Above 1 is better.',
    'Bat+': 'Batting average relative to the model’s expected average on these balls: Avg ÷ xAvg × 100. If Avg is 42 and xAvg is 30, Bat+ is 140: 40% better than expected. Above 100 is better.',
    'Bowl+': 'Expected bowling average divided by actual bowling average: xAvg ÷ Avg × 100. If xAvg is 28 and Avg is 20, Bowl+ is 140: 40% better on this index (not 40% fewer runs conceded). Above 100 is better.',
    'Survival+': 'Expected dismissals ÷ actual dismissals × 100. If the model expects 14 dismissals and a batter is out 10 times, Survival+ is 140. Higher means surviving better than expected.',
    'Scoring+': 'Actual runs ÷ expected runs × 100. Scoring 600 when the model expects 500 gives Scoring+ 120: 20% more runs than expected on those balls.',
    'Wkts+': 'Actual wickets ÷ expected wickets × 100. Taking 14 wickets when 10 were expected gives Wkts+ 140: 40% more wickets than expected.',
    'Econ+': 'Expected runs conceded ÷ actual runs conceded × 100. Conceding 250 when 300 were expected gives Econ+ 120. Higher is better; 120 means the expected total was 20% above the actual total.',
    'Era par': 'The runs per wicket scored by all Test batters, including the tail, in a player’s era. Example: 12,000 runs ÷ 400 wickets = 30 runs/wkt. Career par weights the relevant years; this is a baseline, not a player rating.',
    'Adj avg': 'Rescales average to a common all-time scoring environment: Avg × all-time par ÷ era par. If Avg is 50, era par is 25 and all-time par is 30, adjusted average is 60. Higher is better for batting; lower is better for bowling.',
    'xAvg': 'Expected runs ÷ expected dismissals or wickets, pooled over the recorded balls. For example, 600 expected runs ÷ 20 expected dismissals = 30. The model describes match conditions, not ball-tracking quality.',
    'Joint ridge model': 'Two models fitted together on every legal ball since 2001: one for runs off the bat per ball (Poisson) and one for the chance of a dismissal (logistic). Each ball’s expectation accounts for the batter, the bowler, the match, the host country, home advantage, a year-by-year era trend, the innings and age of the ball, and whether pace or spin suits that country. Players with few balls are pulled toward the average for their role (top seven or tail, frontline or part-time), so a short hot streak can’t dominate.',
    'True Avg': 'The player’s average against an average opponent, in an average era, venue and match. Batting: runs per dismissal, higher is better. Bowling: runs off the bat per wicket, lower is better. It is the neutral scoring rate divided by the neutral dismissal rate: 0.52 runs a ball ÷ 0.012 dismissals a ball ≈ 43.',
    '90% CI': 'The range the True Avg plausibly sits in, given how many balls the model has seen: 90% of the model’s posterior uncertainty lies inside the bar. A 4,000-ball career gets a range roughly twice as wide as a 20,000-ball one.',
    'Conservative': 'The cautious end of the 90% range: the low end for batters, the high end for bowlers. Ranking by it rewards players who are both very good and proven over many balls. Example: 51 (47–56) ranks ahead of 53 (43–61).',
    'Career True RAA': 'Runs above an average player over the recorded career, in neutral conditions: the per-ball edge × legal balls. Batters earn runs scored and dismissals avoided; bowlers earn runs saved and extra wickets, each wicket valued at the average runs per wicket. Long, good careers score highest.'
  };
  const drawer = document.createElement('dialog'); drawer.className = 'metric-drawer'; drawer.setAttribute('aria-labelledby','metric-guide-title');
  drawer.innerHTML = '<header><h2 id="metric-guide-title">Metric guide</h2><button type="button" class="tc-btn">Close ×</button></header><p>Start at 100 for the + indices and Era index, or 1.00× for Match factor. Higher is better. Adjusted bowling average is the exception: lower is better.</p><p>Ball-by-ball metrics cover recorded Tests from 2001. “Expected” means an average player in the same match situations. Small samples and incomplete careers need care.</p>';
  Object.entries(metrics).forEach(([name, text]) => { const section = document.createElement('section'), heading = document.createElement('h3'), para = document.createElement('p'); heading.textContent = name; para.textContent = text; section.append(heading,para); drawer.append(section); });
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
