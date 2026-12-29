// The Higher or Lower page. assets/higher-core.js has the rules; window.HIGHER the files' addresses.
(function () {
  'use strict';
  const C = HigherCore, {Q, TEN} = C, F = window.HIGHER, KEY = 'higher-or-lower', $ = (id) => document.getElementById(id);
  const stage = $('hl-stage'), live = $('hl-live');
  function make(tag, props, ...kids) {
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k in e) e[k] = v; else e.setAttribute(k, v);
    }
    e.append(...kids.flat().filter((x) => x != null && x !== false));
    return e;
  }
  const button = (text, onclick, main) => make(`button.tc-btn${main ? '.tc-btn-primary' : ''}`, {type: 'button', onclick}, text);
  // {day: {no, marks}, record, asked: [names of the last endless pairs]}. A browser that won't store anything still plays.
  const store = {
    get() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } },
    set(v) { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* private window */ } },
  };
  const load = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(`${url}: ${r.status}`); return r.json(); });
  let days, G, turn = 0;     // G: {kind: 'day' | 'rest' | 'endless', no, list, at, marks, recent, best}
  const pool = {rows: [], order: null, used: 0};

  async function more() {                                   // the next packet of endless questions, in an order of its own each visit
    if (!pool.order) pool.order = F.pool.map((_, i) => i).sort(() => Math.random() - .5);
    const asked = new Set(store.get().asked || []), rows = await C.unpack((await load(F.pool[pool.order[pool.used % F.pool.length]])).q);
    pool.used++;
    const fresh = rows.filter((q) => !asked.has(C.id(q)));
    pool.rows.push(...(fresh.length > 60 ? fresh : rows));
  }
  async function today() {
    const mine = ++turn, day = C.iso(new Date()), no = C.dayNo(days.first, day), was = store.get().day;
    let list;
    if (days.days[day]) list = await C.unpack(days.days[day]);
    else { const all = []; for (const f of F.pool) all.push(...await C.unpack((await load(f)).q)); list = C.draw(all, day); }
    if (mine !== turn) return;
    const marks = was && was.no === no ? was.marks : [];
    G = {kind: 'day', no, list, marks, at: marks.length};
    tabs(); if (C.over(marks)) ending(); else ask();
  }
  async function endless() {
    const mine = ++turn;
    if (pool.rows.length < 40) await more();
    if (mine !== turn) return;
    G = {kind: 'endless', marks: [], recent: [], list: [], at: 0, best: (store.get().record || {}).endless || 0};
    tabs(); deal(); ask();
  }
  function deal() { const q = C.next(pool.rows, G.marks.length, G.recent.slice(-12), Math.random); G.list.push(q); G.recent.push(q[6], q[9]); }
  function rest() { turn++; G = {...G, kind: 'rest', at: G.marks.length, was: G.marks, marks: G.marks.slice()}; ask(); }

  function tabs() { for (const [id, k] of [['hl-today', 'day'], ['hl-endless', 'endless']]) $(id).setAttribute('aria-pressed', k === G.kind || (k === 'day' && G.kind === 'rest')); }
  function score() {
    if (G.kind === 'endless') return make('p.hl-score', null, make('b', null, String(C.score(G.marks))), ' in a row', G.best ? make('span', null, `Your best: ${G.best}`) : null);
    return make('div.hl-score', null, make('span.hl-dots', {'aria-hidden': 'true'}, Array.from({length: TEN}, (_, i) => make(`i${G.marks[i] === true ? '.is-yes' : G.marks[i] === false ? '.is-no' : i === G.at ? '.is-now' : ''}`))),
      make('span', null, `${G.at + 1} of ${TEN}${G.kind === 'rest' ? ', just for fun' : ''}`));
  }
  function ask() {
    const q = G.list[G.at];
    const card = (i) => { const s = C.side(q, i); return make('button.hl-card', {type: 'button', onclick: () => tap(i)}, make('b', null, s.name), make('small', null, s.sub), make('span.hl-fig', null, '?')); };
    stage.replaceChildren(score(), make('h2.hl-ask', {id: 'hl-ask', tabIndex: -1}, q[Q.ASK]), make('div.hl-pair', {role: 'group', 'aria-labelledby': 'hl-ask'}, card(0), make('span.hl-or', {'aria-hidden': 'true'}, 'or'), card(1)), make('div.hl-after', {id: 'hl-after'}));
  }
  function tap(i) {
    const q = G.list[G.at], right = q[Q.RIGHT] === i, was = G;
    if (G.kind === 'day' && !G.marks.length && G.no !== C.dayNo(days.first, C.iso(new Date()))) { today(); return; }          // left open past midnight
    G.marks[G.at] = right;
    keep();
    stage.querySelectorAll('.hl-card').forEach((c, j) => {
      const s = C.side(q, j);
      c.disabled = true;
      c.classList.add(j === q[Q.RIGHT] ? 'is-right' : 'is-other');
      if (j === i) c.classList.add(right ? 'is-hit' : 'is-miss');
      c.querySelector('.hl-fig').textContent = s.figure;
      if (j === i) c.append(make('span.hl-mark', null, right ? '✓ You' : '✗ You'));
    });
    stage.replaceChild(score(), stage.firstChild);
    const won = C.side(q, q[Q.RIGHT]), done = G.kind === 'endless' ? !right : G.kind === 'rest' ? G.at === TEN - 1 : C.over(G.marks);
    const on = button(done ? 'See how you did' : 'Next', () => { if (was !== G) return; if (done) { ending(true); return; } G.at++; if (G.kind === 'endless') deal(); ask(); $('hl-ask').focus({preventScroll: true}); fill(); }, true);
    $('hl-after').append(make('p.hl-verdict', null, make('b', null, right ? (q[Q.WRONG] >= C.SURPRISE ? 'Right, and that was a hard one.' : 'Right.') : q[Q.WRONG] >= C.SURPRISE ? 'No, but it catches most people.' : `No, it’s ${won.name}.`), ` ${q[Q.WHY]}`),
      make('div.hl-row', null, on, make('a', {href: `../${q[Q.LINK]}`, target: '_blank', rel: 'noopener'}, 'Where this comes from')));
    live.textContent = `${right ? 'Right' : 'Wrong'}. ${C.side(q, 0).name}: ${C.side(q, 0).figure}. ${C.side(q, 1).name}: ${C.side(q, 1).figure}.`;
    on.focus({preventScroll: true});
    on.scrollIntoView({block: 'nearest'});
  }
  function fill() { if (G.kind === 'endless' && pool.rows.length < 30) more().catch(() => {}); }
  function keep() {
    const all = store.get(), q = G.list[G.at];
    if (G.kind === 'day') {
      all.day = {no: G.no, marks: G.marks};
      if (C.over(G.marks)) all.record = C.tally(all.record, G.no, C.score(G.marks));
    } else if (G.kind === 'endless') {
      all.asked = [...(all.asked || []), C.id(q)].slice(-300);
      all.record = {...C.tally(all.record, 0, 0), endless: Math.max(G.best, C.score(G.marks))};
    }
    store.set(all);
  }
  function ending(jump) {
    const n = C.score(G.marks), r = store.get().record || {}, note = make('p', {role: 'status'}), url = `${location.origin}${location.pathname}`, day = G.kind !== 'endless', marks = G.was || G.marks, got = C.score(marks);
    const copy = () => { const text = C.share(G.no, marks, url); (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => { note.textContent = 'Copied. It gives nothing away.'; }, () => { note.replaceChildren(make('textarea', {readOnly: true, rows: 3, value: text, 'aria-label': 'Your result, to copy'})); }); };
    const nums = day ? [['Best day', `${r.best || 0} of ${TEN}`], ['Days in a row', r.days || 0], ['Days played', r.played || 0], ['Best endless run', r.endless || 0]] : [['This run', n], ['Your best run', r.endless || 0]];
    const words = !day ? (n > G.best && n ? 'Your best run yet.' : 'One miss ends the run.') : got === TEN ? 'All ten. That will take some beating.' : got >= 6 ? 'A fine run.' : 'One miss ends it. The next ten come at midnight.';
    const box = make('section.hl-end', {tabIndex: -1, 'aria-label': 'How you did'}, make('p', null, day ? `Number ${G.no}` : 'Endless'), make('h2', null, day ? `${got} of ${TEN}` : `${n} in a row`),
      day && make('p.hl-squares', {role: 'img', 'aria-label': `${got} right`}, marks.map((m) => (m ? '🟩' : '⬛')).join('')), make('p', null, words, G.was ? ` You had ${n} of ${TEN} right in all.` : ''),
      make('dl.hl-nums', null, nums.map(([k, v]) => make('div', null, make('dt', null, k), make('dd', null, String(v))))),
      make('div.hl-row', null, day && button('Copy my result', copy, true), day && !G.was && marks.length < TEN && button('Play the rest for fun', () => { rest(); $('hl-ask').focus(); }), button(day ? 'Play endless' : 'Go again', () => endless().catch(failed), !day)), note);
    stage.replaceChildren(box);
    if (jump) { box.focus({preventScroll: true}); box.scrollIntoView({block: 'nearest'}); }
  }
  function failed(err) {
    console.error(err);
    stage.replaceChildren(make('p.tc-note', null, typeof DecompressionStream === 'undefined' ? 'This game needs a newer browser than this one.' : 'The questions couldn’t be loaded. '), button('Try again', () => location.reload()));
  }
  $('hl-today').addEventListener('click', () => today().catch(failed));
  $('hl-endless').addEventListener('click', () => endless().catch(failed));
  load(F.days).then((d) => { days = d; return today(); }).catch(failed);
})();
