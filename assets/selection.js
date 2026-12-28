// The Selection Room page. assets/selection-core.js does the sums; window.SELECTION says where the file is.
(function () {
  'use strict';
  const S = SelectionCore, $ = (id) => document.getElementById(id), SVG = 'http://www.w3.org/2000/svg';
  function make(tag, props, ...kids) {
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) { if (v == null || v === false) continue; if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k in e) e[k] = v; else e.setAttribute(k, v); }
    e.append(...kids.flat().filter((x) => x != null && x !== false));
    return e;
  }
  const draw = (name, a) => { const e = document.createElementNS(SVG, name); for (const k in a) e.setAttribute(k, a[k]); return e; };
  const TITLE = {IPL: 'IPL', SMA: 'Syed Mushtaq Ali Trophy'}, NEUTRAL = '';
  const GROUND = {'MA Chidambaram Stadium': 'Chepauk', 'M Chinnaswamy Stadium': 'Chinnaswamy', 'Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium': 'Ekana, Lucknow', 'Rajiv Gandhi International Stadium': 'Uppal, Hyderabad',
    'Maharaja Yadavindra Singh International Cricket Stadium': 'Mullanpur', 'Himachal Pradesh Cricket Association Stadium': 'Dharamsala', 'Sawai Mansingh Stadium': 'Jaipur', 'Barsapara Cricket Stadium': 'Guwahati', 'Narendra Modi Stadium': 'Ahmedabad', 'Arun Jaitley Stadium': 'Delhi', 'Wankhede Stadium': 'Wankhede'};
  const size = (x) => Math.abs(x).toFixed(1), points = (x) => `${size(x)} ${size(x) === '1.0' ? 'point' : 'points'}`;
  let D, key = 'IPL', C, us, them, squad, xi, foes;

  const role = (q) => [q.balls >= 12 ? (q.place < 6.5 ? 'All-rounder' : 'Bowler') : q.keeper ? 'Keeper' : q.balls >= S.OPTION ? 'Batter who bowls' : 'Batter', q.overseas && 'overseas', q.seen < 300 && 'little on file'].filter(Boolean).join(', ');

  function bar(gap, doubt) {                                        // points, on one scale for every row: 2.5 points either side in the IPL, 6 in the trophy
    const x = (v) => 75 + 72 * Math.max(-1, Math.min(1, v / (key === 'IPL' ? 2.5 : 6))), g = draw('svg', {viewBox: '0 0 150 22', 'aria-hidden': 'true'}), out = Math.abs(gap) < doubt * 0.8416;
    g.append(draw('line', {x1: 75, x2: 75, y1: 1, y2: 21, stroke: 'var(--color-fg-muted)', 'stroke-width': 1}),
      draw('line', {x1: x(gap - doubt * 0.8416), x2: x(gap + doubt * 0.8416), y1: 11, y2: 11, stroke: out ? '#B9B1A0' : 'var(--accent)', 'stroke-width': 5, 'stroke-linecap': 'round', opacity: out ? 1 : 0.45}),
      draw('circle', {cx: x(gap), cy: 11, r: 5, fill: out ? '#8C8574' : 'var(--accent)'}));
    return g;
  }

  function show(said) {
    const ground = key === 'IPL' ? $('sr-ground').value : NEUTRAL, full = xi.length === C.names, n = S.lacks(xi, C, squad), ok = S.legal(xi, C, squad);
    const side = full ? xi : S.best(squad, C, D.faced, xi), odds = (l) => S.chance(C, S.lead(C, C.clubs[us], l, C.clubs[them], foes, ground, D.faced)), p = odds(side), can = S.legal(side, C, squad);
    const scale = 100 * C.scale * p * (1 - p), rows = ok ? S.against(xi, squad, C, D.faced) : [];
    $('sr-chance').textContent = can ? `${Math.round(100 * p)}%` : '–';
    const want = [n.men > 0 && `${n.men} more ${n.men === 1 ? 'man' : 'men'}`, n.bowlers && `${n.bowlers} more who ${n.bowlers === 1 ? 'bowls' : 'bowl'}`, n.keeper && 'a keeper'].filter(Boolean);
    const need = [want.length && `You need ${want.join(', ')}.`, n.abroad && `That’s ${n.abroad} overseas ${n.abroad === 1 ? 'man' : 'men'} too many.`].filter(Boolean).join(' ');
    const top = odds(C.clubs[us].best.map((i) => squad[i])), short = 100 * (top - p);
    $('sr-says').textContent = !can || (full && !ok) ? need
      : `${us}: chance to beat ${them}. ${short < 0.05 ? 'No side we can find does better.' : `Our best side gives ${points(short)} more.`}`;
    if (!full && can) $('sr-says').textContent = `${us}: chance to beat ${them} if the best men left fill the gaps. ${need}`;
    $('sr-named').textContent = `${xi.length} of ${C.names} named${can ? `: ${Math.round(100 * p)}%` : ''}`;
    const by = new Map(rows.map((r) => [r.q, r]));
    $('sr-in').replaceChildren(...xi.slice().sort((a, b) => a.place - b.place).map((q) => {
      const r = by.get(q), g = r && r.next && r.gap * scale, z = r && r.next && (r.toss ? `Toss-up with ${r.next.name}` : g > 0 ? `${points(g)} more than ${r.next.name}` : `${points(g)} less than ${r.next.name}`);
      const doubt = r && r.next && Math.hypot(...[xi, xi.map((m) => (m === q ? r.next : m))].map((l) => S.parts(l, D.faced)[l.indexOf(l === xi ? q : r.next)].doubt)) * scale;
      return make('li', null, make('div', null, make('b', null, q.name), make('small', null, role(q)), z && make('small', null, z)), r && r.next ? bar(g, doubt) : make('span'),
        make('button', {type: 'button', 'aria-label': `Drop ${q.name}`, onclick: () => { xi = xi.filter((m) => m !== q); show(`${q.name} dropped.`); focus('sr-out', q); }}, 'Drop'));
    }));
    if (!xi.length) $('sr-in').replaceChildren(make('li', null, make('small', null, 'Nobody yet. Add men from the list below.')));
    $('sr-out').replaceChildren(...squad.filter((q) => !xi.includes(q)).map((q) => {
      let z = null;
      if (ok) {
        let high = -Infinity, off = null;
        for (const m of xi) { const y = xi.map((t) => (t === m ? q : t)); if (S.legal(y, C, squad)) { const v = odds(y); if (v > high) { high = v; off = m; } } }
        const d = 100 * (high - p);
        z = off ? `For ${off.name}: ${size(d) === '0.0' ? 'no change' : `${size(d)} ${d > 0 ? 'up' : 'down'}`}` : 'Can’t come in for one man under the rules';
      }
      return make('li.is-out', null, make('div', null, make('b', null, q.name), make('small', null, role(q)), z && make('small', null, z)), make('span'),
        make('button', {type: 'button', 'aria-label': `Add ${q.name}`, disabled: full, title: full ? 'Drop someone first' : null, onclick: () => { xi = [...xi, q]; show(`${q.name} added.`); focus('sr-in', q); }}, 'Add'));
    }));
    $('sr-h-out').textContent = full ? 'Left out. Drop someone to bring a man in' : 'Left out';
    if (said) $('sr-live').textContent = `${said} ${$('sr-chance').textContent}. ${$('sr-says').textContent}`;
  }
  const focus = (list, q) => { const b = [...$(list).querySelectorAll('button')].find((x) => x.getAttribute('aria-label').endsWith(q.name)); if (b) b.focus({preventScroll: true}); };

  function side(start) {
    squad = S.men(C.clubs[us], D.keys);
    foes = (() => { const l = S.men(C.clubs[them], D.keys); return C.clubs[them].best.map((i) => l[i]); })();
    if (start) xi = C.clubs[us].best.map((i) => squad[i]);
    const homes = [...new Set([us, them].map((t) => Object.keys(C.clubs[t].at)[0]).filter(Boolean))], was = $('sr-ground').value;
    $('sr-ground').replaceChildren(...homes.map((g) => make('option', {value: g}, GROUND[g] || g)), make('option', {value: NEUTRAL}, 'Neutral ground'));
    if (!start && homes.includes(was)) $('sr-ground').value = was;
    const a = C.clubs[us].absent.filter(Boolean);
    $('sr-absent').textContent = a.length ? `Not listed: ${a.join(' and ')}, with no big match on file.` : '';
    show();
  }
  function league(k) {
    key = k; C = D.comps[k];
    $('sr-comp').replaceChildren(...Object.keys(D.comps).map((c) => make('button', {type: 'button', 'aria-pressed': String(c === k), onclick: () => { league(c); $('sr-comp').querySelector('[aria-pressed="true"]').focus(); }}, TITLE[c])));
    const names = Object.keys(C.clubs);
    us = names.includes('Mumbai Indians') ? 'Mumbai Indians' : 'Mumbai'; them = names.includes('Chennai Super Kings') ? 'Chennai Super Kings' : 'Karnataka';
    for (const [id, v] of [['sr-us', us], ['sr-them', them]]) { $(id).replaceChildren(...names.map((t) => make('option', {value: t}, t))); $(id).value = v; }
    $('sr-where').hidden = k !== 'IPL';
    $('sr-warn').textContent = window.SELECTION.warn[k];
    side(true);
  }
  fetch(window.SELECTION.file).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((d) => {
    D = d;
    $('sr-us').addEventListener('change', (e) => { const t = us; us = e.target.value; if (us === them) { them = t; $('sr-them').value = t; } side(true); });
    $('sr-them').addEventListener('change', (e) => { const t = them; them = e.target.value; if (us === them) { us = t; $('sr-us').value = t; side(true); } else side(false); });
    $('sr-ground').addEventListener('change', () => show('Ground changed.'));
    $('sr-best').addEventListener('click', () => { xi = C.clubs[us].best.map((i) => squad[i]); show('Our best side.'); });
    $('sr-clear').addEventListener('click', () => { xi = []; show('Everyone dropped.'); });
    league('IPL');
  }).catch(() => { $('sr-says').textContent = 'The squads didn’t load. Please try again.'; });
})();
