// The white-ball page's "?" explainers: one popover, one set of listeners on the document.
// A button with class "metric-info" and data-explain="key" opens WB.explain.set(key, text)'s text: a string, a list
// of paragraphs, or a function returning either, read when it opens. The listeners are delegated, so a "?" drawn later
// (a lazy-loaded group, a redrawn table head) works with no wiring of its own, and only one explainer is open at a time.
// Mouse: hover opens it, leaving closes it. Touch: tap opens, tap again closes. Keyboard: focus opens, Escape closes.
(function () {
  const texts = new Map();
  const pop = document.createElement('div');
  pop.className = 'metric-popover'; pop.id = 'metric-popover'; pop.setAttribute('role', 'tooltip'); pop.hidden = true;
  document.body.append(pop);
  let active = null, wasOpen = false;
  const buttonOf = (t) => (t instanceof Element ? t.closest('.metric-info[data-explain]') : null);
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

  function hide() {
    pop.hidden = true;
    if (active) { active.setAttribute('aria-expanded', 'false'); active.removeAttribute('aria-describedby'); }
    active = null;
  }
  // Below the button if it fits, else above it, else beside it on the wider side: never on top of the "?" itself.
  function place(b) {
    const r = b.getBoundingClientRect(), gap = 8, edge = 8;
    const w = pop.offsetWidth, h = pop.offsetHeight, W = innerWidth, H = innerHeight;
    let left = clamp(r.left, edge, W - w - edge), top;
    if (H - r.bottom - gap - edge >= h) top = r.bottom + gap;
    else if (r.top - gap - edge >= h) top = r.top - gap - h;
    else {
      top = clamp(r.top + r.height / 2 - h / 2, edge, H - h - edge);
      left = W - r.right >= r.left ? Math.min(r.right + gap, W - w - edge) : Math.max(edge, r.left - gap - w);
    }
    pop.style.left = left + 'px'; pop.style.top = top + 'px';
  }
  function show(b) {
    const t = texts.get(b.dataset.explain);
    const body = typeof t === 'function' ? t() : t;
    if (!body) return;
    if (active && active !== b) hide();
    const paras = Array.isArray(body) ? body : [body];
    pop.replaceChildren(...paras.map((s) => { const p = document.createElement('p'); p.textContent = s; return p; }));
    pop.classList.toggle('is-wide', paras.join(' ').length > 600);
    pop.hidden = false;
    active = b;
    b.setAttribute('aria-expanded', 'true'); b.setAttribute('aria-describedby', pop.id);
    place(b);
  }

  document.addEventListener('pointerover', (e) => {
    const b = buttonOf(e.target);
    if (b && e.pointerType === 'mouse' && b !== active) show(b);
  });
  document.addEventListener('pointerout', (e) => {
    const b = buttonOf(e.target);
    if (b && e.pointerType === 'mouse' && b === active && !b.contains(e.relatedTarget) && document.activeElement !== b) hide();
  });
  document.addEventListener('pointerdown', (e) => { const b = buttonOf(e.target); wasOpen = !!b && b === active; });
  document.addEventListener('click', (e) => {
    const b = buttonOf(e.target);
    if (!b) { hide(); return; }
    e.preventDefault();
    // A tap on an open explainer closes it; a mouse click (already opened by hover) or Enter keeps it open.
    if (wasOpen && e.pointerType && e.pointerType !== 'mouse') hide(); else show(b);
    wasOpen = false;
  });
  document.addEventListener('focusin', (e) => { const b = buttonOf(e.target); if (b) show(b); });
  document.addEventListener('focusout', (e) => { if (buttonOf(e.target) === active && active) hide(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hide(); });
  window.addEventListener('scroll', hide, true);
  window.addEventListener('resize', hide);

  window.WB.explain = {set: (key, text) => texts.set(key, text), hide};
})();
