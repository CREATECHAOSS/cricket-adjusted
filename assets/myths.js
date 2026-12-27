// The Myth Lab page. assets/myths-core.js decides what is said and asked; window.MYTHS_DATA is the results file's address.
(function () {
  'use strict';
  const C = MythsCore, {FORMATS, VERDICTS, ANSWERS} = C, KEY = 'myth-lab', FIRST = 24, ROUND = 10;
  const stage = document.getElementById('ml-stage'), live = document.getElementById('ml-live');
  let M;
  function make(tag, props, ...kids) {
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') e.style.cssText = v; else if (k in e && k !== 'list') e[k] = v; else e.setAttribute(k, v === true ? '' : v);
    }
    e.append(...kids.flat(2).filter((x) => x != null && x !== false && x !== ''));
    return e;
  }
  const button = (text, onclick, main) => make(`button.tc-btn${main ? '.tc-btn-primary' : ''}`, {type: 'button', onclick}, text);
  const cls = (t) => `is-${VERDICTS[t.verdict][0]}`;
  const verdict = (t) => make(`span.ml-verdict.${cls(t)}`, null, make('i', {'aria-hidden': 'true'}, VERDICTS[t.verdict][1]), VERDICTS[t.verdict][2]);
  const plain = (s) => s.replace(/\blook half\b/g, 'practice half');      // the charge sheet's word for it
  const quoted = (c) => `“${c.say}”`;

  // ---------------------------------------------------------------- drawings
  function strip(t, large) {
    const at = (x) => C.place(x, t.tiny), [lo, hi] = t.range.map(at);
    const e = make(`span.ml-strip.${cls(t)}${large ? '.is-large' : ''}`, {'aria-hidden': 'true', style: 'display:block'}, make('u', {style: `left:${lo}%;width:${Math.max(.5, hi - lo)}%`}),
      large && t.look && make('s', {style: `left:${at(t.look[0])}%`}), make('b', {style: `left:${at(t.est)}%`}));
    return e;
  }
  const bigStrip = (t) => make('div', null, strip(t, true), make('p.ml-ends', null, make('span', null, 'The other way round'), make('span', null, `Too small to matter (under ${t.tiny}${C.UNITS[t.unit]})`), make('span', null, 'As they say')),
    make('p.tc-note', {style: 'margin-top:6px'}, `The dot is the result${t.look ? ', the ring what the practice half of the matches said' : ''}, the line where the truth probably lies.`));
  function slices(t) {
    const s = C.slices(t);
    if (!s) return null;
    const grid = () => s.ticks.map((k) => make(`em${s.zero !== null && Math.abs(k.v) < 1e-9 ? '.is-zero' : ''}`, {style: `left:${k.at}%`}));
    const under = [t.by && `By ${plain(t.by)}.`, t.before && 'Rings: the half of the matches where they were named. Dots: the other half.'].filter(Boolean).join(' ');
    return make(`figure.ml-slices.${cls(t)}`, null, make('figcaption', null, t.measure, under && make('small', null, under)),
      s.rows.map((r) => make('div.ml-slice', null, make('span', null, r.name), make('div.ml-plot', null, grid(), make('u', {style: `left:${r.lo}%;width:${Math.max(0, r.hi - r.lo)}%`}),
        r.before !== null && make('s', {style: `left:${r.before}%`}), make('b', {style: `left:${r.at}%`})), make('span', null, r.text, r.before !== null && make('span.tc-vh', null, `, from ${r.beforeText}`)))),
      make('div.ml-slice.ml-axis', {'aria-hidden': 'true'}, make('span'), make('div.ml-plot', null, s.ticks.map((k) => make('span', {style: `left:${k.at}%`}, k.text))), make('span')));
  }

  /** The best-known pairs, beside what the two of them should have made. */
  function known(t) {
    if (!t.pairs) return null;
    const cell = (x, tag = 'td') => make(tag, null, x), one = (x) => x.toFixed(1);
    return make('figure.ml-pairs', null, make('figcaption', null, 'Runs a wicket for the pairs with the most stands', make('small', null, `Due: what the two men’s records, and what they do with others, say they should have made. Luck: how far chance alone moves the gap, 19 times in 20. ${C.lucky(t)}`)),
      make('table', null, make('thead', null, make('tr', null, ['Pair', 'Made', 'Due', 'Luck'].map((x) => make('th', {scope: 'col'}, x)))),
        make('tbody', null, t.pairs.map(([who, , did, due, luck]) => make(`tr${Math.abs(did - due) > luck ? '.is-past' : ''}`, null, make('th', {scope: 'row'}, who), cell(one(did)), cell(one(due)), cell(`±${luck.toFixed(0)}`))))));
  }

  // ---------------------------------------------------------------- one saying in full
  const dialog = make('dialog.ml-dialog', {'aria-labelledby': 'ml-title', onclick: (e) => { if (e.target === dialog) dialog.close(); }, onclose: () => { if (location.hash.startsWith('#say-')) history.replaceState(null, '', location.pathname + location.search); }});
  function evidence(t) {
    return [make('p.ml-lead', null, t.says), bigStrip(t), slices(t), known(t), make('p', null, [C.size(t), M.why(t)].filter(Boolean).join(' ')),
      make('p.tc-note', null, C.range(t), t.look ? ` The practice half of the matches said ${C.signed(t.look[0])}.` : '')];
  }
  function open(c, fmt) {
    const l = c.trials.slice().sort((a, b) => (b.fmt === fmt) - (a.fmt === fmt));
    dialog.replaceChildren(make('div.ml-full', null, make('div.ml-top', null, make('h2', {id: 'ml-title', tabIndex: -1}, quoted(c)), button('Close', () => dialog.close())),
      make('p', null, make('b', null, 'The test. '), plain(c.how)), c.reading && make('p', null, make('b', null, 'Our reading. '), c.reading),
      l.map((t) => make('section.ml-case', null, make('header', null, make('h3', null, FORMATS[t.fmt]), verdict(t)), evidence(t)))));
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    dialog.querySelector('h2').focus({preventScroll: true});
    history.replaceState(null, '', `#say-${c.id}`);
  }
  const opens = (t) => () => open(t.of, t.fmt);

  // ---------------------------------------------------------------- the docket and the costliest beliefs
  function docket() {
    const order = Object.keys(VERDICTS);
    return make('section.ml-docket', {'aria-label': 'The count of verdicts'}, Object.keys(FORMATS).map((f) => make('div.ml-row', null, FORMATS[f], make('div', {'aria-hidden': 'true'},
      M.trials.filter((t) => t.fmt === f).sort((a, b) => order.indexOf(a.verdict) - order.indexOf(b.verdict)).map((t) => make(`button.ml-sq.${cls(t)}`, {type: 'button', tabIndex: -1, title: quoted(t.of), onclick: opens(t)}))))),
      make('div.ml-key', null, order.map((v) => make('span', null, verdict({verdict: v}), ' ', make('b', null, String(M.data.counts[v] || 0))))));
  }
  function costliest() {
    const by = new Map();
    for (const t of M.costly) by.set(t.of, [...(by.get(t.of) || []), t]);
    const row = ([c, l]) => {
      const t = l[0], [big, small] = [C.num(t.win), t.gap ? 'points of win chance between the two' : 'points of win chance given away a match'];
      return make('li', null, make('p.ml-say', null, make('button', {type: 'button', onclick: opens(t)}, quoted(c))), make('p.ml-big', null, big, make('small', null, small)),
        make('p', null, [...new Set(l.map((x) => x.says))].map((says) => `${l.filter((x) => x.says === says).map((x) => FORMATS[x.fmt]).join(' and ')}: ${says}`).join(' ')), c.reading && make('p.tc-note', null, c.reading));
    };
    return make('section.ml-sec', {id: 'costliest'}, make('div', null, make('h2.tc-h2', null, 'The costliest false beliefs'), make('p.tc-p', null, 'Sides plan around these, and the truth is the other way round.')),
      make('ol.ml-cost', null, [...by].map(row)));
  }
  function lists() {                           // after the questions: they give some of the answers away
    const list = (l, tail) => make('ul.ml-list', null, l.map((t) => make('li', null, make('button', {type: 'button', onclick: opens(t)}, make('span', null, t.of.say), make('span', null, tail(t))))));
    const once = (l) => l.filter((t, i) => l.findIndex((x) => x.claim === t.claim) === i);
    const points = (t) => `${FORMATS[t.fmt]}, ${C.num(t.win)}`;
    return make('section.ml-sec', {id: 'sorted'}, make('h2.tc-h2', null, 'What to stop saying, and what to keep'),
      make('div.ml-three', null,
        make('div', null, make('h3', null, 'Heard every match, and backwards'), make('p.tc-note', null, 'The gap or cost in points of win chance.'), list(once(M.heard).slice(0, 6), points)),
        make('div', null, make('h3', null, 'Sides do it, and it buys nothing'), make('p.tc-note', null, 'Any gain is too small to matter.'), list(M.wasted.slice(0, 6), (t) => FORMATS[t.fmt])),
        make('div', null, make('h3', null, 'True, and worth the most'), make('p.tc-note', null, 'Points of win chance in an average match.'), list(once(M.worth).slice(0, 6), points))));
  }

  // ---------------------------------------------------------------- guess first
  const store = {
    get() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } },
    set(v) { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* private window */ } },
  };
  const guess = make('section.tc-card.ml-guess', {id: 'guess', 'aria-label': 'Guess first'});
  let G;                                       // {list, votes: [verdict]}
  function round(seed) { G = {list: M.ask(seed, ROUND), votes: []}; question(); }
  const right = (i) => G.votes[i] === G.list[i].verdict;
  const dots = (now) => make('div.ml-dots', {role: 'img', 'aria-label': `Question ${Math.min(now + 1, ROUND)} of ${ROUND}`}, G.list.map((t, i) => make(`i${i < G.votes.length ? (right(i) ? '.is-right' : '.is-wrong') : i === now ? '.is-now' : ''}`)));
  function question() {
    const i = G.votes.length, t = G.list[i];
    const votes = make('div.ml-votes', null, ANSWERS.map(([v, word]) => make('button', {type: 'button', 'data-v': v, onclick: () => vote(v)}, word)));
    guess.replaceChildren(make('div.tc-card-head', null, make('div', null, make('p.tc-eyebrow', {style: 'margin:0'}, `Guess first · ${i + 1} of ${ROUND}`)), dots(i)),
      make('p.ml-ask', {tabIndex: -1}, quoted(t.of)), make('p.tc-p', null, make('b', null, `In ${FORMATS[t.fmt]}. `), plain(t.of.how)), votes, make('div.ml-answer', {hidden: true}));
  }
  function vote(v) {
    const i = G.votes.length, t = G.list[i];
    G.votes.push(v);
    const ok = right(i), last = G.votes.length === G.list.length;
    for (const b of guess.querySelectorAll('.ml-votes button')) {
      const mine = b.dataset.v === v, answer = b.dataset.v === t.verdict;
      b.disabled = true;
      b.classList.add(`is-${VERDICTS[b.dataset.v][0]}`);
      if (mine) b.classList.add('is-mine');
      if (answer) b.classList.add('is-answer');
      if (mine || answer) b.append(make('small', null, mine && answer ? 'Your guess, and right' : mine ? 'Your guess' : 'The verdict'));
    }
    guess.querySelector('.ml-dots').replaceWith(dots(i));
    const box = guess.querySelector('.ml-answer'), next = button(last ? 'See your score' : 'Next saying', () => { if (last) score(); else question(); guess.scrollIntoView({block: 'start'}); guess.querySelector('.ml-ask,.ml-score').focus({preventScroll: true}); }, true);
    box.hidden = false;
    box.replaceChildren(make('p.ml-lead', null, `${ok ? 'Right.' : 'No.'} ${t.says}`), bigStrip(t), slices(t) || '', make('p', null, [C.size(t), t.of.reading].filter(Boolean).join(' ')), make('div', null, next));
    live.textContent = `${ok ? 'Right' : 'Wrong'}. ${t.says}`;
    next.focus({preventScroll: true});
  }
  function score() {
    const got = G.list.map((t, i) => right(i)), n = got.filter(Boolean).length, all = store.get();
    all.rounds = (all.rounds || 0) + 1; all.right = (all.right || 0) + n; all.best = Math.max(all.best || 0, n);
    store.set(all);
    const fooled = G.list.filter((t, i) => G.votes[i] === 'true' && t.verdict !== 'true').length, doubted = G.list.filter((t, i) => t.verdict === 'true' && G.votes[i] !== 'true').length;
    const said = [n >= 8 ? 'You could commentate.' : n >= 5 ? 'Better than guessing.' : n >= 4 ? 'About what guessing gets.' : 'A coin with three sides would do about as well.',
      fooled ? `You believed ${fooled} that ${fooled === 1 ? 'isn’t' : 'aren’t'} so.` : 'You believed nothing that isn’t so.', doubted ? `You doubted ${doubted} that ${doubted === 1 ? 'is' : 'are'} true.` : ''].filter(Boolean).join(' ');
    const note = make('p.tc-note', {role: 'status'});
    const copy = () => { const text = C.share(got, `${location.origin}${location.pathname}`); (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => { note.textContent = 'Copied.'; }, () => { note.textContent = text; }); };
    guess.replaceChildren(make('div.tc-card-head', null, make('div', null, make('p.tc-eyebrow', {style: 'margin:0'}, 'Your score')), dots(ROUND)), make('p.ml-score', {tabIndex: -1}, `${n} of ${ROUND}`), make('p.tc-p', null, said),
      make('ul.ml-list', null, G.list.map((t, i) => make('li', null, make('button', {type: 'button', onclick: opens(t)}, make('span', null, `${got[i] ? '✓' : '✕'} ${t.of.say}`), make('span', null, `${FORMATS[t.fmt]}: ${VERDICTS[t.verdict][2].toLowerCase()}`))))),
      make('div.ml-go', {style: 'margin:0'}, button('Ten more', () => { round(Date.now()); guess.scrollIntoView({block: 'start'}); guess.querySelector('.ml-ask').focus({preventScroll: true}); }, true), button('Copy my score', copy)), note,
      all.rounds > 1 && make('p.tc-note', null, `${all.right} right of ${all.rounds * ROUND} so far. Best round: ${all.best}.`));
    live.textContent = `${n} of ${ROUND}. ${said}`;
  }

  // ---------------------------------------------------------------- the wall
  function wall() {
    const f = {fmt: '', verdict: '', least: 0, section: '', text: '', sort: ''}, list = make('ul.ml-wall'), count = make('p.tc-note', {role: 'status'}), more = button('', () => { all = true; draw(); });
    let all = false;
    const formats = [['', 'All formats'], ...Object.entries(FORMATS)];
    const seg = make('div.tc-seg', {role: 'group', 'aria-label': 'Format'}, formats.map(([k, n]) => make('button', {type: 'button', 'aria-pressed': String(!k), onclick: (e) => { f.fmt = k; press(seg, e.currentTarget); draw(); }}, n)));
    const press = (box, b) => { for (const x of box.children) x.setAttribute('aria-pressed', String(x === b)); };
    const chips = make('div.ml-chips', {role: 'group', 'aria-label': 'Verdict'}, Object.entries(VERDICTS).map(([v, [c, mark, word]]) => make(`button.is-${c}`, {type: 'button', 'aria-pressed': 'false', 'data-v': v, onclick: (e) => {
      f.verdict = f.verdict === v ? '' : v; press(chips, f.verdict ? e.currentTarget : null); draw(); }}, make('i', {'aria-hidden': 'true'}, mark), word)));
    const pick = (label, key, options) => make('label', null, label, make('select.dash-select', {onchange: (e) => { f[key] = key === 'least' ? +e.target.value : e.target.value; draw(); }}, options.map(([v, n]) => make('option', {value: v}, n))));
    function draw() {
      const l = M.wall(f), trials = l.reduce((n, x) => n + x.trials.length, 0), shown = all ? l : l.slice(0, FIRST);
      count.textContent = `${l.length} ${l.length === 1 ? 'saying' : 'sayings'}, ${trials} ${trials === 1 ? 'trial' : 'trials'}.`;
      list.replaceChildren(...shown.map(({claim, trials: ts}) => make('li', null, make('button.ml-card', {type: 'button', onclick: () => open(claim, ts[0].fmt)}, make('span', null, claim.say),
        make('span.ml-lines', null, ts.map((t) => make('span.ml-line', null, make('span', null, FORMATS[t.fmt]), verdict(t), strip(t))))))));
      if (!l.length) list.append(make('li', null, make('p.ml-none', null, 'Nothing fits. Try another verdict or size.')));
      more.hidden = shown.length === l.length; more.textContent = `Show all ${l.length}`;
    }
    draw();
    return make('section.ml-sec', {id: 'wall'}, make('div', null, make('h2.tc-h2', null, 'Every verdict'), make('p.tc-p', null, 'Tap a saying for the test, the size and the evidence. In the small drawings, right is the way they say, left is the other way, and the grey middle is too small to matter.')),
      make('div.ml-tools', null, seg, pick('How much it matters', 'least', [[0, 'Any size'], [.25, '¼ point of win chance or more'], [1, '1 point or more'], [3, '3 points or more']]),
        pick('About', 'section', [['', 'Everything'], ...Object.entries(M.data.sections)]), pick('Order', 'sort', [['', 'What matters most'], ['section', 'By subject']]),
        make('label', null, 'Find', make('input.tc-search', {type: 'search', placeholder: 'nineties, toss, spin…', oninput: (e) => { f.text = e.target.value; draw(); }}))),
      chips, count, list, more);
  }

  function follow() {
    const c = location.hash.startsWith('#say-') && M.byId[location.hash.slice(5)];
    if (c) open(c); else if (location.hash.length > 1) { const e = document.getElementById(location.hash.slice(1)); if (e) e.scrollIntoView(); }
  }
  fetch(window.MYTHS_DATA).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((data) => {
    M = C.Myths(data);
    stage.replaceChildren(docket(), costliest(), guess, lists(), wall(), dialog);
    round(store.get().rounds ? Date.now() : 1);
    follow();
    window.addEventListener('hashchange', follow);
  }).catch((e) => { stage.replaceChildren(make('p.tc-note', {role: 'alert'}, 'The results didn’t load. Check your connection and reload the page.')); console.error(e); });
})();
