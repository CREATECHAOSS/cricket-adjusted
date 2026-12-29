/* Away From Home: the words (scripts/test_away.js runs them), then the page. Draws data/away/ (scripts/away_page.py). */
(function (root) {
  'use strict';
  const KINDS = ['TEST_bat', 'TEST_bowl', 'ODI_bat', 'ODI_bowl'];
  const NAME = {TEST_bat: 'Test batting', TEST_bowl: 'Test bowling', ODI_bat: 'ODI batting', ODI_bowl: 'ODI bowling'};
  const SIZES = {TEST_bat: ['1 or 2 innings', '3 or 4 innings', '5 or 6 innings', '7 innings or more'], ODI_bat: ['1 or 2 innings', '3 or 4 innings', '5 or 6 innings', '7 innings or more'],
    TEST_bowl: ['40 to 79 overs', '80 to 129 overs', '130 to 199 overs', '200 overs or more'], ODI_bowl: ['20 to 29 overs', '30 to 39 overs', '40 to 49 overs', '50 overs or more']};
  const USUAL = {TEST_bat: 2, TEST_bowl: 1, ODI_bat: 1, ODI_bowl: 0};
  const bowl = (kind) => kind.endsWith('bowl');
  const land = (c) => (c === 'West Indies' ? 'the West Indies' : c === 'United Arab Emirates' ? 'the Emirates' : c);
  const plural = (n, w, many) => `${n.toLocaleString('en-GB')} ${n === 1 ? w : many || `${w}s`}`;

  /* What we expect of him there, with the range for a tour of that size: {avg, lo, hi}. */
  function expect(D, m, kind, to, size) {
    const avg = m.k[kind].to[to], q = D.kinds[kind].spread[size];
    return {avg, lo: avg * q[0], hi: avg * q[1]};
  }
  const range = (e, kind, size) => `Tours are short, so luck counts for a lot. Over ${SIZES[kind][size]}, 8 in 10 such tours end between ${Math.round(e.lo)} and ${Math.round(e.hi)}.`;
  /* The country's share, against what he'd be expected to average on tour in general. */
  function why(m, kind, to) {
    const any = m.k[kind].any, pc = Math.round(100 * (m.k[kind].to[to] / any - 1)), by = kind.startsWith('ODI') ? 'visitors, and his own side,' : 'visitors';
    const usual = `On an ordinary tour we’d expect ${Math.round(any)}.`;
    if (Math.abs(pc) < 3) return `${usual} ${land(to).replace(/^t/, 'T')} is much like anywhere else away.`;
    if (bowl(kind)) return `${usual} Wickets should cost him ${Math.abs(pc)}% ${pc > 0 ? 'more' : 'less'} in ${land(to)}, going by how ${by} have done there lately.`;
    return `${usual} He should make ${Math.abs(pc)}% ${pc > 0 ? 'more' : 'fewer'} in ${land(to)}, going by how ${by} have done there lately.`;
  }
  const was = (m, kind, to) => m.k[kind].was.filter((r) => r[0] === to);
  function did(r, kind) {
    const [, y, R, K, n, e] = r;
    const got = bowl(kind) ? `${plural(K, 'wicket')} for ${R}${K ? `, at ${(R / K).toFixed(1)}` : ''}` : `${plural(R, 'run')} in ${plural(n, 'innings', 'innings')}${K ? `, at ${(R / K).toFixed(1)}` : ', never out'}`;
    return [`${y}`, got, `we’d have said ${e.toFixed(1)}`];
  }
  /* Countries for the bars, hardest for the visitor first. */
  const hard = (D, kind) => Object.entries(D.kinds[kind].now).sort((a, b) => (bowl(kind) ? b[1] - a[1] : a[1] - b[1]) || a[0].localeCompare(b[0]));
  const plain = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f’'.]/g, '');
  function find(men, q) {
    const w = plain(q).split(/[^a-z0-9]+/).filter(Boolean);
    return w.length ? men.filter((m) => { const t = ` ${plain(m.n).replace(/[^a-z0-9]+/g, ' ')}`; return w.every((x) => t.includes(` ${x}`)); }) : [];
  }

  const api = {KINDS, NAME, SIZES, USUAL, expect, range, why, was, did, hard, find, land};
  if (typeof module !== 'undefined') { module.exports = api; return; }

  // ---------------------------------------------------------------- the page
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const get = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(u); return r.json(); });
  const chips = (id, list, on) => { $(id).innerHTML = list.map(([v, n]) => `<button type="button" data-v="${esc(v)}" aria-pressed="${v === on}">${esc(n)}</button>`).join(''); };
  const press = (id, f) => $(id).addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; const v = b.dataset.v; f(v); [...$(id).children].find((x) => x.dataset.v === v)?.focus(); });

  get(root.AWAY.page).then((D) => {
    let job = 'TEST_bat';
    function bars() {
      const rows = hard(D, job), most = Math.max(...rows.map((r) => Math.abs(r[1])));
      chips('aw-jobs', KINDS.map((k) => [k, NAME[k]]), job);
      $('aw-key').textContent = bowl(job) ? 'What a visiting bowler should pay for a wicket today, against an ordinary tour. Hardest first.' : 'What a visiting batter should average today, against an ordinary tour. Hardest first.';
      $('aw-bars').className = `aw-bars${bowl(job) ? ' is-ball' : ''}`;
      $('aw-bars').innerHTML = rows.map(([c, v]) => {
        const w = 50 * Math.abs(v) / most, n = Math.round(v);
        return `<li class="${(bowl(job) ? v > 0 : v < 0) ? 'is-hard' : ''}"><span>${esc(c)}</span><i style="--l:${v < 0 ? 50 - w : 50}%;--w:${w}%"></i><b>${n > 0 ? '+' : n < 0 ? '−' : ''}${Math.abs(n)}%</b></li>`;
      }).join('');
    }
    press('aw-jobs', (v) => { job = v; bars(); });
    bars();
    return get(root.AWAY.men).then((men) => {
      let m = null, kind = 'TEST_bat', to = 'Australia', size = USUAL.TEST_bat;
      function show() {
        if (!m.k[kind]) { kind = KINDS.find((k) => m.k[k]); size = USUAL[kind]; }
        const lands = Object.keys(m.k[kind].to);
        if (!lands.includes(to)) to = lands[0];
        const e = expect(D, m, kind, to, size), past = was(m, kind, to);
        chips('aw-kinds', KINDS.filter((k) => m.k[k]).map((k) => [k, NAME[k]]), kind);
        chips('aw-lands', lands.map((c) => [c, c]), to);
        $('aw-size').innerHTML = SIZES[kind].map((s, i) => `<option value="${i}"${i === size ? ' selected' : ''}>${s}</option>`).join('');
        $('aw-who').textContent = `${m.n} in ${land(to)}, ${NAME[kind].replace('batting', 'matches, with the bat').replace('bowling', 'matches, with the ball')}`;
        $('aw-avg').textContent = `An average of about ${Math.round(e.avg)}`;
        $('aw-range').textContent = range(e, kind, size);
        $('aw-why').textContent = why(m, kind, to);
        $('aw-was').innerHTML = past.map((r) => { const [y, got, said] = did(r, kind); return `<li><span><b>${y}</b> ${esc(got)}</span><small>${said}</small></li>`; }).join('');
        $('aw-was').hidden = $('aw-luck').hidden = !past.length;
      }
      const pick = (x) => { m = x; $('aw-hits').hidden = $('aw-count').hidden = true; $('aw-q').value = ''; $('aw-q').placeholder = x.n; show(); };
      press('aw-kinds', (v) => { kind = v; size = USUAL[v]; show(); });
      press('aw-lands', (v) => { to = v; show(); });
      $('aw-size').addEventListener('change', () => { size = +$('aw-size').value; show(); });
      let got = [];
      $('aw-q').addEventListener('input', () => {
        const q = $('aw-q').value;
        got = find(men, q).slice(0, 8);
        $('aw-hits').hidden = !got.length;
        $('aw-hits').innerHTML = got.map((x, i) => `<li><button type="button" data-i="${i}"><b>${esc(x.n)}</b><small>${esc(x.t)}</small></button></li>`).join('');
        $('aw-count').hidden = !q.trim() || got.length > 0;
        $('aw-count').textContent = 'Nobody by that name who has played enough lately. Try his surname.';
      });
      $('aw-hits').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { pick(got[+b.dataset.i]); history.replaceState(null, '', `#${encodeURIComponent(m.n)}`); $('aw-q').focus(); } });
      let asked = '';
      try { asked = decodeURIComponent(location.hash.slice(1)); } catch (e) { /* not a name */ }
      pick(men.find((x) => x.n === asked) || men.find((x) => x.n === 'Joe Root') || men[0]);
    });
  }).catch(() => { $('aw-who').textContent = 'The numbers didn’t load. Try the page again.'; });
}(typeof window === 'undefined' ? globalThis : window));
