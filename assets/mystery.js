// The Mystery Cricketer page. assets/mystery-core.js has the rules; window.MYSTERY_DATA the two files' addresses.
(function () {
  'use strict';
  const {GUESSES, HINT_AFTER} = MysteryCore, KEY = 'mystery-cricketer';
  function make(tag, props, ...kids) {
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') e.style.cssText = v; else if (k in e) e[k] = v; else e.setAttribute(k, v);
    }
    e.append(...kids.flat().filter((x) => x != null && x !== false));
    return e;
  }
  const stage = document.getElementById('my-stage'), live = document.getElementById('my-live');
  const button = (text, onclick, main) => make(`button.tc-btn${main ? '.tc-btn-primary' : ''}`, {type: 'button', onclick}, text);
  const many = (n, word) => `${n} ${word}${n === 1 ? '' : 'es'}`, years = (q) => (q.first === q.last ? String(q.first) : `${q.first}–${q.last}`);
  // {day: {no, guesses: [pid], hint}, record}. A browser that won't store anything still plays.
  const store = {
    get() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } },
    set(v) { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* private window */ } },
  };
  let M, G;    // G: {no (null in a practice game), who, guesses, hint}

  function today() {
    const no = M.dayNo(new Date()), day = store.get().day, same = day && day.no === no;
    G = {no, who: M.answer(no), guesses: same ? day.guesses.filter((p) => M.byPid[p]) : [], hint: !!(same && day.hint)};
    draw();
  }
  function practice() {
    const last = G.who;
    do G = {no: null, who: M.pool[Math.floor(Math.random() * M.pool.length)], guesses: [], hint: false}; while (G.who === last || G.who === M.answer(M.dayNo(new Date())));
    draw(); live.textContent = 'A new mystery cricketer.';
    stage.scrollIntoView({block: 'start'});
    stage.querySelector('input').focus({preventScroll: true});
  }
  function keep() {
    if (G.no === null) return;
    const all = store.get(), end = M.over(G.guesses, G.who);
    all.day = {no: G.no, guesses: G.guesses, hint: G.hint};
    if (end) all.record = MysteryCore.tally(all.record, G.no, end === 'won' ? G.guesses.length : 0);
    store.set(all);
  }
  const SAID = {hit: 'right', near: 'close', miss: 'no'};
  const heard = (c) => `${c.name} ${c.text}: ${SAID[c.is]}${c.way ? `, his is ${c.way > 0 ? 'bigger' : 'smaller'}` : ''}`;
  function guess(q) {
    // The page may have been left open past midnight
    if (G.no !== null && !G.guesses.length && G.no !== M.dayNo(new Date())) today();
    G.guesses.push(q.pid); keep(); draw(true);
    const end = M.over(G.guesses, G.who);
    live.textContent = end ? `${end === 'won' ? 'You got him' : 'Out of guesses'}: ${G.who.name}.` : `${q.name}. ${M.compare(q, G.who).map(heard).join('. ')}.`;
    const to = end ? stage.querySelector('.my-end') : stage.querySelector('input');
    if (end) to.scrollIntoView({block: 'nearest'});
    to.focus({preventScroll: true});
  }

  function ask() {
    const list = make('div.my-list'), left = GUESSES - G.guesses.length;
    const fill = () => {
      const l = M.find(input.value, G.guesses);
      list.replaceChildren(...l.map((q) => make('button', {type: 'button', onclick: () => guess(q)}, q.name, make('small', null, `${q.country}, ${years(q)}`))), ...(input.value.trim() && !l.length ? [make('p.tc-note', null, 'Nobody by that name, or you’ve tried him already.')] : []));
    };
    const input = make('input', {id: 'my-name', type: 'search', placeholder: 'Start typing a name', autocomplete: 'off', oninput: fill,
      onkeydown: (e) => { if (e.key === 'ArrowDown' && list.firstChild && list.firstChild.focus) { e.preventDefault(); list.firstChild.focus(); } }});
    const hinted = G.guesses.length >= HINT_AFTER;
    return make('section.my-ask', {'aria-label': 'Your guess'}, make('label', {htmlFor: 'my-name'}, G.guesses.length ? `${many(left, 'guess')} left` : 'Your first guess'), input, list,
      G.hint ? make('p.tc-note', null, M.hint(G.who)) : hinted && make('div.my-row', null, button('Give me a hint', () => { G.hint = true; keep(); draw(); live.textContent = M.hint(G.who); stage.querySelector('input').focus({preventScroll: true}); })));
  }
  function row(pid, fresh) {
    const q = M.byPid[pid], clues = M.compare(q, G.who);
    return make(`li${fresh ? '.my-new' : ''}`, null, make('h3', null, q.name), make('ul.my-tiles', null, clues.map((c, i) => make(`li.is-${c.is}${c.text.length > 8 ? '.is-long' : ''}`, {style: `--i:${i}`, title: heard(c)},
      make('small', null, c.name), make('b', null, c.text, c.way ? make('span', {'aria-hidden': 'true'}, c.way > 0 ? '\u200a↑' : '\u200a↓') : ''), make('span.tc-vh', null, `${SAID[c.is]}${c.way ? `, his is ${c.way > 0 ? 'bigger' : 'smaller'}` : ''}`)))));
  }
  function ending(end) {
    const q = G.who, n = G.guesses.length, note = make('p', {role: 'status'}), url = `${location.origin}${location.pathname}`;
    const facts = `${q.country}, ${years(q)}. ${q.tests} Tests. Batting ${q.rBat}${q.rBowl ? `, bowling ${q.rBowl}` : ''}, where 100 is typical for his time.`;
    const share = () => { const text = M.share(G.no, G.guesses, q, G.hint, url); (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => { note.textContent = 'Copied. It doesn’t give the name away.'; }, () => { note.style.whiteSpace = 'pre-wrap'; note.textContent = text; }); };
    const r = G.no !== null && store.get().record, most = r && Math.max(1, ...r.by);
    return make('section.my-end', {tabIndex: -1, 'aria-label': 'The answer'}, make('p', null, end === 'won' ? `Got him in ${many(n, 'guess')}${G.hint ? ', with a hint' : ''}` : 'Out of guesses. It was'), make('h2', null, q.name), make('p', null, facts),
      r && make('dl.my-nums', null, [['Played', r.played], ['Won', `${Math.round(100 * r.won / r.played)}%`], ['Days in a row', r.run], ['Best run', r.best]].map(([k, v]) => make('div', null, make('dt', null, k), make('dd', null, String(v))))),
      r && r.won > 0 && make('div.my-bars', {role: 'img', 'aria-label': `Wins by number of guesses: ${r.by.map((x, i) => `${i + 1}: ${x}`).join(', ')}`}, r.by.map((x, i) => make(`div${end === 'won' && i === n - 1 ? '.is-you' : ''}`, null, String(i + 1), make('i', {style: `width:${100 * x / most}%`}, String(x))))),
      make('div.my-row', null, G.no !== null && button('Copy my result', share, true), button(G.no === null ? 'Another one' : 'Play another for practice', practice, G.no === null), G.no === null && button('Back to today’s', today)),
      note, G.no !== null && make('p', null, 'Someone new arrives at midnight.'));
  }
  function draw(fresh) {
    const end = M.over(G.guesses, G.who), n = G.guesses.length;
    stage.replaceChildren(...[make('p.tc-note', {style: 'margin:0'}, G.no === null ? 'A practice game. It doesn’t count towards your record.' : `Number ${G.no}`),
      end ? ending(end) : ask(),
      n > 0 && make('ol.my-board', {'aria-label': 'Your guesses, latest first'}, G.guesses.map((p, i) => row(p, fresh && i === n - 1)).reverse()),
      n > 0 && make('p.my-key', null, [['hit', 'Right'], ['near', 'Close'], ['miss', 'Not it']].map(([k, t]) => make('span', null, make(`i.is-${k}`), t)), make('span', null, '↑ his number is bigger'))].filter(Boolean));
  }

  const load = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(`${url}: ${r.status}`); return r.json(); });
  Promise.all([load(window.MYSTERY_DATA.players).then(unpack), load(window.MYSTERY_DATA.answers)]).then(([p, a]) => { M = MysteryCore.Mystery(p, a); today(); },
    (err) => { console.error(err); stage.replaceChildren(make('p.tc-note', null, 'The players couldn’t be loaded. '), button('Try again', () => location.reload())); });
})();
