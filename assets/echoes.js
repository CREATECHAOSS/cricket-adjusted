/* Echoes: takes the typed score, asks assets/echoes-core.js for the 50 matches most like it, and shows how those ended. No forecast is made from them: they failed that test (scripts/echoes_test.py). */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id), C = window.EchoesCore, S = window.ECHOES, files = {};
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const day = (d) => new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  const score = (r, w) => w === 10 ? `${r} all out` : `${r}/${w}`;
  const need = (b) => b.g.inns[0].r[b.g.inns[0].n] + 1 - b.runs;
  let now = null, list = [], all = false, picked = 0;

  const load = (fmt) => files[fmt] || (files[fmt] = fetch(S.files[fmt]).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(C.open).catch((e) => { delete files[fmt]; throw e; }));

  function heard(q) {
    const who = q.side || 'A side', o = `${q.over} over${q.over === 1 ? '' : 's'}`;
    const where = q.fmt === 'ODI' ? 'an ODI' : { T20I: 'a T20 international', IPL: 'an IPL match' }[q.comp] || `a ${C.NAMES[q.comp]} match`;
    return q.inn ? `${who} ${score(q.runs, q.down)} after ${o}, chasing ${q.target} in ${where}` : `${who} ${score(q.runs, q.down)} ${q.over === C.FULL[q.fmt] ? 'at the end of the first innings of' : `after ${o}, batting first in`} ${where}`;
  }

  function told(q) {
    const won = C.count(list), n = list.length, whole = q.over === C.FULL[q.fmt], T = C.FULL[q.fmt], few = n < C.NEAR;
    const big = `<b>${won} of ${n}</b> <span>batting sides went on to win</span>`;
    const first = `The closest was ${list[0].g.sides[list[0].side]} against ${list[0].g.sides[1 - list[0].side]} on ${day(list[0].g.date)}.`;
    let mid = '';
    if (!q.inn && !whole) {
      const end = list.map((b) => Math.round(b.inn.r[b.inn.n] * b.scale)).sort((a, b) => a - b), k = Math.floor(n / 4);
      mid = ` Half of them finished between ${end[k]} and ${end[n - 1 - k]}, in today’s runs.`;
    } else if (q.inn) mid = ` ${q.side || 'This side'} need${q.side ? '' : 's'} ${q.target - q.runs} from ${T - q.over} over${T - q.over === 1 ? '' : 's'}. The matches below needed between ${Math.round(Math.min(...list.map((b) => b.today)))} and ${Math.round(Math.max(...list.map((b) => b.today)))}, in today’s runs.`;
    const last = list[n - 1], loose = Math.abs(last.down - q.down) > 1 || list.filter((b) => Math.abs(b.down - q.down) > 1).length > n / 4;
    $('ec-big').innerHTML = big;
    $('ec-say').textContent = first + mid;
    $('ec-heard').textContent = `${heard(q)}.${q.rounded ? ' We look at the end of an over, so we took the nearest.' : ''}`;
    $('ec-loose').hidden = !(few || loose || list[Math.min(9, n - 1)].d > 1.5);
  }

  function chart(q) {
    const T = C.FULL[q.fmt], whole = q.over === T, box = $('ec-chart');
    $('ec-fig').hidden = whole;
    if (whole) return;
    const W = Math.max(300, Math.min(760, box.clientWidth || 640)), H = W < 480 ? 300 : 340, L = 38, R = 14, top = 14, foot = 30;
    const path = (b) => { const t = q.inn ? need(b) : 0, p = []; for (let o = q.over; o <= b.inn.n; o++) p.push([o, b.scale * (q.inn ? Math.max(0, t - (b.inn.r[o] - b.runs)) : b.inn.r[o])]); return p; };
    const paths = list.map(path), v = paths.flat().map((p) => p[1]).concat(q.inn ? q.target - q.runs : q.runs);
    const step = [10, 20, 25, 50, 100].find((s) => (Math.max(...v) - (q.inn ? 0 : Math.min(...v))) / s <= 6) || 100;
    const lo = q.inn ? 0 : Math.floor(Math.min(...v) / step) * step, hi = Math.ceil(Math.max(...v) / step) * step;
    const x = (o) => L + (o - q.over) / (T - q.over) * (W - L - R), y = (r) => top + (hi - r) / (hi - lo) * (H - top - foot);
    const line = (p) => p.map((k, i) => `${i ? 'L' : 'M'}${x(k[0]).toFixed(1)} ${y(k[1]).toFixed(1)}`).join('');
    let s = '';
    for (let r = lo; r <= hi; r += step) s += `<line class="ec-grid" x1="${L}" x2="${W - R}" y1="${y(r)}" y2="${y(r)}"/><text x="${L - 7}" y="${y(r) + 4}" text-anchor="end">${r}</text>`;
    const gap = [1, 2, 5, 10].find((k) => (T - q.over) / k <= 7) || 10;
    for (let o = q.over; o <= T; o += gap) s += `<text x="${x(o)}" y="${H - 8}" text-anchor="${o === q.over ? 'start' : o === T ? 'end' : 'middle'}">${o === q.over ? `over ${o}` : o}</text>`;
    const order = list.map((b, i) => i).sort((a, b) => C.ended(list[a]).won - C.ended(list[b]).won);
    s += order.map((i) => `<path class="${C.ended(list[i]).won ? 'is-won' : 'is-lost'}" data-i="${i}" d="${line(paths[i])}"/>`).join('');
    s += `<path id="ec-hot" d=""/><circle class="ec-dot" cx="${x(q.over)}" cy="${y(q.inn ? q.target - q.runs : q.runs)}" r="6"/>`;
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${q.inn ? 'Runs still needed' : 'Runs'} from over ${q.over} to the end, one line for each of the ${list.length} matches. The table below has the same matches.">${s}</svg>`;
    $('ec-axis').textContent = q.inn ? 'Still needed, in today’s runs' : 'The score, in today’s runs';
    const svg = box.firstChild;
    chart.pick = (i) => {
      picked = i;
      $('ec-hot').setAttribute('d', line(paths[i]));
      $('ec-hot').setAttribute('class', C.ended(list[i]).won ? 'is-won' : 'is-lost');
      const b = list[i];
      $('ec-read').textContent = `${day(b.g.date)}: ${b.g.sides[b.side]} ${score(b.runs, b.down)} against ${b.g.sides[1 - b.side]}, ended ${score(b.inn.r[b.inn.n], b.inn.w[b.inn.n])}. ${C.ended(b).words}.`;
      document.querySelectorAll('#ec-rows tr').forEach((r) => r.classList.toggle('is-on', +r.dataset.i === i));
    };
    svg.addEventListener('pointermove', (e) => {
      const k = svg.getBoundingClientRect(), o = q.over + ((e.clientX - k.left) * W / k.width - L) / (W - L - R) * (T - q.over), r = hi - ((e.clientY - k.top) * H / k.height - top) / (H - top - foot) * (hi - lo);
      let best = 0, far = Infinity;
      paths.forEach((p, i) => { const a = p[Math.max(0, Math.min(p.length - 1, Math.round(o) - q.over))], d = Math.abs(a[1] - r) + 40 * Math.max(0, Math.round(o) - a[0]); if (d < far) { far = d; best = i; } });
      if (best !== picked) chart.pick(best);
    });
    svg.addEventListener('pointerdown', (e) => svg.dispatchEvent(new PointerEvent('pointermove', e)));
    chart.pick(0);
  }

  function rows(q) {
    const show = all ? list : list.slice(0, 10), whole = q.over === C.FULL[q.fmt];
    $('ec-head').innerHTML = `<th scope="col">Side batting</th><th scope="col">${whole ? 'Made' : `After ${q.over}`}</th>${q.inn ? '<th scope="col">Needed</th>' : ''}${whole ? '' : '<th scope="col">Ended</th>'}<th scope="col">Result</th>`;
    $('ec-rows').innerHTML = show.map((b, i) => {
      const e = C.ended(b), today = Math.round(b.today), age = Math.abs(today - (q.inn ? need(b) : b.runs)) >= 5 ? `<small>worth ${today} today</small>` : '';
      return `<tr data-i="${i}"><th scope="row">${b.g.linked ? `<a href="../greatest-matches/?m=${b.g.comp}-${esc(b.g.id)}">${esc(b.g.sides[b.side])}</a>` : esc(b.g.sides[b.side])}<small>v ${esc(b.g.sides[1 - b.side])}, ${day(b.g.date)}${b.g.comp === q.comp || b.g.comp === 'ODI' ? '' : `, ${esc(C.NAMES[b.g.comp])}`}</small></th><td>${score(b.runs, b.down)}${q.inn ? '' : age}</td>${q.inn ? `<td>${need(b)}${age}</td>` : ''}${whole ? '' : `<td>${score(b.inn.r[b.inn.n], b.inn.w[b.inn.n])}</td>`}<td class="${e.won ? 'is-won' : ''}">${e.words}</td></tr>`;
    }).join('');
    $('ec-more').hidden = list.length <= 10;
    $('ec-more').textContent = all ? 'Show the closest 10' : `Show all ${list.length}`;
    $('ec-more').setAttribute('aria-expanded', String(all));
  }

  function fail(words) { $('ec-err').textContent = words; $('ec-err').hidden = false; $('ec-in').setAttribute('aria-invalid', 'true'); }

  function ask(text, keep) {
    const q = C.parse(text);
    $('ec-err').hidden = true; $('ec-in').removeAttribute('aria-invalid');
    if (q.error) { fail(q.error); return; }
    $('ec-go').disabled = true;
    load(q.fmt).then((D) => {
      now = q; all = false; list = C.nearest(D, q, S.wicket[q.fmt]);
      if (!list.length) { fail('No match on file got to that over like this.'); return; }
      $('ec-out').hidden = false;
      told(q); chart(q); rows(q);
      if (keep) try { history.replaceState(null, '', `?q=${encodeURIComponent(text.trim())}`); } catch (e) { /* opened from a file */ }
    }).catch(() => fail('The matches didn’t load. Try again.')).finally(() => { $('ec-go').disabled = false; });
  }

  $('ec-form').addEventListener('submit', (e) => { e.preventDefault(); ask($('ec-in').value, true); });
  $('ec-try').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { $('ec-in').value = b.textContent; ask(b.textContent, true); } });
  $('ec-more').addEventListener('click', () => { all = !all; rows(now); if (chart.pick && !$('ec-fig').hidden) chart.pick(all || picked < 10 ? picked : 0); });
  $('ec-rows').addEventListener('pointerover', (e) => { const r = e.target.closest('tr'); if (r && !$('ec-fig').hidden && +r.dataset.i !== picked) chart.pick(+r.dataset.i); });
  $('ec-rows').addEventListener('focusin', (e) => { const r = e.target.closest('tr'); if (r && !$('ec-fig').hidden) chart.pick(+r.dataset.i); });
  let wait; window.addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(() => { if (now) { const i = picked; chart(now); if (!$('ec-fig').hidden) chart.pick(i); } }, 200); });
  const said = new URLSearchParams(location.search).get('q');
  if (said) $('ec-in').value = said.slice(0, 120);
  ask($('ec-in').value, false);
}());
