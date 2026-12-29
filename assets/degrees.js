// The Six Degrees of Bradman page: join any two men, and the daily puzzle. assets/degrees-core.js searches; window.DEGREES is the address of the web of teams.
(function () {
  'use strict';
  const C = DegreesCore, KEY = 'six-degrees', $ = (id) => document.getElementById(id), stage = $('dg-stage'), live = $('dg-live');
  const FORMATS = ['Test', 'ODI', 'T20 international'], FIRST = ['Virat Kohli', 'Donald Bradman'];
  let w, S = {men: [null, null], opp: false}, G, uid = 0;          // S: the two men; G: today's puzzle {no, par, a, b, path, wrong, hints, over}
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
  const store = {
    get() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } },
    set(v) { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* private window: it still plays */ } },
  };
  const steps = (n) => `${n} step${n === 1 ? '' : 's'}`;
  const about = (p) => `${C.sidesOf(w, p).filter((s) => !/ XI$/.test(s)).join(' and ')}, ${C.span(w, p)}`;
  const slug = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[’']/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const date = (d) => new Date(d).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});

  function man(p, end) {
    const where = w.page[p] === 1 ? slug(w.names[p]) : w.page[p];
    return make(`li.dg-man${end ? '.is-end' : ''}`, null, where ? make('a', {href: `../player/#${where}`}, w.names[p]) : make('b', null, w.names[p]), make('small', null, about(p)));
  }
  function link(all) {
    const m = w.list[all[0].match];
    return make('li.dg-link', null, all[0].same ? 'Same side: ' : 'Opponents: ', make('em', null, m.sides.map((s) => w.sides[s]).join(' v ')), `, ${FORMATS[m.format]}, ${w.grounds[m.ground]}, ${date(m.day)}${all.length > 1 ? ` and ${(all.length - 1).toLocaleString('en')} more` : ''}`);
  }
  const chain = (men, opp) => make('ol.dg-chain', null, men.flatMap((p, i) => [i ? link(C.met(w, men[i - 1], p, opp)) : null, man(p, i === 0 || i === men.length - 1)]));

  // A box to type a man's name in, with a list under it. pick(p) is called with the man chosen
  function picker(label, value, pick) {
    const id = `dg-list-${++uid}`;
    let found = [], on = 0;
    const list = make('ul.dg-list', {id, role: 'listbox', hidden: true, 'aria-label': label});
    const input = make('input', {type: 'text', value: value == null ? '' : w.names[value], autocomplete: 'off', spellcheck: false, role: 'combobox', 'aria-expanded': 'false', 'aria-controls': id, 'aria-autocomplete': 'list', placeholder: 'Type a name'});
    const shut = () => { list.hidden = true; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); };
    const mark = () => { [...list.children].forEach((x, i) => x.setAttribute('aria-selected', String(i === on))); if (found.length) input.setAttribute('aria-activedescendant', `${id}-${on}`); };
    const choose = (i) => { const p = found[i]; if (p == null) return; input.value = w.names[p]; shut(); pick(p); };
    const look = () => {
      found = C.search(w, input.value); on = 0;
      list.replaceChildren(...(found.length ? found.map((p, i) => make('li', {id: `${id}-${i}`, role: 'option', onmousedown: (e) => { e.preventDefault(); choose(i); }}, w.names[p], make('small', null, about(p)))) : [make('li', {role: 'option', 'aria-disabled': 'true'}, 'Nobody of that name')]));
      list.hidden = !input.value.trim(); input.setAttribute('aria-expanded', String(!list.hidden)); mark();
    };
    input.addEventListener('input', look);
    input.addEventListener('focus', () => input.select());
    input.addEventListener('blur', () => { shut(); if (value != null) input.value = w.names[value]; });
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') shut();
      if (list.hidden || !found.length) return;
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { on = (on + (e.key === 'ArrowDown' ? 1 : found.length - 1)) % found.length; mark(); e.preventDefault(); }
      if (e.key === 'Enter') { e.preventDefault(); choose(on); }
    });
    const box = make('div.dg-pick', null, make('label', {htmlFor: `${id}-in`}, label), input, list);
    input.id = `${id}-in`;
    return box;
  }

  const tabs = (day) => { $('dg-any').setAttribute('aria-pressed', String(!day)); $('dg-today').setAttribute('aria-pressed', String(day)); };
  function any(say) {
    tabs(false);
    const [a, b] = S.men, c = a === b ? null : C.chain(w, a, b, S.opp);
    const set = (i) => (p) => { S.men[i] = p; any(true); };
    const box = make('input', {type: 'checkbox', checked: S.opp, onchange: () => { S.opp = box.checked; any(true); box.isConnected || stage.querySelector('.dg-switch input').focus(); }});
    const words = a === b ? 'That is one and the same man.' : c ? steps(c.steps) : 'No chain joins them';
    const more = a === b ? null : !c ? `No man links their sides, among teammates. ${S.opp ? '' : 'Try counting opponents too.'}`
      : c.steps === 1 ? (c.links[0][0].same ? 'They shared a side.' : 'They met as opponents.') : `${c.ways > 1 ? `There are ${c.ways.toLocaleString('en')} chains as short as this; here is the one through the men who played most.` : 'There is no other chain as short as this.'}`;
    stage.replaceChildren(make('div.dg-two', null, picker('From', a, set(0)), picker('To', b, set(1))),
      make('div.dg-row', null, make('label.dg-switch', null, box, 'Count opponents too'), button('Two at random', () => { S.men = lucky(); any(true); })),
      make('h2.dg-big', null, words), more && make('p.tc-p', null, more), c && chain(c.men, S.opp));
    if (say) {
      live.textContent = `${w.names[a]} to ${w.names[b]}: ${words}.`;
      const q = new URLSearchParams({from: w.names[a], to: w.names[b], ...(S.opp ? {opponents: 1} : {})});
      history.replaceState(null, '', `?${q}`);
    }
  }
  function lucky() {                                               // two men with 60 matches or more, of different sides, so the names mean something
    const known = [...Array(w.men).keys()].filter((p) => C.caps(w, p) >= 60);
    for (;;) { const [a, b] = [0, 0].map(() => known[Math.floor(Math.random() * known.length)]); if (a !== b && !C.near(w, a, false).has(b)) return [a, b]; }
  }

  function today() {
    tabs(true);
    const no = C.dayNo(w.first, C.iso(new Date())), [a, b] = C.puzzle(w, no), par = C.chain(w, a, b, false).steps, was = store.get().day;
    G = {no, a, b, par, path: [a], wrong: 0, hints: 0, over: false};
    if (was && was.no === no && was.from === w.names[a] && was.to === w.names[b]) {
      for (const n of was.path) {                                  // by name, for the numbers can change with a new week's matches
        const p = [...C.near(w, G.path[G.path.length - 1], false).keys()].filter((q) => w.names[q] === n)[0];
        if (p == null) break;
        G.path.push(p);
      }
      Object.assign(G, {wrong: was.wrong, hints: was.hints, over: G.path[G.path.length - 1] === b});
    }
    if (G.over) ending(); else play();
  }
  function keep() {
    const all = store.get();
    all.day = {no: G.no, from: w.names[G.a], to: w.names[G.b], path: G.path.slice(1).map((p) => w.names[p]), wrong: G.wrong, hints: G.hints};
    if (G.over) all.record = C.tally(all.record, G.no, G.par, {steps: G.path.length - 1, hints: G.hints});
    store.set(all);
  }
  function play(note, bad) {
    const at = G.path[G.path.length - 1];
    stage.replaceChildren(make('p.tc-note', null, `Number ${G.no}. It can be done in ${steps(G.par)}.`), make('h2.dg-big', null, `Join ${w.names[G.a]} to ${w.names[G.b]}`),
      make('ol.dg-chain', null, G.path.flatMap((p, i) => [i ? link(C.met(w, G.path[i - 1], p, false)) : null, man(p, i === 0)]), make('li.dg-man.is-gap', null, make('small', null, '…')), man(G.b, true)),
      picker(`Who shared a side with ${w.names[at]}?`, null, step), make(bad ? 'p.dg-bad' : 'p.tc-p', null, note || `Name a teammate, then a teammate of his, until one of them shared a side with ${w.names[G.b]}. Internationals only.`),
      make('div.dg-row', null, G.path.length > 1 && button('Take the last man back', () => { G.path.pop(); keep(); play(); focus(); }), button('Give me the next man', hint)));
    if (note) live.textContent = note;
  }
  const focus = () => { const i = stage.querySelector('.dg-pick input'); if (i) i.focus({preventScroll: true}); };
  function step(p) {
    if (G.no !== C.dayNo(w.first, C.iso(new Date()))) { today(); return; }          // left open past midnight
    const at = G.path[G.path.length - 1];
    if (G.path.includes(p)) { play(`${w.names[p]} is in your chain already.`, true); focus(); return; }
    if (!C.near(w, at, false).has(p)) { G.wrong++; keep(); play(`${w.names[p]} never shared a side with ${w.names[at]} in the matches we have.`, true); focus(); return; }
    G.path.push(p);
    done();
  }
  function hint() { G.hints++; G.path.push(C.chain(w, G.path[G.path.length - 1], G.b, false).men[1]); done(); }
  function done() {
    const at = G.path[G.path.length - 1];
    if (at !== G.b && C.near(w, at, false).has(G.b)) G.path.push(G.b);              // the last link makes itself
    G.over = G.path[G.path.length - 1] === G.b;
    keep();
    if (G.over) { ending(true); return; }
    play(`Yes. ${w.names[at]} is in. ${steps(G.path.length - 1)} so far.`); focus();
  }
  function ending(jump) {
    const n = G.path.length - 1, r = store.get().record || {}, note = make('p', {role: 'status'}), mine = {steps: n, wrong: G.wrong, hints: G.hints}, best = C.chain(w, G.a, G.b, false);
    const text = C.share(G.no, G.par, mine, `${location.origin}${location.pathname}#today`), squares = text.split('\n')[1];
    const copy = () => (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => { note.textContent = 'Copied. It gives no names away.'; }, () => { note.replaceChildren(make('textarea', {readOnly: true, rows: 3, value: text, 'aria-label': 'Your result, to copy'})); });
    const box = make('section.dg-end', {tabIndex: -1, 'aria-label': 'How you did'}, make('p', null, `Number ${G.no}: ${w.names[G.a]} to ${w.names[G.b]}`), make('h2', null, `Joined in ${steps(n)}`), make('p.dg-squares', {'aria-hidden': 'true'}, squares),
      make('p', null, `${n === G.par ? (G.hints ? 'As short as it gets, with a little help.' : 'As short as it gets.') : `The shortest takes ${G.par}.`} ${G.wrong ? `${G.wrong} wrong guess${G.wrong > 1 ? 'es' : ''}. ` : ''}The next one comes at midnight.`),
      make('p', null, `Days in a row: ${r.days || 0}. Days played: ${r.played || 0}. In the fewest steps without help: ${r.perfect || 0}.`),
      make('div.dg-row', null, button('Copy my result', copy, true), button('Join any two', () => any())), note);
    stage.replaceChildren(box, make('h3.tc-h3', null, 'Your chain'), chain(G.path, false), n > G.par && make('h3.tc-h3', null, 'A shorter one'), n > G.par && chain(best.men, false));
    if (jump) { live.textContent = `Joined in ${steps(n)}.`; box.focus({preventScroll: true}); box.scrollIntoView({block: 'nearest'}); }
  }

  function failed(err) {
    console.error(err);
    const say = make('p.tc-note', null, typeof DecompressionStream === 'undefined' ? 'Searching needs a newer browser than this one. ' : 'The list of teams couldn’t be loaded. ');
    stage.prepend(say, button('Try again', () => location.reload()));
  }
  fetch(window.DEGREES).then((r) => { if (!r.ok) throw new Error(`${r.status}`); return r.arrayBuffer(); }).then(C.unpack).then((web) => {
    w = web;
    const q = new URLSearchParams(location.search), one = (n, or) => { const x = C.search(w, n || or, 1)[0]; return x == null ? C.search(w, or, 1)[0] : x; };
    S = {men: [one(q.get('from'), FIRST[0]), one(q.get('to'), FIRST[1])], opp: q.has('opponents')};
    $('dg-any').addEventListener('click', () => any());
    $('dg-today').addEventListener('click', today);
    if (location.hash === '#today') today(); else any();
  }).catch(failed);
})();
