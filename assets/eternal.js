// The Eternal Cup's page: a draw, a side to follow or a bracket to fill in, and one round at a time. The cup itself is played in eternal-core.js.
(function () {
  'use strict';
  const C = window.EternalCore, $ = (id) => document.getElementById('ec-' + id), game = $('game'), live = $('live');
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const pc = (v) => (v >= .095 ? `${Math.round(100 * v)}%` : `${(100 * v).toFixed(1)}%`), in100 = (p) => Math.min(99, Math.max(1, Math.round(100 * p)));
  const LAST = ['the last 16', 'the quarter-finals', 'the semi-finals', 'the final'];
  const RISE = {0: ['No: each side against its own time', ''], 1: ['A little better', 'Here, if two sides ten years apart stood equally far above their own times, the later one wins 52 or 53 times in 100.'], 2: ['A lot better', 'Here, if two sides ten years apart stood equally far above their own times, the later one wins 55 times in 100. This is a what-if: nobody has measured it.']};
  let D, K, S, rise = '0';

  fetch(window.ETERNAL_DATA).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((d) => {
    D = d; K = C.Cup(D);
    const q = new URLSearchParams(location.search), side = D.sides.findIndex((s) => s.id === q.get('side'));
    start(C.clean(q.get('cup')) || fresh(), side); chances();
  }).catch((e) => { console.error(e); game.innerHTML = '<p class="tc-note">The cup could not be loaded. Reload the page to try again.</p>'; });

  const fresh = () => C.newCode(Math.random), name = (i) => `${D.sides[i].team} ${D.sides[i].year}`, label = (i) => esc(name(i));
  // done: rounds played so far. mode: follow or predict. picks: the sides named to win, round by round.
  function start(code, me = -1, mode = 'follow') {
    S = {code, cup: K.fromCode(code), done: 0, mode, me: me < 0 ? byTitle()[0] : me, picks: [[], [], [], [], []]};
    draw();
  }
  const byTitle = () => D.sides.map((_, i) => i).sort((a, b) => D.chances[0].win[b] - D.chances[0].win[a] || a - b);
  // Who meets whom in round n by the reader's own bracket; null where a winner hasn't been named.
  function field(n) { return n === 0 ? S.cup.order : Array.from({length: 32 >> n}, (_, i) => { const p = field(n - 1); return S.picks[n - 1].find((s) => s === p[2 * i] || s === p[2 * i + 1]) ?? null; }); }
  const full = () => S.picks.every((l, n) => l.length === 16 >> n);
  function choose(n, s) {
    const f = field(n), i = f.indexOf(s), other = f[i ^ 1];
    if (S.picks[n].includes(s)) return;
    S.picks[n] = S.picks[n].filter((x) => x !== other).concat(s);
    if (other !== null) for (let k = n + 1; k < 5; k++) S.picks[k] = S.picks[k].filter((x) => x !== other);      // the side dropped can't win later
  }
  function fill() { for (let n = 0; n < 5; n++) { const f = field(n); for (let i = 0; i < f.length; i += 2) if (!S.picks[n].some((s) => s === f[i] || s === f[i + 1])) S.picks[n].push(K.chance(f[i], f[i + 1]) >= .5 ? f[i] : f[i + 1]); } }

  // ---------- drawing ----------
  const btn = (act, text, main, more = '') => `<button type="button" class="tc-btn ${main ? 'tc-btn-primary' : ''}" data-act="${act}" ${more}>${text}</button>`;
  function played(t, n) {
    const p = t.won === t.a ? t.p : 1 - t.p, mine = S.mode === 'follow' && (t.a === S.me || t.b === S.me), right = S.mode === 'predict' && S.picks[n].includes(t.won);
    const row = (s, q) => `<div class="ec-side ${s === t.won ? 'is-won' : 'is-lost'}"><span>${label(s)}</span><span>${s === t.won ? 'won' : 'out'}</span></div>`;
    return `<li class="ec-tie${mine ? ' is-mine' : ''}">${row(t.a)}${row(t.b)}<p>${t.upset ? '<b>Upset.</b> ' : ''}${label(t.won)} had ${in100(p)} chances in 100.${S.mode === 'predict' ? (right ? ` You had them: ${C.POINTS[n]} point${C.POINTS[n] > 1 ? 's' : ''}.` : ' You didn’t have them.') : ''}</p></li>`;
  }
  const coming = (a, b) => `<li class="ec-tie${S.mode === 'follow' && (a === S.me || b === S.me) ? ' is-mine' : ''}"><div class="ec-side"><span>${label(a)}</span><span>${in100(K.chance(a, b))} in 100</span></div><div class="ec-side"><span>${label(b)}</span><span>${100 - in100(K.chance(a, b))} in 100</span></div></li>`;
  function toPick(n) {
    const f = field(n), out = [];
    for (let i = 0; i < f.length; i += 2) {
      const [a, b] = [f[i], f[i + 1]], both = a !== null && b !== null;
      const one = (s, o) => (s === null ? '<div class="ec-side is-lost"><span>Winner of an earlier match</span><span></span></div>' : `<button type="button" class="ec-side" data-pick="${n}:${s}" aria-pressed="${S.picks[n].includes(s)}"${both ? '' : ' disabled'}><span>${label(s)}</span><span>${both ? `${s === a ? in100(K.chance(a, b)) : 100 - in100(K.chance(a, b))} in 100` : ''}</span></button>`);
      out.push(`<li class="ec-tie">${one(a, b)}${one(b, a)}</li>`);
    }
    return out.join('');
  }
  const section = (title, body) => `<section class="ec-round"><h3 class="tc-h3">${title}</h3><ol class="ec-ties">${body}</ol></section>`;
  const mineFirst = (l) => (S.mode === 'follow' ? [...l].sort((x, y) => +(y.a === S.me || y.b === S.me) - +(x.a === S.me || x.b === S.me)) : l);
  const outIn = () => S.cup.rounds.slice(0, S.done).findIndex((r) => r.some((t) => (t.a === S.me || t.b === S.me) && t.won !== S.me));

  function headline() {
    const n = S.done, me = name(S.me), out = outIn(), w = name(S.cup.winner), pts = K.score(S.cup, S.picks).slice(0, n).reduce((a, b) => a + b, 0), most = C.POINTS.slice(0, n).reduce((s, p, i) => s + p * (16 >> i), 0);
    if (S.mode === 'predict') {
      if (!n) return full() ? ['Your bracket is full', 'Play the first round and see how you did.'] : ['Who wins each match?', 'Press the side you think will win, round by round. You can change your mind until you play.'];
      if (n < 5) return [`${pts} points out of ${most}`, `${S.cup.rounds[n - 1].filter((t) => S.picks[n - 1].includes(t.won)).length} of ${16 >> (n - 1)} right in the last round.`];
      const fav = K.score(S.cup, K.favourites(S.cup.order)).reduce((a, b) => a + b, 0);
      return [`${w} win the Eternal Cup`, `You scored <b>${pts} out of ${C.MOST}</b>. Always taking the favourite scored ${fav} in this cup, and averages ${Math.round(D.chances[0].favPoints)}.`];
    }
    if (!n) return ['The draw is made', `You’re following <b>${esc(me)}</b>. They win ${pc(D.chances[0].win[S.me])} of cups.`];
    if (n === 5) return [`${w} win the Eternal Cup`, out < 0 ? 'Your side: five matches, five wins.' : `${esc(me)} went out in the ${C.ROUNDS[out].toLowerCase()}.`];
    if (out < 0) return [`${me} are through`, `They’re in ${LAST[n - 1]}.`];
    return [`${me} are out`, out === n - 1 ? 'Play on to see who wins it.' : `${32 >> n} sides are left.`];
  }
  function path() {                                         // how the winner got there
    const w = S.cup.winner, t = S.cup.rounds.map((r) => r.find((x) => x.won === w)), p = t.map((x) => (x.a === w ? x.p : 1 - x.p));
    const all = S.cup.rounds.flat(), big = all.reduce((m, x) => { const q = x.won === x.a ? x.p : 1 - x.p; return q < m[1] ? [x, q] : m; }, [null, 1]), ups = all.filter((x) => x.upset).length;
    return `<p>They beat ${t.map((x) => label(x.a === w ? x.b : x.a)).join(', ').replace(/, ([^,]*)$/, ' and $1')}. Before the draw they had ${pc(D.chances[0].win[w])} of winning it.</p><p>${ups ? `${ups === 1 ? 'One upset' : `${ups} upsets`} in this cup. The biggest shock` : 'No upsets in this cup. The least likely win'}: ${label(big[0].won)} beat ${label(big[0].won === big[0].a ? big[0].b : big[0].a)} with ${in100(big[1])} chances in 100.</p>`;
  }
  function draw(focus) {
    const n = S.done, [head, line] = headline(), left = n && n < 5 ? S.cup.rounds[n - 1].map((t) => t.won) : S.cup.order, over = n === 5, ready = S.mode === 'follow' || full();
    const seg = (m, t) => `<button type="button" data-mode="${m}" aria-pressed="${S.mode === m}">${t}</button>`;
    let next = '';
    if (!over && (S.mode === 'follow' || n)) { const l = []; for (let i = 0; i < left.length; i += 2) l.push({a: left[i], b: left[i + 1]}); next = section(`Next: ${C.ROUNDS[n]}`, mineFirst(l).map((t) => coming(t.a, t.b)).join('')); }
    const results = Array.from({length: n}, (_, i) => n - 1 - i).map((i) => section(C.ROUNDS[i], mineFirst(S.cup.rounds[i]).map((t) => played(t, i)).join('')));
    game.innerHTML = `<div class="tc ec">
      ${n ? '' : `<div class="ec-row"><div class="tc-seg" role="group" aria-label="How do you want to play?">${seg('follow', 'Follow one side')}${seg('predict', 'Predict every match')}</div>
        ${S.mode === 'follow' ? `<label>Your side<select id="ec-me">${byTitle().map((i) => `<option value="${i}"${i === S.me ? ' selected' : ''}>${label(i)}</option>`).join('')}</select></label>` : ''}</div>`}
      <section class="ec-board" aria-label="The cup"><h2 id="ec-head" tabindex="-1">${esc(head)}</h2><p>${line}</p>${over ? path() : ''}
        <div class="ec-row">${over ? btn('new', 'Play another cup', true) : ready ? btn('play', n === 4 ? 'Play the final' : `Play the ${C.ROUNDS[n].toLowerCase()}`, true) : ''}${!n && S.mode === 'predict' && !full() ? btn('fill', S.picks.flat().length ? 'Fill the rest with favourites' : 'Fill it with favourites') : ''}${n && !over ? btn('end', 'Play to the end') : ''}</div></section>
      ${S.mode === 'predict' && !n ? C.ROUNDS.map((r, i) => section(`${r} <small class="tc-note">${C.POINTS[i]} point${i ? 's' : ''} each</small>`, toPick(i))).join('') : n === 0 ? next : results[0] + next + results.slice(1).join('')}
      <section class="tc-card"><p class="tc-p">This is cup <b>${S.code}</b>. Anyone with the code gets the same draw and the same results.</p>
        <form class="ec-row" id="ec-form">${btn('copy', 'Copy a link to it')}${btn('new', 'New draw')}<label>A friend’s code<input id="ec-code" maxlength="5" autocomplete="off" spellcheck="false" placeholder="5 letters"></label><button class="tc-btn" type="submit">Open it</button><span class="tc-note" id="ec-said" role="status"></span></form></section></div>`;
    if (focus === 'head') { const h = $('head'); h.focus({preventScroll: true}); h.scrollIntoView({block: 'center', behavior: 'instant'}); live.textContent = `${head}.`; } else if (focus) { const e = game.querySelector(focus); if (e) e.focus({preventScroll: true}); }
  }
  const said = (t) => { $('said').textContent = t; };
  function link() { const u = new URL(location.href); u.hash = ''; u.search = `?cup=${S.code}${S.mode === 'follow' ? `&side=${D.sides[S.me].id}` : ''}`; return u.href; }
  function open(code) { history.replaceState(null, '', location.pathname); start(code, S.me, S.mode); }

  game.addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.mode) { S.mode = b.dataset.mode; draw(`[data-mode=${S.mode}]`); return; }
    if (b.dataset.pick) { const [n, s] = b.dataset.pick.split(':').map(Number); choose(n, s); draw(`[data-pick="${n}:${s}"]`); if (full()) live.textContent = 'Your bracket is full.'; return; }
    const act = b.dataset.act;
    if (act === 'play') { S.done++; draw('head'); }
    if (act === 'end') { S.done = 5; draw('head'); }
    if (act === 'fill') { fill(); draw('head'); }
    if (act === 'new') { open(fresh()); draw('head'); }
    if (act === 'copy') { const u = link(); (navigator.clipboard ? navigator.clipboard.writeText(u) : Promise.reject()).then(() => said('Copied.'), () => said(u)); }
  });
  game.addEventListener('change', (e) => { if (e.target.id === 'ec-me') { S.me = +e.target.value; draw('#ec-me'); } });
  game.addEventListener('submit', (e) => { e.preventDefault(); const c = C.clean($('code').value); if (c) { open(c); draw('head'); } else said('A code is five letters and numbers, such as K7M2Q.'); });

  // ---------- the chances ----------
  function chances() {
    const Q = D.chances[rise], top = Math.max(...Object.values(D.chances).flatMap((q) => q.hi)) * 1.03, at = (v) => `${(100 * v / top).toFixed(2)}%`;
    $('rise').innerHTML = Object.keys(RISE).map((k) => `<button type="button" data-rise="${k}" aria-pressed="${k === rise}">${RISE[k][0]}</button>`).join('');
    $('rise-note').textContent = `Has the game got better? ${RISE[rise][1] || 'Here we don’t say: a side ten years later isn’t better or worse for it.'}`;
    $('list').innerHTML = D.sides.map((_, i) => i).sort((a, b) => Q.win[b] - Q.win[a] || a - b).map((i) => {
      const s = D.sides[i];
      return `<details><summary><b>${label(i)}</b><span class="ec-bar" aria-hidden="true"><i style="left:${at(Q.lo[i])};width:${at(Q.hi[i] - Q.lo[i])}"></i><u style="left:${at(Q.win[i])}"></u></span><span>${pc(Q.win[i])}</span></summary>
        <div class="ec-more"><p>Wins the cup ${pc(Q.win[i])} of the time (${pc(Q.lo[i])} to ${pc(Q.hi[i])}), and reaches the final ${pc(Q.final[i])}.</p><p>In the two years to ${new Date(`${s.on}T00:00Z`).toLocaleDateString('en-GB', {month: 'long', year: 'numeric', timeZone: 'UTC'})} they won ${s.won} of ${s.played} ODIs.</p><p>Usual eleven: ${s.xi.map(esc).join(', ')}.</p></div></details>`;
    }).join('');
  }
  $('rise').addEventListener('click', (e) => { const b = e.target.closest('[data-rise]'); if (b) { rise = b.dataset.rise; chances(); $('rise').querySelector(`[data-rise="${rise}"]`).focus(); } });
})();
