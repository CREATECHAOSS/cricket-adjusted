// The Selectors page. assets/selectors-core.js reads the files and has the wording; window.SELECTORS_DATA the files' addresses.
(function () {
  'use strict';
  const C = SelectorsCore, $ = (id) => document.getElementById(id), FORMATS = Object.keys(C.FORMATS);
  const NS = 'http://www.w3.org/2000/svg';
  function fill(e, props, kids) {
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') e.style.cssText = v; else if (k in e && !(e instanceof SVGElement)) e[k] = v; else e.setAttribute(k, v);
    }
    e.append(...kids.flat(2).filter((x) => x != null && x !== false));
    return e;
  }
  const make = (tag, props, ...kids) => { const [name, ...cls] = tag.split('.'), e = document.createElement(name); if (cls.length) e.className = cls.join(' '); return fill(e, props, kids); };
  const draw = (tag, props, ...kids) => fill(document.createElementNS(NS, tag), props, kids);
  const get = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
  let page, players, byId, format = 'ODI', man = {}, team = {}, game = {}, cup = {}, files = {};
  const load = (name) => files[name] || (files[name] = get(SELECTORS_DATA.files[name]));
  const fileOf = (f, t) => `${f}-${C.slug(t)}`, link = (end) => history.replaceState(null, '', `#${end}`);

  // ---- Who was right? What the numbers claimed beside what happened ----
  function right() {
    const d = page.check.drops, x = (v, s) => 26 + (v / s) / .24 * 60;                       // each format in units of its own match-to-match spread
    $('sl-right').replaceChildren(...FORMATS.map((f) => {
      const r = d[f], s = r.spread, [lo, hi] = r.gain_range, at = (v) => `${Math.max(0, Math.min(100, x(v, s)))}%`;
      return make('div.sl-duel', {}, make('h3', {}, C.FORMATS[f][0]),
        make('div.sl-track', {role: 'img', 'aria-label': `${C.FORMATS[f][0]}: the numbers claimed ${r.claimed} runs a match, the measured gain was ${r.gain}, range ${lo} to ${hi}`}, make('s', {style: `left:${at(0)}`}), make('i', {style: `left:${at(lo)};width:calc(${at(hi)} - ${at(lo)})`}),
          make('u', {style: `left:${at(r.gain)}`}), make('em', {style: `left:${at(r.claimed)}`})),
        make('p', {}, 'Claimed ', make('b', {}, r.claimed.toFixed(1)), ', got ', make('b', {}, C.sign(r.gain)), make('small', {}, `95% range ${C.sign(lo)} to ${C.sign(hi)} runs a match, from ${C.plural(r.preferred_returned, 'man', 'men')} who came back`)));
    }));
  }

  // ---- The format bar ----
  function bar() {
    $('sl-bar').replaceChildren(make('div.tc-seg', {role: 'group', 'aria-label': 'Format'}, FORMATS.map((f) => make('button', {type: 'button', 'aria-pressed': String(f === format), onclick: () => { format = f; everything(); }}, C.FORMATS[f][0]))), make('p', {}, 'for everything below'));
  }

  // ---- Whose picks follow the numbers ----
  function follow() {
    const rows = page.follow[format], x = (v) => `${(v - 30) / 65 * 100}%`, best = rows[0], last = rows[rows.length - 1];
    $('sl-follow-words').textContent = `Take a man picked and a man in the same role who was playing elsewhere and left out. How often did the one picked have the better projection? In ${C.FORMATS[format][0]} since 2015 it’s ${Math.round(best[1])}% for ${best[0]} and ${Math.round(last[1])}% for ${last[0]}. Picking blind would give 50%.`;
    $('sl-follow').replaceChildren(...rows.map((r) => make('div', {}, make('span', {}, r[0]), make('div.sl-track', {}, make('s', {style: `left:${x(50)}`}), make('i', {style: `left:${x(r[2])};width:calc(${x(r[3])} - ${x(r[2])})`}), make('u', {style: `left:${x(r[1])}`})), make('b', {}, `${Math.round(r[1])}%`))));
  }

  // ---- One player ----
  async function player(id, country) {
    const f = format, p = byId.get(id);
    if (!p) return;
    const here = p[2].filter((w) => w[0].startsWith(f + '-')).sort((a, b) => b[1] - a[1]), at = here.find((w) => w[0] === country) || here[0], box = $('sl-man');
    man[f] = id; box.dataset.man = id;
    if (!at) { box.replaceChildren(make('h3.tc-h3', {}, p[0]), make('p.tc-note', {}, `Never in the running in ${C.FORMATS[f][0]} on file. Try another format.`)); return; }
    const file = await load(at[0]);
    if (f !== format || man[f] !== id) return;
    const rows = C.career(file, id), s = C.summary(rows), chart = make('div.sl-chart', {});
    box.replaceChildren(make('div.sl-head', {}, make('h3.tc-h3', {}, p[0]), make('p.tc-note', {}, `${file.team}, ${C.FORMATS[f][0]}, ${rows[0].date.slice(0, 4)}–${rows[rows.length - 1].date.slice(0, 4)}. Mostly a ${C.ROLES[mode(rows.map((r) => r.role))]}.`)),
      make('p.tc-p', {}, C.words(s, p[0], f)), chart,
      make('p.sl-key', {}, make('span', {}, make('i.is-in', {}), 'Picked'), make('span', {}, make('i.is-out', {}), 'Playing elsewhere, not picked'), make('span', {}, make('i.is-gone', {}), 'Not seen playing')),
      make('p.tc-note', {}, 'What he was projected to add, in runs a match against the usual man picked in his role. Press a dot for the match.'));
    paint(chart, rows, file);
    chart.redraw = () => paint(chart, rows, file);
    $('sl-live').textContent = `${p[0]}, ${file.team}, ${C.FORMATS[f][0]}`;
  }
  const mode = (a) => { const n = {}; let best = a[0]; for (const v of a) { n[v] = (n[v] || 0) + 1; if (n[v] > n[best]) best = v; } return best; };
  function paint(box, rows, file) {
    const W = box.clientWidth, H = 230, L = 34, R = 8, T = 10, B = 24, t = (d) => Date.parse(d), t0 = t(rows[0].date), t1 = Math.max(t(rows[rows.length - 1].date), t0 + 864e5 * 60);
    const lo = Math.min(-2, ...rows.map((r) => r.worth)), hi = Math.max(2, ...rows.map((r) => r.worth)), x = (d) => L + 5 + (t(d) - t0) / (t1 - t0) * (W - L - R - 10), y = (v) => T + (hi - v) / (hi - lo) * (H - T - B);
    const step = [1, 2, 5, 10, 20, 50].find((k) => (hi - lo) / k <= 5) || 100, ticks = [], years = [], y0 = Number(rows[0].date.slice(0, 4)), y1 = Number(rows[rows.length - 1].date.slice(0, 4)), gap = Math.max(1, Math.ceil((y1 - y0) / (W / 70)));
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) ticks.push(v);
    for (let v = y0 + 1; v <= y1; v += gap) years.push(v);
    const svg = draw('svg', {viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': `Projection for each of ${rows.length} matches`});
    svg.append(...ticks.map((v) => draw('g', {}, draw('line', {x1: L, x2: W - R, y1: y(v), y2: y(v), class: v === 0 ? 'is-zero' : ''}), draw('text', {x: L - 6, y: y(v) + 4, 'text-anchor': 'end'}, C.sign(v, 0)))), ...years.map((v) => draw('text', {x: x(`${v}-01-01`), y: H - 6, 'text-anchor': 'middle'}, String(v))));
    const tip = make('div.tc-tip', {hidden: true});
    const order = rows.slice().sort((a, b) => (a.state === 0) - (b.state === 0) || 0), says = (r) => `${r.state === 0 ? `Picked: projected ${C.sign(r.worth)}, made ${C.sign(r.did)}` : `${r.state === 2 ? 'Not seen playing' : 'Left out'}: projected ${C.sign(r.worth)}`}`;
    for (const r of order) svg.append(draw('circle', {cx: x(r.date).toFixed(1), cy: y(r.worth).toFixed(1), r: r.state === 2 ? 2 : 3.6, class: r.state === 0 ? 'is-in' : r.state === 2 ? 'is-gone' : 'is-out'}));
    const near = (e) => { const b = svg.getBoundingClientRect(), px = (e.clientX - b.left) * W / b.width, py = (e.clientY - b.top) * H / b.height; let best = null, d = 700; for (const r of rows) { const q = (x(r.date) - px) ** 2 + (y(r.worth) - py) ** 2; if (q < d) { d = q; best = r; } } return best; };
    svg.addEventListener('pointermove', (e) => {
      const r = near(e);
      tip.hidden = !r;
      if (!r) return;
      tip.replaceChildren(make('strong', {}, `v ${r.opp}, ${C.day(r.date)}`), make('span', {}, says(r)));
      tip.style.left = `${Math.max(0, Math.min(W - tip.offsetWidth, x(r.date) - tip.offsetWidth / 2))}px`; tip.style.top = `${y(r.worth) - tip.offsetHeight - 10}px`;
    });
    svg.addEventListener('pointerleave', () => { tip.hidden = true; });
    svg.addEventListener('click', (e) => { const r = near(e); if (r) { team[format] = file.team; game[format] = r.i; cup[format] = null; matchCard(true).then(() => $('sl-h-match').scrollIntoView({block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'})); } });
    box.replaceChildren(svg, tip);
  }
  function hits() {
    const box = $('sl-hits'), typed = $('sl-find').value;
    if (!typed.trim() || !players) { box.hidden = true; return; }
    const here = players.filter((p) => p[2].some((w) => w[0].startsWith(format + '-'))), found = C.find(here, typed);
    box.replaceChildren(...(found.length ? found.map((p) => { const w = p[2].filter((q) => q[0].startsWith(format + '-')).sort((a, b) => b[1] - a[1])[0]; return make('button', {type: 'button', onclick: () => pick(p[1])}, p[0], make('small', {}, `${w[0].slice(format.length + 1).replace(/-/g, ' ')}${w[1] ? `, ${w[2]}–${w[3]}` : ', never picked'}`)); }) : [make('p', {}, `Nobody by that name in the running in ${C.FORMATS[format][0]}.`)]));
    box.hidden = false;
  }
  function pick(id) { $('sl-hits').hidden = true; $('sl-find').value = ''; link(`${format}/${id}`); player(id); }

  // ---- One match ----
  async function matchCard(chosen) {
    const f = format, t = team[f], file = await load(fileOf(f, t));
    if (f !== format || t !== team[f]) return;
    const n = file.matches.length;
    if (typeof game[f] === 'string') { const j = C.findMatch(file, game[f]); game[f] = j < 0 ? null : j; if (j >= 0) cup[f] = C.match(file, j).cup; }      // a link, or the match the page opens on
    if (!file.cups.includes(cup[f])) cup[f] = null;
    if (game[f] == null || game[f] >= n) game[f] = cup[f] ? C.choices(file, {cup: cup[f]}).pop()[0] : n - 1;
    const i = game[f], m = C.match(file, i), year = m.date.slice(0, 4), name = (r) => file.men[r.man][0], go = (j) => { if (f === format) game[f] = j; matchCard(true); };
    if (chosen) link(C.matchLink(f, file, i));
    const years = [...new Set(file.matches.map((x) => x[0].slice(0, 4)))].reverse(), teams = Object.keys(SELECTORS_DATA.files).filter((k) => k.startsWith(f + '-')).map((k) => k.slice(f.length + 1).replace(/-/g, ' '));
    const choose = (label, list, value, on) => make('label', {}, label, make('select', {onchange: (e) => on(e.target.value)}, list.map(([v, text]) => make('option', {value: v, selected: String(v) === String(value)}, text))));
    $('sl-choose').replaceChildren(choose('Country', teams.map((x) => [x, x]), t, (v) => { team[format] = v; game[format] = null; matchCard(true); }),
      choose('Tournament', [['', 'All matches'], ...file.cups.slice().reverse().map((x) => [x, x])], cup[f] || '', (v) => { cup[f] = v || null; go(v ? null : i); }),
      choose('Year', years.map((x) => [x, x]), year, (v) => { cup[f] = null; go(file.matches.findIndex((x) => x[0].startsWith(v))); }),
      choose('Match', C.choices(file, cup[f] ? {cup: cup[f]} : {year}), i, (v) => go(Number(v))));
    $('sl-missing').textContent = C.MISSING[f];
    const person = (r) => make('button.sl-name', {type: 'button', onclick: () => { pick(file.men[r.man][1]); $('sl-h-man').scrollIntoView({block: 'start'}); }}, name(r));
    const row = (r) => make(r.state ? 'li.is-out' : 'li', {}, person(r), make('b', {}, C.sign(r.worth)), make('span', {}, r.state ? (r.state === C.NEVER ? 'never capped' : 'left out') : C.sign(r.did)));
    const sides = C.sides(m), better = sides.reduce((a, s) => a + s.better.length, 0);
    $('sl-match').replaceChildren(make('div.sl-head', {}, make('h3.tc-h3', {}, `${t} v ${m.opp}, ${C.day(m.date)}`), m.cup && make('p.sl-cup', {}, C.titled(m)), make('p.tc-note', {}, better ? `The numbers had ${C.plural(better, 'man', 'men')} who ${better === 1 ? 'was' : 'were'} playing elsewhere above somebody picked in the same role.` : 'Nobody known to be playing elsewhere was projected above the men picked.')),
      make('div.sl-sides', {}, sides.map((s) => make('section', {}, make('h4', {}, C.PLURAL[s.role]), make('ul', {}, make('li.sl-cols', {'aria-hidden': 'true'}, make('span', {}, ''), make('b', {}, 'Projected'), make('span', {}, 'Made')), [...s.picked, ...s.better].sort((a, b) => b.worth - a.worth).map(row)),
        s.unseen.length ? make('p.tc-note', {}, `Not seen playing: ${s.unseen.slice(0, 4).map(name).join(', ')}${s.unseen.length > 4 ? ` and ${s.unseen.length - 4} more` : ''}.`) : null))),
      make('button.sl-copy', {type: 'button', onclick: (e) => { const b = e.target; link(C.matchLink(f, file, i)); (navigator.clipboard ? navigator.clipboard.writeText(location.href) : Promise.reject()).then(() => { b.textContent = 'Link copied'; }, () => { b.textContent = 'The link is in the address bar'; }); }}, 'Copy a link to this match'));
  }

  // ---- The longest disagreements ----
  function cases() {
    const {left, kept} = page.cases[format], one = C.FORMATS[format], cell = (label, ...x) => make('td', {'data-label': label}, x), who = (r) => make('button.sl-name', {type: 'button', onclick: () => { pick(r.id); $('sl-h-man').scrollIntoView({block: 'start'}); }}, r.name);
    const table = (heads, rows) => make('table.sl-table', {}, make('thead', {}, make('tr', {}, heads.map((h) => make('th', {scope: 'col'}, h)))), make('tbody', {}, rows));
    $('sl-left').replaceChildren(table(['Left out', 'Missed', 'Projected', 'Made on return'], left.slice(0, 10).map((r) => make('tr', {}, make('th', {scope: 'row'}, who(r), make('small', {}, `${r.team}, from ${C.day(r.since).slice(-8)}`)),
      cell('Missed', String(r.missed), make('small', {}, `playing elsewhere for ${r.games}`)), cell('Projected', C.sign(r.expected), make('small', {}, `${r.margin.toFixed(1)} better than ${r.kept}`)), cell('Made', C.sign(r.back), make('small', {}, r.n === 1 ? 'in 1 match' : `in ${r.n} matches`))))));
    $('sl-kept').replaceChildren(table(['Kept in', 'Matches', 'Projected', 'Made'], kept.slice(0, 10).map((r) => make('tr', {}, make('th', {scope: 'row'}, who(r), make('small', {}, `${r.team}, ${r.since.slice(0, 4)}${r.until.slice(0, 4) === r.since.slice(0, 4) ? '' : `–${r.until.slice(0, 4)}`}`)),
      cell('Matches', String(r.games), make('small', {}, 'in a row')), cell('Projected', C.sign(r.expected), make('small', {}, `${r.margin.toFixed(1)} below ${r.instead}`)), cell('Made', C.sign(r.did))))));
    const up = left.slice(0, 10).filter((r) => r.back >= r.expected).length, good = kept.slice(0, 10).filter((r) => r.did >= r.expected).length;
    $('sl-cases-words').textContent = `The ten biggest of each in ${one[0]} since 1990. Of the men left out, ${up} of 10 made at least what they were projected to when they came back. Of the men kept in, ${good} of 10 did.`;
  }

  function everything() {
    bar(); follow(); cases(); $('sl-hits').hidden = true;
    return Promise.all([player(man[format]), matchCard()]).catch(fail);
  }
  function fail() { $('sl-live').textContent = 'The numbers didn’t load. Try again in a moment.'; for (const id of ['sl-man', 'sl-match']) $(id).replaceChildren(make('p.tc-note', {}, 'The numbers didn’t load. Try again in a moment.')); }
  async function start() {
    [page, players] = await Promise.all([get(SELECTORS_DATA.page), get(SELECTORS_DATA.players)]);
    byId = new Map(players.map((p) => [p[1], p]));
    for (const f of FORMATS) { man[f] = page.start[f]; [team[f], game[f]] = page.open[f]; }
    const there = follow_link();
    addEventListener('hashchange', () => { const to = follow_link(); if (to) everything().then(() => $(to).scrollIntoView({block: 'start'})); });
    right();
    $('sl-find').addEventListener('input', hits);
    $('sl-find').addEventListener('keydown', (e) => { if (e.key === 'Enter') { const b = $('sl-hits').querySelector('button'); if (b && !$('sl-hits').hidden) b.click(); } if (e.key === 'Escape') $('sl-hits').hidden = true; });
    document.addEventListener('click', (e) => { if (!e.target.closest('.sl-ask')) $('sl-hits').hidden = true; });
    let wide = innerWidth;
    addEventListener('resize', () => { if (innerWidth !== wide) { wide = innerWidth; const c = document.querySelector('.sl-chart'); if (c && c.redraw) c.redraw(); } });
    await everything();
    if (there) $(there).scrollIntoView({block: 'start'});
  }
  // #ODI/k:60806 is a man, #ODI/England/2019-07-14 a match. Returns the heading to go to
  function follow_link() {
    const [f, who, date] = decodeURIComponent(location.hash.slice(1)).split('/');
    if (!C.FORMATS[f]) return null;
    if (date && SELECTORS_DATA.files[`${f}-${who}`]) { format = f; team[f] = who.replace(/-/g, ' '); game[f] = date; cup[f] = null; return 'sl-h-match'; }
    if (byId.has(who)) { format = f; man[f] = who; return 'sl-h-man'; }
    return null;
  }
  start().catch(fail);
})();
