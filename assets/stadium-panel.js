// The 3D stadium as a box a page can show. Nothing 3D is fetched until open() is called. Used by assets/draft.js, assets/replay.js and assets/home.js.
(function () {
  'use strict';
  const CSS = `.st{position:relative;aspect-ratio:16/9;max-height:78vh;width:100%;border-radius:12px;overflow:hidden;background:#0b1430;color:#fff;isolation:isolate}
.st canvas{position:absolute;inset:0;width:100%;height:100%;display:block}
.st-bar{position:absolute;z-index:2;right:10px;top:10px;display:flex;flex-wrap:wrap;justify-content:flex-end;gap:6px}
.st .st-bar button{min-height:36px;padding:0 13px;border:1px solid rgb(255 255 255/.28);border-radius:999px;background:rgb(8 14 34/.66);color:#fff;font:600 13px/1 var(--font-anthropic-sans,system-ui,sans-serif);cursor:pointer}
.st .st-bar button[aria-pressed=true]{background:#fff;color:#0b1430}
.st .st-bar button:focus-visible{outline:3px solid #ffb27a;outline-offset:2px}
.st-say{position:absolute;z-index:2;left:12px;right:12px;bottom:12px;margin:0;pointer-events:none;display:flex}
.st-say span{padding:8px 14px;border-radius:9px;background:rgb(8 14 34/.74);font:600 15px/1.35 var(--font-anthropic-sans,system-ui,sans-serif)}
.st-say:empty,.st-say span:empty{display:none}
@media (max-width:640px){.st{aspect-ratio:4/3}.st-say span{font-size:13.5px}.st-bar{left:6px;right:6px;gap:4px}.st .st-bar button{padding:0 9px;font-size:12px}}
@media (max-width:440px){.st-bar{flex-wrap:nowrap}.st .st-bar button{padding:0 7px;font-size:11.5px;white-space:nowrap}}`;
  const VIEWS = [['tv', 'TV'], ['eyes', 'Batter’s view'], ['free', 'Look round']];

  // The champions lifting the cup in 3D (assets/trophy.mjs), as a box to put in the page. info: their name, or {name, under, star, titles} for more
  // engraving. It is fetched only when this is called; where 3D won't start the box hides itself.
  window.TrophyBox = function (info) {
    if (typeof info === 'string') info = {name: info};
    const box = document.createElement('div'), url = (f) => new URL(f, document.baseURI).href;
    if (!document.getElementById('cup-css')) { const s = document.createElement('style'); s.id = 'cup-css'; s.textContent = '.cup3d{position:relative;width:min(100%,900px);height:clamp(340px,62vh,540px);margin:0 auto;border-radius:12px;overflow:hidden;background:#0a0f26}.cup3d canvas{display:block;width:100%;height:100%;cursor:grab;touch-action:pan-y}.cup3d canvas:active{cursor:grabbing}.cup3d button{position:absolute;right:10px;bottom:10px;min-height:36px;padding:0 14px;border:1px solid rgb(255 255 255/.28);border-radius:999px;background:rgb(8 14 34/.66);color:#fff;font:600 13px/1 var(--font-anthropic-sans,system-ui,sans-serif);cursor:pointer}.cup3d button:focus-visible{outline:3px solid #ffb27a;outline-offset:2px}'; document.head.append(s); }
    box.className = 'cup3d'; box.setAttribute('role', 'group'); box.setAttribute('aria-label', `${info.name} lift the cup, a silver one held in gold willow${info.star ? `, engraved with the club and its best player, ${info.star}` : ', engraved with their name'}`);
    const S = window.STADIUM, urls = {three: url(S.three), stadium: url(S.module), figures: new URL('stadium-figures.mjs', url(S.module)).href};
    import(url(S.trophy)).then((m) => box.isConnected && m.mount(box, urls, info)).then((cup) => {
      if (!cup || cup.calm) return;
      const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Lift it again'; b.addEventListener('click', cup.again); box.append(b);
    }).catch((err) => { console.warn(err); box.hidden = true; });
    return box;
  };

  // o: {closed} is called when the reader shuts the box
  window.StadiumPanel = function (o) {
    if (!document.getElementById('st-css')) { const s = document.createElement('style'); s.id = 'st-css'; s.textContent = CSS; document.head.append(s); }
    const el = document.createElement('div'), bar = document.createElement('div'), say = document.createElement('p'), line = document.createElement('span');
    el.className = 'st'; bar.className = 'st-bar'; say.className = 'st-say'; say.append(line); el.append(bar, say);
    let ground = null, loading = null, spin = new Set(), turn = null;
    const button = (text, fn) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = text; b.addEventListener('click', fn); bar.append(b); return b; };
    const views = VIEWS.map(([id, text]) => { const b = button(text, () => { ground && ground.view(id); views.forEach((v) => v.setAttribute('aria-pressed', String(v === b))); }); b.setAttribute('aria-pressed', String(id === 'tv')); return b; });
    button('Skip', () => ground && ground.skip());
    button('Close', () => { api.close(); o.closed(); });
    const api = {
      el, on: () => !!ground, busy: () => !!ground && ground.busy(), skip: () => ground && ground.skip(),
      // Resolves to true once the ground is up, false if this browser can't show it.
      open() {
        if (loading) return loading;
        line.textContent = 'Opening the ground…';
        const u = Object.fromEntries(Object.entries(window.STADIUM).map(([k, v]) => [k, new URL(v, document.baseURI).href])), mine = loading = Promise.all([import(u.module), fetch(u.spinners).then((r) => (r.ok ? r.json() : [])).catch(() => [])])
          .then(([m, ids]) => { spin = new Set(ids); return m.mount(el, u.three); })
          .then((g) => { if (loading !== mine) { g.close(); return false; } ground = g; line.textContent = ''; return true; }, (err) => { console.error(err); if (loading === mine) loading = null; return false; });
        return mine;
      },
      // e is an engine event. i: {side, team, score, note, bowler (his id), text}. Resolves when the ball is dead.
      play(e, i, rate) {
        line.textContent = '';
        return ground.play(e, Object.assign({spin: spin.has(i.bowler)}, i), rate).then(() => { line.textContent = i.text || ''; });
      },
      // Balls one after the other: [{e, info, before}]. Resolves to true at the end, false if the box was closed on the way.
      async reel(list, winner) {
        const mine = turn = {}, gone = () => turn !== mine || !ground || !el.isConnected;
        ground && ground.skip();
        for (const x of list) {
          if (gone()) return false;
          ground.board(x.before || x.info);
          await api.play(x.e, x.info, 1.15);
          if (gone()) return false;
          await new Promise((next) => setTimeout(next, 1100));
        }
        if (gone()) return false;
        if (winner != null) ground.win(winner);
        return true;
      },
      note(text) { line.textContent = text; }, board: (i) => ground && ground.board(i), win: (side) => ground && ground.win(side),
      close() { loading = null; turn = null; if (ground) { const g = ground; ground = null; g.close(); } },
    };
    return api;
  };
})();
