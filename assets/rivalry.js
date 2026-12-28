// The Rivalry Engine page: pick two men, a format and a year; the sums and words are in assets/rivalry-core.js.
(function (root) {
  'use strict';
  const C = root.RivalryCore, F = root.FindMan, $ = (id) => document.getElementById('rv-' + id), esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const START = {fmt: 'TEST', bat: 'donald-bradman', bowl: 'shane-warne', year: 2000, balls: 100}, got = {}, lists = {bat: [], bowl: []};                                          // the name boxes keep these two lists, refilled for each format
  let s = START, asked = 0;
  const get = (name) => (got[name] = got[name] || fetch(`../data/rivalry/${name}.json?v=${root.RIVALRY_DATA.v}`).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).catch((e) => { delete got[name]; throw e; }));

  /** A measure as a bar: the range, the likeliest, and a tick for the ordinary pair. */
  function bar(title, x, dec, unit) {
    const top = Math.max(x.high, x.usual) * 1.15, at = (v) => `${Math.min(100, 100 * v / top).toFixed(1)}%`, f = (v) => v.toFixed(dec);
    return `<li><span class="rv-what">${title}</span><b>${f(x.rate)}</b><span class="rv-bar" role="img" aria-label="${title}: ${f(x.rate)}, range ${f(x.low)} to ${f(x.high)}; an ordinary pair ${f(x.usual)}"><i style="left:${at(x.low)};width:calc(${at(x.high)} - ${at(x.low)})"></i><u style="left:${at(x.usual)}"></u><b style="left:${at(x.rate)}"></b></span><small>${f(x.low)} to ${f(x.high)}${unit || ''}</small></li>`;
  }
  const link = (m) => (m[1][0] === '~' ? esc(m[0]) : `<a href="../player/#${m[1]}">${esc(m[0])}</a>`);

  function draw(d, met) {
    const i = C.man(d, s.bat, C.BAT), j = C.man(d, s.bowl, C.BOWL), name = C.FORMATS.find((f) => f[0] === s.fmt)[2];
    if (i < 0 || j < 0) {
      const any = (slug) => { const m = d.men[C.man(d, slug)]; return m ? m[0] : slug.replace(/^~/, '').replace(/-/g, ' ').replace(/\b[a-z]/g, (c) => c.toUpperCase()); };
      const who = [i < 0 && `${any(s.bat)} hasn’t batted`, j < 0 && `${any(s.bowl)} hasn’t bowled`].filter(Boolean).join(', and ');
      $('out').innerHTML = `<section class="tc-card"><h2 class="tc-h2">Not enough to go on</h2><p>${esc(who)} enough in ${name} to be rated. Try another format, or another man.</p></section>`;
      chosen(d);
      return;
    }
    const a = d.men[i], b = d.men[j], m = C.meet(d, a, b, s.year, s.balls), r = ((met || {})[i] || []).find((x) => x[0] === j);
    const per = {rate: 100 * m.runs.rate, low: 100 * m.runs.low, high: 100 * m.runs.high, usual: 100 * m.runs.usual}, w = m.wickets, out = {rate: 1 / w.rate, low: 1 / w.high, high: 1 / w.low, usual: 1 / w.usual};
    $('out').innerHTML = `<section class="tc-card"><h2 class="tc-h2">${link(a)} against ${link(b)}</h2><p class="rv-when">${name}, on neutral ground, ${m.year}</p>
      <p class="rv-big"><b>${C.num(m.runs.mu)}</b> runs off ${s.balls} balls, out <b>${C.times(w.mu)}</b></p>
      <ul class="rv-bars">${bar('Average', m.average, 0)}${bar('Runs per 100 balls', per, 0)}${bar('Balls per dismissal', out, 0)}</ul>
      <p class="rv-key"><span><i></i>Range, right eight times in ten</span> <span><u></u>An ordinary pair that year</span></p>
      <p>Any one spell can go anywhere. Over ${s.balls} balls, eight times in ten he’d make ${C.span(m.runs.from, m.runs.to)} runs and be out ${C.span(w.from, w.to)} ${w.to === 1 && w.from === 1 ? 'time' : 'times'}.</p>
      <ul class="rv-why">${C.basis(d, a, b, s.fmt).map((t) => `<li>${esc(t)}</li>`).join('')}</ul></section>
      <section class="tc-card"><h2 class="tc-h2">When they really met</h2>${(met ? C.met(d, r, a, b, s.fmt) : ['Their record could not be loaded. Reload the page to try again.']).map((t) => `<p>${esc(t)}</p>`).join('')}${r ? '<p class="rv-small">This isn’t used in the forecast above. In our test, what two men had done to each other before didn’t improve it.</p>' : ''}</section>`;
    document.title = `${a[0]} against ${b[0]}: The Rivalry Engine`;
    $('live').textContent = `${a[0]} against ${b[0]}, ${name}: ${C.num(m.runs.mu)} runs off ${s.balls} balls, out ${C.times(w.mu)}`;
    chosen(d);
  }
  function fill(d) { for (const [id, part] of [['bat', C.BAT], ['bowl', C.BOWL]]) lists[id].splice(0, lists[id].length, ...C.rows(d, part)); }
  function chosen(d) {
    fill(d);
    for (const [id, slug] of [['bat', s.bat], ['bowl', s.bowl]]) { const m = d.men[C.man(d, slug)]; $(id).placeholder = m ? m[0] : 'Type a name'; }
    $('fmt').value = s.fmt; $('balls').value = s.balls;
    $('year').innerHTML = d.years.map((y) => `<option>${y[0]}</option>`).reverse().join(''); $('year').value = s.year;
  }
  function open() {
    const me = ++asked, p = C.parse(root.location.hash) || START;
    const pick = p.fmt ? Promise.resolve(p.fmt) : Promise.all(C.FORMATS.map((f) => get(f[0]))).then((all) => { const n = all.findIndex((d) => C.man(d, p.bat, C.BAT) >= 0 && C.man(d, p.bowl, C.BOWL) >= 0); return C.FORMATS[Math.max(n, 0)][0]; });
    return pick.then((fmt) => Promise.all([fmt, get(fmt), get(`met-${fmt}`).catch(() => null)])).then(([fmt, d, met]) => {
      if (me !== asked) return;
      const ys = d.years.map((y) => y[0]);
      s = {...p, fmt, year: ys.includes(p.year) ? p.year : ys[ys.length - 1]};
      draw(d, met);
    }).catch((e) => { if (me !== asked) return; console.error(e); $('out').innerHTML = '<section class="tc-card"><p>The figures could not be loaded. Reload the page to try again.</p></section>'; });
  }
  const go = (more) => { s = {...s, ...more}; const h = C.address(s);          // kept at once, so a second choice made before the address changes adds to the first
    if (root.location.hash === h) open(); else root.location.hash = h; };
  for (const [id, part] of [['bat', C.BAT], ['bowl', C.BOWL]]) F.finder($(id), $(`${id}-hits`), () => get(s.fmt).then((d) => { fill(d); return lists[id]; }), (r) => go({[id]: r[1]}));
  for (const id of ['fmt', 'year', 'balls']) $(id).addEventListener('change', () => { go({[id]: id === 'fmt' ? $(id).value : +$(id).value}); });
  $('copy').addEventListener('click', () => {
    const url = root.location.href.split('#')[0] + C.address(s), say = (t) => { $('copy').textContent = t; setTimeout(() => { $('copy').textContent = 'Copy link'; }, 1800); };
    (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject(new Error('no clipboard'))).then(() => say('Copied')).catch(() => { root.prompt('Copy this link', url); });
  });
  root.addEventListener('hashchange', open);
  open();
}(window));
