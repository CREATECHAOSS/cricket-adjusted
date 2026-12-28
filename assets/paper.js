/* The Monday Paper: sets an issue from data/paper/ (scripts/paper.py). The newest is in the page as window.PAPER; the rest are fetched when picked. */
(function (root) {
  'use strict';
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const PAGES = {'greatest-matches': 'The Greatest Matches', ledger: 'The Ledger', wtc: 'The Road to the Final', records: 'The Record Book', scout: 'The Scout', player: 'The Player File', 'stat-machine': 'The Stat Machine'};

  function table(s) {
    if (s.rows && s.rows.length) {
      return `<table class="pp-t"><thead><tr><th scope="col"></th><th scope="col">Match</th><th scope="col" class="is-n">We favoured</th></tr></thead><tbody>${s.rows.map(([ok, what, how, said]) =>
        `<tr><td><b>${ok ? 'Right' : 'Wrong'}</b></td><td>${esc(what)}<br>${esc(how)}</td><td class="is-n">${esc(said.replace(/^((?:under |over )?\d+%) (.*)$/, '$2')).replace(/ /g, '&nbsp;').replace(/&nbsp;(?=\S+$)/, ' ')}<br>${esc(said.match(/^(?:under |over )?\d+%/)[0])}</td></tr>`).join('')}</tbody></table>`;
    }
    if (s.moves) {
      return `<table class="pp-t"><thead><tr><th scope="col">Side</th><th scope="col" class="is-n">Before</th><th scope="col" class="is-n">Now</th></tr></thead><tbody>${s.moves.map(([t, a, b]) =>
        `<tr><th scope="row">${esc(t)}</th><td class="is-n">${esc(a)}</td><td class="is-n"><b>${esc(b)}</b></td></tr>`).join('')}</tbody></table>`;
    }
    return '';
  }

  /* How many of six columns each story takes: the lead 4 and its neighbour 2, then rows of three, and a last row of one or two filled out. */
  function widths(stories) {
    const lead = stories.length && stories[0].key === 'lead', n = stories.length, out = stories.map(() => 2);
    let i = 0;
    if (lead) { out[0] = n > 1 ? 4 : 6; i = Math.min(2, n); }
    const left = (n - i) % 3;
    if (left === 2) { out[n - 1] = out[n - 2] = 3; }
    if (left === 1) { if (n - i >= 4) { out.fill(3, n - 4); } else out[n - 1] = 6; }
    return out;
  }

  function set(d) {
    const w = widths(d.stories);
    let at = 0;
    return d.stories.map((s, i) => {
      const edge = at % 6 === 0;
      at += w[i];
      const c = ['pp-s', w[i] >= 4 && s.key === 'lead' ? 'is-lead' : w[i] === 3 ? 'is-half' : w[i] === 6 ? 'is-lead' : '', edge ? 'is-edge' : '', at % 6 === 0 ? 'is-end' : ''].filter(Boolean).join(' ');
      return `<article class="${c}"${w[i] === 6 ? ' style="grid-column:1/-1"' : ''}><small>${esc(s.label)}</small><h2>${esc(s.head)}</h2>${s.text.map((t) => `<p>${esc(t)}</p>`).join('')}${table(s)}${
        s.after && !d.after ? '<p class="pp-late">Odds worked out afterwards, not frozen beforehand.</p>' : ''}<p class="pp-go"><a href="../${esc(s.href)}">${esc(PAGES[s.page])} →</a></p></article>`;
    }).join('');
  }

  const LATE = (d) => `This issue was made on ${d.made.split('-')[2] | 0} December ${d.made.slice(0, 4)}, not at the time. Its odds and chances were worked out afterwards, so none of them counts as a forecast.`;
  if (typeof module !== 'undefined') { module.exports = {set, widths, table, PAGES}; return; }

  const $ = (id) => document.getElementById(id), P = root.PAPER, have = {[P.newest.id]: P.newest};
  let asked = 0;
  function show(d) {
    $('pp-title').textContent = d.title;
    $('pp-notes').textContent = d.notes.join(' ');
    $('pp-after').hidden = !d.after;
    $('pp-after').textContent = d.after ? LATE(d) : '';
    $('pp-grid').innerHTML = set(d);
    $('pp-pick').value = d.id;
  }
  function open() {
    const want = root.location.hash.slice(1), e = P.issues.find((x) => x.id === want) || P.issues[0], me = ++asked;
    if (have[e.id]) { show(have[e.id]); return; }
    fetch(`${P.folder}${e.id}.json?v=${e.print}`).then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then((d) => { have[d.id] = d; if (me === asked) show(d); })
      .catch(() => { if (me === asked) { $('pp-notes').textContent = 'That issue didn’t load. Check your connection and pick it again.'; $('pp-pick').value = ''; } });
  }
  $('pp-pick').innerHTML = P.issues.map((e) => `<option value="${e.id}">${esc(e.title)}${e.after ? ' (made later)' : ''}</option>`).join('');
  $('pp-pick').addEventListener('change', (e) => { if (root.location.hash.slice(1) === e.target.value) open(); else root.location.hash = e.target.value; });
  root.addEventListener('hashchange', open);
  open();
}(typeof window === 'undefined' ? {} : window));
