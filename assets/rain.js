/* The Rain Rule page: reads the form, asks assets/rain-engine.js, draws the answers and the evidence. */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const overs = (b) => Math.floor(b / 6) + (b % 6 ? '.' + b % 6 : '');
  const whose = (n) => esc(n) + (/s$/.test(n) ? '’' : '’s');
  const RULES = [['ours', 'Ours'], ['dls', 'DLS, our rebuild'], ['table', 'D/L published table'], ['rate', 'Plain run rate']];
  const NAMES = { NTB: 'England’s T20 Blast', SMA: 'Syed Mushtaq Ali Trophy', T20I: 'T20 international', SAT: 'SA20', ILT: 'ILT20' };
  const day = (d) => new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  let D, R, when = 'before', breaks = [];

  const TRY = [
    { name: 'IPL final 2023', runs: 214, when: 'before', overs: '15' },
    { name: 'India’s tie in Napier, 2022', runs: 160, when: 'end', score: 75, down: 4, bowled: '9' },
    { name: 'Kolkata cut short, 2011', runs: 89, faced: '13', out: 4, when: 'before', overs: '13' }
  ];

  function whole(id, low, high, name) {
    const v = $(id).value.trim(), n = Number(v), ok = /^\d+$/.test(v) && n >= low && n <= high;
    $(id).setAttribute('aria-invalid', String(!ok));
    if (!ok) throw new Error(`${name} should be a whole number from ${low} to ${high}.`);
    return n;
  }
  function balls(id, low, high, name) {
    const m = /^(\d+)(?:\.([0-5]))?$/.exec($(id).value.trim()), n = m ? 6 * m[1] + Number(m[2] || 0) : -1, ok = n >= low && n <= high;
    $(id).setAttribute('aria-invalid', String(!ok));
    if (!ok) throw new Error(`${name} should be from ${overs(low)} to ${overs(high)}, like 9 or 9.3.`);
    return n;
  }

  function first() {
    const stopped = $('rr-cut').checked, runs = whole('rr-runs', 1, 350, 'First-innings runs');
    return stopped ? { runs, stopped, balls: balls('rr-faced', 30, 119, 'Overs faced'), down: whole('rr-out', 0, 9, 'Wickets down') } : { runs };
  }
  function soFar(m) {
    const last = breaks[breaks.length - 1] || { bowled: 0, score: 0, down: 0 };
    const at = {
      score: whole('rr-score', last.score, Math.max(last.score, Math.ceil(m.target) - 1), 'Chasers’ runs'), down: whole('rr-down', last.down, 9, 'Wickets down'),
      bowled: balls('rr-bowled', last.bowled, m.due - 6, 'Overs bowled')
    };
    return at;
  }

  function match() {                                   // the match up to the break being typed in
    let m = R.begin(first());
    for (const b of breaks) m = R.lose(m, b);
    return m;
  }

  // Runs and moves, never a side's chance itself: those read low for the chasers (scripts/watch_check.py).
  const than = (d) => (d === 0 ? 'the same' : `${Math.abs(d)} run${Math.abs(d) === 1 ? '' : 's'} ${d > 0 ? 'harder' : 'easier'}`);
  const points = (r) => Math.round(100 * Math.abs(r.chance - r.before));

  function lines(t, chance, head) {
    return `<table class="rr-rules"><thead><tr><th scope="col">Rule</th><th scope="col">${head[0]}</th><th scope="col">${head[1]}</th></tr></thead><tbody>` +
      RULES.map(([k, name]) => `<tr${k === 'ours' ? ' class="is-ours"' : ''}><th scope="row">${name}</th><td>${t[k]}</td><td>${chance(t[k], k)}</td></tr>`).join('') + '</tbody></table>';
  }

  function show() {
    const box = $('rr-result'), err = $('rr-err');
    let m, at, after;
    $('rr-form').querySelectorAll('[aria-invalid]').forEach((e) => e.removeAttribute('aria-invalid'));
    try {
      m = match();
      if (when === 'before') {
        const o = balls('rr-overs', 30, m.due, 'Overs to chase in');
        at = { bowled: 0, score: 0, down: 0, lost: m.due - o };
      } else {
        at = soFar(m);
        if (when === 'during') at.lost = balls('rr-lost', 0, m.due - at.bowled - 6, 'Overs lost');
      }
      err.hidden = true;
    } catch (e) {
      err.textContent = e.message;
      err.hidden = false;
      $('rr-more').disabled = true;
      return null;
    }
    const left = m.due - at.bowled, before = R.chance(left, at.down, m.target - at.score, m.day);
    const heading = m.faced < 120 ? `<p>The first side was heading for about <b>${Math.round(m.full)}</b> in 20 overs.</p>` : '';
    if (when === 'end') {
      const t = R.stop(m, at), says = (n) => at.score >= n ? 'Chasers' : at.score === n - 1 ? 'Tie' : 'First side';
      const who = before > .5 ? 'the chasers win' : 'the first side wins';
      box.innerHTML = `<div class="rr-big"><b>${t.ours}</b><span>to be ahead after ${overs(at.bowled)} overs, ${at.down} down</span></div>${heading}` +
        `<p>The chasers have ${at.score}. That is <b>${before > .5 ? 'ahead of' : 'behind'}</b> where an even match would be, so on our rule ${who}.</p>` + lines(t, says, ['Runs to win', 'Winner']);
    } else {
      after = R.lose(m, at);
      const t = R.targets(after);
      box.innerHTML = `<div class="rr-big"><b>${t.ours}</b><span>to win in ${overs(after.due)} overs</span></div>${heading}` +
        `<p>Ours leaves the chase as likely as it was before the rain, as near as whole runs allow. DLS’s target is <b>${than(t.dls - t.ours)}</b>.</p>` + lines(t, (n, k) => (k === 'ours' ? '–' : than(n - t.ours)), ['Target', 'Against ours']);
    }
    $('rr-more').disabled = false;
    return { at, m };
  }

  function set(to) {
    when = to;
    $('rr-when').querySelectorAll('button').forEach((b) => { b.setAttribute('aria-pressed', String(b.dataset.when === to)); b.hidden = b.dataset.when === 'before' && breaks.length > 0; });
    $('rr').querySelectorAll('[data-for]').forEach((e) => { e.hidden = !e.dataset.for.split(' ').includes(to); });
    $('rr').querySelectorAll('[data-cut]').forEach((e) => { e.hidden = !$('rr-cut').checked; });
    $('rr-more').hidden = to === 'end';
    $('rr-undo').hidden = $('rr-breaks').hidden = !breaks.length;
    $('rr-breaks').innerHTML = breaks.map((b) => `<li>${b.bowled ? `${b.score}/${b.down} after ${overs(b.bowled)} overs` : 'Before the chase'}, ${overs(b.lost)} overs lost</li>`).join('');
    show();
  }

  function wire() {
    $('rr-form').addEventListener('submit', (e) => e.preventDefault());
    $('rr-form').addEventListener('input', () => set(when));
    $('rr-when').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) set(b.dataset.when); });
    $('rr-more').addEventListener('click', () => {
      const r = show();
      if (!r) return;
      breaks.push(r.at);
      const m = match();
      $('rr-bowled').value = overs(Math.min(m.due - 6, r.at.bowled + 18));
      $('rr-score').value = String(Math.min(Math.ceil(m.target) - 1, r.at.score + 24));
      $('rr-down').value = String(r.at.down);
      $('rr-lost').value = '1';
      set('during');
    });
    $('rr-undo').addEventListener('click', () => { breaks.pop(); set(when); });
    $('rr-try').innerHTML = TRY.map((t, i) => `<button type="button" data-i="${i}">${t.name}</button>`).join('');
    $('rr-try').addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      const t = TRY[b.dataset.i];
      breaks = [];
      $('rr-cut').checked = !!t.faced;
      for (const [k, id] of [['runs', 'rr-runs'], ['faced', 'rr-faced'], ['out', 'rr-out'], ['overs', 'rr-overs'], ['score', 'rr-score'], ['down', 'rr-down'], ['bowled', 'rr-bowled']]) if (k in t) $(id).value = String(t[k]);
      set(t.when);
    });
    $('rr-which').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) grid(b.dataset.which); });
  }

  // ---- the evidence ----
  function bars(id, values, unit) {
    const top = Math.max(...Object.values(values));
    $(id).innerHTML = Object.entries(values).map(([k, v]) => `<div${k === 'Ours' ? ' class="is-ours"' : ''}><dt>${k}</dt><i style="width:${100 * v / top}%"></i><dd>${v.toFixed(1)}${unit}</dd></div>`).join('');
  }

  function level() {
    const L = D.result.level, x = (v) => 88 + 2.3 * v;
    let y = 34, out = `<text class="is-soft" x="${x(50)}" y="14" text-anchor="middle">Half</text><line x1="${x(50)}" x2="${x(50)}" y1="20" y2="196" stroke="var(--cds-chart-reference)" stroke-dasharray="3 4"/>`;
    L.targets.forEach((t, i) => {
      out += `<text x="0" y="${y + 17}">${t}</text>`;
      [['dls', 'var(--series-2)'], ['ours', 'var(--accent)']].forEach(([k, c], j) => {
        const [m, lo, hi] = L[k][i], yy = y + 4 + 20 * j;
        out += `<line x1="${x(lo)}" x2="${x(hi)}" y1="${yy}" y2="${yy}" stroke="${c}" stroke-width="3" stroke-linecap="round" opacity=".45"/><circle cx="${x(m)}" cy="${yy}" r="6" fill="${c}"/><text x="${x(hi) + 9}" y="${yy + 4.5}">${m}%</text>`;
      });
      y += 56;
    });
    const say = L.targets.map((t, i) => `targets ${t}: DLS ${L.dls[i][0]}%, ours ${L.ours[i][0]}%`).join('; ');
    $('rr-level').innerHTML = `<svg class="rr-svg" viewBox="0 0 360 204" role="img" aria-label="Share of chases won by sides level with each rule. ${say}">${out}</svg>` +
      '<p class="tc-legend"><span><i style="background:var(--series-2)"></i>Within 5 runs of DLS’s par</span><span><i style="background:var(--accent)"></i>Given 40 to 60% by ours</span></p><p class="tc-note">By size of target. Lines are 95% ranges.</p>';
  }

  function wickets() {
    const W = D.wickets, names = { '1st, after 3 overs': '1st wicket, after 3 overs', '2nd, after 6 overs': '2nd, after 6', '4th, after 10 overs': '4th, after 10', '6th, after 15 overs': '6th, after 15' };
    const x = (v) => 8 + 36 * v, shades = ['var(--cds-chart-reference)', 'var(--series-2)', 'var(--accent)'];
    let y = 18, out = '';
    W[0].points.forEach((p, i) => {
      out += `<text x="0" y="${y - 6}">${names[p]}</text>`;
      W.forEach((w, j) => {
        const [m, lo, hi] = w.first[i], yy = y + 12 + 18 * j;
        out += `<line x1="${x(lo)}" x2="${x(hi)}" y1="${yy}" y2="${yy}" stroke="${shades[j]}" stroke-width="3" stroke-linecap="round" opacity=".5"/><circle cx="${x(m)}" cy="${yy}" r="5.5" fill="${shades[j]}"/><text x="${x(hi) + 10}" y="${yy + 4.5}">${m.toFixed(1)}</text>`;
      });
      y += 80;
    });
    $('rr-wickets').innerHTML = `<svg class="rr-svg" viewBox="0 0 360 312" role="img" aria-label="Runs lost with each wicket. ${W[0].points.map((p, i) => `${p}: ${W.map((w) => `${w.spell.join(' to ')} ${w.first[i][0]}`).join(', ')}`).join('; ')}">${out}</svg>` +
      `<p class="tc-legend">${W.map((w, j) => `<span><i style="background:${shades[j]}"></i>${w.spell.join('–')}</span>`).join('')}</p><p class="tc-note">For an average day. Lines are 95% ranges.</p>`;
  }

  function grid(which) {
    $('rr-which').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.which === which)));
    const O = [19, 18, 16, 14, 12, 10, 8, 6, 5, 4, 3, 2, 1];
    let out = '<thead><tr><th scope="col">Overs<br>left</th>' + [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((w) => `<th scope="col">${w}</th>`).join('') + '</tr></thead><tbody>';
    O.forEach((o, i) => {
      out += `<tr><th scope="row">${o}</th>` + D.often[i].map((n, w) => {
        const v = 100 * (which === 'ours' ? R.share(o * 6, w, 170) : R.table(o * 6, w));
        return n < 30 ? '<td class="is-none">–</td>' : `<td style="--v:${v.toFixed(0)}">${v.toFixed(0)}</td>`;
      }).join('') + '</tr>';
    });
    $('rr-grid').innerHTML = out + '</tbody>';
  }

  function real() {
    const about = (r) => `${NAMES[r.comp] && !(r.comp === 'T20I') ? NAMES[r.comp] : r.event || NAMES[r.comp] || r.comp}, ${day(r.date)}`;
    const pair = (r, a, b) => `<div class="rr-pair"><small>${a}</small><small>${b}</small><b>${r.target}</b><b>${r.ours}</b></div>`;
    const won = (r) => r.winner ? `${esc(r.winner)} won.` : 'It was a tie.';
    const list = D.matches.filter((r) => r.kind !== 'stopped').sort((a, b) => Math.abs(b.chance - b.before) - Math.abs(a.chance - a.before)).slice(0, 10);
    $('rr-new').innerHTML = list.map((r) => {
      const helped = r.chance > r.before ? r.second : r.first;
      return `<li><h3>${esc(r.second)} chasing ${whose(r.first)} ${r.s1}${r.kind === 'first cut' ? ` in ${overs(r.b1)} overs` : ''}</h3><p>${esc(about(r))}. The new target in ${r.target_overs} overs helped ${esc(helped)}: it moved the match by ${points(r)} points in 100. ${won(r)}</p>${pair(r, 'Real target', 'Ours')}</li>`;
    }).join('');
    const wrong = D.matches.filter((r) => r.kind === 'stopped' && (r.chance > .5) !== (r.winner === r.second)).sort((a, b) => Math.abs(b.chance - .5) - Math.abs(a.chance - .5));
    $('rr-stopped').innerHTML = wrong.map((r) => `<li><h3>${esc(r.second)} ${r.s2}/${r.w2} after ${r.target_overs} overs, chasing ${whose(r.first)} ${r.s1}</h3><p>${esc(about(r))}. We had ${r.chance > .5 ? 'the chasers' : 'the first side'} ahead. ${won(r)}</p>${pair(r, 'Needed on DLS', 'Ours')}</li>`).join('');
    const stopped = D.matches.filter((r) => r.kind === 'stopped').length, fresh = D.matches.length - stopped;
    $('rr-real-note').innerHTML = `Judged with our rule as it stood that season, so it can differ from the calculator’s. We could place ${D.matches.length} of ${D.seen.hits} rain-hit T20s since 2010: ${fresh} with a new target and ${stopped} stopped for good. For the rest, the scorecard doesn’t show when it rained. A few of these may have lost their overs just after the chase began.`;
  }

  fetch(window.RAIN_DATA).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((data) => {
    D = data;
    R = window.RainRule.make(D);
    bars('rr-leader', D.result.leader, '%');
    bars('rr-moved', D.result.moved, '');
    level();
    wickets();
    grid('ours');
    real();
    $('rr-targets').textContent = D.rebuilt.targets;
    $('rr-close').textContent = `${D.rebuilt.within2} of ${D.rebuilt.stopped}`;
    wire();
    set('before');
  }).catch(() => { $('rr-result').innerHTML = '<p>The numbers didn’t load. Reload the page to try again.</p>'; });
})();
