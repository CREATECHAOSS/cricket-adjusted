/* Getting In page: finds a batter, asks assets/settle-engine.js to play out his innings, draws the lines and the lists. */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const whose = (n) => esc(n) + (/s$/.test(n) ? '’' : '’s');
  const pct = (x) => Math.round(100 * Math.abs(x));
  const than = (x) => pct(x) === 0 ? 'Average' : `${pct(x)}% ${x < 0 ? 'less' : 'more'}`;
  const signed = (x) => pct(x) === 0 ? '0%' : `${x < 0 ? '−' : '+'}${pct(x)}%`;
  const PLACES = { 2: 'opener', 3: 'No. 3', 4: 'No. 4', 5: 'No. 5', 6: 'No. 6', 7: 'No. 7', 8: 'No. 8', 9: 'No. 9', 10: 'No. 10', 11: 'No. 11' };
  let S, man, places = [2, 3];

  /* lines: [{y, band, him}] over balls 1..n; numbers on the y axis through `label` */
  function chart(lines, n, top, ticks, label, said) {
    const W = 360, H = 224, L = 38, R = 14, T = 12, B = 40, X = (t) => L + (W - L - R) * t / (n - 1), Y = (v) => T + (H - T - B) * (1 - v / top);
    const path = (y) => y.slice(0, n).map((v, t) => `${t ? 'L' : 'M'}${X(t).toFixed(1)} ${Y(v).toFixed(1)}`).join('');
    const marks = [1, 10, 20, 30, 40].filter((b) => b <= n);
    return `<svg class="gi-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(said)}">` +
      ticks.map((v) => `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--color-border-line)"/><text class="is-soft" x="${L - 7}" y="${Y(v) + 4}" text-anchor="end">${label(v)}</text>`).join('') +
      marks.map((b) => `<text class="is-soft" x="${X(b - 1)}" y="${H - B + 17}" text-anchor="middle">${b}</text>`).join('') +
      `<text class="is-soft" x="${(L + W - R) / 2}" y="${H - 5}" text-anchor="middle">Ball of his innings</text>` +
      lines.map((l) => (l.band ? `<path d="${path(l.band[0])}${l.band[1].slice(0, n).map((v, t) => [v, t]).reverse().map(([v, t]) => `L${X(t).toFixed(1)} ${Y(v).toFixed(1)}`).join('')}Z" fill="${l.him ? 'var(--accent)' : 'var(--series-2)'}" opacity=".15"/>` : '') +
        `<path d="${path(l.y)}" fill="none" stroke="${l.him ? 'var(--accent)' : 'var(--series-2)'}" stroke-width="2.4" stroke-linejoin="round"/>`).join('') + '</svg>';
  }
  const steps = (top, by) => Array.from({ length: Math.floor(top / by + 1e-9) + 1 }, (_, i) => i * by);

  function draw() {
    const over = Number($('gi-over').value), him = S.play(man, over), avg = S.play(S.usual(man.place), over), r = S.against(man);
    const lo = S.play({ ...man, level: man.level - 1.96 * man.sd }, over), hi = S.play({ ...man, level: man.level + 1.96 * man.sd }, over);
    const n = Math.min(40, him.length), place = PLACES[man.place];
    $('gi-name').textContent = man.name;
    $('gi-about').textContent = `${man.side} · Usually ${man.place === 2 ? 'an opener' : place} · ${man.innings} innings, ${man.first}–${man.last}`;
    $('gi-at').textContent = over === 0 ? 'at the start' : `in over ${over + 1}`;
    $('gi-over').setAttribute('aria-valuetext', $('gi-at').textContent);
    const at = Math.min(20, n - 1);
    const cells = [
      [pct(r.mid) === 0 ? 'Average' : `${pct(r.mid)}%`, pct(r.mid) === 0 ? 'chance of being out on any ball' : `${r.mid < 0 ? 'less' : 'more'} likely than average to be out on any ball`, `Range ${signed(r.lo)} to ${signed(r.hi)}`],
      [Math.round(him.ahead[0]), 'runs coming as he walks in', `Average ${place}: ${Math.round(avg.ahead[0])}`],
      [`${Math.round(100 * him.here[at])}%`, `chance he’s still in after ${at} balls`, `Average ${place}: ${Math.round(100 * avg.here[at])}%`]
    ];
    $('gi-nums').innerHTML = cells.map(([big, what, more]) => `<div><dt>${what}</dt><dd>${big}</dd><span>${more}</span></div>`).join('');
    const h = (p) => p.out.map((x) => 100 * x), top = Math.max(6, 1.06 * Math.max(...h(hi).slice(0, n), ...h(avg).slice(0, n)));
    $('gi-out').innerHTML = chart([{ y: h(avg) }, { y: h(him), band: [h(lo), h(hi)], him: true }], n, top, steps(top, top > 12 ? 5 : 2), (v) => `${v}%`, `${man.name}: ${h(him)[0].toFixed(1)}% on his first ball, ${h(him)[n - 1].toFixed(1)}% on ball ${n}`);
    const most = 1.06 * Math.max(...lo.ahead, ...avg.ahead);
    $('gi-ahead').innerHTML = chart([{ y: avg.ahead }, { y: him.ahead, band: [lo.ahead, hi.ahead], him: true }], n, most, steps(most, 10), (v) => v, `${man.name}: ${Math.round(him.ahead[0])} runs coming at the start, ${Math.round(him.ahead[n - 1])} at ball ${n}`);
    $('gi-key-him').textContent = man.name; $('gi-key-avg').textContent = `Average ${place}`;
    const gap = him.ahead[0] - avg.ahead[0], later = Math.min(20, n - 1);
    $('gi-worth').innerHTML = `<b>Get him early?</b> Out first ball, ${esc(man.name)} misses the ${Math.round(him.ahead[0])} runs he’d make on average. Out after ${later} balls, he misses ${Math.round(him.ahead[later])} more. ` +
      (Math.abs(gap) < 1 ? `That’s much like any ${place}.` : `As he walks in, he has ${Math.abs(gap).toFixed(0)} ${gap > 0 ? 'more' : 'fewer'} coming than the average ${place}.`);
  }

  function pick(m, quiet) {
    man = m;
    $('gi-over').value = S.meta.start[m.place];
    draw();
    $('gi-q').value = ''; $('gi-found').replaceChildren();
    if (quiet) return;
    $('gi-live').textContent = `${m.name}. ${$('gi-nums').innerText.replace(/\s+/g, ' ')}`;
    try { history.replaceState(null, '', `?p=${encodeURIComponent(m.name)}`); } catch (e) { /* opened from a file */ }
  }
  const jump = (name) => { pick(S.named(name)); $('gi-man').scrollIntoView({ block: 'start' }); $('gi-name').focus({ preventScroll: true }); };

  function lists() {
    const all = S.playing(600, places).map((m) => {
      const p = S.play(m);
      let riding = 0;
      for (let t = 0; t < 12; t++) riding += p.out[t] * p.ahead[t] / 2;
      return { m, r: S.against(m), runs: p.ahead[0], riding };
    });
    const fill = (id, key, big, small) => {
      $(id).innerHTML = [...all].sort((a, b) => key(a) - key(b)).slice(0, 8).map((x) =>
        `<li><button type="button" data-man="${esc(x.m.name)}">${esc(x.m.name)}<small>${esc(x.m.side)}</small></button><b>${big(x)}<small>${small(x)}</small></b></li>`).join('');
    };
    const range = (x) => `${signed(x.r.lo)} to ${signed(x.r.hi)}`, usual = (x) => S.play(S.usual(x.m.place)).ahead[0];
    fill('gi-hard', (x) => x.r.mid, (x) => signed(x.r.mid), range);
    fill('gi-easy', (x) => -x.r.mid, (x) => signed(x.r.mid), range);
    fill('gi-runs', (x) => -x.runs, (x) => Math.round(x.runs), (x) => `average ${PLACES[x.m.place]} ${Math.round(usual(x))}`);
    fill('gi-aim', (x) => -x.riding, (x) => x.riding.toFixed(1), (x) => `${signed(x.r.mid)} to be out`);
  }

  function still() {
    const [mid, lo, hi] = S.curve;
    $('gi-curve').innerHTML = chart([{ y: mid, band: [lo, hi], him: true }], 41, 2.1, [0, .5, 1, 1.5, 2], (v) => `${v}×`, `Danger is ${mid[5].toFixed(1)} times the first ball’s after 5 balls, ${mid[10].toFixed(1)} after 10 and ${mid[40].toFixed(1)} after 40`);
    const names = ['Balls 1–5', '6–10', '11–20', '21–30', 'Past 30'];
    $('gi-speed').innerHTML = S.pace.speed.map((v, i) => `<div${i ? '' : ' class="is-first"'}><dt>${names[i]}</dt><i style="width:${(100 * v / 1.1).toFixed(1)}%"></i><dd>${Math.round(100 * v)}</dd></div>`).join('');
  }

  function start(file) {
    S = window.Settle(file);
    const q = $('gi-q'), found = $('gi-found');
    q.addEventListener('input', () => {
      const l = S.find(q.value);
      found.innerHTML = l.map((m) => `<button type="button" data-man="${esc(m.name)}">${esc(m.name)}<small>${esc(m.side)}, ${m.first}–${m.last}</small></button>`).join('') ||
        (q.value.trim() ? `<p class="tc-note">No batter by that name with ${S.meta.least} balls or more. Try his surname.</p>` : '');
    });
    q.addEventListener('keydown', (e) => {
      const b = found.querySelector('button');
      if (b && e.key === 'Enter') { e.preventDefault(); b.click(); }
      if (b && e.key === 'ArrowDown') { e.preventDefault(); b.focus(); }
    });
    found.addEventListener('click', (e) => { const b = e.target.closest('[data-man]'); if (b) pick(S.named(b.dataset.man)); });
    for (const id of ['gi-hard', 'gi-easy', 'gi-runs', 'gi-aim']) $(id).addEventListener('click', (e) => { const b = e.target.closest('[data-man]'); if (b) jump(b.dataset.man); });
    $('gi-over').addEventListener('input', draw);
    $('gi-place').addEventListener('click', (e) => {
      const b = e.target.closest('[data-place]');
      if (!b) return;
      places = b.dataset.place.split(',').map(Number);
      $('gi-place').querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
      lists();
    });
    $('gi-count').textContent = `each of ${S.meta.men} batters`;
    $('gi-since').textContent = S.meta.years[1] - 1;
    $('gi-data').textContent = `${S.meta.balls.toLocaleString('en-GB')} balls in ${S.meta.innings.toLocaleString('en-GB')} innings, ${S.meta.years.join(' to ')}: internationals and 11 leagues.`;
    const asked = new URLSearchParams(location.search).get('p');
    pick((asked && S.named(asked)) || S.named('V Kohli') || S.men[0], true);
    lists(); still();
    $('gi-man').hidden = false; $('gi-wait').hidden = true;
  }
  fetch(window.SETTLE_DATA).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(start).catch(() => { $('gi-wait').textContent = 'The numbers didn’t load. Reload the page to try again.'; });
}());
