// "More on him": under a player's name, links to the same man on the other pages that know him. Who is who comes from
// data/players/links.json (scripts/player_links.py; each page gets only its own men, scripts/page_files.py), which leaves out anybody it can't place for certain. The row follows the page's own
// player: it watches the box his name is drawn in, so the page's script doesn't have to know about it.
(function (root) {
  'use strict';
  const NAME = 0, SHORT = 1, WINS = 2, PICKS = 3, TESTS = 4, LAB = 5, BOWLS = 6, BATS = 7, CAREER = 8, TWIN = 9, LOST = 10, SCOUT = 11, FILE = 12, LABEL = {IPL: 'IPL', T20I: 'T20Is', ODI: 'ODIs'}, e = encodeURIComponent;
  // how each page says who it's showing: its own address for him where it has one, his name where names there are never shared
  const SAME = {
    player: (r, who) => !!r[FILE] && r[FILE] === who, wins: (r, who) => r[WINS] === who, selectors: (r, who) => !!r[PICKS] && r[PICKS].split('/')[1] === who,
    tests: (r, who) => !!r[TESTS] && r[SHORT] === who, 'white-ball': (r, who) => !!r[LAB] && r[SHORT] === who,
    'one-cricket': (r, who) => !!r[BOWLS] && r[SHORT] === who, 'getting-in': (r, who) => !!r[BATS] && r[SHORT] === who,
    twins: (r, who) => !!r[TWIN] && r[TWIN].split('/')[1] === who,
    'lost-years': (r, who) => !!r[LOST] && r[LOST] === who,
    scout: (r, who) => !!r[SCOUT] && r[SCOUT] === who,
    careers: (r, who) => !!r[CAREER] && r[CAREER].some((c) => c.join('|') === who),
  };
  function links(rows, page, who) {
    const same = rows.filter((r) => SAME[page](r, who));
    if (same.length !== 1) return [];
    const r = same[0], out = [], add = (key, href, text) => { if (key !== page) out.push({page: key, href: `../${key}/${href}`, text}); };
    if (r[FILE]) add('player', `#${r[FILE]}`, 'Everything on him');
    if (r[WINS]) add('wins', `#${r[WINS]}`, 'Matches he won');
    if (r[CAREER]) add('careers', `?f=${r[CAREER][0][0]}&p=${e(r[CAREER][0][1])}`, 'His career forecast');
    if (r[TWIN]) add('twins', `#${r[TWIN]}`, 'Who he plays like');
    if (r[TESTS]) add('tests', `?player=${e(r[SHORT])}&role=${r[TESTS]}#player`, 'His Tests in detail');
    if (r[LAB]) add('white-ball', `?player=${e(r[SHORT])}&role=${r[LAB][0]}&format=${r[LAB][1]}#player`, `His ${LABEL[r[LAB][1]]} in detail`);
    if (r[BOWLS]) add('one-cricket', `?p=${e(r[SHORT])}`, 'How he’d bowl in any format');
    if (r[BATS]) add('getting-in', `?p=${e(r[SHORT])}`, 'How hard he is to get out');
    if (r[PICKS]) add('selectors', `#${r[PICKS]}`, 'When he was picked');
    if (r[SCOUT]) add('scout', `#${r[SCOUT]}`, 'Was he tipped to last?');
    if (r[LOST]) add('lost-years', `#${r[LOST]}`, 'The years he missed');
    return out;
  }
  if (typeof module !== 'undefined') { module.exports = {links}; return; }

  const doc = root.document, $ = (s) => doc.querySelector(s), said = (s) => { const n = $(s); return n ? n.textContent.trim() : ''; }, slug = () => ($('.wn-name[data-slug]') || {dataset: {}}).dataset.slug;
  const PAGES = {        // the box to watch, who is in it, and what the row goes after
    wins: ['#wn-man', slug, () => $('#wn-man .wn-name')],
    twins: ['#tw-man', () => $('#tw-man').dataset.man, () => $('#tw-about')],
    scout: ['#sc-man', () => $('#sc-man').dataset.man, () => $('#sc-about')],
    careers: ['#cf-man', () => { const f = $('#cf-format [aria-pressed="true"]'); return f && `${f.dataset.f}|${said('#cf-name')}`; }, () => $('#cf-about')],
    'one-cricket': ['#oc-man', () => said('#oc-name'), () => $('#oc-about')],
    'getting-in': ['#gi-man', () => said('#gi-name'), () => $('#gi-about')],
    'lost-years': ['#ly-man', () => $('#ly-man').dataset.man, () => $('#ly-about')],
    selectors: ['#sl-man', () => $('#sl-man').dataset.man, () => $('#sl-man .sl-head')],
    tests: ['#player-spotlight', () => said('.viz-spotlight-name'), () => $('#player-spotlight [data-draw="spotlight"]')],
    'white-ball': ['#player-hub', () => (root.WB && root.WB.hubName ? root.WB.hubName() : ''), () => $('#player-hub [data-draw="hub_head"]')],
  };
  const page = doc.currentScript.dataset.page, [watch, who, after] = PAGES[page], box = $(watch);
  const row = doc.createElement('nav');
  row.className = 'more-him'; row.setAttribute('aria-label', 'More on him');
  let rows = null, shown = null, due = false;
  function draw() {
    due = false;
    const him = who() || '', spot = after();
    if (him !== shown) {
      shown = him;
      row.replaceChildren(...links(rows, page, him).map((l) => { const a = doc.createElement('a'); a.href = l.href; a.textContent = l.text; return a; }));
      if (row.firstChild) { const b = doc.createElement('b'); b.textContent = 'More on him'; row.prepend(b); }
    }
    if (!row.firstChild || !spot) row.remove();
    else if (spot.nextSibling !== row) spot.after(row);
  }
  fetch(doc.currentScript.dataset.links).then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then((got) => {
    rows = got.map((r) => (r[FILE] === 1 ? [...r.slice(0, FILE), r[WINS]] : r)); draw();
    new MutationObserver(() => { if (!due) { due = true; requestAnimationFrame(draw); } }).observe(box, {childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['data-man', 'data-slug']});
  }).catch(() => { /* no row: the page is whole without it */ });
}(this));
