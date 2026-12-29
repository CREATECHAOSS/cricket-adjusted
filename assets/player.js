// The Player File page: finds a man, draws what assets/player-core.js has to say about him, and sets two side by side.
(function (root) {
  'use strict';
  const C = root.PlayerCore, S = root.StoryCore, F = root.FindMan, $ = (id) => document.getElementById('pf-' + id), esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const FIRST = 'virat-kohli', shelves = {}, tales = {};
  let men, now = null, other = null, asked = 0;
  const get = (url) => fetch(`${url}?v=${root.PLAYER_DATA.v}`).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
  const index = () => men || (men = get('../data/player/index.json').catch((e) => { men = null; throw e; }));
  const file = (slug) => { const k = C.shelf(slug); return (shelves[k] = shelves[k] || get(`../data/player/${k}.json`).catch((e) => { delete shelves[k]; throw e; })).then((d) => d[slug] && {...d[slug], slug}); };

  /** What data/stories/ adds to his file; null if there's nothing, and his page goes on without it. */
  const tale = (slug) => { const k = C.shelf(slug); return (tales[k] = tales[k] || get(`../data/stories/${k}.json`)).then((d) => d[slug] || null).catch(() => { delete tales[k]; return null; }); };

  // ---- pictures ----
  /** His career year by year against the average man, with his peak and his low marked if we can be sure of them. */
  function career(s, name) {
    const c = S.chart(s), W = small() ? 330 : 860, H = small() ? 230 : 250, L = 40, R = 12, T = 30, B = 26, day = (d) => { const [y, m, n] = d.split('-').map(Number); return y + (m - 1) / 12 + n / 365; };
    const x0 = c.years[0][0], x1 = c.years[c.years.length - 1][0] + 1, v = [0, c.all, ...c.years.map((y) => y[2]), ...c.marks.filter((m) => m.v != null).map((m) => m.v)], pad = (Math.max(...v) - Math.min(...v)) * .08 || 1;
    const hi = Math.max(...v) + pad, lo = Math.min(...v) - pad, X = (y) => L + (W - L - R) * (y - x0) / (x1 - x0), Y = (k) => T + (H - T - B) * (hi - Math.max(lo, Math.min(hi, k))) / (hi - lo), step = [2, 5, 10, 20, 25, 50, 100].find((k) => (hi - lo) / k <= 5) || 200, lines = [];
    for (let k = Math.ceil(lo / step) * step; k <= hi; k += step) lines.push(k);
    const every = Math.ceil((x1 - x0) / (small() ? 5 : 11)), top = Math.max(...c.years.map((y) => y[1])), said = c.marks.map((m) => `${m.name.toLowerCase()} ${m.from.slice(0, 4)} to ${m.to.slice(0, 4)}`).join(', ');
    return `<div class="pf-pic pf-career"><p class="pf-key"><b>${c.unit}</b> <span>Runs a match better than the average man. A dot is a year; bigger dots, more matches.</span></p><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(name)}, year by year against the average man${said ? `: ${said}` : ''}">` +
      c.marks.map((m) => { const a = X(Math.max(x0, Math.min(x1 - .2, day(m.from)))), b = Math.max(a + 3, X(Math.min(x1, day(m.to)))); return `<g class="${m.name === 'Peak' ? 'is-peak' : 'is-low'}"><rect x="${a.toFixed(1)}" y="${T}" width="${(b - a).toFixed(1)}" height="${H - T - B}"/>${m.v == null ? '' : `<line x1="${a.toFixed(1)}" x2="${b.toFixed(1)}" y1="${Y(m.v).toFixed(1)}" y2="${Y(m.v).toFixed(1)}"/>`}<text x="${Math.min(Math.max((a + b) / 2, L + 18), W - 22).toFixed(1)}" y="${T - 9}" text-anchor="middle">${m.name}</text></g>`; }).join('') +
      lines.map((k) => `<line x1="${L}" x2="${W - R}" y1="${Y(k)}" y2="${Y(k)}" class="${k ? 'pf-grid' : 'pf-zero'}"/><text x="${L - 6}" y="${Y(k) + 4}" text-anchor="end">${C.dec(k, 0)}</text>`).join('') +
      c.years.map((y) => `<circle cx="${X(y[0] + .5).toFixed(1)}" cy="${Y(y[2]).toFixed(1)}" r="${(2.5 + 4 * Math.sqrt(y[1] / top)).toFixed(1)}" class="pf-dot"><title>${y[0]}: ${C.plus(y[2])} in ${y[1]}</title></circle>`).join('') +
      c.years.filter((y) => (y[0] - x0) % every === 0).map((y) => `<text x="${X(y[0] + .5).toFixed(1)}" y="${H - 6}" text-anchor="middle">${y[0]}</text>`).join('') + '</svg></div>';
  }
  function story(f) {
    const box = $('story');
    box.hidden = !f.story;
    if (!f.story) return;
    const t = S.tell(f, f.story), many = f.story.y.length > 2;
    box.innerHTML = `<h3 class="tc-h2">His story</h3>${t.paras.map((p) => `<p>${esc(p)}</p>`).join('')}${many ? career(f.story, f.n) : ''}<p class="pf-small">Written by rules from this site’s figures. ${t.sure ? 'We name a peak or a slump only when we’re at least 95% sure it was real, judging all his formats together.' : 'Most careers swing too much to name a peak or a slump for sure, so where there’s none we say so. That doesn’t mean he never changed.'}</p>`;
  }
  const small = () => root.innerWidth < 640;
  function line(points, half, name) {                                      // wins added so far, year by year
    const W = small() ? 330 : 460, H = 170, L = 34, R = 46, T = 14, B = 26, x0 = points[0][0] - 1, x1 = points[points.length - 1][0], v = points.map((p) => p[1]), end = v[v.length - 1];
    const hi = Math.max(...v, end + half, 1), lo = Math.min(0, ...v, end - half), X = (y) => L + (W - L - R) * (y - x0) / (x1 - x0), Y = (w) => H - B - (H - T - B) * (w - lo) / (hi - lo);
    const step = [1, 2, 5, 10].find((s) => (hi - lo) / s <= 5) || 20, marks = [];
    for (let k = Math.ceil(lo / step) * step; k <= hi; k += step) marks.push(k);
    const path = [[x0, 0], ...points].map((p, i) => `${i ? 'L' : 'M'}${X(p[0]).toFixed(1)} ${Y(p[1]).toFixed(1)}`).join('');
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(name)}: wins added by the end of each year, reaching ${C.dec(end)}">` + marks.map((k) => `<line x1="${L}" x2="${W - R}" y1="${Y(k)}" y2="${Y(k)}" class="pf-grid"/><text x="${L - 6}" y="${Y(k) + 4}" text-anchor="end">${C.dec(k, 0)}</text>`).join('') +
      `<text x="${L}" y="${H - 6}">${points[0][0]}</text><text x="${X(x1)}" y="${H - 6}" text-anchor="middle">${x1}</text><path d="${path}" class="pf-line"/><line x1="${X(x1)}" x2="${X(x1)}" y1="${Y(end - half)}" y2="${Y(end + half)}" class="pf-span"/><circle cx="${X(x1)}" cy="${Y(end)}" r="4.5" class="pf-dot"/><text x="${X(x1) + 9}" y="${Y(end) + 5}" class="is-big">${C.dec(end)}</text></svg>`;
  }
  function fan(c, name, what) {                                            // runs so far, and where they may end
    const W = small() ? 330 : 460, H = 180, L = 54, R = 64, T = 12, B = 26, x0 = c.y - 1, x1 = c.cut + c.fan.length, end = c.fan[c.fan.length - 1], top = Math.max(end[2], c.now) * 1.05;
    const X = (y) => L + (W - L - R) * (y - x0) / (x1 - x0), Y = (v) => H - B - (H - T - B) * v / top, at = (y, v) => `${X(y).toFixed(1)} ${Y(v).toFixed(1)}`;
    const past = [[x0, 0], ...c.h.map((v, i) => [c.y + i, v])], ahead = [[c.cut, c.now, c.now, c.now], ...c.fan.map((q, i) => [c.cut + 1 + i, ...q])], step = [100, 200, 500, 1000, 2000, 5000].find((s) => top / s <= 4) || 10000, marks = [];
    for (let k = 0; k <= top; k += step) marks.push(k);
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(name)}: ${C.num(c.now)} ${what} runs so far, likely to end near ${C.num(C.about(end[1]))}">` + marks.map((k) => `<line x1="${L}" x2="${W - R}" y1="${Y(k)}" y2="${Y(k)}" class="pf-grid"/><text x="${L - 6}" y="${Y(k) + 4}" text-anchor="end">${C.num(k)}</text>`).join('') +
      `<text x="${L}" y="${H - 6}">${c.y}</text><text x="${X(c.cut)}" y="${H - 6}" text-anchor="middle">${c.cut}</text>${X(x1) - X(c.cut) > 44 ? `<text x="${X(x1)}" y="${H - 6}" text-anchor="middle">${x1}</text>` : ''}` +
      `<path d="M${ahead.map((q) => at(q[0], q[3])).join('L')}L${ahead.slice().reverse().map((q) => at(q[0], q[1])).join('L')}Z" class="pf-fan"/><path d="M${ahead.map((q) => at(q[0], q[2])).join('L')}" class="pf-line is-ahead"/><path d="M${past.map((q) => at(...q)).join('L')}" class="pf-line"/><circle cx="${X(c.cut)}" cy="${Y(c.now)}" r="4.5" class="pf-dot"/><text x="${X(x1) + 7}" y="${Math.min(H - B, Y(end[1]) + 5)}" class="is-big">${C.num(C.about(end[1]))}</text></svg>`;
  }
  function bars(rated) {                                                   // each rating with its range; white-ball ones have a line at the average man
    return `<ul class="pf-rates">${rated.map((r) => {
      const test = r[0] === 'TEST', [a, b] = test ? [0, 70] : [-35, 60], at = (v) => Math.max(0, Math.min(100, 100 * (v - a) / (b - a)));
      return `<li><span><b>${C.trade(r)}</b> <small>${C.good(r)}</small></span><span class="pf-bar" role="img" aria-label="Range ${C.to(r[3], r[4])}">${test ? '' : `<u style="left:${at(0)}%"></u>`}<i style="left:${at(r[3])}%;width:${Math.max(1, at(r[4]) - at(r[3]))}%"></i><b style="left:${at(r[2])}%"></b></span><small class="pf-range">${C.to(r[3], r[4])}</small></li>`;
    }).join('')}</ul>`;
  }
  const picture = (x, f) => (x.rated && x.rated.length ? bars(x.rated) : '') + (x.line && x.line.length > 1 ? `<div class="pf-pic">${line(x.line, x.half, f.n)}</div>` : '') + (x.fan ? `<div class="pf-pic">${fan(x.fan, f.n, x.title.split(': ')[1])}</div>` : '') +
    (x.matches ? `<ul class="pf-matches">${x.matches.map((m) => `<li><a href="../greatest-matches/?m=${encodeURIComponent(m.id)}">${esc(m.text)}</a>${m.side ? `<em>${m.side}<small>${m.sub}</small></em>` : ''}<small>${esc(m.more)}</small></li>`).join('')}</ul>` : '') +
    (x.men && x.men.length ? `<p class="pf-chips">${x.men.map(([s, n]) => `<a class="pf-chip" href="#${s}">${esc(n)}</a>`).join('')}</p>` : '');

  // ---- one man ----
  function man(f) {
    story(f);
    const told = C.facts(f), rec = C.record(f), av = (v) => (v == null ? '–' : v.toFixed(2)), n = (v) => (v ? C.num(v) : '–');
    $('top').innerHTML = `<h2 class="pf-name" id="pf-name" tabindex="-1">${esc(f.n)}</h2><p class="pf-about">${esc(C.line(f))}</p>${C.lacks(f) ? `<p class="pf-small">${esc(C.lacks(f))}</p>` : ''}` +
      (rec.length ? `<table class="pf-rec"><thead><tr><th scope="col"><span class="tc-vh">Format</span></th><th scope="col">Matches</th><th scope="col">Runs</th><th scope="col">Average</th><th scope="col">Wickets</th><th scope="col">Average</th></tr></thead><tbody>${rec.map((r) => `<tr><th scope="row">${r[0]}</th><td>${C.num(r[1])}</td><td>${n(r[2])}</td><td>${av(r[3])}</td><td>${n(r[4])}</td><td>${r[4] ? av(r[5]) : '–'}</td></tr>`).join('')}</tbody></table>${rec.some((r) => r[0] === 'ODIs') ? '<p class="pf-small">ODI matches are those he batted or bowled in.</p>' : ''}` : '');
    const extra = C.more(f);
    $('facts').innerHTML = told.map((x) => `<section class="tc-card pf-fact" data-key="${x.key}"><h3 class="tc-h2">${esc(x.title)}</h3>${x.key === 'ratings' ? picture(x, f) : ''}${x.lines.map((l) => `<p>${esc(l)}</p>`).join('')}${x.key === 'ratings' ? '' : picture(x, f)}<p class="pf-go"><a href="${esc(x.href)}">${esc(x.link)}</a></p></section>`).join('') +
      (told.length ? '' : '<section class="tc-card pf-fact"><p>We have little on him beyond this page’s links.</p></section>') + (extra.length ? `<section class="tc-card pf-fact"><h3 class="tc-h2">One more</h3>${extra.map((l) => `<p class="pf-go"><a href="${esc(l.href)}">${esc(l.text)}</a></p>`).join('')}</section>` : '');
    $('pair').hidden = true; $('facts').hidden = false; $('drop').hidden = true;
    document.title = `${f.n}: The Player File`;
  }
  // ---- two men ----
  /** One batting to the other, on The Rivalry Engine, if the second has taken wickets. */
  const duel = (f, g) => (C.record(g).some((r) => r[4] >= 20) ? `<p class="pf-go"><a href="../rivalry/#${f.slug}+${g.slug}">How would ${esc(f.n)} go against ${esc(g.n)}’s bowling?</a></p>` : '');
  function pair(f, g) {
    const d = C.compare(f, g), cell = (r, k, side) => `<td${r.who === k ? ' class="is-ahead"' : ''}>${r[side]}${r['r' + side] ? `<small>${r['r' + side]}</small>` : ''}</td>`;
    $('top').innerHTML = `<h2 class="pf-name" id="pf-name" tabindex="-1">${esc(f.n)} and ${esc(g.n)}</h2><p class="pf-about">${esc(C.line(f))}; ${esc(C.line(g))}</p>`;
    $('pair').innerHTML = `${d.notes.map((n) => `<p class="pf-warn">${esc(n)}</p>`).join('')}${d.parts.map((p) => `<h3 class="tc-h2">${p.fmt}</h3><table class="pf-two"><thead><tr><th scope="col"><span class="tc-vh">Figure</span></th><th scope="col">${esc(f.n)}</th><th scope="col">${esc(g.n)}</th></tr></thead><tbody>${p.rows.map((r) => `<tr><th scope="row">${esc(r.what)}${r.who === 0 ? '<small>Too close to call</small>' : r.who === null ? '<small>No range, so no call</small>' : ''}</th>${cell(r, 1, 'a')}${cell(r, 2, 'b')}</tr>`).join('')}</tbody></table>`).join('')}
      <p class="tc-note">The coloured figure is clearly ahead: the gap is bigger than the doubt about both. Ranges hold nine times in ten. In Tests a lower bowling figure is better. Nothing is added up across formats, because a Test and a T20I don’t ask the same things of a man. ODI matches are those he batted or bowled in.</p>
      ${duel(f, g) + duel(g, f)}
      <p class="pf-chips"><a class="pf-chip" href="#${f.slug}">All about ${esc(f.n)}</a><a class="pf-chip" href="#${g.slug}">All about ${esc(g.n)}</a></p>`;
    $('pair').hidden = false; $('facts').hidden = $('story').hidden = true; $('drop').hidden = false;
    document.title = `${f.n} and ${g.n}: The Player File`;
  }

  function lost(slug) {                                                    // an address nobody has: say so, and look for a man it might mean
    return index().then((rows) => { const r = F.search(rows, slug.replace(/-/g, ' '), 2); if (r.length === 1) { root.location.replace('#' + r[0][1]); return; } throw new Error('nobody'); });
  }
  function open() {
    const me = ++asked, [a, b] = F.parse(root.location.hash), start = a || FIRST;
    return Promise.all([file(start), b && b !== start ? file(b) : null, b && b !== start ? null : tale(start)]).then(([f, g, s]) => {
      if (me !== asked) return null;
      if (!f) return lost(start);
      if (b && b !== start && !g) return lost(b);
      now = f; other = g;
      if (s) f.story = s;
      if (g) pair(f, g); else man(f);
      $('live').textContent = g ? `${f.n} beside ${g.n}` : f.n;
      return null;
    }).catch((e) => {
      if (me !== asked) return;
      const none = e.message === 'nobody';
      if (!none) console.error(e);
      $('top').innerHTML = `<h2 class="pf-name">${none ? 'Nobody here by that address' : 'The figures could not be loaded'}</h2><p class="pf-about">${none ? 'Look him up by name instead.' : 'Reload the page to try again.'}</p>`;
      $('facts').innerHTML = ''; $('pair').hidden = $('story').hidden = true;
    });
  }
  const go = (hash) => { if (root.location.hash === '#' + hash) open(); else root.location.hash = hash; };
  F.finder($('q'), $('hits'), index, (r) => { go(r[1]); $('man').scrollIntoView({block: 'start'}); });
  F.finder($('q2'), $('hits2'), index, (r) => { if (now) go(`${now.slug}+${r[1]}`); });
  $('drop').addEventListener('click', () => { if (now) go(now.slug); });
  $('copy').addEventListener('click', () => {
    const b = $('copy'), url = `${root.location.href.split('#')[0]}#${now ? now.slug : FIRST}${other ? '+' + other.slug : ''}`, say = (t) => { b.textContent = t; setTimeout(() => { b.textContent = 'Copy link'; }, 1800); };
    (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject(new Error('no clipboard'))).then(() => say('Copied')).catch(() => { root.prompt('Copy this link', url); });
  });
  root.addEventListener('hashchange', open);
  let wide = !small();
  root.addEventListener('resize', () => { if (wide === small()) { wide = !small(); if (now && !other) man(now); } });
  const typed = new URLSearchParams(root.location.search).get('q');         // from the home page's box, where its script hadn't loaded
  if (typed && !root.location.hash) index().then((rows) => { const r = F.search(rows, typed, 1)[0]; if (r) root.location.replace(`${root.location.pathname}#${r[1]}`); else { $('q').value = typed; open(); } }).catch(open);
  else open();
}(window));
