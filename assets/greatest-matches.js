/* The Greatest Matches page: a match's chances ball by ball, the lists, the balls worth most, and the test of who stands up when it matters.
   Every figure is worked out beforehand by scripts/great_build.py and great_nerve.py; a match's own file is fetched when it is opened. */
(function (root) {
  'use strict';
  const FORMATS = {TEST: 'Tests', ODI: 'ODIs', T20: 'T20s'}, ONE = {TEST: 'Test', ODI: 'ODI', T20: 'T20'};
  const row = (r) => ({g: r[0], id: r[1], date: r[2], a: r[3], b: r[4], won: r[5], text: r[6], ground: r[7], event: r[8], round: r[9], swing: r[10], low: r[11], last: r[12], big: r[13]});
  const file = (r) => `${r.id.slice(0, r.id.indexOf('-'))}-${r.date.slice(0, 4)}`;
  const SORTS = {
    swing: ['Most swing', () => true, (x, y) => y.swing - x.swing, 'Every move of the chances added up, against the average match of that format. It measures swing, not occasion.', (r) => [`${(r.swing / 100).toFixed(1)}×`, 'the usual swing']],
    low: ['Greatest escapes', (r) => r.won < 2, (x, y) => x.low - y.low || y.swing - x.swing, 'Sides that won from the least likely position, and so the greatest collapses too. Under 1% the order is rough.', (r) => [pct(r.low / 10), 'the winner’s worst']],
    last: ['Alive to the last ball', (r) => r.won < 2, (x, y) => y.last - x.last || y.swing - x.swing, 'The beaten side’s chance before the final ball.', (r) => [pct(r.last / 10), 'chance they had']],
  };
  /** 2.4 -> '2%', and never a flat 0% or 100% for something that could still happen. */
  function pct(v) { return v <= 0 || v >= 100 ? `${Math.round(v)}%` : v < 1 ? 'under 1%' : v > 99 ? 'over 99%' : `${Math.round(v)}%`; }
  function pick(rows, f) {
    const s = SORTS[f.sort];
    return rows.filter((r) => s[1](r) && (!f.format || r.g === f.format) && (f.team < 0 || r.a === f.team || r.b === f.team) && (f.event < 0 || r.event === f.event) && (!f.year || r.date.startsWith(f.year))).sort(s[2]);
  }
  /** The state before each point of a match, and the finish: chances of the side batting first (a) and of a draw (d), innings, score. */
  function decode(rec, r) {
    const s = root.atob ? root.atob(rec.o) : Buffer.from(rec.o, 'base64').toString('latin1'), test = r.g === 'TEST', w = test ? 4 : 2, out = [];
    let k = 0;
    rec.n.forEach((n, inn) => {
      let runs = 0, out_ = 0, balls = 0, overs = -1;
      for (let j = 0; j < n; j++, k++) {
        const c = (i) => s.charCodeAt(k * w + i), more = test ? c(3) : c(1);
        if (test && more & 16) overs++;
        out.push({a: c(0) / 2.5, d: test ? c(1) / 2.5 : 0, inn, side: test ? rec.s[inn] : inn, runs, out: out_, over: test ? `${Math.max(overs, 0)}` : `${Math.floor(balls / 6)}.${balls % 6}`});
        const got = test ? c(2) : more & 15, wk = test ? more & 15 : more >> 4 & 1;
        runs += got; out_ += wk;
        if (!test && more & 32) balls++;
        out[out.length - 1].wk = wk;
      }
    });
    out.push({a: [100, 0, r.g === 'TEST' ? 0 : 50][r.won], d: r.won === 2 && test ? 100 : 0, end: true});
    return out;
  }
  if (typeof module !== 'undefined') { module.exports = {row, file, pick, decode, pct, SORTS}; return; }

  const $ = (id) => document.getElementById(id), num = (x) => Math.round(x).toLocaleString('en-GB');
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
  const day = (d) => { const [y, m, x] = d.split('-'); return `${+x} ${'January February March April May June July August September October November December'.split(' ')[m - 1]} ${y}`; };
  const f = {sort: 'swing', format: '', team: -1, event: -1, year: ''}, cache = {};
  let D, N, rows, now, P, rec, shown = 12, who = 'bat', ballFormat = '', trial = 'T20_bat', nerve, asked = 0;
  const team = (i) => D.names.team[i], result = (r) => r.text.replace(/^([01]) won/, (_, i) => `${team(i === '0' ? r.a : r.b)} won`);
  const place = (r) => (r.event >= 0 ? D.names.event[r.event] + (r.round ? ` ${D.names.round[r.round]}` : '') : ONE[r.g] + (r.g === 'T20' ? ' international' : ''));

  function chart() {
    const small = root.innerWidth < 720, W = small ? 360 : 1080, H = small ? 260 : 340, T = 8, B = 44, L = small ? 30 : 40, n = P.length - 1;
    const X = (i) => L + (W - L) * i / n, Y = (v) => T + (H - T - B) * (1 - v / 100);
    const line = (get) => P.map((p, i) => `${X(i).toFixed(1)} ${Y(get(p)).toFixed(1)}`), low = line((p) => p.a), high = line((p) => p.a + p.d);
    const starts = []; let k = 0;
    rec.n.forEach((c, i) => { starts.push([k, c, rec.s ? rec.s[i] : i]); k += c; });
    const named = (i) => team(i ? now.b : now.a), fits = (t) => (small && t.length > 22 ? t.replace(/^(\S+) .*?(\S+)$/, '$2') : t);
    // the balls that moved it most: numbered circles on the line, moved apart where they would touch, each tied to its ball
    const dots = [];
    rec.big.forEach((b, k) => {
      const at = Math.min(b[0] + 1, n), top = T + 11, low0 = H - B - 11, x = Math.min(X(at), W - 11), y0 = Math.min(Math.max(Y(P[at].a), top), low0);
      const free = (y) => y >= top && y <= low0 && dots.every((o) => Math.hypot(o.x - x, o.y - y) >= 22);
      let y = y0;
      for (let step = 1; !free(y) && step < 200; step++) y = y0 + (step % 2 ? -1 : 1) * Math.ceil(step / 2) * 2;
      dots.push({x, y, px: X(at), py: Y(P[at].a), k});
    });
    // each side's name goes in the corner of its own band with the most room, clear of the line and the circles
    const name = (t, up) => {
      const wide = t.length * 7.6 + 8, y = up ? T + 17 : H - B - 9, room = (left) => {
        const x0 = left ? L + 6 : W - 6 - wide, x1 = x0 + wide;
        const line = Math.min(...P.map((p, i) => (X(i) < x0 - 4 || X(i) > x1 + 4 ? 1e3 : up ? Y(p.a + p.d) - y : y - 11 - Y(p.a))));
        return dots.some((o) => o.x > x0 - 13 && o.x < x1 + 13 && Math.abs(o.y - y + 5) < 20) ? -1e3 : line;
      }, left = room(true) >= Math.min(room(false), 12);
      return `<text class="is-name" x="${left ? L + 8 : W - 8}" y="${y}" text-anchor="${left ? 'start' : 'end'}">${esc(t)}</text>`;
    };
    return `<svg class="gm-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`${named(0)} and ${named(1)}: each side’s chance of winning after every ball. ${result(now)}.`)}">` +
      `<path d="M${X(0)} ${Y(0)}L${low.join('L')}L${X(n)} ${Y(0)}Z" fill="var(--accent)" opacity=".3"/><path d="M${X(0)} ${Y(100)}L${high.join('L')}L${X(n)} ${Y(100)}Z" fill="var(--series-2)" opacity=".34"/>` +
      `<path d="M${low.join('L')}" fill="none" stroke="var(--accent)" stroke-width="2"/>${now.g === 'TEST' ? `<path d="M${high.join('L')}" fill="none" stroke="var(--series-2)" stroke-width="2"/>` : ''}` +
      `<line x1="${L}" x2="${W}" y1="${Y(50)}" y2="${Y(50)}" stroke="var(--color-fg-muted)" stroke-dasharray="3 5" opacity=".6"/>` +
      [0, 50, 100].map((v) => `<text class="is-soft" x="${L - 5}" y="${Y(v) + (v === 100 ? 11 : 4)}" text-anchor="end">${v}${small ? '' : '%'}</text>`).join('') +
      starts.map(([s, c, side], i) => `${i ? `<line x1="${X(s)}" x2="${X(s)}" y1="${T}" y2="${H - B + 14}" stroke="var(--color-fg-muted)" opacity=".7"/>` : ''}${X(s + c) - X(s) > (small ? 60 : 90) ? `<text class="is-soft" x="${X(s) + (i ? 5 : 0)}" y="${H - 8}">${esc(small ? named(side).slice(0, Math.floor((X(s + c) - X(s)) / 7)) : `${named(side)} bat`)}</text>` : ''}`).join('') +
      P.map((p, i) => (p.wk ? `<line x1="${X(i + 1).toFixed(1)}" x2="${X(i + 1).toFixed(1)}" y1="${H - B + 4}" y2="${H - B + 13}" stroke="var(--color-fg)" stroke-width="1.6"/>` : '')).join('') +
      name(fits(named(0)), false) + name(fits(named(1)), true) +
      dots.map((o) => `${Math.hypot(o.px - o.x, o.py - o.y) > 12 ? `<line x1="${o.px.toFixed(1)}" y1="${o.py.toFixed(1)}" x2="${o.x.toFixed(1)}" y2="${o.y.toFixed(1)}" stroke="var(--color-fg)"/>` : ''}<circle cx="${o.x.toFixed(1)}" cy="${o.y.toFixed(1)}" r="10" fill="var(--color-fg)"/><text class="is-n" x="${o.x.toFixed(1)}" y="${(o.y + 4).toFixed(1)}" text-anchor="middle">${o.k + 1}</text>`).join('') +
      `<line id="gm-cursor" y1="${T}" y2="${H - B}" stroke="var(--color-fg)" stroke-width="1.5"/></svg>`;
  }
  function at(i) {
    const p = P[i], c = $('gm-cursor'), svg = $('gm-chart').firstChild.viewBox.baseVal, L = svg.width < 700 ? 30 : 40, x = L + (svg.width - L) * i / (P.length - 1);
    c.setAttribute('x1', x); c.setAttribute('x2', x);
    const odds = `${team(now.a)} <b>${pct(p.a)}</b>, ${team(now.b)} <b>${pct(Math.max(0, 100 - p.a - p.d))}</b>${now.g === 'TEST' ? `, draw <b>${pct(p.d)}</b>` : ''}`;
    $('gm-now').innerHTML = p.end ? `<b>${esc(result(now))}</b>` : `${esc(team(p.side ? now.b : now.a))} ${p.runs}–${p.out} after ${p.over} overs${now.g === 'TEST' ? ` (innings ${p.inn + 1} of the match)` : ''}.<br>${odds}.`;
    $('gm-scrub').setAttribute('aria-valuetext', $('gm-now').textContent);
  }
  const said = (b) => { const t = b[3] + b[4]; return b[5] ? `${b[6] === b[1] ? esc(b[1]) : `${esc(b[6])}`} ${b[5] === 'run out' ? 'run out' : `out to ${esc(b[2])}`}` : `${esc(b[1])} ${b[4] && !b[3] ? `faces ${esc(b[2])}: ${t} extra${t > 1 ? 's' : ''}` : b[3] === 0 ? `can’t score off ${esc(b[2])}` : `takes ${['', 'one', 'two', 'three', 'four', 'five', 'six'][b[3]] || b[3]} off ${esc(b[2])}`}`; };
  function show() {
    $('gm-match').dataset.match = now.id;
    $('gm-title').textContent = `${team(now.a)} v ${team(now.b)}`;
    $('gm-sub').innerHTML = `<b>${esc(result(now))}.</b> ${esc(place(now))}, ${esc(D.names.ground[now.ground])}, ${day(now.date)}`;
    $('gm-chart').innerHTML = chart();
    $('gm-scrub').max = P.length - 1; $('gm-scrub').value = P.length - 1;
    at(P.length - 1);
    const beaten = now.won === 2 ? '' : team(now.won ? now.a : now.b), won = now.won === 2 ? '' : team(now.won ? now.b : now.a), order = 1 + rows.filter((r) => r.g === now.g && r.swing > now.swing).length;
    $('gm-nums').innerHTML = [
      [`${(now.swing / 100).toFixed(1)}×`, `the swing of an average ${ONE[now.g]}. No. ${num(order)} of ${num(rows.filter((r) => r.g === now.g).length)}`],
      now.won === 2 ? [pct(now.low / 10), 'the lowest chance either side had of winning'] : [pct(now.low / 10), `${won}’s chance at their worst`],
      now.won === 2 ? [`${now.big}`, 'points: the most one ball moved it'] : [pct(now.last / 10), `${beaten}’s chance${now.g === 'TEST' ? ' of a win or a draw' : ''} before the last ball`],
    ].map(([a, b]) => `<div><dt>${esc(b)}</dt><dd>${a}</dd></div>`).join('');
    $('gm-big-name').textContent = now.won === 2 ? 'The balls that moved it most' : 'The balls that decided it';
    $('gm-big').innerHTML = rec.big.map((b, i) => `<li><button type="button" data-at="${b[0]}"><span>${i + 1}</span><span><b>${said(b)}</b><small>${now.won === 2 ? esc(team(now.g === 'TEST' ? now.a : now.b)) : esc(won)}: ${pct(b[7])} to ${pct(b[8])}</small></span><em>${b[8] > b[7] ? '+' : '−'}${Math.round(Math.abs(b[8] - b[7]))}<small>points</small></em></button></li>`).join('');
    document.querySelectorAll('#gm-list li').forEach((li) => li.classList.toggle('is-open', li.firstChild.dataset.id === now.id));
  }
  function open(r, how) {
    const mine = ++asked, key = file(r);
    cache[key] = cache[key] || fetch(`${root.GREAT.sets}${key}.json?v=${root.GREAT.v}`).then((x) => (x.ok ? x.json() : Promise.reject(x.status)));
    return cache[key].then((set) => {
      if (mine !== asked) return;
      now = r; rec = set[r.id.slice(r.id.indexOf('-') + 1)]; P = decode(rec, r); $('gm-match').hidden = false;
      show();
      if (!how) return;
      try { history.replaceState(null, '', `?m=${r.id}`); } catch (e) { /* opened from a file */ }
      $('gm-live').textContent = `${$('gm-title').textContent}. ${$('gm-sub').textContent}`;
      if (how === 'jump') { $('gm-match').scrollIntoView({block: 'start'}); $('gm-title').focus({preventScroll: true}); }
    }, () => { delete cache[key]; $('gm-live').textContent = 'That match didn’t load. Please try again.'; });
  }

  const options = (all, list) => `<option value="">${all}</option>` + list.map(([v, t]) => `<option value="${v}">${esc(t)}</option>`).join('');
  function filters() {
    const inside = rows.filter((r) => !f.format || r.g === f.format), teams = [...new Set(inside.flatMap((r) => [r.a, r.b]))].map((i) => [i, team(i)]).sort((x, y) => x[1].localeCompare(y[1]));
    const events = [...new Set(inside.map((r) => r.event))].filter((i) => i >= 0).map((i) => [i, D.names.event[i]]), base = (t) => t.replace(/ \d{4}.*$/, ''), big = (t) => (/^World Cup/.test(t) ? 0 : /^T20 World Cup/.test(t) ? 1 : /Champions|Championship|Asia/.test(t) ? 2 : 3);
    events.sort((x, y) => big(x[1]) - big(y[1]) || base(x[1]).localeCompare(base(y[1])) || y[1].localeCompare(x[1]));
    if (!teams.some((t) => t[0] === f.team)) f.team = -1;
    if (!events.some((t) => t[0] === f.event)) f.event = -1;
    $('gm-format').innerHTML = options('All formats', Object.entries(FORMATS)); $('gm-format').value = f.format;
    $('gm-team').innerHTML = options('All teams', teams); $('gm-team').value = f.team < 0 ? '' : f.team;
    $('gm-event').innerHTML = options('All tournaments', events); $('gm-event').value = f.event < 0 ? '' : f.event;
    $('gm-year').innerHTML = options('All years', [...new Set(inside.map((r) => r.date.slice(0, 4)))].sort().reverse().map((y) => [y, y])); $('gm-year').value = f.year;
  }
  function list() {
    const s = SORTS[f.sort], all = pick(rows, f);
    $('gm-sort').innerHTML = Object.entries(SORTS).map(([k, v]) => `<button type="button" data-sort="${k}" aria-pressed="${k === f.sort}">${v[0]}</button>`).join('');
    $('gm-about').textContent = all.length ? `${s[3]} ${num(all.length)} match${all.length === 1 ? '' : 'es'}.` : 'No matches fit all of that. Try fewer filters.';
    $('gm-list').innerHTML = all.slice(0, shown).map((r, i) => { const [big, small] = s[4](r); return `<li${now && r.id === now.id ? ' class="is-open"' : ''}><button type="button" data-id="${r.id}"><span>${i + 1}</span><span><b>${esc(team(r.a))} v ${esc(team(r.b))}</b><small>${esc(result(r))}. ${esc(place(r))}, ${day(r.date)}</small></span><em>${big}<small>${small}</small></em></button></li>`; }).join('');
    $('gm-more').hidden = all.length <= shown;
  }
  function balls() {
    $('gm-who').innerHTML = [['bat', 'Hit'], ['bowl', 'Bowled']].map(([k, t]) => `<button type="button" data-who="${k}" aria-pressed="${k === who}">${t}</button>`).join('');
    $('gm-ball-format').innerHTML = [['', 'All'], ...Object.entries(FORMATS)].map(([k, t]) => `<button type="button" data-bf="${k}" aria-pressed="${k === ballFormat}">${t}</button>`).join('');
    const l = D.balls[who].filter((b) => !ballFormat || b[1] === ballFormat).sort((x, y) => y[0] - x[0]).slice(0, 10);
    $('gm-ball-list').innerHTML = l.map((b, i) => {
      const r = N.get(b[2]), did = who === 'bat' ? `takes ${['none', 'one', 'two', 'three', 'four', 'five', 'six'][b[5]] || b[5]} off ${esc(b[4])}` : b[6] ? `gets ${esc(b[4])} ${b[6] === 'run out' ? 'run out' : b[6] === 'lbw' ? 'lbw' : b[6].replace('caught and bowled', 'caught and bowled')}` : `keeps ${esc(b[4])} to ${b[5] || 'nothing'}`;
      return `<li><button type="button" data-id="${b[2]}" data-ball="${b[9]}"><span>${i + 1}</span><span><b>${esc(b[3])}</b> ${did}<small>${esc(team(r.a))} v ${esc(team(r.b))}, ${esc(place(r))}, ${day(r.date)}</small></span><em>${pct(b[7])} → ${pct(b[8])}<small>chance of winning</small></em></button></li>`;
    }).join('');
  }

  function dots(name) {
    const t = nerve[trial], S = 400, M = 34, lim = 1.05 * Math.max(...t.his.map((m) => Math.max(Math.abs(m[1]), Math.abs(m[2])))), X = (v) => M + (S - M - 6) * (v / lim + 1) / 2, Y = (v) => S - M - (S - M - 6) * (v / lim + 1) / 2, him = t.his.find((m) => m[0] === name);
    $('gm-dots').innerHTML = `<svg class="gm-svg" viewBox="0 0 ${S} ${S}" role="img" aria-label="${t.men} men: how much better each was when it mattered in his odd matches, against his even ones. The dots form a round cloud with no slope.">` +
      `<line x1="${M}" x2="${S - 6}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--color-border-line)"/><line x1="${X(0)}" x2="${X(0)}" y1="6" y2="${S - M}" stroke="var(--color-border-line)"/><line x1="${X(-lim)}" y1="${Y(-lim)}" x2="${X(lim)}" y2="${Y(lim)}" stroke="var(--color-fg-muted)" stroke-dasharray="4 6" opacity=".7"/>` +
      t.his.map((m) => `<circle cx="${X(m[1]).toFixed(1)}" cy="${Y(m[2]).toFixed(1)}" r="3" fill="var(--series-2)" opacity=".5"/>`).join('') +
      (him ? `<circle cx="${X(him[1])}" cy="${Y(him[2])}" r="7" fill="var(--accent)" stroke="var(--color-bg)" stroke-width="2"/>` : '') +
      `<text class="is-soft" x="${(S + M) / 2}" y="${S - 10}" text-anchor="middle">Better when it matters, odd matches →</text><text class="is-soft" transform="translate(14 ${(S - M) / 2}) rotate(-90)" text-anchor="middle">Better when it matters, even →</text></svg>`;
    $('gm-man').innerHTML = him ? `<b>${esc(him[0])}</b>: ${num(him[5])} balls when it mattered most. ${Math.abs(him[3]) > him[4] ? `On paper ${him[3] > 0 ? 'better' : 'worse'} than his usual self by more than his own luck allows. Among ${t.men} men about ${Math.round(t.men / 20)} would look like that by luck alone, and as a group their gaps don’t come back.` : 'No clear difference from his usual self.'}` : name ? 'He isn’t in this group. A man needs 30 such balls in his odd matches and 30 in his even ones.' : '';
  }
  function trials(name) {
    const t = nerve[trial], names = {T20: 'T20s', ODI: 'ODIs', TEST: 'Tests'};
    $('gm-trial').innerHTML = Object.keys(nerve).map((k) => { const [g, r] = k.split('_'); return `<button type="button" data-trial="${k}" aria-pressed="${k === trial}">${names[g]}, ${r === 'bat' ? 'batting' : 'bowling'}</button>`; }).join('');
    $('gm-verdict').innerHTML = `Each dot is one of ${t.men} ${trial.endsWith('bat') ? 'batters' : 'bowlers'}. If some men really stood up, the cloud would lean along the dashed line. <b>It doesn’t.</b> Had men usually differed by ${(t.missed * t.stake * t.each).toFixed(0)} points of win chance a match, this would have caught it four times in five.`;
    $('gm-men').innerHTML = t.his.map((m) => `<option value="${esc(m[0])}">`).join('');
    dots(name);
  }

  const get = (u) => fetch(u).then((r) => (r.ok ? r.json() : Promise.reject(r.status)));
  Promise.all([get(root.GREAT.index).then(root.unpack), get(root.GREAT.nerve)]).then(([d, t]) => {
    D = d; nerve = t; rows = d.rows.map(row); N = new Map(rows.map((r) => [r.id, r]));
    const wanted = () => N.get(new URLSearchParams(location.search).get('m'));
    filters(); list(); balls(); trials('MS Dhoni'); $('gm-q').value = 'MS Dhoni';
    $('gm-old-rows').innerHTML = d.old.map((o) => `<tr><td>${day(o[0])}</td><td>${esc(o[1])} v ${esc(o[2])}, ${esc(o[3])}</td><td>${esc(o[4])}</td></tr>`).join('');
    ['gm-lists', 'gm-balls', 'gm-nerve', 'gm-old'].forEach((id) => { $(id).hidden = false; });
    $('gm-wait').remove();
    open(wanted() || N.get('ODI-1144530') || rows[0]);
    root.addEventListener('popstate', () => { const r = wanted(); if (r) open(r); });
    let wide = root.innerWidth >= 720;
    root.addEventListener('resize', () => { if (now && wide !== (root.innerWidth >= 720)) { wide = !wide; const i = +$('gm-scrub').value; $('gm-chart').innerHTML = chart(); at(i); } });
    $('gm-scrub').addEventListener('input', () => at(+$('gm-scrub').value));
    const drag = (e) => { const b = $('gm-chart').getBoundingClientRect(), v = $('gm-chart').firstChild.viewBox.baseVal.width, L = v < 700 ? 30 : 40, i = Math.round(((e.clientX - b.left) / b.width * v - L) / (v - L) * (P.length - 1)); $('gm-scrub').value = Math.min(Math.max(i, 0), P.length - 1); at(+$('gm-scrub').value); };
    $('gm-chart').addEventListener('pointerdown', drag);
    $('gm-chart').addEventListener('pointermove', (e) => { if (e.buttons || e.pointerType === 'mouse') drag(e); });
    [['gm-format', 'format'], ['gm-team', 'team'], ['gm-event', 'event'], ['gm-year', 'year']].forEach(([id, k]) => $(id).addEventListener('change', () => {
      const v = $(id).value; f[k] = k === 'team' || k === 'event' ? (v === '' ? -1 : +v) : v; shown = 12; if (k === 'format') filters(); list();
    }));
    $('gm-q').addEventListener('change', () => { const q = $('gm-q').value.trim().toLowerCase(), m = q && (nerve[trial].his.find((x) => x[0].toLowerCase() === q) || nerve[trial].his.find((x) => x[0].toLowerCase().includes(q))); dots(m ? m[0] : q); });
    $('gm').addEventListener('click', (e) => {
      const b = e.target.closest('button'); if (!b) return;
      const s = b.dataset;
      if (b.id === 'gm-any') { const l = rows.filter((r) => r.swing >= 130 && r !== now); open(l[Math.floor(Math.random() * l.length)], 'any'); }
      else if (b.id === 'gm-link') {
        const u = `${location.origin}${location.pathname}?m=${now.id}`, done = (t) => { b.textContent = t; setTimeout(() => { b.textContent = 'Copy link'; }, 2500); };
        (navigator.clipboard ? navigator.clipboard.writeText(u) : Promise.reject()).then(() => { done('Copied'); $('gm-live').textContent = 'Link copied'; }, () => { try { history.replaceState(null, '', `?m=${now.id}`); } catch (x) { /* opened from a file */ } done('It’s in the address bar'); });
      } else if (b.id === 'gm-more') { const first = shown; shown += 24; list(); $('gm-list').children[first].firstChild.focus(); }
      else if (s.at) { $('gm-scrub').value = +s.at + 1; at(+s.at + 1); $('gm-chart').scrollIntoView({block: 'nearest'}); }
      else if (s.id) open(N.get(s.id), 'jump').then(() => { if (s.ball && now.id === s.id) { $('gm-scrub').value = s.ball; at(+s.ball); } });
      else if (s.sort) { f.sort = s.sort; shown = 12; list(); $('gm-sort').querySelector(`[data-sort="${s.sort}"]`).focus(); }
      else if (s.who) { who = s.who; balls(); $('gm-who').querySelector(`[data-who="${who}"]`).focus(); }
      else if ('bf' in s) { ballFormat = s.bf; balls(); $('gm-ball-format').querySelector(`[data-bf="${ballFormat}"]`).focus(); }
      else if (s.trial) { trial = s.trial; const q = $('gm-q').value.trim(); trials(q); $('gm-trial').querySelector(`[data-trial="${trial}"]`).focus(); }
    });
  }).catch(() => { const w = $('gm-wait'); if (w) w.textContent = 'The matches didn’t load. Please try again.'; });
}(typeof window === 'undefined' ? globalThis : window));
