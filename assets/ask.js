// Ask Cricket, the page: the box, the choices under it, and the files each question needs, fetched only when asked for.
(function () {
  'use strict';
  const C = window.AskCore, R = window.AskRead, S = window.AskSay, $ = (id) => document.getElementById('ask-' + id), esc = S.esc, V = window.ASK_DATA.v;
  const held = {}, plain = new Map();
  let who, words, read, q = null, text = '', most = 10, turn = 0, notes = [];
  const get = (f) => fetch(`../data/ask/${f}.json?v=${V}`).then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.status))));
  const file = (f) => { if (!plain.has(f)) plain.set(f, get(f).then((d) => { held[f] = f.startsWith('balls') ? C.unpack(d) : d; }).catch((e) => { plain.delete(f); throw e; })); return plain.get(f); };
  const say = (t) => { $('live').textContent = t; };

  // ---- how it was read, as choices ----
  function choices() {
    const on = S.shown(q), rest = R.KEYS.filter((k) => !on.includes(k) && !['man', 'vs', 'order'].includes(k)), men = (q.ids || []).map((i) => ['man', i]).concat(q.vsId != null ? [['vs', q.vsId]] : []);
    const select = (k) => {
      const l = S.options(k, q, words), opt = (o) => `<option value="${esc(o[0])}"${(q[k] || '') === o[0] ? ' selected' : ''}>${esc(o[1])}</option>`;
      const inside = k === 'what' ? (q.ids && q.ids.length ? opt(l[0]) : '') + S.JOBS.map(([t, j]) => `<optgroup label="${t}">${l.filter((o) => o[0] && C.WHAT[o[0]].job === j).map(opt).join('')}</optgroup>`).join('') : l.map(opt).join('');
      return `<label class="ask-pick${q[k] ? ' is-set' : ''}"><span>${S.NAME[k]}</span><select data-k="${k}">${inside}</select></label>`;
    };
    $('picks').innerHTML = men.map(([k, i], n) => `<span class="ask-pick is-set ask-man"><span>${k === 'vs' ? S.NAME.vs : S.NAME.man}</span><b>${esc(who[i][0])}${who[i][3] ? `<small>${esc(who[i][3])}</small>` : ''}</b><button type="button" data-drop="${n}" aria-label="Take out ${esc(who[i][0])}">×</button></span>`).join('') + on.map(select).join('')
      + `<label class="ask-pick ask-add"><span>Add</span><select data-k="+"><option value="">a choice…</option>${rest.map((k) => `<option value="${k}">${S.NAME[k]}</option>`).join('')}</select></label>`;
    $('said').innerHTML = notes.map((t) => `<li>${esc(t)}</li>`).join('');
    $('read').hidden = false;
  }
  /** After a choice changes, drop what no longer makes sense with it. */
  function tidy(k, was) {
    if (k === 'what') { delete q.min; delete q.order; if (q.pos && (q.what === 'stand') !== (was === 'stand')) delete q.pos; }
    if (k === 'fmt') {
      const o = q.overs && Object.values(C.PHASE).flatMap((p) => Object.entries(p)).find((e) => e[1] === q.overs);
      if (q.overs) { const g = q.fmt === 'TEST' || q.fmt === 'ODI' ? q.fmt : 'T20'; q.overs = o && !q.fmt ? o[0] : C.PHASE[g][o ? o[0] : q.overs] || (q.fmt === 'TEST' || !q.fmt ? '' : q.overs); }
      if (q.event) delete q.event;
      for (const s of ['team', 'against']) if (q[s] && q.fmt && q.fmt !== 'T20' && !words.sides[q.fmt].includes(C.name(q[s]))) delete q[s];
    }
    if (k === 'event') { const f = {World_Cup: 'ODI', T20_World_Cup: 'T20I', Champions_Trophy: 'ODI', World_Test_Championship: 'TEST', Ashes: 'TEST'}[q.event]; if (f) q.fmt = f; }
    if (q.from && q.to && +q.from > +q.to) { if (k === 'from') delete q.to; else delete q.from; }
    for (const x of Object.keys(q)) if (q[x] === '' || q[x] == null || x === 'ids' && !q.ids.length) delete q[x];
    if (q.vsId != null && !q.ids) { q.ids = [q.vsId]; delete q.vsId; delete q.vs; }
    if (!q.ids && !q.what) q.what = 'runs';
  }

  // ---- the answer ----
  async function answer() {
    const mine = ++turn, sets = q.fmt ? [q.fmt] : C.used(q), out = $('out');
    history.replaceState(null, '', `#${R.link(q, who)}${text ? `&q=${encodeURIComponent(text)}` : ''}`);
    $('act').hidden = false; out.innerHTML = '';
    if (!C.used(q).length) { out.innerHTML = '<section class="tc-card"><p class="ask-none">No kind of cricket here has all of that together. Change a choice above.</p></section>'; return; }
    const spans = [], extra = new Set(), bare = [];
    for (const f of sets) {                                                // one format at a time, so the first answer doesn't wait for the last
      const one = {...q, fmt: f}, need = C.files(one), fresh = need.filter((x) => !held[x]), kb = fresh.reduce((s, x) => s + (words.size[x] || 0), 0);
      if (!C.used(one).length) continue;
      const box = document.createElement('div');
      box.innerHTML = `<section class="tc-card"><p class="ask-none">Counting ${esc(R.LONG[f])}${kb > 50 ? `. This fetches ${kb >= 1000 ? `${(kb / 1024).toFixed(1)} MB` : `${kb} KB`} the first time` : ''}…</p></section>`;
      out.append(box);
      try { await Promise.all(fresh.map(file)); } catch (e) { if (mine === turn) box.innerHTML = '<section class="tc-card"><p class="ask-none">The balls didn’t load. Check your connection and ask again.</p></section>'; continue; }
      await new Promise((r) => setTimeout(r, 0));
      if (mine !== turn) return;
      const a = C.answer(one, held, who), draw = (n) => { box.innerHTML = a.groups.map((g) => S.card(q, g, who, words, n)).join(''); const b = box.querySelector('.ask-more'); if (b) b.onclick = () => draw(n + 40); };
      if (sets.length > 1 && a.groups.every(S.empty)) { box.remove(); bare.push(R.LONG[f]); } else draw(most);
      spans.push(...a.spans); a.notes.forEach((n) => extra.add(n));
    }
    if (bare.length) out.insertAdjacentHTML('beforeend', `<section class="tc-card"><p class="ask-none">Nothing in ${esc(bare.join(' or '))}.</p></section>`);
    out.insertAdjacentHTML('beforeend', `<ul class="ask-since">${[...S.since(spans), ...extra].map((t) => `<li>${esc(t)}</li>`).join('')}</ul>`);
    say('Answered.');
  }
  function refuse(r) {
    turn++; q = null; $('read').hidden = true; $('act').hidden = true;
    history.replaceState(null, '', `#q=${encodeURIComponent(text)}`);
    const near = r.rest && r.rest.trim(), got = near && near !== R.plain(text).trim() ? read(near) : null, ok = got && !got.cant;
    $('out').innerHTML = `<section class="tc-card ask-cant"><h2 class="tc-h2">I can’t answer that one</h2><p>${esc(r.why)}</p>${ok ? `<p>The nearest I can do:</p><button type="button" class="ask-try" data-ask="${esc(near)}">${esc(got.q.fmt ? S.title(got.q, C.used(got.q), who, words) : near)}</button>` : ''}</section>`;
    say(`Can’t answer that. ${r.why}`);
  }
  function ask(t, focus) {
    text = t.trim(); if (!text) return;
    $('q').value = text;
    const r = read(text); most = 10;
    if (r.cant) return refuse(r);
    q = r.q; notes = r.said; choices(); answer();
    if (focus) $('read').scrollIntoView({block: 'start'});
  }

  $('form').addEventListener('submit', (e) => { e.preventDefault(); if (read) ask($('q').value, true); });
  document.addEventListener('click', (e) => {
    const t = e.target.closest('.ask-try'), d = e.target.closest('[data-drop]');
    if (t && read) ask(t.dataset.ask || t.textContent, true);
    if (d) { const n = +d.dataset.drop, k = (q.ids || []).length; if (n < k) q.ids.splice(n, 1); else { delete q.vsId; delete q.vs; } changed('man'); }
  });
  function changed(k, was) { tidy(k, was); notes = []; text = ''; $('q').value = ''; choices(); answer(); }
  $('picks').addEventListener('change', (e) => {
    const k = e.target.dataset.k, v = e.target.value;
    if (k === '+') { if (!v) return; const o = S.options(v, q, words)[1]; q[v] = o[0]; changed(v); const s = $('picks').querySelector(`[data-k="${v}"]`); if (s) s.focus(); return; }
    const was = q[k]; if (v) q[k] = v; else delete q[k];
    changed(k, was); const s = $('picks').querySelector(`[data-k="${k}"]`); if (s) s.focus();
  });
  $('copy').addEventListener('click', () => { navigator.clipboard.writeText(location.href).then(() => { $('copy').textContent = 'Copied'; setTimeout(() => { $('copy').textContent = 'Copy link'; }, 1600); }, () => { $('copy').textContent = 'Copy it from the address bar'; }); });

  function open() {
    const h = location.hash.slice(1), m = h.match(/(?:^|&)q=([^&]*)/), at = R.unlink(h, who);
    let t = ''; try { t = m ? decodeURIComponent(m[1]) : ''; } catch (e) { /* a broken link: go by the rest */ }
    if (at.what && !C.WHAT[at.what]) delete at.what;
    if (at.what || at.ids) { q = at; text = t; $('q').value = t; const r = t && read(t); notes = r && !r.cant && R.link(r.q, who) === R.link(q, who) ? r.said : []; tidy(); choices(); answer(); } else if (t) ask(t); else ask('best IPL death bowlers since 2020');      // one league: every T20 on file is 1.6 MB
  }
  Promise.all([get('who'), get('words')]).then(([a, b]) => {
    who = a; words = b; read = R.reader(who, words);
    // add a man, or change one, by name
    window.FindMan.finder($('who'), $('hits'), () => Promise.resolve(who.map((r, i) => [r[0], i, r[3], null, null, r[1] || '']).sort((x, y) => who[y[1]][5] - who[x[1]][5])), (r) => { if (!q) return; q.ids = [...new Set([...(q.ids || []), r[1]])].slice(-4); if (C.WHAT[q.what] && ['team', 'pair'].includes(C.WHAT[q.what].job) && q.what !== 'stand') delete q.what; changed('man'); });
    open();
    window.addEventListener('hashchange', open);
  }).catch(() => { $('out').innerHTML = '<section class="tc-card"><p class="ask-none">The page didn’t load. Check your connection and try again.</p></section>'; });
}());
