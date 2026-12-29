/* The Greatest, Your Way: the sliders and the lists. The sums are in greatest-core.js; the counts come from scripts/greatest_mixes.js. */
(function () {
  'use strict';
  const G = window.Greatest, F = window.GREATEST, $ = (id) => document.getElementById(id), one = matchMedia('(prefers-reduced-motion:reduce)');
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const get = (f) => fetch(f).then((r) => { if (!r.ok) throw new Error(f); return r.json(); });
  const pct = (v) => (v <= 0 ? '0' : v < .01 ? 'under 1%' : v > .99 && v < 1 ? 'over 99%' : `${Math.round(100 * v)}%`);
  // turn: the slider runs the other way from the figure behind it
  const SLIDERS = [
    ['long', 'Best years or a long career?', 'Best years', 'Whole career'],
    ['test', 'Tests or white ball?', 'Tests', 'White ball', true],
    ['side', 'Batting or bowling?', 'Batting', 'Bowling'],
    ['home', 'Playing away from home', 'Count every match', 'Only away', true],
    ['weak', 'Strong opponents', 'Count every match', 'Only strong sides', true],
    ['plain', 'Big matches', 'Count every match', 'Only big ones', true],
    ['era', 'Eras with few sides', 'Take them as they were', 'Mark them down'],
  ];
  const VIEWS = [['Even', {}], ['Tests only', {test: 1}], ['White ball only', {test: 0}], ['Best batter', {side: -1}], ['Best bowler', {side: 1}], ['At his best', {long: 0}], ['Won it away', {home: 0}], ['Against the strong', {weak: 0}], ['Big matches', {plain: 0}], ['Doubt the old days', {era: 1, fair: 0}]];
  const QUICK = ['Sachin Tendulkar', 'Garry Sobers', 'Jacques Kallis', 'Shane Warne', 'Muthiah Muralidaran', 'Virat Kohli', 'Jasprit Bumrah', 'Donald Bradman'];

  // ---- the sliders are there before the figures are
  $('gy-set').innerHTML = '<p class="gy-top" id="gy-top" aria-hidden="true"></p>' + SLIDERS.map(([k, ask, a, b]) => `<div><label for="gy-${k}">${ask}</label><input type="range" id="gy-${k}" min="0" max="100" step="1"><span class="gy-ends" aria-hidden="true"><span>${a}</span><span>${b}</span></span><output for="gy-${k}" id="gy-${k}-say"></output></div>`).join('') + '<label class="gy-tick"><input type="checkbox" id="gy-fair"><span>Judge men from before one-day cricket on Tests alone</span></label>';
  $('gy-chips').innerHTML = VIEWS.map(([t], i) => `<button type="button" data-i="${i}">${t}</button>`).join('');
  let S = G.read(location.hash.slice(1)) || {...G.MIDDLE}, long = 10;
  const into = (k, turn) => { const [a, b] = G.RANGE[k], v = Math.round(100 * (S[k] - a) / (b - a)); return turn ? 100 - v : v; };
  const place = () => {
    SLIDERS.forEach(([k, , , , turn]) => { $(`gy-${k}`).value = into(k, turn); $(`gy-${k}-say`).textContent = G.SAY[k](S[k]); $(`gy-${k}`).setAttribute('aria-valuetext', G.SAY[k](S[k])); });
    $('gy-fair').checked = !!S.fair;
    const now = G.write(S);
    document.querySelectorAll('#gy-chips button').forEach((x) => x.setAttribute('aria-pressed', String(G.write({...G.MIDDLE, ...VIEWS[x.dataset.i][1]}) === now)));
  };
  place();

  Promise.all([get(F.men), get(F.page)]).then(([men, P]) => {
    const D = G.unpack(men), M = G.load(D), name = (i) => D.men[i].name, years = (i) => `${M.first[i]}–${M.last[i] >= F.year ? '' : M.last[i]}`;

    function list() {
      const R = G.score(M, S), o = G.order(R.score).filter((i) => R.score[i] > 0).slice(0, long), d = o.map((i) => G.doubt(M, S, R, i));
      if (!o.length) { $('gy-first').textContent = 'Nobody scores on these values.'; $('gy-list').innerHTML = ''; return; }
      const level = o.map((i, k) => !k || !G.apart(R.score[o[0]] - R.score[i], d[0], d[k])), most = Math.max(...o.map((i, k) => R.score[i] + 1.645 * d[k])), w = (v) => Math.max(0, Math.min(100, 100 * v / most)).toFixed(1), n = level.filter(Boolean).length - 1;
      $('gy-first').textContent = n ? `${name(o[0])} comes first, but ${n === 1 ? name(o[level.lastIndexOf(true)]) + ' can’t be told apart from him' : `${n}${n + 1 === o.length ? ' or more' : ''} others can’t be told apart from him`}.` : `${name(o[0])} comes first, clear of everyone.`;
      $('gy-top').innerHTML = o.slice(0, 3).map((i, k) => `<b>${k + 1}</b> ${esc(name(i))}`).join(' &nbsp;');
      $('gy-list').innerHTML = o.map((i, k) => `<li class="${level[k] ? 'is-level' : ''}"><span>${k + 1}</span><b>${esc(name(i))}<small>${esc(D.men[i].teams[0])}, ${years(i)}</small></b><em>${Math.round(R.score[i])}</em><i aria-hidden="true"><b style="width:${w(R.score[i])}%"></b><u style="left:${w(R.score[i] - 1.645 * d[k])}%;width:${(w(R.score[i] + 1.645 * d[k]) - w(R.score[i] - 1.645 * d[k])).toFixed(1)}%"></u></i></li>`).join('');
    }
    let due = 0;
    const moved = () => { place(); $('gy-copied').textContent = ''; if (!due) due = requestAnimationFrame(() => { due = 0; list(); }); };
    const keep = () => { const u = new URL(location.href); u.hash = G.write(S) === G.write(G.MIDDLE) ? '' : G.write(S); history.replaceState(null, '', u); };
    SLIDERS.forEach(([k, , , , turn]) => {
      const x = $(`gy-${k}`), [a, b] = G.RANGE[k];
      x.addEventListener('input', () => { const v = (turn ? 100 - x.value : +x.value) / 100; S = {...S, [k]: a + v * (b - a)}; moved(); });
      x.addEventListener('change', keep);
    });
    $('gy-fair').addEventListener('change', (e) => { S = {...S, fair: +e.target.checked}; moved(); keep(); });
    $('gy-chips').addEventListener('click', (e) => { const x = e.target.closest('button'); if (x) { S = {...G.MIDDLE, ...VIEWS[x.dataset.i][1]}; moved(); keep(); } });
    addEventListener('hashchange', () => { S = G.read(location.hash.slice(1)) || S; moved(); });
    $('gy-longer').addEventListener('click', (e) => { long = long === 10 ? 30 : 10; e.target.textContent = long === 10 ? 'Show 30' : 'Show 10'; list(); });
    $('gy-link').addEventListener('click', () => {
      const u = new URL(location.href);
      u.hash = G.write(S);
      const done = () => { $('gy-copied').textContent = 'Copied.'; }, not = () => { $('gy-copied').textContent = u.href; };
      if (navigator.clipboard) navigator.clipboard.writeText(u.href).then(done, not); else not();
    });

    // ---- every mix
    const rank = D.men.map((_, i) => i).filter((i) => P.men[i] && P.men[i][0][2] > 0).sort((a, b) => P.men[b][0][2] - P.men[a][0][2] || P.men[b][0][1] - P.men[a][0][1]);
    let many = 12;
    const table = () => { $('gy-many').innerHTML = rank.slice(0, many).map((i) => { const [c, l] = P.men[i]; return `<tr><th scope="row">${esc(name(i))}</th>${[...c, l].map((v) => `<td class="is-n">${pct(v)}</td>`).join('')}</tr>`; }).join(''); $('gy-all').hidden = many >= rank.length; };
    table();
    $('gy-all').addEventListener('click', () => { many = many < 50 ? 50 : rank.length; table(); });

    // ---- what you'd have to believe
    const pool = D.men.map((_, i) => i).filter((i) => P.men[i]).sort((a, b) => name(a).localeCompare(name(b)));
    $('gy-man').innerHTML = pool.map((i) => `<option value="${i}">${esc(name(i))}</option>`).join('');
    $('gy-names').innerHTML = QUICK.map((n) => pool.find((i) => name(i) === n)).filter((i) => i !== undefined).map((i) => `<button type="button" data-i="${i}">${esc(name(i))}</button>`).join('');
    function need(i) {
      const [c, , , way, close, best] = P.men[i], T = way && G.read(way);
      $('gy-man').value = i;
      document.querySelectorAll('#gy-names button').forEach((x) => x.setAttribute('aria-pressed', String(+x.dataset.i === i)));
      if (!T) {
        const v = best && G.read(best);
        $('gy-need').innerHTML = `<h3>No mix we found makes ${esc(name(i))} first</h3><p>We tried ${P.draws.toLocaleString('en-GB')} mixes over the whole of every slider. The nearest he came was ${Math.round(100 * close)}% of the leader’s score.${c[2] ? ` He is in the top ten in ${pct(c[2])} of the reasonable mixes.` : ''}</p>${v ? `<button type="button" class="gy-more" data-way="${best}">Show me that mix</button>` : ''}`;
        return;
      }
      const R = G.score(M, T), o = G.order(R.score), d = o.slice(0, 40).map((j) => G.doubt(M, T, R, j)), n = d.filter((x, k) => k && !G.apart(R.score[o[0]] - R.score[o[k]], d[0], x)).length, b = G.beliefs(T);
      $('gy-need').innerHTML = `<h3>${b.length ? `For ${esc(name(i))} to be first` : `${esc(name(i))} is first with every slider in the middle`}</h3>${b.length ? `<ul>${b.map((x) => `<li>${x}.</li>`).join('')}</ul><p>Everything else stays even. This is the mix closest to the middle that we found.</p>` : ''}<p>${n ? `Even then, ${n === 1 ? 'one other man' : `${n} others`} can’t be told apart from him.` : 'Then he is clear of everyone.'} He is first in ${pct(c[0]) === '0' ? 'none' : pct(c[0])} of the reasonable mixes.</p>${b.length ? `<button type="button" class="gy-more" data-way="${way}">Set the sliders like this</button>` : ''}`;
    }
    $('gy-names').addEventListener('click', (e) => { const x = e.target.closest('button'); if (x) need(+x.dataset.i); });
    $('gy-man').addEventListener('change', (e) => need(+e.target.value));
    $('gy-need').addEventListener('click', (e) => { const x = e.target.closest('[data-way]'); if (x) { S = G.read(x.dataset.way); moved(); keep(); $('gy-yours').scrollIntoView({behavior: one.matches ? 'auto' : 'smooth'}); } });
    need(+document.querySelector('#gy-names button').dataset.i);
    list();
  }).catch(() => { $('gy-first').textContent = 'This page couldn’t load its figures. Please try again.'; });
}());
