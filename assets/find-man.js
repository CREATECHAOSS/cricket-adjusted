// The search box for a man, on the home page and The Player File. The list of men (data/player/index.json) is fetched when the box is first used.
(function (root) {
  'use strict';
  const plain = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[’']/g, '');
  const years = (a, b) => (a === b ? `${a}` : `${a}–${b}`);
  /** rows: [name, address, side, first year, last year, short name], the men with most matches first. A man we have only as "JG Bethell" is found by "Jacob Bethell" too. */
  function search(rows, typed, most = 8) {
    const words = plain(typed).split(/[\s.-]+/).filter(Boolean), sure = [], maybe = [];
    if (!words.length) return sure;
    for (const r of rows) {
      const names = plain(`${r[0]} ${r[5] || ''}`).split(/[\s.-]+/);
      if (words.every((w) => names.some((n) => n.startsWith(w)))) { sure.push(r); if (sure.length === most) break; }
      else if (words.length > 1 && maybe.length < most && /^[A-Z]{1,5} /.test(r[0]) && words[0][0] === names[0][0] && words[0].length > 1 && words.slice(1).every((w) => names.slice(1).some((n) => n.startsWith(w)))) maybe.push(r);
    }
    return sure.concat(maybe).slice(0, most);
  }
  const small = (r) => [r[2] || 'T20 leagues', r[3] && years(r[3], r[4])].filter(Boolean).join(', ');
  /** An address: #virat-kohli for one man, #virat-kohli+joe-root for two. */
  const parse = (hash) => { let h = hash.replace(/^#/, ''); try { h = decodeURIComponent(h); } catch (x) { /* as it is */ } return h.split('+').filter((s) => /^[a-z0-9-]+$/.test(s)).slice(0, 2); };

  /** Wires a box: q the input, box its list, load() the men, take(row) what to do with the one chosen. */
  function finder(q, box, load, take) {
    const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
    let rows = null, asked = false, hits = [], at = 0;
    const waiting = (on) => {                                                            // said inside the box: a list with nothing in it would only cover the page
      const around = box.parentElement; q.setAttribute('aria-busy', on); around.classList.toggle('is-waiting', on);
      if (on) { around.style.setProperty('--box-top', `${q.offsetTop}px`); around.style.setProperty('--box-tall', `${q.offsetHeight}px`); }
    };
    const close = () => { waiting(false); box.hidden = true; q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); };
    const show = () => {
      if (!rows && asked !== 'failed') { close(); waiting(true); return; }
      waiting(false);
      box.innerHTML = hits.length ? hits.map((r, n) => `<li role="option" id="${box.id}-${n}" data-i="${n}" aria-selected="${n === at}">${esc(r[0])}<small>${esc(small(r))}</small></li>`).join('') : `<li>${rows ? 'Nobody here by that name. Try his surname.' : 'The list didn’t load. Try again in a moment.'}</li>`;
      box.hidden = false; q.setAttribute('aria-expanded', 'true');
      box.scrollIntoView({block: 'nearest'});                                            // the home page's box sits near the foot of the screen
      if (hits.length) q.setAttribute('aria-activedescendant', `${box.id}-${at}`); else q.removeAttribute('aria-activedescendant');
    };
    const look = () => { hits = rows ? search(rows, q.value) : []; at = 0; if (q.value.trim()) show(); else close(); };
    const ask = () => { if (rows || asked === true) return; asked = true; load().then((got) => { rows = got; if (document.activeElement === q) look(); }).catch(() => { asked = 'failed'; if (q.value.trim()) show(); }); };
    const choose = (n) => { const r = hits[n]; if (!r) return; q.value = ''; hits = []; close(); take(r); };
    q.addEventListener('focus', ask);
    q.addEventListener('input', () => { ask(); look(); });
    q.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); choose(at); } else if (e.key === 'Escape') close();
      else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && hits.length) { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length; show(); }
    });
    box.addEventListener('pointerdown', (e) => e.preventDefault());                    // keep the box in focus, so a list can be scrolled
    box.addEventListener('click', (e) => { const li = e.target.closest('[data-i]'); if (li) choose(+li.dataset.i); });
    q.addEventListener('blur', close);
  }
  root.FindMan = {plain, years, small, search, parse, finder};
  if (typeof module !== 'undefined') module.exports = root.FindMan;
}(typeof window !== 'undefined' ? window : globalThis));
