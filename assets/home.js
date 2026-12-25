// The film behind the heading (blender/film.py). It starts and ends on the still picture, so the page never waits for it: it is fetched once
// everything else is in, plays three times with a rest between, and stops for good when the reader says so. Readers who ask for less
// movement or less data get the still, and a button if they want the film.
const film = (function () {
  'use strict';
  const v = document.getElementById('film'), b = document.getElementById('film-do'), hero = document.getElementById('hero'), phone = matchMedia('(max-width: 700px)');
  const net = navigator.connection || {}, quiet = matchMedia('(prefers-reduced-motion: reduce)').matches || matchMedia('(prefers-reduced-data: reduce)').matches || net.saveData || /2g|3g/.test(net.effectiveType || '');
  let left = 3, wait = 0, auto = !quiet, seen = true, got = false;
  const mark = () => { const on = !v.paused || !!wait; b.classList.toggle('is-on', on); b.setAttribute('aria-label', on ? 'Pause the film' : 'Play the film'); };
  function fetchIt() {
    if (got) return;
    got = true;
    v.replaceChildren(...v.dataset[phone.matches ? 'tall' : 'wide'].split(' ').map((src) => { const s = document.createElement('source'); s.src = src; s.type = /\.webm/.test(src) ? 'video/webm' : 'video/mp4'; return s; }));
    v.preload = 'auto'; v.load();
  }
  function play() { clearTimeout(wait); wait = 0; fetchIt(); v.play().catch(() => {}).then(mark); }
  function pause() { auto = false; clearTimeout(wait); wait = 0; v.pause(); mark(); }
  const go = () => { if (auto && left > 0 && seen && !document.hidden && !hero.classList.contains('is-live') && v.paused && !wait && v.readyState > 3) play(); };
  v.addEventListener('playing', () => { v.classList.add('is-on'); mark(); });
  v.addEventListener('canplaythrough', go);
  v.addEventListener('ended', () => { left--; if (auto && left > 0) wait = setTimeout(() => { wait = 0; mark(); go(); }, 6000); mark(); });
  v.addEventListener('error', (e) => { if (e.target === v.lastElementChild) b.hidden = true; }, true);      // neither kind of video plays here
  b.addEventListener('click', () => { if (!v.paused || wait) pause(); else { auto = !quiet; left = Math.max(left, 1); play(); } });
  document.addEventListener('visibilitychange', () => { if (document.hidden) { if (!v.paused) v.pause(); mark(); } else go(); });
  new IntersectionObserver((e) => { seen = e[e.length - 1].isIntersecting; if (seen) go(); else if (!v.paused) { v.pause(); mark(); } }, {threshold: 0.15}).observe(hero);
  phone.addEventListener('change', () => { clearTimeout(wait); wait = 0; v.pause(); v.classList.remove('is-on'); got = false; if (auto) fetchIt(); mark(); });
  b.hidden = false; mark();
  if (auto) { const start = () => (window.requestIdleCallback || setTimeout)(fetchIt); if (document.readyState === 'complete') start(); else window.addEventListener('load', start); }
  return {pause};
})();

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
    if (!panel) { panel = window.StadiumPanel({closed: shut}); hero.append(panel.el); hero.classList.add('is-live'); film.pause(); }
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

// On this day: a great performance in a Test that began on today's date, or on the nearest day before it that has one.
(async function () {
  'use strict';
  const card = document.getElementById('past'), day = document.getElementById('past-day'), text = document.getElementById('past-text'), more = document.getElementById('past-more');
  const two = (n) => String(n).padStart(2, '0'), got = {};
  const month = (m) => got[m] || (got[m] = fetch(window.ON_THIS_DAY.replace('{month}', m)).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }));
  try {
    const now = new Date(), at = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 12);
    let rows = null;
    for (let i = 0; i < 10 && !rows; i++) { if (i) at.setDate(at.getDate() - 1); rows = (await month(two(at.getMonth() + 1)))[two(at.getDate())]; }
    if (!rows) return;
    let k = 0;
    const tell = () => {
      const [year, ground, team, against, who, score, worth, bowling, result] = rows[k];
      day.textContent = `${at.toLocaleDateString('en-GB', {day: 'numeric', month: 'long'})} ${year}`;
      text.textContent = `A Test began at ${ground}. ${who} ${bowling ? 'took' : 'made'} ${score} for ${team} against ${against}, about ${worth} runs better than par for that match.${result ? ` ${result}.` : ''}`;
    };
    more.hidden = rows.length < 2;
    more.addEventListener('click', () => { k = (k + 1) % rows.length; tell(); });
    tell(); card.hidden = false;
  } catch (err) { console.error(err); }       // the card stays hidden
})();
