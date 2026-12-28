// The One Cricket page. assets/one-cricket-core.js reads the numbers; window.ONE_CRICKET_DATA is the file's address.
(function () {
  'use strict';
  const {OneCricket, STEADY} = OneCricketCore, LOW = -40, HIGH = 45;
  function make(tag, props, ...kids) {
    const [name, ...cls] = tag.split('.'), e = document.createElement(name);
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') e.style.cssText = v; else if (k in e) e[k] = v; else e.setAttribute(k, v);
    }
    e.append(...kids.flat().filter((x) => x != null && x !== false));
    return e;
  }
  const $ = (id) => document.getElementById(id), num = (n) => n.toLocaleString('en-GB'), over = (c, r) => (r * c.cost).toFixed(2);
  const at = (r) => (100 * (Math.min(HIGH, Math.max(LOW, 100 * r - 100)) - LOW)) / (HIGH - LOW);
  const about = (p) => [p.side, p.kind, `${num(p.balls)} balls on file`, p.first === p.last ? p.first : `${p.first}–${p.last}`].filter(Boolean).join(' · ');
  const there = (c) => (c.t < 3 ? c.name : /^(Syed|T20 Blast|SA20|ILT20)/.test(c.name) ? c.name : `the ${c.name}`);
  let O, man, view = 'comp', comp = 0, recent = true;

  function bar(c) {
    const mark = (cls, r) => make(`i.${cls}`, {style: `left:${at(r)}%`});
    return make('span.oc-track', {'aria-hidden': 'true'}, make('i.oc-mid', {style: `left:${at(1)}%`}), make('i.oc-range', {style: `left:${at(c.lo)}%;width:${at(c.hi) - at(c.lo)}%`}), mark('oc-said', c.f), c.real !== null && mark('oc-real', c.real));
  }
  function row(c) {
    const note = c.balls ? `${num(c.balls)} balls` : c.elsewhere ? 'matches not on file' : 'never bowled there';
    const said = `${c.name}, ${note}: forecast ${over(c, c.f)} an over, range ${over(c, c.lo)} to ${over(c, c.hi)}${c.real !== null ? `, really ${over(c, c.real)}` : ''}. The average there is ${c.cost.toFixed(2)}.`;
    return make('li.oc-row', null, make('span.tc-vh', null, said), make('span.oc-name', {'aria-hidden': 'true'}, c.name, make('small', null, note)), bar(c),
      make('span.oc-num', {'aria-hidden': 'true'}, over(c, c.f)), make('b.oc-num', {'aria-hidden': 'true', title: c.real !== null ? `${c.rough.toFixed(2)} before allowing for when, where and to whom he bowled` : ''}, c.real !== null ? over(c, c.real) : '–'));
  }
  function chart() {
    const all = O.cells(man, view), head = () => make('div.oc-row.oc-head', {'aria-hidden': 'true'}, make('span', null, 'Runs an over'), make('span.oc-scale', null, make('span', null, '← cheaper'), make('span', {style: `left:${at(1)}%`}, 'average there'), make('span', null, 'dearer →')), make('span.oc-num', null, 'Forecast'), make('span.oc-num', null, 'Real'));
    const list = (l) => make('ul.oc-list', null, l.map(row));
    if (view === 'phase') return [head(), list(all)];
    const been = all.filter((c) => c.balls || c.t < 3), not = all.filter((c) => !c.balls && c.t >= 3);
    return [head(), list(been), not.length > 0 && make('details', {open: been.length < 6}, make('summary', null, `${not.length} league${not.length === 1 ? '' : 's'} he hasn’t bowled in`), list(not))];
  }
  function headline() {
    const c = O.surprise(man);
    if (!c) return O.cells(man, 'comp').some((x) => x.real !== null) ? 'Every record of his is about what the rest of his cricket suggests.' : 'Too little in any one place to compare with the forecast.';
    return `${c.z < 0 ? 'Cheaper' : 'Dearer'} in ${there(c)} than the rest of his cricket suggests: ${over(c, c.real)} an over, where the forecast was ${over(c, c.f)}.`;
  }
  function print() {
    const ways = ['Ones and twos', 'Fours', 'Sixes'], places = ['Tests', 'ODIs', 'T20Is'];
    const cell = (x) => { const d = Math.round(x / 10 - 100); return make('td', {style: `--t:${Math.min(1, Math.abs(d) / 45)}`, className: d < 0 ? 'is-less' : d > 0 ? 'is-more' : ''}, d === 0 ? '0%' : `${d > 0 ? '+' : '−'}${Math.abs(d)}%`); };
    return make('table.oc-print', null, make('thead', null, make('tr', null, make('th', null, make('span.tc-vh', null, 'Scored in')), places.map((p) => make('th', {scope: 'col'}, p)))),
      make('tbody', null, ways.map((w, m) => make('tr', null, make('th', {scope: 'row'}, w), places.map((_, f) => cell(man.print[3 * f + m]))))));
  }
  function drawMan() {
    $('oc-name').textContent = man.name; $('oc-about').textContent = about(man); $('oc-headline').textContent = headline();
    $('oc-chart').replaceChildren(...chart().filter(Boolean));
    $('oc-print').replaceChildren(print());
    $('oc-twins').replaceChildren(...O.twins(man).map(({p}) => make('li', null, who(p), make('small', null, [p.side, p.kind].filter(Boolean).join(' · ')))));
    for (const b of document.querySelectorAll('#oc-view button')) b.setAttribute('aria-pressed', String(b.dataset.view === view));
  }
  const who = (p) => make('button.oc-who', {type: 'button', onclick: () => { pick(p); $('oc-man').scrollIntoView({block: 'start'}); $('oc-name').focus({preventScroll: true}); }}, p.name);
  function pick(p, quiet) {
    man = p; drawMan();
    $('oc-q').value = ''; $('oc-found').replaceChildren();
    if (!quiet) { $('oc-live').textContent = `${p.name}. ${headline()}`; try { history.replaceState(null, '', `?p=${encodeURIComponent(p.name)}`); } catch (e) { /* opened from a file */ } }
  }
  function drawComp() {
    const said = (x) => `${over(x, x.lo)}–${over(x, x.hi)}`, none = (t) => make('li.oc-none', null, t);
    $('oc-never').replaceChildren(...O.never(comp, recent).map(({p, c}) => make('li', null, who(p), make('small', null, [p.side, p.kind].filter(Boolean).join(' · ')), make('b', null, over(c, c.f)), make('span', null, said(c)))));
    for (const [id, way] of [['oc-cheap', -1], ['oc-dear', 1]]) {
      const l = O.odd(comp, way);
      $(id).replaceChildren(...(l.length ? l.map(({p, c}) => make('li', null, who(p), make('small', null, `${num(c.balls)} balls`), make('b', null, over(c, c.real)), make('span', null, `said ${over(c, c.f)}`))) : [none(`Nobody with ${STEADY} balls there is outside his range on this side.`)]));
    }
    const name = O.meta.comps[comp], average = `The average over there costs ${O.meta.cost[comp].toFixed(2)} off the bat.`;
    $('oc-never-h').textContent = `Never bowled in ${there({t: comp, name})}`; $('oc-odd-h').textContent = `Different men in ${there({t: comp, name})}`; $('oc-average').textContent = average;
  }
  function start(file) {
    O = OneCricket(file);
    const q = $('oc-q'), found = $('oc-found');
    const fill = () => { const l = O.find(q.value); found.replaceChildren(...l.map((p) => make('button', {type: 'button', onclick: () => pick(p)}, p.name, make('small', null, `${p.side}, ${p.first}–${p.last}`))), ...(q.value.trim() && !l.length ? [make('p.tc-note', null, `No bowler by that name with ${O.meta.least} balls or more.`)] : [])); };
    q.addEventListener('input', fill);
    q.addEventListener('keydown', (e) => { if (e.key === 'Enter' && found.querySelector('button')) { e.preventDefault(); found.querySelector('button').click(); } if (e.key === 'ArrowDown' && found.querySelector('button')) { e.preventDefault(); found.querySelector('button').focus(); } });
    for (const b of document.querySelectorAll('#oc-view button')) b.addEventListener('click', () => { view = b.dataset.view; drawMan(); });
    $('oc-comp').replaceChildren(...O.meta.comps.map((c, t) => make('option', {value: String(t)}, c)));
    $('oc-comp').addEventListener('change', (e) => { comp = Number(e.target.value); drawComp(); });
    $('oc-recent').addEventListener('change', (e) => { recent = e.target.checked; drawComp(); });
    const asked = new URLSearchParams(location.search).get('p');
    pick((asked && O.named(asked)) || O.named('JJ Bumrah') || O.men[0], true);
    drawComp();
    $('oc-body').hidden = false; $('oc-wait').hidden = true;
  }
  fetch(window.ONE_CRICKET_DATA).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(unpack).then(start).catch(() => { $('oc-wait').textContent = 'The numbers didn’t load. Reload the page to try again.'; });
}());
