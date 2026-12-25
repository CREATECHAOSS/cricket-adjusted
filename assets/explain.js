// The "?" explainers shared by the Tests and white-ball pages: one popover (#metric-popover), one set of listeners on
// the document. Two tiers, both opening Explain.set(key, text)'s text: a string, a list of paragraphs, or a function
// returning either, read when it opens.
//  1. A card's "?" circle: <button class="metric-info" data-explain="key">, put after a card title by Explain.cards().
//  2. A quieter cue for a column header, stat tile or toggle, added by Explain.terms(): the label gets a dotted
//     underline (<span class="tip-term" data-explain="key">) and a tiny muted "?" (<button class="tip-q">). Hovering
//     the label opens the explainer, but clicking it still does what it always did (sorts the column, ticks the box);
//     clicking or tapping the tiny "?" opens the explainer and is stopped before a sort or toggle can see it.
// The listeners are delegated and decoration re-runs when the page redraws, so a "?" drawn later (a lazy-loaded group,
// a redrawn table head) works with no wiring of its own, and only one explainer is open at a time.
// Mouse: hover opens it, leaving closes it. Touch: tap opens, tap again closes. Keyboard: focus opens, Escape closes.
(function () {
  const texts = new Map();
  let pop = document.getElementById('metric-popover');
  if (!pop) {
    pop = document.createElement('div');
    pop.className = 'metric-popover'; pop.id = 'metric-popover'; pop.setAttribute('role', 'tooltip'); pop.hidden = true;
    document.body.append(pop);
  }
  let active = null, wasOpen = false;
  const el = (t) => (t instanceof Element ? t : t && t.parentElement) || null;
  // What a pointer is over: a dotted label (with its "?") counts as one target, so moving onto the "?" keeps it open.
  const hoverOf = (t) => { t = el(t); return t && (t.closest('.tip-term[data-explain]') || t.closest('.tip-q[data-explain], .metric-info[data-explain]')); };
  // What a click or focus opens: only the buttons, so a click on a dotted label is left to the label.
  const buttonOf = (t) => { t = el(t); return t && t.closest('.tip-q[data-explain], .metric-info[data-explain]'); };
  const anchorOf = (b) => b.closest('.tip-term[data-explain]') || b;
  const ctl = (a) => (a.matches('button') ? a : a.querySelector('button[data-explain]'));
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

  function hide() {
    pop.hidden = true;
    const b = active && ctl(active);
    if (b) { b.setAttribute('aria-expanded', 'false'); b.removeAttribute('aria-describedby'); }
    active = null;
  }
  // Below the anchor if it fits, else above it, else beside it on the wider side: never on top of the label itself.
  function place(a) {
    const r = a.getBoundingClientRect(), gap = 8, edge = 8;
    const w = pop.offsetWidth, h = pop.offsetHeight, W = document.documentElement.clientWidth || innerWidth, H = innerHeight;
    let left = clamp(r.left, edge, W - w - edge), top;
    if (H - r.bottom - gap - edge >= h) top = r.bottom + gap;
    else if (r.top - gap - edge >= h) top = r.top - gap - h;
    else {
      top = clamp(r.top + r.height / 2 - h / 2, edge, H - h - edge);
      left = W - r.right >= r.left ? Math.min(r.right + gap, W - w - edge) : Math.max(edge, r.left - gap - w);
    }
    pop.style.left = left + 'px'; pop.style.top = top + 'px';
  }
  function show(a) {
    const t = texts.get(a.dataset.explain);
    const body = typeof t === 'function' ? t() : t;
    if (!body) return;
    if (active && active !== a) hide();
    const paras = Array.isArray(body) ? body : [body];
    pop.replaceChildren(...paras.map((s) => { const p = document.createElement('p'); p.textContent = s; return p; }));
    pop.classList.toggle('is-wide', paras.join(' ').length > 600);
    pop.hidden = false;
    active = a;
    const b = ctl(a);
    if (b) { b.setAttribute('aria-expanded', 'true'); b.setAttribute('aria-describedby', pop.id); }
    place(a);
  }

  document.addEventListener('pointerover', (e) => {
    const a = hoverOf(e.target);
    if (a && e.pointerType === 'mouse' && a !== active) show(a);
  });
  document.addEventListener('pointerout', (e) => {
    const a = hoverOf(e.target);
    if (a && e.pointerType === 'mouse' && a === active && !a.contains(e.relatedTarget) && !a.contains(document.activeElement)) hide();
  });
  document.addEventListener('pointerdown', (e) => { const b = buttonOf(e.target); wasOpen = !!b && anchorOf(b) === active; }, true);
  // Capture phase, so a "?" inside a sortable header or a checkbox label is handled before the header or label sees it.
  document.addEventListener('click', (e) => {
    const b = buttonOf(e.target);
    if (!b) { hide(); return; }
    e.preventDefault();
    if (b.classList.contains('tip-q')) e.stopPropagation();
    const a = anchorOf(b);
    // A tap on an open explainer closes it; a mouse click (already opened by hover) or Enter keeps it open.
    if (wasOpen && e.pointerType && e.pointerType !== 'mouse') hide(); else show(a);
    wasOpen = false;
  }, true);
  // Enter or Space on the tiny "?" inside a sortable header must not reach the header's own key handler.
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { hide(); return; }
    if ((e.key === 'Enter' || e.key === ' ') && buttonOf(e.target)?.classList.contains('tip-q')) e.stopPropagation();
  }, true);
  document.addEventListener('focusin', (e) => { const b = buttonOf(e.target); if (b) show(anchorOf(b)); });
  document.addEventListener('focusout', (e) => { const b = buttonOf(e.target); if (b && anchorOf(b) === active) hide(); });
  window.addEventListener('scroll', hide, true);
  window.addEventListener('resize', hide);

  // ---------- decoration ----------
  const cardRules = [], termRules = [];
  // The label text of an element: its own text nodes, trimmed (a checkbox label's text sits beside its <input>).
  const ownText = (n) => [...n.childNodes].filter((c) => c.nodeType === 3).map((c) => c.data).join('').replace(/\s+/g, ' ').trim();
  function cue(key, label) {
    const q = document.createElement('button');
    q.type = 'button'; q.className = 'tip-q'; q.dataset.explain = key; q.textContent = '?';
    q.setAttribute('aria-label', 'Explain ' + label); q.setAttribute('aria-expanded', 'false');
    return q;
  }
  // Wrap a label's text in a dotted term with its tiny "?"; for a button (a toggle) the "?" goes after it instead.
  function decorateTerm(n, key, label) {
    if (n.matches('button, .tc-seg')) {
      if (n.nextElementSibling?.matches('.tip-term.tip-solo')) return;
      const solo = document.createElement('span');
      solo.className = 'tip-term tip-solo'; solo.dataset.explain = key;
      solo.append(cue(key, label));
      if (n.matches('.tc-seg, .av-chip')) {
        const pair = document.createElement('span');
        pair.className = 'tip-pair';
        n.replaceWith(pair); pair.append(n, solo);
      } else n.after(solo);
      return;
    }
    const nodes = [...n.childNodes].filter((c) => c.nodeType === 3 && c.data.trim());
    if (!nodes.length) return;
    const last = nodes[nodes.length - 1], m = last.data.match(/^(\s*)([\s\S]*?)(\s*)$/);
    const term = document.createElement('span');
    term.className = 'tip-term'; term.dataset.explain = key;
    // Every text node but the last joins the term too, so a label split over two text nodes underlines as one.
    nodes.slice(0, -1).forEach((t) => { term.append(t.data.trim() + ' '); t.remove(); });
    term.append(m[2], cue(key, label));
    last.replaceWith(...[m[1], term, m[3]].filter(Boolean));
    // A native tooltip would double up with the explainer.
    if (n.title) n.removeAttribute('title');
  }
  function decorate() {
    cardRules.forEach(([sel, key, label]) => {
      document.querySelectorAll(sel).forEach((h) => {
        if (h.querySelector('.metric-info')) return;
        const b = document.createElement('button');
        b.type = 'button'; b.className = 'metric-info tip-card'; b.dataset.explain = key; b.textContent = '?';
        b.setAttribute('aria-label', 'About ' + (label || h.textContent.trim())); b.setAttribute('aria-expanded', 'false');
        // Glued to the title's last word, so it never starts a line of its own.
        const last = h.lastChild, m = last && last.nodeType === 3 && last.data.match(/^([\s\S]*?)(\S+)\s*$/);
        if (!m) { h.append(b); return; }
        const glue = document.createElement('span');
        glue.className = 'tip-glue'; glue.append(m[2], b);
        last.replaceWith(m[1], glue);
      });
    });
    termRules.forEach(([sel, map]) => {
      document.querySelectorAll(sel).forEach((n) => {
        if (n.querySelector(':scope > .tip-term') || n.closest('.tip-term')) return;
        const label = n.matches('.tc-seg') ? n.getAttribute('aria-label') : n.matches('button') ? n.textContent.trim() : ownText(n);
        const key = typeof map === 'function' ? map(label, n) : map[label];
        if (key && texts.has(key)) decorateTerm(n, key, label);
      });
    });
  }
  let queued = false;
  const later = () => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; decorate(); }); } };
  new MutationObserver(later).observe(document.body, {childList: true, subtree: true});

  const api = {
    set: (key, text) => { texts.set(key, text); later(); },
    hide,
    // cards([[titleSelector, key, text, label?], …]): a "?" circle at the end of each matching title.
    cards: (list) => { list.forEach(([sel, key, text, label]) => { if (text) texts.set(key, text); cardRules.push([sel, key, label]); }); later(); },
    // terms(selector, {label: key} or (label, node) => key): dotted labels with a tiny "?" on each matching node.
    terms: (sel, map) => { termRules.push([sel, map]); later(); }
  };
  window.Explain = api;
  if (window.WB) window.WB.explain = api;
})();
