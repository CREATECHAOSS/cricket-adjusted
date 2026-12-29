// The Grid page. assets/grid-core.js knows the rules; window.GRID is the address of the men and of the days.
(function () {
  'use strict';
  const C = GridCore, KEY = 'the-grid', $ = (id) => document.getElementById(id), stage = $('gr-stage'), live = $('gr-live');
  let w, days, G, uid = 0;                          // G: {grid, got, left, no (the day, or null in endless play), open (the square being answered), quit}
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
  const show = (...kids) => stage.replaceChildren(...kids.filter((x) => x != null && x !== false));
  const store = {
    get() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } },
    set(v) { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* private window: it still plays */ } },
  };
  const now = () => C.dayNo(days.first, C.iso(new Date()));
  const many = (n, one, more) => `${n.toLocaleString('en')} ${n === 1 ? one : more || `${one}${/[sx]$/.test(one) ? 'es' : 's'}`}`;
  const fact = (key) => w.facts[w.at[key]], ends = (i) => [G.grid[Math.floor(i / 3)], G.grid[3 + i % 3]];
  const slug = (s) => C.plain(s).replace(/ /g, '-');
  const over = () => G.quit || C.over(G);
  function man(p) {
    const where = w.page[p] === 1 ? slug(w.names[p]) : w.page[p];
    return where ? make('a', {href: `../player/#${where}`}, w.names[p]) : w.names[p];
  }

  // A box to type a man's name in, with a list under it. pick(p) is called with the man chosen
  function picker(label, pick) {
    const key = `gr-list-${++uid}`;
    let found = [], on = 0;
    const list = make('ul.gr-list', {id: key, role: 'listbox', hidden: true, 'aria-label': 'Names'});
    const input = make('input', {id: `${key}-in`, type: 'text', autocomplete: 'off', spellcheck: false, role: 'combobox', 'aria-expanded': 'false', 'aria-controls': key, 'aria-autocomplete': 'list', placeholder: 'Type a name'});
    const shut = () => { list.hidden = true; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); };
    const mark = () => { [...list.children].forEach((x, i) => x.setAttribute('aria-selected', String(i === on))); if (found.length) input.setAttribute('aria-activedescendant', `${key}-${on}`); };
    const choose = (i) => { if (found[i] != null) { shut(); pick(found[i]); } };
    const look = () => {
      found = C.search(w, input.value); on = 0;
      list.replaceChildren(...(found.length ? found.map((p, i) => make('li', {id: `${key}-${i}`, role: 'option', onmousedown: (e) => { e.preventDefault(); choose(i); }}, w.names[p], make('small', null, C.about(w, p))))
        : [make('li', {role: 'option', 'aria-disabled': 'true'}, 'No one by that name')]));
      list.hidden = C.plain(input.value).length < 2; input.setAttribute('aria-expanded', String(!list.hidden)); mark();
    };
    input.addEventListener('input', look);
    input.addEventListener('blur', shut);
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') shut();
      if (list.hidden || !found.length) return;
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { on = (on + (e.key === 'ArrowDown' ? 1 : found.length - 1)) % found.length; mark(); e.preventDefault(); }
      if (e.key === 'Enter') { e.preventDefault(); choose(on); }
    });
    return make('div.gr-pick', null, make('label', {htmlFor: `${key}-in`}, label), input, list);
  }

  function board() {
    const head = (k, scope) => make('th', {scope}, fact(k)[2]), shut = over();
    const cell = (i) => {
      const p = G.got[i], [a, b] = ends(i);
      if (p != null) return make('td.is-got', null, make('b', null, w.names[p]), make('small', null, `rarity ${C.rare(w, w.at[a], w.at[b], p).score}`));
      if (shut) return make('td.is-empty', null, make('span.tc-vh', null, 'not answered'));
      return make('td', null, make('button', {type: 'button', id: `gr-cell-${i}`, 'aria-pressed': String(G.open === i), 'aria-label': `${fact(a)[2]} and ${fact(b)[2]}`, onclick: () => { G.open = i; play(); focus(); }}, '+'));
    };
    return make('table.gr-board', null, make('caption.tc-vh', null, 'The grid: each man must fit his row and his column'), make('thead', null, make('tr', null, make('td', null), G.grid.slice(3).map((k) => head(k, 'col')))),
      make('tbody', null, [0, 1, 2].map((r) => make('tr', null, head(G.grid[r], 'row'), [0, 1, 2].map((c) => cell(3 * r + c))))));
  }
  const focus = () => { const i = stage.querySelector('.gr-pick input'); if (i) i.focus(); };
  function play(note, bad) {
    if (over()) { ending(); return; }
    if (G.got[G.open] != null) G.open = null;
    const [a, b] = G.open == null ? [] : ends(G.open);
    show(make('p.tc-note', null, `${G.no ? `Number ${G.no}. ` : 'Endless play. '}${many(G.left, 'guess')} left.`), board(),
      note && make(bad ? 'p.gr-bad' : 'p.gr-good', null, note),
      G.open == null ? make('p.tc-p', null, 'Choose a square, then name a man who fits its row and its column. A wrong name costs a guess, and nobody can be used twice.')
        : picker(`Name a man who ${fact(a)[1]} and ${fact(b)[1]}`, (p) => answer(G.open, p)),
      make('div.tc-row.gr-row', null, button('Give up and see the answers', () => { G.quit = true; keep(); ending(true); }), !G.no && button('A different grid', endless)));
    if (note) live.textContent = `${note} ${many(G.left, 'guess')} left.`;
  }
  function answer(i, p) {
    if (G.no && G.no !== now()) { today(); return; }                // left open past midnight
    const [a, b] = ends(i), said = C.guess(w, G, i, p), n = w.names[p];
    keep();
    if (C.over(G)) { ending(true, said === 'yes' ? `${n} is right.` : `${n} doesn’t fit there.`); return; }
    if (said === 'yes') { play(`Yes: ${n}. ${many(C.fits(w, w.at[a], w.at[b]).length, 'man fits', 'men fit')} that square.`); const next = G.got.findIndex((x, k) => x == null && k > i), to = $(`gr-cell-${next < 0 ? G.got.findIndex((x) => x == null) : next}`); if (to) to.focus({preventScroll: true}); return; }
    const not = [a, b].filter((k) => !C.has(w, w.at[k], p)).map((k) => fact(k)[2]);
    play(said === 'unsure' ? `We can’t be sure about ${n}: our files lack some of Afghanistan’s matches since 2024. That cost you nothing.` : said === 'used' ? `${n} is in your grid already. That cost you nothing.` : `${n} is not a man for “${not.join('” or “')}”.`, true);
    focus();
  }

  const quiet = (p) => { const no = now(); return C.mark(w, p, no) === days.quiet[(no - 1) % days.quiet.length]; };
  const list = (men) => men.flatMap((p, i) => [i ? (i === men.length - 1 ? ' and ' : ', ') : null, man(p)]);
  function ending(jump, first) {
    const t = C.total(w, G), note = make('p', {role: 'status'}), text = G.no && C.share(w, G, G.no, `${location.origin}${location.pathname}`), r = store.get().record || {};
    const copy = () => (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => { note.textContent = 'Copied. It gives no names away.'; },
      () => { note.replaceChildren(make('textarea', {readOnly: true, rows: 5, value: text, 'aria-label': 'Your result, to copy'})); note.firstChild.select(); });
    const box = make('section.gr-end', {tabIndex: -1, 'aria-label': 'How you did'}, make('p', null, `${first ? `${first} ` : ''}${G.no ? `Number ${G.no}` : 'Endless play'}`), make('h2', null, `${t.right} of 9`),
      make('p', null, `Rarity ${t.score} of 900. ${G.no ? 'The next grid comes at midnight.' : ''}`),
      G.no && make('p', null, `Days in a row: ${r.days || 0}. Days played: ${r.played || 0}. All nine: ${r.full || 0}.`),
      make('div.gr-row', null, G.no && button('Copy my result', copy, true), button(G.no ? 'Play another, any grid' : 'Another grid', endless, !G.no)), note);
    const rows = [...Array(9).keys()].map((i) => {
      const [a, b] = ends(i).map((k) => w.at[k]), p = G.got[i], x = C.others(w, a, b, (q) => q === p || quiet(q)), s = p == null ? null : C.rare(w, a, b, p), n = C.fits(w, a, b).length;
      return make('li', null, make('h3', null, `${w.facts[a][2]} + ${w.facts[b][2]}`),
        s ? make('p', null, make('b', null, man(p)), `, rarity ${s.score}: one of ${n.toLocaleString('en')} who fit. ${w.count[p].toLocaleString('en')} matches; ${s.less ? `${many(s.less, 'man', 'men')} of them played fewer` : 'none of them played fewer'}.`)
          : make('p', null, `Not answered. ${many(n, 'man fits', 'men fit')}.`),
        make('p.tc-note', null, `${s ? 'Also' : 'Such as'} `, list(x.top), x.least != null && [`. The one with fewest matches: `, man(x.least), ` (${w.count[x.least]})`], '.'));
    });
    show(box, board(), make('h2.tc-h2', null, 'Square by square'), make('ol.gr-list9', null, rows));
    if (jump) { live.textContent = `${t.right} of 9. Rarity ${t.score} of 900.`; box.focus({preventScroll: true}); box.scrollIntoView({block: 'nearest'}); }
  }

  const tabs = (day) => { $('gr-today').setAttribute('aria-pressed', String(day)); $('gr-endless').setAttribute('aria-pressed', String(!day)); };
  const fresh = (grid, no) => ({grid, got: Array(9).fill(null), left: C.GUESSES, no, open: null, quit: false});
  function keep() {
    if (!G.no) return;
    const all = store.get();
    all.day = {no: G.no, grid: G.grid, got: G.got.map((p) => (p == null ? null : C.id(w, p))), left: G.left, quit: G.quit};
    if (over()) all.record = C.tally(all.record, G.no, C.total(w, G).right);
    store.set(all);
  }
  function today() {
    tabs(true);
    const no = now(), was = store.get().day;
    G = fresh(C.ofDay(days, no), no);
    if (was && was.no === no && String(was.grid) === String(G.grid)) {               // men are kept by name, for their numbers change with a new week's matches
      const at = new Map(w.names.map((_, p) => [C.id(w, p), p])), c = C.cells(w, G.grid);
      G.got = was.got.map((x, i) => { const p = at.get(x); return p != null && c[i].every((f) => C.has(w, f, p)) ? p : null; });
      G.left = was.left; G.quit = was.quit;
    }
    if (over()) ending(); else play();
  }
  function endless() { tabs(false); G = fresh(C.draw(w, Math.random), null); play(); live.textContent = 'A new grid.'; }

  Promise.all(window.GRID.map((u) => fetch(u).then((r) => { if (!r.ok) throw new Error(`${r.status}`); return r.json(); }))).then(([men, d]) => {
    w = C.open(men); days = d;
    $('gr-today').addEventListener('click', today);
    $('gr-endless').addEventListener('click', endless);
    if (location.hash === '#endless') endless(); else today();
  }).catch((err) => {
    console.error(err);
    stage.replaceChildren(make('p.tc-note', null, 'The grid couldn’t be loaded. '), button('Try again', () => location.reload()));
  });
})();
