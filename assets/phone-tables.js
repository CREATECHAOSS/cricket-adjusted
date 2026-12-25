// Ranking tables on a phone: the name stays put on the left and the table slides to the column it is sorted by, which would otherwise be off the screen.
// Works from the header alone (aria-sort), so it doesn't care which script draws the rows.
(function () {
  'use strict';
  const small = window.matchMedia('(max-width: 640px)');
  const css = document.createElement('style');
  css.textContent = [1, 2, 3].map((n) => `.pin-${n} tr > :nth-child(${n})`).reduce((out, cell) => `${out}
${cell}{position:sticky;left:0;z-index:1;background:var(--color-panel);white-space:normal;min-width:92px;max-width:136px;box-shadow:inset 0 -1px 0 var(--color-border-line),7px 0 8px -7px rgb(0 0 0/.35)}
${cell.replace(' tr', ' thead tr')}{z-index:2;background:var(--color-bg)}
${cell.replace(' tr', ' tr.viz-selected')}{background:linear-gradient(var(--accent-soft),var(--accent-soft)),var(--color-panel)}`, '@media (max-width:640px){') + '\n}';
  document.head.append(css);

  function follow(table) {
    const wrap = table.closest('.tc-wrap') || table.parentElement;
    // The column shown, and whether the reader has touched the table since: then it stays where he puts it. Its position alone can't tell,
    // because a table redrawn with fewer rows is narrower for a moment, and the browser pulls it back.
    let done = null, his = false;
    for (const e of ['pointerdown', 'touchstart', 'wheel', 'keydown']) wrap.addEventListener(e, () => { his = true; }, {passive: true});
    function look() {
      const heads = [...table.querySelectorAll('thead tr:last-child > th')];
      const name = heads.findIndex((th) => /^(player|name)$/.test(th.dataset.field || '') || /^(player|batter|bowler|league)\b/i.test(th.textContent.trim()));
      for (const n of [1, 2, 3]) table.classList.toggle(`pin-${n}`, name === n - 1);
      const at = heads.findIndex((th) => th.hasAttribute('aria-sort') && th.getAttribute('aria-sort') !== 'none');
      if (!small.matches || name < 0 || at < 0 || (at === done && his) || !wrap.clientWidth || !table.tBodies[0] || !table.tBodies[0].rows.length) return;
      done = at; his = false;
      if (at <= name) return;
      // Far enough to show the sorted column, then on to the next column's edge, so the name never covers half a figure.
      // Measured from the table itself: offsetLeft can count from the page instead.
      const from = table.getBoundingClientRect().left, left = (th) => th.getBoundingClientRect().left - from;
      const need = left(heads[at]) + heads[at].offsetWidth + 10 - wrap.clientWidth, wide = heads[name].offsetWidth;
      const edge = heads.slice(name + 1, at + 1).map((th) => Math.round(left(th) - wide)).find((x) => x >= need);
      wrap.scrollLeft = need <= 0 ? 0 : edge === undefined ? need : edge;
    }
    let due = 0;
    const soon = () => { if (!due) due = requestAnimationFrame(() => { due = 0; look(); }); };
    new MutationObserver(soon).observe(table, {childList: true, subtree: true, attributes: true, attributeFilter: ['aria-sort']});
    // A table in a closed tab has no width until it opens, and its columns widen as rows and fonts arrive.
    if (window.ResizeObserver) { const o = new ResizeObserver(soon); o.observe(wrap); o.observe(table); }
    if (document.fonts) document.fonts.ready.then(soon);
    small.addEventListener('change', soon);
    soon();
  }
  document.querySelectorAll('.tc-table').forEach(follow);
})();
