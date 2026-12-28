// The one search box: a man, two men, a page or topic, or a question. The sorting is SiteSearch.hits; the list of men, the list of pages and
// assets/find-man.js (which looks names up) are fetched when the box is first used.
(function (root) {
  'use strict';
  const SMALL = new Set('a an and the of for in on at to is are was were do does did i me my we our you your this that it its with about any who whos what whats which when where how page pages show find see best greatest'.split(' '));
  const ASKING = /^\s*(who|what|which|when|where|how|did|does|do|is|was|were|has|have|can|will|most|highest|lowest|fewest|best|worst|top)\b|\?\s*$/i;
  const PAIR = /\s+(?:v|vs|versus|against|and|with|or|to)\.?\s+|\s*(?:\+|&|,|\/)\s*/i;

  /** The pages for what was typed, as [page, 2 if a topic is exactly that, else 1], in the menu's order. */
  function pages(F, list, typed) {
    const cut = (s) => F.plain(s).split(/[^a-z0-9]+/).filter(Boolean), all = cut(typed), words = all.filter((w) => !SMALL.has(w));
    if (!words.length) return [];
    const whole = all.join(' '), core = words.join(' '), out = [];
    for (const p of list) {
      const topics = [p[1], ...p[3].split(',')].map((t) => cut(t).join(' ')), any = cut(`${p[1]} ${p[2]} ${p[3]}`);
      if (topics.some((t) => t === whole || t === core || t === `the ${core}`)) out.push([p, 2]);
      else if (words.every((w) => any.some((a) => (w.length > 1 ? a.startsWith(w) : a === w)))) out.push([p, 1]);
    }
    return out.sort((a, b) => b[1] - a[1]);
  }

  /** What to offer, best first: {t: title, s: the small line, u: address}. d: {men: rows of data/player/index.json, pages, rated}. */
  function hits(F, d, typed, most = 8) {
    const t = String(typed).trim(), out = [], add = (h) => { if (!out.some((x) => x.u === h.u)) out.push(h); };
    if (!t) return out;
    const ask = {t: `Ask: ${t}`, s: 'Counted from every ball on record', u: `ask/#q=${encodeURIComponent(t)}`}, two = t.split(PAIR).filter(Boolean), sides = two.length === 2 ? two.map((x) => F.search(d.men, x, 2)) : [];
    if (sides.length && sides.every((x) => x.length)) {                                  // two men
      const pairs = [[0, 0], [0, 1], [1, 0]].map(([i, j]) => [sides[0][i], sides[1][j]]).filter(([a, b]) => a && b && a !== b), can = (r, bit) => (d.at || (d.at = new Map(d.men.map((m, i) => [m[1], +d.rated[i]])))).get(r[1]) & bit;
      pairs.slice(0, 1).forEach(([a, b]) => {
        if (can(a, 1) && can(b, 2)) add({t: `${a[0]} facing ${b[0]}`, s: 'How it would go, on The Rivalry Engine', u: `rivalry/#${a[1]}+${b[1]}`});
        add({t: `${a[0]} and ${b[0]}`, s: 'Side by side, on The Player File', u: `player/#${a[1]}+${b[1]}`});
        if (can(b, 1) && can(a, 2)) add({t: `${b[0]} facing ${a[0]}`, s: 'How it would go, on The Rivalry Engine', u: `rivalry/#${b[1]}+${a[1]}`});
      });
      pairs.slice(1).forEach(([a, b]) => add({t: `${a[0]} and ${b[0]}`, s: 'Side by side, on The Player File', u: `player/#${a[1]}+${b[1]}`}));
      add(ask);
    }
    const words = F.plain(t).split(/[\s.-]+/).filter(Boolean), men = F.search(d.men, t, 6).map((r) => ({t: r[0], s: F.small(r), u: `player/#${r[1]}`, sure: words.every((w) => F.plain(r[0]).split(/[\s.-]+/).includes(w))}));
    const found = pages(F, d.pages, t), page = ([p]) => ({t: p[1], s: p[2], u: `${p[0]}/`});
    const asking = ASKING.test(t) && words.length > 2;
    men.filter((m) => m.sure).forEach(add);
    found.filter((x) => x[1] === 2).slice(0, 4).map(page).forEach(add);
    if (asking) add(ask);
    men.forEach(add);
    found.slice(0, 5).map(page).forEach(add);
    const list = out.filter((h) => h !== ask), at = out.indexOf(ask), cut = list.slice(0, most - 1);
    cut.splice(at < 0 ? cut.length : Math.min(at, cut.length), 0, ask);                 // a question can always be asked
    return cut;
  }

  /** Wires the box. Until its lists have come, or if they don't, the words typed can still go to Ask Cricket. */
  function wire(form) {
    const q = form.querySelector('input'), box = form.querySelector('ul'), base = form.dataset.root, esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
    let d = null, state = '', list = [], at = 0, enter = false;
    const json = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
    const finder = () => (root.FindMan ? Promise.resolve() : new Promise((ok, no) => { const s = document.createElement('script'); s.src = form.dataset.finder; s.onload = ok; s.onerror = no; document.head.append(s); }));
    const load = () => {
      if (state === 'asked' || d) return;
      state = 'asked';
      Promise.all([json(form.dataset.men), json(form.dataset.pages), finder()]).then(([men, p]) => { d = {men, pages: p.pages, rated: p.rated}; }).catch(() => { state = 'failed'; }).then(() => { if (document.activeElement === q) look(); if (enter) go(0); });
    };
    const shut = () => { box.hidden = true; q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); };
    const draw = () => {
      if (!list.length) { shut(); return; }
      box.innerHTML = list.map((h, i) => `<li role="option" id="${box.id}-${i}" data-i="${i}" aria-selected="${i === at}">${esc(h.t)}<small>${esc(h.s)}</small></li>`).join('');
      box.hidden = false; q.setAttribute('aria-expanded', 'true'); q.setAttribute('aria-activedescendant', `${box.id}-${at}`);
    };
    const look = () => {
      const t = q.value.trim();
      at = 0; list = !t ? [] : d ? hits(root.FindMan, d, t) : [{t: `Ask: ${t}`, s: state === 'failed' ? 'The names didn’t load, but you can still ask' : 'Looking for players and pages…', u: `ask/#q=${encodeURIComponent(t)}`}];
      draw();
    };
    const go = (i) => { const h = list[i]; enter = false; if (!h) return; shut(); q.blur(); const url = new URL(base + h.u, location.href), same = url.pathname === location.pathname && url.hash; q.value = ''; list = []; location.href = url.href; if (same) root.scrollTo(0, 0); };
    q.addEventListener('focus', load);
    q.addEventListener('input', () => { enter = false; load(); look(); });
    q.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') shut();
      else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && list.length) { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : list.length - 1)) % list.length; draw(); }
    });
    form.addEventListener('submit', (e) => { e.preventDefault(); if (!list.length) look(); if (!d && state === 'asked') enter = true; else go(at); });          // Enter before the lists have come waits for them
    box.addEventListener('pointerdown', (e) => e.preventDefault());
    box.addEventListener('click', (e) => { const li = e.target.closest('[data-i]'); if (li) go(+li.dataset.i); });
    q.addEventListener('blur', shut);
  }
  root.SiteSearch = {hits, pages};
  if (typeof module !== 'undefined') module.exports = root.SiteSearch;
  else document.querySelectorAll('form[data-root]').forEach(wire);
}(typeof window !== 'undefined' ? window : globalThis));
