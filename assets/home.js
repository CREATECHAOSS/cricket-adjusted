// Home page: famous last balls acted out in the 3D stadium (assets/stadium-panel.js), from data/replay/famous.json.
(function () {
  'use strict';
  const hero = document.getElementById('hero'), note = document.getElementById('hero-note'), row = document.getElementById('moments');
  let panel = null, list = null, last = null;
  const say = (...kids) => note.replaceChildren(...kids);
  const load = () => list || (list = fetch(window.STADIUM.famous).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).catch((err) => { list = null; throw err; }));

  function shut() { if (panel) panel.el.remove(); panel = null; hero.classList.remove('is-live'); row.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', 'false')); say(); }
  async function show(i) {
    const mine = last = {};
    row.querySelectorAll('button').forEach((b, k) => b.setAttribute('aria-pressed', String(k === i)));
    if (!panel) { panel = window.StadiumPanel({closed: shut}); hero.append(panel.el); hero.classList.add('is-live'); }
    const p = panel;
    hero.scrollIntoView({block: 'nearest'});
    try {
      const [all, ok] = await Promise.all([load(), p.open()]);
      if (panel !== p || last !== mine) return;
      if (!ok) { shut(); say('The 3D stadium didn’t open in this browser.'); return; }
      const m = all[i], link = document.createElement('a');
      p.note(m.stake); say(m.stake);
      if (!await p.reel(m.balls, m.winner) || last !== mine) return;
      p.note(m.result);
      link.href = `replay/#m=${m.id}&b=${m.n}`; link.textContent = 'Change that ball';
      say(`${m.result} `, link);
    } catch (err) {
      console.error(err);
      if (panel === p) { p.close(); shut(); say('That didn’t load. Check your connection and try again.'); }
    }
  }
  row.querySelectorAll('button').forEach((b, i) => { b.disabled = false; b.addEventListener('click', () => show(i)); });
  document.getElementById('hero-go').addEventListener('click', () => show(0));
})();

// On This Day: the page's lead story for today's date (data/today, scripts/today.py). It says so when the date has none.
(async function () {
  'use strict';
  const two = (n) => String(n).padStart(2, '0'), now = new Date(), said = now.toLocaleDateString('en-GB', {day: 'numeric', month: 'long'});
  try {
    const r = await fetch(window.ON_THIS_DAY.replace('{month}', two(now.getMonth() + 1)));
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const s = ((await r.json()).days[two(now.getDate())] || [])[0];
    document.getElementById('past-day').textContent = s ? `${said} ${s[0]}: ${s[2]}` : said;
    document.getElementById('past-text').textContent = s ? s[3] : 'No match that began on this date is among the best we have. Try your birthday.';
    document.getElementById('past').hidden = false;
  } catch (err) { console.error(err); }       // the card stays hidden
})();
