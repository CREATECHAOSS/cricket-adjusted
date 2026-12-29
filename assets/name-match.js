// The Name That Match page. assets/name-match-core.js knows the rules; window.NAME_MATCH is the address of the matches, and ends with the version of the lines.
(function () {
  'use strict';
  const C = NameMatchCore, KEY = 'name-that-match', $ = (id) => document.getElementById(id), stage = $('nm-stage'), live = $('nm-live');
  let w, G, asked = 0;                  // G: {id, no (the day, or null), tries: [{sides, year}], won, quit, P (the line), rec}
  const seen = [];                      // endless: the last ones, not to be drawn again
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
  const show = (...kids) => stage.replaceChildren(...kids.filter((x) => x != null && x !== false));
  const button = (text, onclick, main) => make(`button.tc-btn${main ? '.tc-btn-primary' : ''}`, {type: 'button', onclick}, text);
  const store = {
    get() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } },
    set(v) { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* private window: it still plays */ } },
  };
  const now = () => C.dayNo(w.first, C.iso(new Date())), over = () => G.won || G.quit || G.tries.length >= C.GUESSES;
  const date = (d) => new Date(d).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});

  /* The picture: the first side's chance fills from the foot, the second's from the top, and any gap is the draw. */
  function chart() {
    const small = window.innerWidth < 720, W = small ? 360 : 1080, H = small ? 250 : 330, L = small ? 30 : 42, B = 26, T = 6, n = G.P.length - 1, m = w.matches[G.id], done = over();
    const X = (i) => (L + (W - L - 2) * i / n).toFixed(1), Y = (v) => (T + (H - T - B) * (1 - v / 100)).toFixed(1);
    const low = G.P.map((p, i) => `${X(i)} ${Y(p.a)}`).join('L'), high = G.P.map((p, i) => `${X(i)} ${Y(100 - p.b)}`).join('L'), who = done ? m.sides : ['The side batting first', 'The side batting second'];
    const box = make('figure.nm-fig', null), pic = make('div', null);
    pic.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-labelledby="nm-alt"><title id="nm-alt">Each side’s chance of winning, from the first ball to the last. Described in words below.</title>`
      + `<path d="M${X(0)} ${Y(0)}L${low}L${X(n)} ${Y(0)}Z" fill="var(--accent)" opacity=".3"/><path d="M${X(0)} ${Y(100)}L${high}L${X(n)} ${Y(100)}Z" fill="var(--series-2)" opacity=".34"/>`
      + `<path d="M${low}" fill="none" stroke="var(--accent)" stroke-width="2"/><path d="M${high}" fill="none" stroke="var(--series-2)" stroke-width="2"/>`
      + `<line x1="${L}" x2="${W}" y1="${Y(50)}" y2="${Y(50)}" stroke="var(--color-fg-muted)" stroke-dasharray="3 5" opacity=".6"/>`
      + [0, 50, 100].map((v) => `<text x="${L - 5}" y="${+Y(v) + (v === 100 ? 11 : 4)}" text-anchor="end">${v}${small ? '' : '%'}</text>`).join('')
      + `<text x="${L}" y="${H - 6}">First ball</text><text x="${W - 2}" y="${H - 6}" text-anchor="end">Last ball</text></svg>`;
    box.append(pic, make('figcaption', null, make('span.nm-key.is-a', null, make('i', {'aria-hidden': 'true'}), `${who[0]}, up from the foot`), make('span.nm-key.is-b', null, make('i', {'aria-hidden': 'true'}), `${who[1]}, down from the top`), make('span.nm-key', null, 'A gap between them is the draw')),
      make('details', null, make('summary', null, 'The line in words'), make('p', null, C.words(G.P))));
    return box;
  }
  const clues = (n) => (n ? make('section', null, make('h2.tc-h3', null, 'Clues'), make('ol.nm-clues', null, w.matches[G.id].clues.slice(0, n).map((x) => make('li', null, x)))) : null);

  function form() {
    const last = G.tries[G.tries.length - 1], group = (name, l) => make('optgroup', {label: name}, l.map((t) => make('option', {value: t}, w.say(t))));
    const side = (label, k) => {
      const s = make('select', {id: `nm-side-${k}`}, make('option', {value: ''}, 'Choose'), group('Countries', w.lands), group('IPL', w.clubs));
      if (last) s.value = last.sides[k];
      return [make('label', null, label, s), s];
    };
    const [la, a] = side('One side', 0), [lb, b] = side('The other side', 1), y = make('select', {id: 'nm-year'}, make('option', {value: ''}, 'Choose'));
    for (let k = w.years[1]; k >= w.years[0]; k--) y.append(make('option', {value: String(k)}, String(k)));
    if (last) y.value = String(last.year);
    const say = make('p.nm-bad', {role: 'alert'});
    const go = (e) => {
      e.preventDefault();
      const same = G.tries.some((t) => String([...t.sides].sort()) === String([a.value, b.value].sort()) && t.year === +y.value);
      say.textContent = !a.value || !b.value || !y.value ? 'Choose two sides and a year.' : a.value === b.value ? 'Choose two different sides.'
        : w.lands.includes(a.value) !== w.lands.includes(b.value) ? 'A country and an IPL side never meet. Choose two of a kind.' : same ? 'You have tried that one.' : '';
      if (!say.textContent) answer([a.value, b.value], +y.value);
    };
    return make('form.nm-form', {onsubmit: go}, la, lb, make('label', null, 'Year, give or take one', y), make('button.tc-btn.tc-btn-primary', {type: 'submit'}, `Guess ${G.tries.length + 1} of ${C.GUESSES}`), say);
  }
  function play(note) {
    if (over()) { ending(); return; }
    const n = G.tries.length;
    show(make('p.tc-note', null, `${G.no ? `Number ${G.no}. ` : 'Endless play. '}Which match is this?`), chart(), note && make('p.nm-bad', null, note), clues(n), form(),
      make('div.nm-row', null, button('Give up and see', () => { G.quit = true; keep(); ending(true); }), !G.no && button('Another match', endless)));
    if (note) live.textContent = `${note} A new clue: ${w.matches[G.id].clues[n - 1]}`;
  }
  function answer(sides, year) {
    if (G.no && G.no !== now()) { today(); return; }                  // left open past midnight
    const r = C.guess(w, G.id, sides, year);
    G.tries.push({sides, year}); G.won = r.done;
    keep();
    if (over()) { ending(true); return; }
    play(`Not ${sides.map(w.say).join(' v ')}, ${year}. ${C.told(w, r)}`);
    const f = $('nm-side-0'); if (f) f.focus({preventScroll: true});
  }

  /* 'BA Stokes hits TA Boult for 6' */
  const ball = (b) => (b[5] ? `${b[6]} ${b[5] === 'run out' ? 'is run out' : `is out to ${b[2]}`}` : b[3] ? `${b[1]} takes ${b[3]} off ${b[2]}` : b[4] ? `${b[4]} extra${b[4] > 1 ? 's' : ''} off ${b[2]}` : `${b[2]} gives ${b[1]} nothing`);
  function story() {
    const m = w.matches[G.id], [a, b] = m.sides, winner = m.won < 2 ? m.sides[m.won] : null, loser = winner && m.sides[1 - m.won], big = G.rec.big[0], who = winner || (m.g === 'TEST' ? a : b), p = (v) => C.pct(v).replace('near certainty', 'over 99%').replace('almost nothing', 'under 1%');
    return [make('p', null, make('b', null, `${m.result}. `), `${m.event ? `${m.event}${m.round ? ` ${m.round}` : ''}, ` : ''}${m.clues[1].slice(10, -1)}, ${date(m.date)}.`),
      make('p', null, `${m.stars.join('. ')}.`),
      winner && make('p', null, `At their worst ${winner} had a ${p(m.low / 10)} chance.${m.last >= 50 ? ` ${loser} still had ${p(m.last / 10)} before the last ball${m.g === 'TEST' ? ', of a win or a draw' : ''}.` : ''}`),
      big && make('p', null, `The ball that ${winner ? 'did most for them' : 'moved it most'}: ${ball(big)}, and ${who} go from ${p(big[7])} to ${p(big[8])}.`)];
  }
  function ending(jump) {
    const m = w.matches[G.id], n = G.tries.length, r = store.get().record || {}, note = make('p', {role: 'status'}), text = G.no && C.share(G.no, n, G.won, `${location.origin}${location.pathname}`), last = G.tries[n - 1];
    const head = G.won ? (n === 1 ? 'First time' : `Named in ${n}`) : 'It was this one', near = G.won && !C.guess(w, G.id, last.sides, last.year).exact;
    const copy = () => (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => { note.textContent = 'Copied. It doesn’t say which match.'; },
      () => { note.replaceChildren(make('textarea', {readOnly: true, rows: 3, value: text, 'aria-label': 'Your result, to copy'})); note.firstChild.select(); });
    const box = make('section.nm-end', {tabIndex: -1, 'aria-label': 'The answer'}, make('p', null, head), make('h2', null, `${m.sides.join(' v ')}, ${m.date.slice(0, 4)}`), near && make('p', null, 'A year out, and near enough.'), story(),
      make('p', null, make('a', {href: `../greatest-matches/?m=${G.id}`}, 'See every ball of it on The Greatest Matches')),
      G.no && make('p', null, `Days in a row: ${r.days || 0}. Named: ${r.won || 0} of ${r.played || 0}. First time: ${r.first || 0}. The next one comes at midnight.`),
      make('div.nm-row', null, G.no && button('Copy my result', copy, true), button(G.no ? 'Play another, any match' : 'Another match', endless, !G.no)), note);
    show(box, chart(), clues(m.clues.length));
    if (jump) { live.textContent = `${head}. ${m.sides.join(' v ')}, ${m.date.slice(0, 4)}. ${m.result}.`; box.focus({preventScroll: true}); box.scrollIntoView({block: 'nearest'}); }
  }

  const tabs = (day) => { $('nm-today').setAttribute('aria-pressed', String(day)); $('nm-endless').setAttribute('aria-pressed', String(!day)); };
  function keep() {
    if (!G.no) return;
    const all = store.get();
    all.day = {no: G.no, id: G.id, tries: G.tries, won: G.won, quit: G.quit};
    if (over()) all.record = C.tally(all.record, G.no, G.won, G.tries.length);
    store.set(all);
  }
  async function load(id, no, was) {
    const mine = ++asked, m = w.matches[id], [, mid] = id.split('-');
    show(make('p.tc-note', null, 'Drawing the line…'));
    try {
      const file = await get(`../data/greatest-matches/${C.file(w, id)}.json${window.NAME_MATCH[1]}`);
      if (mine !== asked) return;
      if (!file[mid]) throw new Error(`no line for ${id}`);
      G = {id, no, tries: [], won: false, quit: false, rec: file[mid], P: C.line(file[mid], m.g === 'TEST', m.won), ...was};
      if (over()) ending(); else play();
    } catch (err) {
      if (mine !== asked) return;
      console.error(err);
      show(make('p.tc-note', null, 'The line couldn’t be loaded. '), button('Try again', () => load(id, no, was), true));
    }
  }
  function today() {
    tabs(true);
    const no = now(), id = C.ofDay(w, no), was = store.get().day;
    return load(id, no, was && was.no === no && was.id === id ? {tries: was.tries, won: was.won, quit: was.quit} : {});
  }
  function endless() {
    tabs(false);
    const id = C.any(w, now(), Math.random, seen);
    seen.push(id); if (seen.length > 60) seen.shift();
    return load(id, null, {});
  }
  const get = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(`${r.status}`); return r.json(); });
  get(window.NAME_MATCH[0]).then((d) => {
    w = C.open(d);
    $('nm-today').addEventListener('click', today);
    $('nm-endless').addEventListener('click', endless);
    return location.hash === '#endless' ? endless() : today();
  }).catch((err) => {
    console.error(err);
    show(make('p.tc-note', null, 'The matches couldn’t be loaded. '), button('Try again', () => location.reload(), true));
  });
})();
