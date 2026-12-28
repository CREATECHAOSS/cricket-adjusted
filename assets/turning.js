/* The Turning Points page: draws data/turning/ (scripts/turning_page.py). The sums are in turning-core.js. */
(function () {
  'use strict';
  const T = window.Turning, F = window.TURNING, $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const day = (s) => new Date(`${s}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
  const get = (f) => fetch(f).then((r) => { if (!r.ok) throw new Error(f); return r.json(); });
  const points = (x) => `${x >= 10 ? Math.round(x) : x.toFixed(1)}`;

  Promise.all([get(F.page), get(F.balls)]).then(([P, D]) => {
    const cups = P.cups.map((c, i) => c && {...c, i}).filter(Boolean), newest = [...cups].sort((a, b) => b.y.localeCompare(a.y));
    const options = (sel) => { sel.innerHTML = P.kinds.map((k, j) => `<optgroup label="${esc(k)}">${newest.filter((c) => c.k === j).map((c) => `<option value="${c.i}">${esc(c.l)}</option>`).join('')}</optgroup>`).join(''); };
    let b, end, story;

    // ---------------------------------------------------------------- change one ball
    function open(i, say) {
      b = T.ball(D, i);
      story = P.famous.find((f) => f.i === i);
      const c = P.cups[b.cup], real = T.code(b), sel = $('tp-ball');
      if ($('tp-cup').value !== String(b.cup) || !sel.options.length || ![...sel.options].some((o) => +o.value === i)) {
        $('tp-cup').value = b.cup;
        const list = c.big.includes(i) ? c.big : [i, ...c.big];
        sel.innerHTML = list.map((j) => { const x = T.ball(D, j); return `<option value="${j}">${esc(`${x.bowler} to ${x.striker}: ${T.got(x)} (${T.stage(x.f).toLowerCase()})`)}</option>`; }).join('');
      }
      sel.value = i;
      $('tp-where').textContent = `${c.l}, ${T.stage(b.f).toLowerCase()}. ${b.chaser} against ${b.other}, ${day(b.f.d)}. ${b.inn === 2 ? `Super over, ball ${b.at.split('.')[1]}` : `Ball ${b.at}`}.`;
      $('tp-what').textContent = `${b.bowler} to ${b.striker}: ${T.got(b)}`;
      $('tp-story').hidden = !story;
      if (story) $('tp-story').innerHTML = `${esc(story.s)} <a href="${esc(story.u)}">Source</a>${story.also ? `, <a href="${esc(story.also)}">another</a>` : ''}.`;
      const alts = b.alts.filter((a) => a[1] >= .004 || a[0] === real || (story && story.say[a[0]]));
      if (!alts.some((a) => a[0] === real)) alts.push([real, 0, b.to]);
      const order = ['W', '0', '1', '2', '3', '4', '5', '6', '+1'];
      alts.sort((x, y) => order.indexOf(x[0]) - order.indexOf(y[0]));
      $('tp-ends').innerHTML = alts.map((a) => `<button type="button" data-end="${esc(a[0])}" data-p="${a[0] === real ? b.to : a[2]}"><b>${a[0] === real && !T.NAMES[real] ? esc(T.got(b)) : T.NAMES[a[0]]}</b><small>${a[0] === real ? 'happened' : story && story.say[a[0]] ? esc(story.say[a[0]]) : T.pct(a[1])}</small></button>`).join('');
      const notes = [];
      if (story) notes.push(`This ball ranks ${story.rank.toLocaleString('en-GB')}${T.place(story.rank).slice(-2)} of ${P.balls.toLocaleString('en-GB')} for title chance moved.`);
      if (b.tight) notes.push('A tight finish in a one-day match is our odds’ weak spot: sides chasing have won about 6 points more often than they say, though that could be luck.');
      if (b.f.cut) notes.push('Rain cut this match, so only the end of the chase could be read.');
      if (b.inn === 2) notes.push('Super overs are read ball by ball from how last overs go, and there are too few to test that well.');
      if (b.f.d === '2019-07-14' && P.cups[b.cup].l === 'World Cup 2019') notes.push(`England had hit more boundaries, so a tied super over would do for them. That made a tie worth ${T.pct(P.tie19)} to them, not half.`);
      if (c.l === 'World Cup 2015' && b.f.cut) notes.push('We count a tie as half to each side, though the rules for a tied semi-final may have said otherwise.');
      $('tp-note').hidden = !notes.length;
      $('tp-note').textContent = notes.join(' ');
      document.querySelectorAll('#tp-famous button').forEach((x) => x.setAttribute('aria-pressed', String(+x.dataset.i === i)));
      const shut = story && Object.keys(story.say).find((k) => k !== real), other = [...alts].filter((a) => a[0] !== real).sort((x, y) => T.moved(D, b, b.to, y[2]) - T.moved(D, b, b.to, x[2]))[0];
      choose(say === undefined ? shut || (other ? other[0] : real) : say);
      const url = new URL(location.href);
      url.hash = `${b.fx}-${b.inn}-${b.at}-${b.striker.replace(/\s+/g, '_')}`;
      history.replaceState(null, '', url);
    }

    function choose(k) {
      const but = [...document.querySelectorAll('#tp-ends button')].find((x) => x.dataset.end === k), p = +but.dataset.p, real = T.code(b);
      end = k;
      document.querySelectorAll('#tp-ends button').forEach((x) => x.setAttribute('aria-pressed', String(x === but)));
      const now = T.titles(D, b, p), was = T.titles(D, b, b.to), before = T.titles(D, b, b.p), rows = T.shown(D, b, 7);
      const most = b.f.t.map((_, j) => j).sort((x, y) => Math.abs(now[y][1] - was[y][1]) - Math.abs(now[x][1] - was[x][1]))[0];
      const mine = b.inn === 2 ? b.chaser : b.chaser, match = `${mine}’s chance of this match ${k === real ? `went from ${T.pct(b.p)} to ${T.pct(b.to)}` : `would have been ${T.pct(p)}, not ${T.pct(b.to)}`}`;
      const j = b.f.t.map((_, x) => x).sort((x, y) => Math.abs(was[y][1] - before[y][1]) - Math.abs(was[x][1] - before[x][1]))[0];
      $('tp-say').textContent = k === real
        ? `What happened. ${T.stood(b)}. ${match}, and ${was[j][0]}’s chance of the title went from ${T.pct(before[j][1])} to ${T.pct(was[j][1])}.`
        : `${T.stood(b)}. ${match}. ${now[most][0]}’s chance of the title: ${T.pct(now[most][1])}, not ${T.pct(was[most][1])}.`;
      $('tp-bars').innerHTML = rows.map((x) => `<li><span>${esc(now[x][0])}</span><i><b style="width:${(100 * now[x][1]).toFixed(1)}%"></b><u style="left:${(100 * was[x][1]).toFixed(1)}%"></u></i><span><b>${T.pct(now[x][1])}</b> <small>${k === real ? '' : `was ${T.pct(was[x][1])}`}</small></span></li>`).join('');
    }

    options($('tp-cup'));
    $('tp-famous').innerHTML = P.famous.map((f) => `<button type="button" data-i="${f.i}">${esc(f.t)}</button>`).join('');
    $('tp-famous').addEventListener('click', (e) => { const x = e.target.closest('button'); if (x) open(+x.dataset.i); });
    $('tp-cup').addEventListener('change', (e) => { $('tp-ball').innerHTML = ''; open(P.cups[+e.target.value].big[0]); });
    $('tp-ball').addEventListener('change', (e) => open(+e.target.value));
    $('tp-ends').addEventListener('click', (e) => { const x = e.target.closest('button'); if (x) choose(x.dataset.end); });

    // ---------------------------------------------------------------- the list
    let long = 12;
    const list = () => {
      $('tp-list').innerHTML = P.top.slice(0, long).map((i, n) => {
        const x = T.ball(D, i), c = P.cups[x.cup];
        return `<li><button type="button" data-i="${i}"><span>${n + 1}</span><b>${esc(`${x.bowler} to ${x.striker}: ${T.got(x)}`)}</b><em>${Math.round(x.moved)}</em><small>${esc(`${c.l}, ${T.stage(x.f).toLowerCase()}. ${T.stood(x)}.`)}</small></button></li>`;
      }).join('');
      $('tp-more').hidden = long >= P.top.length;
    };
    list();
    $('tp-more').addEventListener('click', () => { long = P.top.length; list(); $('tp-list').querySelectorAll('button')[12].focus(); });
    $('tp-list').addEventListener('click', (e) => { const x = e.target.closest('button'); if (x) { open(+x.dataset.i); $('tp-change').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth'}); } });

    // ---------------------------------------------------------------- big balls and quiet ones
    const one = $('tp-one');
    options(one);
    one.insertAdjacentHTML('afterbegin', `<option value="all" selected>An average tournament</option>`);
    const mean = (f) => cups.reduce((s, c) => s + f(c.s), 0) / cups.length;
    const split = () => {
      const c = one.value === 'all' ? null : P.cups[+one.value], f = (g) => (c ? g(c.s) : mean(g));
      const parts = [['The ten biggest balls', f((s) => s.top / s.all)], ['The next 90', f((s) => (s.hundred - s.top) / s.all)], [`The other ${Math.round(f((s) => s.balls - 100)).toLocaleString('en-GB')}`, f((s) => 1 - s.hundred / s.all)]];
      $('tp-split').innerHTML = parts.map((x) => `<i style="width:${100 * x[1]}%"></i>`).join('');
      $('tp-split').setAttribute('aria-label', parts.map((x) => `${x[0]}: ${T.pct(x[1])}`).join(', '));
      $('tp-parts').innerHTML = parts.map((x) => `<div><dt>${x[0]}</dt><dd>${T.pct(x[1])}</dd></div>`).join('');
      $('tp-split-note').textContent = `Share of all the title chance that changed hands. ${c ? `${c.w === undefined ? '' : `${D.teams[c.w]} won it, from a ${T.pct(c.s.start)} chance at the start. `}The biggest ball moved it ${points(T.ball(D, c.big[0]).moved)} points.${c.s.matches < c.s.of ? ` ${c.s.of - c.s.matches} of its ${c.s.of} matches have no odds here, because of rain or missing files.` : ''}` : 'Pick a tournament to see its own.'}`;
    };
    one.addEventListener('change', split);
    split();

    const want = decodeURIComponent(location.hash.slice(1)), hit = want && D.rows.findIndex((r) => `${r[0]}-${r[2]}-${r[3]}-${r[5].replace(/\s+/g, '_')}` === want);
    open(want && hit >= 0 ? hit : P.famous[0].i);
  }).catch(() => { $('tp-panel').innerHTML = '<p>This page couldn’t load its figures. Please try again.</p>'; });
}());
