// Links to one player on the Tests and White-Ball pages: ?player=V%20Kohli&role=bat&format=IPL#player opens Player Lab on him,
// and a button in Player Lab's bar copies that link. The name goes through the page's own search box, which only ever picks a
// player in the data, so nothing from the address is drawn on the page.
(function () {
  'use strict';
  const WB = window.WB, TC = window.TC, form = document.querySelector(WB ? '#hub-search' : '#spotlight-search');
  if (!form) return;
  const role = () => (WB ? WB.hub.role : TC.selectionFor('bat') ? 'bat' : 'bowl'), player = () => (WB ? WB.hubName() : TC.selectionFor(role()));

  const button = document.createElement('button'), said = document.createElement('span');
  button.type = 'button'; button.className = 'tc-btn tc-btn-ghost'; button.textContent = 'Copy link'; button.title = 'Copy a link that opens this player';
  said.className = 'tc-note'; said.setAttribute('role', 'status');
  form.append(button, said);
  let clear = null;
  button.addEventListener('click', async () => {
    const name = player();
    if (!name) { said.textContent = 'Choose a player first.'; return; }
    const q = new URLSearchParams({player: name, role: role()}), url = () => `${location.origin}${location.pathname}?${q}#player`;
    if (WB) q.set('format', WB.fmt);
    try { await navigator.clipboard.writeText(url()); said.textContent = `Link to ${name} copied.`; } catch (e) {      // no clipboard: put it in the address bar
      history.replaceState(null, '', url()); said.textContent = 'The link is in the address bar.';
    }
    clearTimeout(clear);
    clear = setTimeout(() => { said.textContent = ''; }, 5000);
  });

  // ---------- opening a link ----------
  const asked = new URLSearchParams(location.search), name = (asked.get('player') || '').trim().slice(0, 60);
  if (!name) return;
  const main = Object.keys(window.DASH_SOURCES || {}).filter((id) => typeof window.DASH_SOURCES[id] === 'string');
  const until = (ready) => new Promise((done) => { let n = 0; const t = setInterval(() => { if (ready() || ++n > 300) { clearInterval(t); done(ready()); } }, 100); });
  addEventListener('DOMContentLoaded', async () => {
    const format = WB && [...document.querySelectorAll('[data-fmt]')].find((b) => b.dataset.fmt === asked.get('format'));
    if (format && format.dataset.fmt !== WB.fmt) format.click();
    if (!await until(() => (WB ? WB.ml() : main.every((id) => dash.data(id).status !== 'loading')))) return;
    form.elements.discipline.value = asked.get('role') === 'bowl' ? 'bowl' : 'bat';
    form.elements.player.value = name;
    form.dispatchEvent(new Event('submit', {bubbles: true, cancelable: true}));
  });
})();
