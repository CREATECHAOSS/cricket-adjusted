/* Against All Odds: the words and lists (scripts/test_odds.js runs them), then the page. Draws data/odds/ (scripts/odds_page.py). */
(function (root) {
  'use strict';
  const FORMS = ['TEST', 'ODI', 'T20I', 'LEAGUE'], JOBS = ['bat', 'bowl', 'both'];
  const FORM = {TEST: 'Tests', ODI: 'ODIs', T20I: 'T20 internationals', LEAGUE: 'T20 leagues'}, ONE = {TEST: 'Test', ODI: 'ODI', T20I: 'T20 international', LEAGUE: 'T20 league'};
  const JOB = {bat: 'Innings', bowl: 'Spells', both: 'Bat and ball'}, DAYS = {bat: 'innings', bowl: 'spells', both: 'matches with bat and ball'};
  const LEAGUES = {IPL: 'IPL', BBL: 'Big Bash', PSL: 'PSL', CPL: 'CPL', NTB: 'T20 Blast', SMA: 'Syed Mushtaq Ali Trophy', SAT: 'SA20', ILT: 'ILT20', MLC: 'Major League Cricket', BPL: 'BPL', LPL: 'LPL'};
  const TH = [, 'first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth', 'last'];
  const plural = (n, w) => `${n.toLocaleString('en-GB')} ${w}${n === 1 ? '' : 's'}`;
  const num = (n) => n.toLocaleString('en-GB');

  /* Eleven numbers from a file as a day. D: page.json */
  function open(D, kind, r) {
    const [form, job] = D.kinds[kind].split('_'), [date, t, o, c, place, a, b, mu, n] = r;
    return {kind, form, job, date, team: D.teams[t], opp: D.teams[o], comp: D.comps[c], place, a, b, mu, n, cap: (D.lists[D.kinds[kind]] || {}).cap};
  }
  const odds = (d) => (d.n ? `About 1 in ${num(d.n)}` : `Rarer than 1 in ${num(d.cap)}`);
  const feat = (d) => (d.job === 'bat' ? (d.a === 1 ? '1 run' : d.a === 0 ? 'A nought' : `${d.a}${d.b ? '' : ' not out'}`) : d.job === 'bowl' ? `${d.a} for ${d.b}` : `${plural(d.a, 'run')} and ${plural(d.b, 'wicket')}`);
  const day = (s) => new Date(`${s}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
  const where = (d) => `${d.team} v ${d.opp}, ${d.form === 'LEAGUE' ? LEAGUES[d.comp] : ONE[d.form]}, ${day(d.date)}`;

  /* What was usual for him there. */
  function usual(d) {
    if (d.job === 'both') return '';
    const mu = d.mu < 10 ? d.mu.toFixed(1) : String(Math.round(d.mu));
    if (d.job === 'bowl') return `He came on ${d.place > 11 ? 'last' : TH[d.place]}. The usual for him there: ${mu} wickets.`;
    return `${d.place > 10 ? 'He came in last.' : d.place < 3 ? 'He opened.' : `He batted at ${d.place}.`} The usual for him there: ${mu} runs.`;
  }

  /* How likely a man with that many days is to have one that rare. */
  function luck(d, days) {
    const p = 1 - Math.pow(1 - 1 / (d.n || d.cap), days), pc = Math.round(p * 100);
    if (days < 2 || (d.n && d.n < 2)) return '';
    const chance = p < .01 ? 'less than 1%' : `${d.n ? 'about' : 'less than'} ${Math.max(pc, 1)}%`;
    return `Give him ${num(days)} ${DAYS[d.job]}, and the chance of at least one day this rare is ${pc > 97 ? 'nearly 100%' : chance}.`;
  }

  /* A man's days, rarest first. Beyond the cap we can't say which is rarer, so the further cap comes first. */
  const size = (d) => d.n || d.cap * 1.0001;
  const own = (D, rows) => rows.map(([kind, days, ...r]) => Object.assign(open(D, kind, r), {days})).sort((x, y) => size(y) - size(x) || x.kind - y.kind);

  const plain = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f’'.]/g, '');
  const text = (m) => ` ${plain(m[0]).replace(/[^a-z0-9]+/g, ' ')}`;
  /* Every word typed must start a word of his name. */
  function find(T, q) {
    const w = plain(q).split(/[^a-z0-9]+/).filter(Boolean), out = [];
    if (w.length) T.forEach((t, i) => { if (w.every((x) => t.includes(` ${x}`))) out.push(i); });
    return out;
  }
  const years = (e, i) => (i === 0 ? `Up to ${e[1]}` : i === e.length - 2 ? `${e[i] + 1} on` : `${e[i] + 1}–${e[i + 1]}`);
  const eras = (D, form) => D.eras[form === 'T20I' || form === 'LEAGUE' ? 'T20' : form];
  const top = (D, key, era) => D.lists[key].rows.filter((r) => era < 0 || r[2] === era).map((r) => Object.assign(open(D, D.kinds.indexOf(key), r.slice(3)), {name: r[0], man: r[1]}));
  function balance(D, key) {
    const L = D.lists[key], [form, job] = key.split('_');
    return `Among ${num(L.days)} ${DAYS[job]} in ${FORM[form]} since ${L.first}, luck alone should give about ${Math.round(L.due)} days rarer than 1 in ${num(L.cap)}. There were ${L.came}. Past that point the order is our model’s opinion, and nobody can check it.`;
  }

  const api = {open, odds, feat, where, usual, luck, own, text, find, years, eras, top, balance, FORMS, JOBS, LEAGUES};
  if (typeof module !== 'undefined') { module.exports = api; return; }

  // ---------------------------------------------------------------- the page
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const F = root.ODDS, get = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(u); return r.json(); });
  let people = null;
  const everyone = () => people || (people = get(F.men).then((M) => { M.text = M.men.map(text); return M; }).catch((e) => { people = null; throw e; }));
  const FAMOUS = ['Ashton Agar', 'Ian Botham', 'VVS Laxman', 'Jim Laker', 'Donald Bradman', 'Rohit Sharma'];

  get(F.page).then((D) => {
    const shards = {};
    let turn = 0;
    function show(i, move) {
      const mine = ++turn, s = (i % 64).toString(16).padStart(2, '0');
      shards[s] = shards[s] || get(`${F.shards}${s}.json?v=${D.last}`);
      return Promise.all([everyone(), shards[s]]).then(([M, S]) => {
        if (mine !== turn) return;
        const [name, side, lo, hi] = M.men[i], days = own(D, S[i]), d = days[0];
        $('ao-who').textContent = `${name}, ${M.teams[side]}, ${lo === hi ? lo : `${lo} to ${hi}`}`;
        $('ao-what').textContent = `${feat(d)}, ${where(d)}`;
        $('ao-odds').textContent = d.n && d.n < 2 ? 'Nothing out of the ordinary' : odds(d);
        $('ao-say').textContent = `${usual(d)} ${luck(d, d.days)}`.trim();
        $('ao-own').innerHTML = days.slice(1).filter((x) => !x.n || x.n >= 5).map((x) => `<li><b>${esc(feat(x))}</b><em>${odds(x)}</em><small>${esc(where(x))}. ${esc(usual(x))}</small></li>`).join('');
        $('ao-famous').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', b.textContent === name));
        if (move) { history.replaceState(null, '', `#${encodeURIComponent(name)}`); $('ao-panel').scrollIntoView({block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'}); }
      }).catch(() => { delete shards[s]; if (mine === turn) $('ao-say').textContent = 'His days didn’t load. Try again.'; });
    }
    const named = (name, move) => everyone().then((M) => { const i = M.men.findIndex((m) => m[0] === name); if (i >= 0) show(i, move); return i >= 0; });

    $('ao-famous').innerHTML = FAMOUS.map((n) => `<button type="button">${esc(n)}</button>`).join('');
    $('ao-famous').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) named(b.textContent, true); });
    $('ao-q').addEventListener('focus', () => everyone().catch(() => {}));
    $('ao-q').addEventListener('input', () => everyone().then((M) => {
      const q = $('ao-q').value, got = find(M.text, q);
      $('ao-hits').hidden = !got.length;
      $('ao-hits').innerHTML = got.slice(0, 8).map((i) => `<li><button type="button" data-i="${i}"><b>${esc(M.men[i][0])}</b><small>${esc(M.teams[M.men[i][1]])}, ${M.men[i][2]} to ${M.men[i][3]}</small></button></li>`).join('');
      $('ao-count').hidden = !q.trim();
      $('ao-count').textContent = !got.length ? 'Nobody by that name. Scorecards often use initials, so try his surname.' : got.length > 8 ? `The busiest 8 of ${got.length}. Add a name to narrow it.` : `${plural(got.length, 'man').replace('mans', 'men')}.`;
    }).catch(() => { $('ao-count').hidden = false; $('ao-count').textContent = 'The names didn’t load. Try again.'; }));
    $('ao-hits').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) show(+b.dataset.i, true); });

    let form = 'TEST', job = 'bat', era = -1, whole = false;
    const chips = (id, list, on) => { $(id).innerHTML = list.map(([v, n]) => `<button type="button" data-v="${v}" aria-pressed="${v === on}">${esc(n)}</button>`).join(''); };
    function list() {
      if (!D.lists[`${form}_${job}`]) job = 'bat';
      const key = `${form}_${job}`, E = eras(D, form), rows = top(D, key, era), all = era < 0 ? rows.slice(0, 25) : rows.slice(0, 15);
      chips('ao-forms', FORMS.map((f) => [f, FORM[f]]), form);
      chips('ao-jobs', JOBS.filter((j) => D.lists[`${form}_${j}`]).map((j) => [j, JOB[j]]), job);
      chips('ao-eras', [[-1, 'All years'], ...E.slice(1).map((_, i) => [i, years(E, i)]).filter(([i]) => D.lists[key].rows.some((r) => r[2] === i))], era);
      $('ao-top').innerHTML = all.slice(0, whole ? 25 : 10).map((d) => `<li><span><button type="button" data-i="${d.man}">${esc(d.name)}</button> <b>${esc(feat(d))}</b></span><em>${odds(d)}</em><small>${esc(where(d))}. ${esc(usual(d))}</small></li>`).join('');
      $('ao-more').hidden = whole || all.length <= 10;
      $('ao-luck').textContent = balance(D, key);
    }
    const on = (id, f) => $(id).addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { f(b.dataset.v); whole = false; list(); $(id).querySelector(`[data-v="${b.dataset.v}"]`)?.focus(); } });
    on('ao-forms', (v) => { form = v; era = -1; });
    on('ao-jobs', (v) => { job = v; era = -1; });
    on('ao-eras', (v) => { era = +v; });
    $('ao-more').addEventListener('click', () => { whole = true; list(); });
    $('ao-top').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) show(+b.dataset.i, true); });
    list();
    let asked = '';
    try { asked = decodeURIComponent(location.hash.slice(1)); } catch (e) { /* not a name */ }
    (asked ? named(asked) : Promise.resolve(false)).then((ok) => ok || named(FAMOUS[0])).catch(() => { $('ao-say').textContent = 'The names didn’t load. Try the page again.'; });
  }).catch(() => { $('ao-say').textContent = 'The days didn’t load. Try the page again.'; });
}(typeof window === 'undefined' ? globalThis : window));
