/* The Lost Years page: finds a man, fills in his missing years, draws the record list and the biggest losses. Every figure is worked out
   beforehand by scripts/lost_build.py; this only adds them up. */
(function (root) {
  'use strict';
  const OUT = ['ww1', 'ww2', 'sa', 'zim'];                      // years nobody on his side could play
  const KINDS = {
    war: ['The wars', ['ww1', 'ww2'], 'The First World War counts five years without Tests, the Second six.'],
    out: ['Sides shut out', ['sa', 'zim'], 'South Africans’ first eight years only, 1971–78: further ahead than that was never tested. Nobody could see how they went on, so their ranges are the widest.'],
    ban: ['Bans', ['ban'], 'The years he was banned, up to eight. His side played on, so its matches are known.'],
    away: ['Other long absences', ['missing', 'other', 'dropped'], 'Left out, hurt, retired for a while: mostly we don’t know which. This is what men with his record usually did, not proof the selectors were wrong.'],
  };
  const lost = (g, k) => (g[k] ? g[k].v : [0, 0, 0]);
  /** The real record list, with each man's lost years added at their middle; best first. */
  function record(top, gaps, k, n) {
    const back = new Map(gaps.filter((g) => OUT.includes(g.kind) && g[k]).map((g) => [g.id, g]));
    const rows = top.map(([id, name, real]) => ({id, name, real, g: back.get(id)}));
    const have = new Set(rows.map((r) => r.id)), at = k === 'R' ? 1 : 2;
    for (const [id, g] of back) if (!have.has(id)) rows.push({id, name: g.n, real: g.tot[at], g});
    rows.forEach((r, i) => { r.was = i < top.length ? i + 1 : 0; r.range = (r.g ? lost(r.g, k) : [0, 0, 0]).map((v) => v + r.real); });
    return rows.sort((a, b) => b.range[1] - a.range[1]).slice(0, n);
  }
  const losses = (gaps, kind, k, n) => gaps.filter((g) => KINDS[kind][1].includes(g.kind) && g[k] && g[k].v[1] > 0).sort((a, b) => b[k].v[1] - a[k].v[1]).slice(0, n);
  /** Running totals by year: real, and with the gap filled at its low, middle and high. */
  function lines(g, k) {
    const at = k === 'R' ? 2 : 3, v = lost(g, k), real = [[g.y[0][0], 0]], end = g.to + 1;
    let run = 0, done = false;
    const fan = [[], [], []], fill = () => { real.push([g.from, run], [end, run]); fan.forEach((f, i) => f.push([g.from, run], [end, run + v[i]])); done = true; };
    for (const row of g.y) {
      if (!done && row[0] > g.to) fill();
      run += row[at];
      real.push([row[0] + 1, run]);
      if (done) fan.forEach((f, i) => f.push([row[0] + 1, run + v[i]]));
    }
    if (!done) fill();
    return {real, fan, total: run};
  }
  if (typeof module !== 'undefined') { module.exports = {record, losses, lines, KINDS}; return; }

  const $ = (id) => document.getElementById(id), num = (x) => Math.round(x).toLocaleString('en-GB');
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
  const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const years = (g) => (g.from === g.to ? g.from : `${g.from}–${String(g.to).slice(g.to - g.from < 100 && String(g.from).slice(0, 2) === String(g.to).slice(0, 2) ? 2 : 0)}`);
  const WHAT = {R: 'runs', W: 'wickets'}, plural = (n, s) => `${num(n)} ${s}${n === 1 ? '' : 's'}`;
  let D, T, man, what = 'R', kind = 'war';

  function chart(g, k) {
    const {real, fan, total} = lines(g, k), small = root.innerWidth < 600, W = small ? 360 : 720, H = small ? 250 : 300, L = 50, R = small ? 84 : 116, TOP = 14, B = 30;
    const x0 = real[0][0], x1 = Math.max(real[real.length - 1][0], g.to + 1), most = Math.max(total + lost(g, k)[2], 1) * 1.04;
    const X = (y) => L + (W - L - R) * (y - x0) / (x1 - x0), Y = (v) => TOP + (H - TOP - B) * (1 - v / most), path = (p) => p.map(([y, v], i) => `${i ? 'L' : 'M'}${X(y).toFixed(1)} ${Y(v).toFixed(1)}`).join('');
    const step = [5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000].find((s) => most / s <= 5) || 10000, marks = [];
    for (let v = 0; v <= most; v += step) marks.push(v);
    const mid = total + lost(g, k)[1], gap = Math.max(0, 17 - (Y(total) - Y(mid)));
    return `<svg class="ly-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(g.n)}: ${num(total)} Test ${WHAT[k]} really, about ${num(mid)} with ${years(g)} filled in">` +
      marks.map((v) => `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--color-border-line)"/><text class="is-soft" x="${L - 7}" y="${Y(v) + 4}" text-anchor="end">${num(v)}</text>`).join('') +
      [...new Set([x0, g.from, g.to + 1, x1])].filter((y, i, a) => !i || X(y) - X(a[i - 1]) > 34).map((y) => `<text class="is-soft" x="${X(y)}" y="${H - 8}" text-anchor="middle">${y}</text>`).join('') +
      `<path d="${path(fan[0])}${path([...fan[2]].reverse()).replace('M', 'L')}Z" fill="var(--accent)" opacity=".16"/>` +
      `<path d="${path(real)}" fill="none" stroke="var(--series-2)" stroke-width="2.4" stroke-linejoin="round"/><path d="${path(fan[1])}" fill="none" stroke="var(--accent)" stroke-width="2.6" stroke-linejoin="round"/>` +
      `<text class="is-him" x="${W - R + 8}" y="${Y(mid) + 4 - gap / 2}">${small ? '' : 'About '}${num(mid)}${small ? '?' : ''}</text><text x="${W - R + 8}" y="${Y(total) + 4 + gap / 2}">${num(total)} real</text></svg>`;
  }

  const NO = {
    few: (g) => `He’d played only ${plural(g.before, 'Test')} before them, too few to go on. We need three.`,
    bowler: () => 'He was a bowler who came back, and filling in wickets for them failed our test. So there is no figure.',
    low: () => 'He made too few runs and took too few wickets a match for a figure to mean much.',
  };
  function notes(g, k) {
    const out = [], f = g[k];
    if (g.why) out.push(`<b>Why he was missing:</b> ${esc(g.why)} (<a href="${esc(g.src)}">source</a>).`);
    else out.push('<b>Why he was missing</b> isn’t in our data, so we don’t say. If he was left out, the selectors may have had good reason.');
    if (g.no) out.push(NO[g.no](g));
    if (f) {
      if (g.before < 10) out.push(`<b>Thin evidence.</b> The years before rest on ${plural(g.before, 'Test')}, so the range is wide.`);
      if (g.kind === 'sa') out.push('This is his first eight years shut out. He might have lost more.');
      if (g.case === 'gone') out.push('He never played another Test when they came back, so he’s compared with others who didn’t.');
      if (g.from === 1939 || g.from === 1913 || g.from === 1938) out.push('His side had no Tests just before the war either. Only the war years’ matches are guessed.');
      if (f.none >= .1) out.push(`${Math.round(100 * f.none)} in 100 men like him didn’t play at all in such years.`);
      out.push(`<b>Closest matches in the past:</b> ${f.like.map(([n, a, b, m, v]) => `${esc(n)} in ${years({from: a, to: b})} (${plural(m, 'Test')}, ${num(v)} ${WHAT[k]})`).join('; ')}. Many more go into the range.`);
    }
    return out;
  }

  function draw() {
    const g = man, has = ['R', 'W'].filter((k) => g[k]), others = D.gaps.filter((x) => x.id === g.id && x !== g);
    const k = has.includes(what) ? what : has[0];
    $('ly-man').dataset.man = g.id;
    $('ly-name').textContent = g.n;
    $('ly-about').textContent = `${g.t} · Missing ${years(g)}, from age ${g.age} · ${plural(g.tot[0], 'Test')}, ${num(g.tot[1])} runs, ${plural(g.tot[2], 'wicket')}`;
    $('ly-which').innerHTML = (has.length > 1 ? has.map((x) => `<button type="button" data-k="${x}" aria-pressed="${x === k}">${x === 'R' ? 'Runs' : 'Wickets'}</button>`).join('') : '') +
      others.map((o) => `<button type="button" data-gap="${D.gaps.indexOf(o)}" aria-pressed="false">Also missing ${years(o)}</button>`).join('');
    $('ly-which').hidden = !$('ly-which').childElementCount;
    $('ly-nums').hidden = $('ly-key').hidden = !k;
    if (k) {
      const f = g[k], [lo, mid, hi] = f.v, tot = g.tot[k === 'R' ? 1 : 2];
      $('ly-nums').innerHTML = [
        [num(mid), `${WHAT[k]} lost, most likely`, `Range ${num(lo)} to ${num(hi)}`],
        [num(tot + mid), `career ${WHAT[k]} with them back`, `Range ${num(tot + lo)} to ${num(tot + hi)}. Real: ${num(tot)}`],
        [num(f.m[1]), `Tests he’d have played`, `Range ${num(f.m[0])} to ${num(f.m[2])}, of ${g.guessed ? 'about ' : ''}${num(g.N)}${g.guessed ? ' his side would have had' : ' his side played'}`],
      ].map(([big, dt, more]) => `<div><dt>${dt}</dt><dd>${big}</dd><span>${more}</span></div>`).join('');
    }
    $('ly-chart').innerHTML = k ? chart(g, k) : '';
    $('ly-notes').innerHTML = notes(g, k).map((x) => `<li>${x}</li>`).join('');
  }
  function pick(g, quiet) {
    man = g; draw();
    $('ly-q').value = ''; $('ly-found').replaceChildren();
    if (quiet) return;
    $('ly-live').textContent = `${g.n}. ${$('ly-nums').hidden ? $('ly-notes').innerText : $('ly-nums').innerText.replace(/\s+/g, ' ')}`;
    try { history.replaceState(null, '', `#${g.id}`); } catch (e) { /* opened from a file */ }
  }
  const jump = (g) => { pick(g); $('ly-man').scrollIntoView({block: 'start'}); $('ly-name').focus({preventScroll: true}); };
  const rank = (g) => (g.R ? g.R.v[1] : 0) + 20 * (g.W ? g.W.v[1] : 0);
  function found(q) {
    const w = plain(q).trim().split(/\s+/).filter(Boolean), seen = new Set();
    if (!w.length) return [];
    return D.gaps.filter((g) => w.every((x) => plain(g.n).includes(x))).sort((a, b) => rank(b) - rank(a)).filter((g) => !seen.has(g.id) && seen.add(g.id)).slice(0, 6);
  }

  function rows(list, most) {
    return list.map((r, i) => {
      const w = (v) => `${(100 * v / most).toFixed(2)}%`;
      return `<li class="ly-row"><span>${i + 1}</span><div>${r.g ? `<button type="button" data-gap="${D.gaps.indexOf(r.g)}">${esc(r.name)}</button>` : `<span>${esc(r.name)}</span>`}<small>${r.note}</small></div>` +
        `<div class="ly-bar" aria-hidden="true"><i style="left:0;width:${w(r.real)}"></i>${r.g ? `<i class="is-lost" style="left:${w(r.real)};width:${w(r.range[1] - r.real)}"></i><i class="is-range" style="left:${w(r.range[0])};width:${w(r.range[2] - r.range[0])}"></i>` : ''}</div>` +
        `<b>${num(r.show)}${r.g ? `<small>${num(r.said[0])} to ${num(r.said[1])}</small>` : ''}</b></li>`;
    }).join('');
  }
  function record15() {
    const list = record(T.R, D.gaps, 'R', 18);
    list.forEach((r) => { r.show = r.range[1]; r.said = [r.range[0], r.range[2]]; r.note = r.g ? `Really ${num(r.real)}${r.was ? `, No. ${r.was}` : ''}` : r.was ? `No. ${r.was} in the real list` : ''; });
    $('ly-table').innerHTML = rows(list, Math.max(...list.map((r) => r.range[2])));
  }
  function most() {
    $('ly-kind').innerHTML = Object.entries(KINDS).map(([k, v]) => `<button type="button" data-kind="${k}" aria-pressed="${k === kind}">${v[0]}</button>`).join('');
    $('ly-kind-note').textContent = KINDS[kind][2];
    const list = losses(D.gaps, kind, 'R', 10).map((g) => ({g, name: g.n, real: 0, range: g.R.v, show: g.R.v[1], said: [g.R.v[0], g.R.v[2]], note: `${g.t}, ${years(g)}${g.why && !OUT.includes(g.kind) ? '. ' + esc(g.why) : ''}`}));
    $('ly-losses').innerHTML = rows(list, Math.max(...list.map((r) => r.range[2])));
  }
  function trust() {
    const t = D.meta.test, NAME = {back: 'men who came back', gone: 'men who never did', blind: 'anyone, not knowing which'};
    const line = (r, i, who) => `<tr><th scope="row">${who}<small> · ${WHAT[r.what]}, ${num(r.men)} men</small></th>${['career', 'sides'].map((h) => `<td>${r[h][0]}% <small>(${r[h][1]} to ${r[h][2]})</small></td>`).join('')}<td>${r.holds} in 100</td></tr>`.replace(/-(\d)/g, '−$1');
    const get = (who, what, c) => t.rows.find((r) => r.who === who && r.matches === 'known' && r.what === what && r.case === c);
    $('ly-test').innerHTML = [['R', 'back'], ['R', 'gone'], ['R', 'blind'], ['W', 'back'], ['W', 'gone'], ['W', 'blind']].map(([w, c]) => line(get('all', w, c), 0, NAME[c].replace(/^./, (x) => x.toUpperCase()) + (w === 'W' && c === 'back' ? ' (failed)' : ''))).join('') +
      line(get('thin', 'R', 'blind'), 0, 'Men with 3 to 9 Tests before');
    $('ly-men').textContent = num(t.men);
  }

  Promise.all(['lost', 'top'].map((k) => fetch(root.LOST_DATA[k]).then((r) => (r.ok ? r.json() : Promise.reject(r.status))))).then(([d, t]) => {
    D = d; T = t;
    $('ly-count').textContent = num(new Set(D.gaps.filter((g) => g.R || g.W).map((g) => g.id)).size);
    const asked = () => { const h = decodeURIComponent(location.hash.slice(1)); return h && D.gaps.filter((g) => g.id === h).sort((a, b) => rank(b) - rank(a))[0]; };
    pick(asked() || D.gaps.find((g) => g.n === 'Donald Bradman'), true);
    record15(); most(); trust();
    ['ly-man', 'ly-record', 'ly-most', 'ly-trust'].forEach((id) => { $(id).hidden = false; });
    $('ly-wait').remove();
    let wide = root.innerWidth >= 600;
    root.addEventListener('resize', () => { if (wide !== (root.innerWidth >= 600)) { wide = !wide; draw(); } });
    root.addEventListener('hashchange', () => { const g = asked(); if (g && g.id !== man.id) jump(g); });
    $('ly-q').addEventListener('input', () => {
      const f = found($('ly-q').value);
      $('ly-found').innerHTML = f.map((g) => `<button type="button" data-gap="${D.gaps.indexOf(g)}">${esc(g.n)}<small>${esc(g.t)}, ${years(g)}</small></button>`).join('') || ($('ly-q').value.trim() ? '<p class="tc-note">Nobody of that name missed 3 to 8 years and came back, or was shut out by war or a ban we could check.</p>' : '');
    });
    $('ly-q').addEventListener('keydown', (e) => { if (e.key === 'Enter') { const g = found($('ly-q').value)[0]; if (g) pick(g); } });
    $('ly').addEventListener('click', (e) => {
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.k) { what = b.dataset.k; draw(); $('ly-which').querySelector(`[data-k="${what}"]`).focus(); }
      else if (b.dataset.kind) { kind = b.dataset.kind; most(); $('ly-kind').querySelector(`[data-kind="${kind}"]`).focus(); }
      else if (b.dataset.gap) { const g = D.gaps[b.dataset.gap]; if (b.closest('.ly-man')) { pick(g); $('ly-name').focus({preventScroll: true}); } else jump(g); }
    });
  }).catch(() => { const w = $('ly-wait'); if (w) w.textContent = 'The numbers didn’t load. Please try again.'; });
}(this));
