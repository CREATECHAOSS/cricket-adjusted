// The clubhouse as a card on The Draft's page: a button that opens the 3D room (assets/clubhouse.mjs, fetched only then), a button for each
// thing in it, and the same things as a plain list for anybody without 3D. What is in it comes from assets/clubhouse-plan.js.
(function (root) {
  'use strict';
  const CSS = `.ch-box{position:relative;height:clamp(320px,62vh,560px);border-radius:12px;overflow:hidden;background:#1d1a17;color:#fff}.ch-box[hidden]{display:none}
.ch-box canvas{display:block;width:100%;height:100%;cursor:grab;touch-action:pan-y}
.ch-box p{position:absolute;inset:0;display:grid;place-items:center;margin:0;font-size:15px}.ch-box canvas~p{display:none}
.ch-things{display:flex;flex-wrap:wrap;gap:6px}.ch-things[hidden]{display:none}.ch-things button{min-height:36px}.ch-things button[aria-pressed=true]{outline:2px solid currentColor;outline-offset:-2px}
.ch-say{min-height:3em}.ch-list{display:grid;gap:12px;margin:12px 0 0;padding:0;list-style:none}.ch-list ul{margin:4px 0 0;padding-left:20px}.ch-list b{display:block}`;

  // kit: {make, C, L, career(), draw nothing itself}. Returns the card, or null for a season that isn't part of a career.
  root.ClubhouseCard = function ({make, C, L, career}) {
    const c = career();
    if (c.season.real || !root.CLUBHOUSE) return null;
    if (!document.getElementById('ch-css')) { const s = document.createElement('style'); s.id = 'ch-css'; s.textContent = CSS; document.head.append(s); }
    const plan = root.ClubhousePlan.plan(C, L, c), calm = matchMedia('(prefers-reduced-motion: reduce)').matches, url = (f) => new URL(f, document.baseURI).href;
    let room = null, opening = false;
    // The first of the thing's places on the page that is there now.
    const target = (t) => t.go.map((id) => document.getElementById(id)).find(Boolean);
    const see = (t) => { const to = target(t); if (!to) return; to.scrollIntoView({behavior: calm ? 'auto' : 'smooth', block: 'start'}); const h = to.querySelector('h2, h3') || to; h.tabIndex = -1; h.focus({preventScroll: true}); };
    const link = (t) => (target(t) ? make('button.tc-btn.tc-btn-ghost', {type: 'button', onclick: () => see(t)}, 'See it on the page') : null);
    const words = (t) => [make('b', null, t.title), t.say, t.more.length ? make('ul', null, t.more.map((x) => make('li', null, x))) : null];

    const box = make('div.ch-box', {hidden: true}, make('p', null, 'Opening the clubhouse…')), say = make('div.tc-p.ch-say', {role: 'status', hidden: true});
    const list = make('ul.ch-list', null, plan.things.map((t) => make('li', null, words(t)))), plain = make('details', {open: calm}, make('summary', null, 'What is in the clubhouse'), list);
    const chips = plan.things.map((t) => make('button.tc-btn', {type: 'button', 'aria-pressed': 'false', onclick: () => { const on = chosen === t.id; choose(on ? null : t.id); if (room) room.go(on ? null : t.id); }}, t.title));
    const things = make('div.ch-things', {hidden: true, role: 'group', 'aria-label': 'Things in the clubhouse'}, chips);
    let chosen = null;
    function choose(id) {
      chosen = id; const t = plan.things.find((x) => x.id === id);
      chips.forEach((b, i) => b.setAttribute('aria-pressed', String(plan.things[i].id === id)));
      say.replaceChildren(...(t ? [...words(t), link(t)] : ['Drag to look round. Tap anything to go up to it.']).filter(Boolean));
    }
    function shut(sorry) {
      if (room) room.close(); room = null; opening = false; box.hidden = things.hidden = say.hidden = true; door.textContent = 'Step inside';
      if (sorry) { plain.open = true; note.textContent = 'The 3D room won’t open in this browser. Here is what is in it.'; }
    }
    const door = make('button.tc-btn', {type: 'button', 'data-key': 'clubhouse', onclick: async () => {
      if (room || opening) { shut(); return; }
      const mine = opening = {}; box.hidden = things.hidden = say.hidden = false; door.textContent = 'Leave the clubhouse'; choose(null);
      try {
        const m = await import(url(root.CLUBHOUSE)), r = opening === mine && box.isConnected ? await m.mount(box, url(root.STADIUM.three), plan, {chosen: choose, lost: () => shut(true)}) : null;
        if (opening !== mine || !box.isConnected) { if (r) r.close(); return; }
        room = r; if (chosen) room.go(chosen);
      } catch (e) { console.warn(e); if (opening === mine) shut(true); }
    }}, 'Step inside');
    const note = make('p.tc-p', null, plan.bare ? 'A bare room with one bench. It fills up as you win things, set records and say goodbye to players.' : 'Your career in one room: the cups, the shirts, the records and the owner’s letter.');
    return make('section.tc-card', {id: 'df-clubhouse'}, make('h3.tc-h3', null, 'The clubhouse'), note, make('div.df-row', null, door), box, things, say, plain);
  };
})(window);
