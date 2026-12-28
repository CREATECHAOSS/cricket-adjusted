/* The Collapse page: draws what scripts/collapse_page.py worked out. Nothing is estimated here. */
(function (root) {
  'use strict';
  const FMT = {TEST: 'Test', ODI: 'ODI', T20: 'T20'}, MANY = {TEST: 'Tests', ODI: 'ODIs', T20: 'T20s'};
  const COMPS = {T20I: 'T20 international', IPL: 'IPL', BBL: 'Big Bash League', PSL: 'Pakistan Super League', CPL: 'Caribbean Premier League', SAT: 'SA20', ILT: 'ILT20', MLC: 'Major League Cricket', NTB: 'T20 Blast', BPL: 'Bangladesh Premier League', LPL: 'Lanka Premier League', SMA: 'Syed Mushtaq Ali Trophy', TEST: 'Test', ODI: 'ODI'};
  /** 1 in how many, rounded so it doesn't claim more than it knows. */
  const oneIn = (p, least) => { if (least && p <= least) return `rarer than 1 in ${(Math.floor(1 / least / 100) * 100).toLocaleString('en-GB')}`; const n = 1 / p, k = 10 ** Math.max(0, Math.floor(Math.log10(n)) - 1); return `1 in ${(Math.round(n / k) * k).toLocaleString('en-GB')}`; };
  const pct = (x) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${(Math.round(Math.abs(x) * 10 + 1e-6) / 10).toFixed(1).replace(/\.0$/, '')}%`;
  /** Wickets down after each ball, as an SVG path of steps. falls: the balls wickets fell on. */
  function steps(falls, last, x, y) { let d = `M${x(0)} ${y(0)}`; falls.forEach((b, i) => { d += `H${x(b)}V${y(i + 1)}`; }); return `${d}H${x(Math.max(last, falls[falls.length - 1] || 0))}`; }
  /** The state of an innings after ball b. */
  const state = (g, b) => { const f = g.falls.filter((w) => w[0] <= b); return {down: f.length, last: f[f.length - 1] || null, chance: g.chance[Math.min(b, g.chance.length) - 1] / 10}; };
  const place = (n) => `${n}${n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th'}`;
  if (typeof module !== 'undefined') { module.exports = {oneIn, pct, steps, state, place}; return; }

  const $ = (id) => document.getElementById(id), F = root.COLLAPSE, num = (n) => n.toLocaleString('en-GB');
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const day = (s) => new Date(`${s}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
  const phone = () => $('co').clientWidth < 600;
  const get = (f) => fetch(f).then((r) => { if (!r.ok) throw new Error(f); return r.json(); });

  function after() {
    const say = {TEST: ['Tests: no such thing', 'in the 30 balls after a wicket'], ODI: ['ODIs: no such thing', 'in the 18 balls after a wicket'], T20: ['T20s: the opposite', 'in the 6 balls after a wicket']};
    $('co-after').innerHTML = Object.keys(say).map((g) => {
      const [m, lo, hi] = F.after[g], x = (v) => 200 + v * 12;
      return `<div><p><b>${say[g][0]}</b>${pct(Math.abs(m)).slice(1)} ${m < 0 ? 'fewer' : 'more'} wickets than expected ${say[g][1]}</p><svg viewBox="0 0 400 62" role="img" aria-label="${MANY[g]}: ${pct(m)}, range ${pct(lo)} to ${pct(hi)}"><line x1="${x(0)}" x2="${x(0)}" y1="4" y2="40" stroke="var(--color-fg-muted)"/><line x1="8" x2="392" y1="22" y2="22" stroke="var(--color-border-line)"/><rect x="${x(lo)}" y="16" width="${x(hi) - x(lo)}" height="12" rx="6" fill="var(--accent)" opacity=".3"/><circle cx="${x(m)}" cy="22" r="7" fill="var(--accent)"/><text x="${x(-15)}" y="57">fewer wickets</text><text x="${x(0)}" y="57" text-anchor="middle">as expected</text><text x="${x(15)}" y="57" text-anchor="end">more wickets</text></svg></div>`;
    }).join('');
  }

  function hist(page) {
    const h = page.later.hist, top = Math.max(...h), a = h.findIndex(Boolean), b = h.length - [...h].reverse().findIndex(Boolean), w = 420 / (b - a), x = (v) => 10 + (v - 440 - 10 * a) / 10 * w;
    const real = x(page.later.real);
    $('co-hist').innerHTML = `<svg viewBox="0 0 440 236" role="img" aria-label="Collapses in 2,000 luck-only replays, in a hump round ${page.later.luck}. The real count, ${page.later.real}, is in the middle."><text x="10" y="14">Replays by number of collapses</text>${h.slice(a, b).map((n, i) => `<rect x="${(11 + i * w).toFixed(1)}" y="${(200 - 145 * n / top).toFixed(1)}" width="${(w - 2).toFixed(1)}" height="${(145 * n / top).toFixed(1)}" fill="var(--cds-chart-muted,#b9b5aa)"/>`).join('')}<line x1="10" x2="430" y1="200" y2="200" stroke="var(--color-border-line)"/><line x1="${real}" x2="${real}" y1="44" y2="200" stroke="var(--accent)" stroke-width="3"/><text class="is-strong" x="${real}" y="38" text-anchor="middle">Really happened: ${page.later.real}</text><text x="10" y="220">${440 + 10 * a}</text><text x="430" y="220" text-anchor="end">${440 + 10 * b}</text></svg>`;
  }

  function sides(page) {
    const names = [...new Set(page.sides.map((s) => s[0]))].sort(), sel = $('co-side');
    sel.innerHTML = names.map((n) => `<option${n === 'England' ? ' selected' : ''}>${esc(n)}</option>`).join('');
    const draw = () => {
      const rows = page.sides.filter((s) => s[0] === sel.value), most = Math.max(...rows.map((r) => Math.max(r[6], r[3]))), W = phone() ? 360 : 760, L = 62, x = (v) => L + v / most * (W - L - 20), H = 30 * rows.length + 34;
      $('co-sides').innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(sel.value)}’s collapses in each decade against the range luck gives">${rows.map((r, i) => { const y = 18 + 30 * i; return `<text x="0" y="${y + 5}">${r[1]}s</text><line x1="${L}" x2="${W - 8}" y1="${y}" y2="${y}" stroke="var(--color-border-line)"/><rect x="${x(r[5])}" y="${y - 7}" width="${Math.max(2, x(r[6]) - x(r[5]))}" height="14" rx="7" fill="var(--cds-chart-muted,#b9b5aa)" opacity=".55"/><circle cx="${x(r[3])}" cy="${y}" r="6.5" fill="var(--accent)"/>`; }).join('')}<text x="${L}" y="${H - 2}">0</text><text x="${W - 20}" y="${H - 2}" text-anchor="middle">${most}</text></svg>`;
      const all = rows.reduce((t, r) => [t[0] + r[3], t[1] + r[4]], [0, 0]), odd = page.sides.filter((s) => s[7] < .05).length;
      $('co-side-note').textContent = `Red dot: ${sel.value}’s Test collapses in each decade. Grey bar: what luck gives those batters, 95 times in 100. In all, ${num(all[0])} against ${num(Math.round(all[1]))}. Of the ${page.sides.length} sides and decades here, ${odd} are outside their bar; luck alone would put about ${Math.round(page.sides.length * .05)} there. Decades with under 20 innings are left out.`;
    };
    sel.addEventListener('change', draw); root.addEventListener('resize', draw); draw();
  }

  function worst(page) {
    $('co-worst').innerHTML = page.worst.map((r) => `<tr><th scope="row">${esc(r[1])}<small>v ${esc(r[2])}, ${day(r[0])}</small></th><td>${r[5]} wickets for ${r[6]} ${r[6] === 1 ? 'run' : 'runs'}<small>${r[7]} for ${r[8] - 1} to ${r[9]} for ${r[10]}; ${r[4] === 10 ? 'all out' : 'finished on'} ${r[3]}</small></td><td class="is-n">${oneIn(r[11])}</td></tr>`).join('');
  }

  function watch(list) {
    const sel = $('co-which'), ball = $('co-ball'), order = ['TEST', 'ODI', 'T20'];
    sel.innerHTML = order.map((g) => `<optgroup label="${MANY[g]}">${list.map((c, i) => (c.fmt === g ? `<option value="${i}">${esc(c.side)} ${c.total} v ${esc(c.opp)}, ${c.date.slice(0, 4)}</option>` : '')).join('')}</optgroup>`).join('');
    let c, geo;
    const draw = () => {
      const W = phone() ? 360 : 800, end = c.chance.length, far = Math.max(end, Math.min(c.luck.reduce((m, f) => Math.max(m, f[f.length - 1] || 0), 0), Math.round(end * 1.6))), L = 30, x = (b) => +(L + b / far * (W - L - 8)).toFixed(1), y = (n) => 24 + 20 * n, most = Math.max(60, ...c.chance), z = (v) => +(392 - 90 * v / most).toFixed(1);
      const cap = (f) => f.filter((b) => b <= far);
      geo = {x, z, y};
      $('co-chart').innerHTML = `<svg viewBox="0 0 ${W} 424" role="img" aria-label="Wickets down ball by ball, the real innings against 100 luck-only copies, and the chance of a wicket on each ball"><text x="0" y="12">Wickets down</text>${[0, 5, 10].map((n) => `<text x="0" y="${y(n) + 4}">${n}</text><line x1="${L}" x2="${W - 8}" y1="${y(n)}" y2="${y(n)}" stroke="var(--color-border-line)"/>`).join('')}<g fill="none" stroke="var(--color-fg-muted)" stroke-width="1" opacity=".22">${c.luck.map((f) => `<path d="${steps(cap(f), f.length === 10 ? 0 : Math.min(far, end), x, y)}"/>`).join('')}</g><path d="${steps(c.falls.map((f) => f[0]), end, x, y)}" fill="none" stroke="var(--accent)" stroke-width="3"/><text x="0" y="282">Chance of a wicket on each ball</text><text x="0" y="${z(50) + 4}">5%</text><line x1="${L}" x2="${W - 8}" y1="${z(50)}" y2="${z(50)}" stroke="var(--color-border-line)"/><line x1="${L}" x2="${W - 8}" y1="392" y2="392" stroke="var(--color-border-line)"/><path d="M${c.chance.map((v, i) => `${x(i + 1)} ${z(v)}`).join('L')}" fill="none" stroke="var(--color-fg)" stroke-width="1.4"/>${c.falls.map((f) => `<line x1="${x(f[0])}" x2="${x(f[0])}" y1="392" y2="401" stroke="var(--accent)" stroke-width="2"/>`).join('')}<text x="${L}" y="419">Ball 1</text><text x="${x(end)}" y="419" text-anchor="${x(end) > W - 60 ? 'end' : 'middle'}">${end}</text><line id="co-at" y1="24" y2="392" stroke="var(--color-fg)" stroke-dasharray="3 4"/></svg>`;
      now();
    };
    const now = () => {
      const b = +ball.value, s = state(c, b), at = $('co-at'), l = s.last;
      at.setAttribute('x1', geo.x(b)); at.setAttribute('x2', geo.x(b));
      $('co-now').innerHTML = `<b>Ball ${b}: a ${s.chance.toFixed(1)}% chance of a wicket.</b> ${l ? `${s.down} down. Last out: ${esc(l[2])} (${esc(l[3])}), ${l[1]} for ${s.down}.` : 'No wicket yet.'}`;
    };
    const pick = () => {
      c = list[+sel.value];
      const a = c.falls[c.first], z = c.falls[c.first + c.n - 1];
      $('co-say').innerHTML = `<b>${esc(c.side)} lost ${c.n} wickets for ${c.runs} ${c.runs === 1 ? 'run' : 'runs'} in ${c.balls} balls</b>, from ${a[1]} for ${c.first} to ${z[1]} for ${c.first + c.n}. ${COMPS[c.comp] || FMT[c.fmt]}, ${esc(c.venue)}, ${day(c.date)}. The odds of one this steep from luck alone: <b>${oneIn(c.odds, 1 / 10001)}</b>.`;
      ball.max = c.chance.length; ball.value = Math.min(c.chance.length, a[0]); draw();
    };
    sel.addEventListener('change', pick); ball.addEventListener('input', now); root.addEventListener('resize', draw); pick();
  }

  after();
  get(F.page).then((p) => { hist(p); sides(p); worst(p); });
  get(F.innings).then(watch).catch(() => { $('co-watch').hidden = true; });
})(typeof window !== 'undefined' ? window : globalThis);
