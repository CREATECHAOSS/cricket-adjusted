/* On This Day: the dates and the words (scripts/test_today.js runs them), then the page. Draws data/today/ (scripts/today.py). A birthday is kept in the box it's typed in and nowhere else. */
(function (root) {
  'use strict';
  const MONTHS = 'January February March April May June July August September October November December'.split(' ');
  const two = (n) => String(n).padStart(2, '0');
  const long = (m) => new Date(Date.UTC(2024, m, 0)).getUTCDate();                       // 2024 had a 29 February
  const step = (m, d, by) => { const t = new Date(Date.UTC(2024, m - 1, d + by)); return [t.getUTCMonth() + 1, t.getUTCDate()]; };
  const named = (m, d) => `${d} ${MONTHS[m - 1]}`;
  const FMT = {Test: 'a Test', ODI: 'an ODI', T20I: 'a T20I', IPL: 'an IPL match'};

  /** 'YYYY-MM-DD' from the box, or null if it isn't a day that has been. */
  function birthday(text, today) {
    const m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(text || '');
    if (!m || text > today || +m[1] < 1877) return null;
    const t = new Date(`${text}T00:00:00Z`);
    return isNaN(t) || t.toISOString().slice(0, 10) !== text ? null : [+m[1], +m[2], +m[3]];
  }

  /** The matches that began on the day itself, and if there were none the last to begin before it that month. */
  function born(all, y, m, d) {
    const on = (all[two(d)] || []).filter((r) => r[0] === y);
    if (on.length) return {on, before: null};
    for (let k = d - 1; k > 0; k--) {
      const r = (all[two(k)] || []).filter((x) => x[0] === y);
      if (r.length) return {on, before: {day: k, row: r[r.length - 1]}};
    }
    return {on, before: null};
  }

  const line = (r) => `${r[2]} v ${r[3]}`;
  const thin = (n) => (n ? `${n[0]} ${n[0] === 1 ? 'match' : 'matches'} in our files began on this date, the first in ${n[1]}. None is among the best we have, so there’s no story to tell.` : 'No match in our files began on this date.');
  const T = {MONTHS, two, long, step, named, birthday, born, thin, line, FMT};
  if (typeof module !== 'undefined') { module.exports = T; return; }

  const $ = (id) => document.getElementById(id), got = {};
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const file = (name) => got[name] || (got[name] = fetch(root.TODAY.replace('{file}', name)).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).catch((e) => { delete got[name]; throw e; }));
  const now = new Date(), today = `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
  let at = [now.getMonth() + 1, now.getDate()], birth = null, turn = 0;

  const story = (s, lead) => `<article class="${lead ? 'td-lead' : 'td-item'}"><p class="td-year">${s[0]}</p><div><h${lead ? 2 : 3}>${esc(s[2])}</h${lead ? 2 : 3}><p>${esc(s[3])}</p><a href="../${esc(s[4])}">${esc(s[5])}</a></div></article>`;
  const row = (r) => `<li><span>${r[0]}</span><div><b>${esc(line(r))}</b> <small>${esc(r[1])}${r[4] ? `. ${esc(r[4])}` : ''}</small></div></li>`;

  async function draw() {
    const me = ++turn, [m, d] = at;
    $('td-month').value = m;
    $('td-day').innerHTML = Array.from({length: long(m)}, (_, i) => `<option>${i + 1}</option>`).join('');
    $('td-day').value = d;
    $('td-date').textContent = named(m, d);
    $('td-today').hidden = `${two(m)}-${two(d)}` === today.slice(5);
    $('td-all').open = false; $('td-rows').innerHTML = '';
    try {
      const D = await file(two(m));
      if (me !== turn) return;
      const v = D.days[two(d)] || [], n = D.n[two(d)];
      $('td-out').innerHTML = v.length ? story(v[0], true) + v.slice(1).map((s) => story(s)).join('') : `<p class="td-none">${esc(thin(n))}</p>`;
      $('td-all').hidden = !n;
      if (n) $('td-count').textContent = `Every match that began on ${named(m, d)}: ${n[0]} since ${n[1]}`;
      $('td-born').hidden = !birth;
      if (birth) {
        const b = born(await file(`all-${two(m)}`), ...birth);
        if (me !== turn) return;
        $('td-born').innerHTML = `<h2>The day you were born</h2>` + (b.on.length ? `<p>${b.on.length === 1 ? 'One match' : `${b.on.length} matches`} began on ${named(m, d)} ${birth[0]}.</p><ul class="td-list">${b.on.map(row).join('')}</ul>`
          : `<p>No match in our files began on ${named(m, d)} ${birth[0]}.${b.before ? ` The last to begin before it was ${FMT[b.before.row[1]]} on ${named(m, b.before.day)}: ${esc(line(b.before.row))}. ${b.before.row[4] ? `${esc(b.before.row[4])}.` : ''}` : ''}</p>`);
      }
    } catch (e) { console.error(e); if (me === turn) $('td-out').innerHTML = '<p class="td-none">This month’s stories didn’t load. Try again in a moment.</p>'; }
  }
  const go = (to) => { at = to; birth = null; $('td-birth').value = ''; $('td-say').textContent = ''; draw(); };
  $('td-back').addEventListener('click', () => go(step(...at, -1)));
  $('td-on').addEventListener('click', () => go(step(...at, 1)));
  $('td-today').addEventListener('click', () => go([now.getMonth() + 1, now.getDate()]));
  $('td-month').addEventListener('change', (e) => { const m = +e.target.value; go([m, Math.min(at[1], long(m))]); });
  $('td-day').addEventListener('change', (e) => go([at[0], +e.target.value]));
  $('td-form').addEventListener('submit', (e) => {
    e.preventDefault();                                                        // or the browser would put the date in the address
    const b = birthday($('td-birth').value, today);
    if (!b) { $('td-say').textContent = 'Choose a full date, from 1877 to today.'; return; }
    $('td-say').textContent = ''; birth = b; at = [b[1], b[2]];
    draw().then(() => $('td-born').scrollIntoView({block: 'nearest'}));
  });
  $('td-all').addEventListener('toggle', async () => {
    if (!$('td-all').open || $('td-rows').innerHTML) return;
    const [m, d] = at;
    try { const D = await file(`all-${two(m)}`); if (at[0] === m && at[1] === d) $('td-rows').innerHTML = (D[two(d)] || []).slice().reverse().map(row).join(''); }
    catch (e) { console.error(e); $('td-rows').innerHTML = '<li>The list didn’t load. Close it and try again.</li>'; }
  });
  $('td-month').innerHTML = MONTHS.map((n, i) => `<option value="${i + 1}">${n}</option>`).join('');
  $('td-birth').max = today;
  draw();
})(typeof window === 'undefined' ? globalThis : window);
