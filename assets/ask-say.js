// Ask Cricket, the words: the choices a reading is shown as, and an answer as HTML. No page needed, so test_ask.js can run it all.
(function (root) {
  'use strict';
  const C = root.AskCore || require('./ask-core.js'), R = root.AskRead || require('./ask-read.js'), LONG = R.LONG;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c])), n0 = (v) => Math.round(v).toLocaleString('en-GB'), cap = (s) => s[0].toUpperCase() + s.slice(1), under = (s) => s.replace(/ /g, '_');
  const MONTH = 'January February March April May June July August September October November December'.split(' ');
  const day = (d) => `${+d.slice(6)} ${MONTH[+d.slice(4, 6) - 1]} ${d.slice(0, 4)}`, short = (d) => `${+d.slice(6)} ${MONTH[+d.slice(4, 6) - 1].slice(0, 3)} ${d.slice(0, 4)}`;
  const WHAT = {   // [in the list, after a number, decimals]
    runs: ['Runs', 'runs'], avg: ['Batting average', 'runs each time out', 2], sr: ['Strike rate', 'runs per 100 balls', 1], hs: ['Highest score', ''], hundreds: ['Hundreds', 'hundreds'], fifties: ['Fifties (50 to 99)', 'fifties'], sixes: ['Sixes', 'sixes'], fours: ['Fours', 'fours'],
    isix: ['Most sixes in an innings', 'sixes'], ifour: ['Most fours in an innings', 'fours'], ducks: ['Ducks', 'ducks'], outs: ['Times out', 'times out'], balls: ['Balls faced', 'balls'], innings: ['Innings', 'innings'], dot: ['Dot balls, batting', '% dot balls', 1], bpct: ['Balls hit for four or six', '% of balls hit for four or six', 1], fast50: ['Fastest fifty', 'balls'], fast100: ['Fastest hundred', 'balls'],
    wkts: ['Wickets', 'wickets'], bavg: ['Bowling average', 'runs a wicket', 2], econ: ['Economy', 'runs an over', 2], bsr: ['Balls per wicket', 'balls a wicket', 1], bbi: ['Best bowling', ''], fivefors: ['Five wickets in an innings', 'five-wicket hauls'], bdot: ['Dot balls, bowling', '% dot balls', 1], maidens: ['Maidens', 'maidens'],
    matches: ['Matches batted or bowled in', 'matches'], stand: ['Partnerships', 'runs'], total: ['Team totals', ''], chase: ['Chases that won', ''], defended: ['Totals defended', ''], wins: ['Matches won', 'wins'], winpct: ['Matches won, %', '% won', 1]};
  const JOBS = [['Batting', 'bat'], ['Bowling', 'bowl'], ['Either', 'both'], ['Partnerships', 'pair'], ['Sides', 'team']];
  const LISTS = {
    fmt: [['', 'Tests, ODIs, T20Is apart'], ...Object.entries(LONG).map(([k, v]) => [k, cap(v)])], stage: [['', 'Every round'], ['final', 'Finals'], ['semi-final', 'Semi-finals'], ['quarter-final', 'Quarter-finals'], ['knockout', 'All knockouts']],
    event: [['', 'Any event'], ['World_Cup', 'World Cup'], ['T20_World_Cup', 'T20 World Cup'], ['Champions_Trophy', 'Champions Trophy'], ['Asia_Cup', 'Asia Cup'], ['World_Test_Championship', 'World Test Championship'], ['Ashes', 'The Ashes']],
    inn: [['', 'Every innings'], ['1', 'First innings'], ['2', 'Second innings'], ['3', 'Third innings (Tests)'], ['4', 'Fourth innings (Tests)']], at: [['', 'Home and away'], ['home', 'At home'], ['away', 'Away'], ['neutral', 'Neutral grounds']], result: [['', 'Any result'], ['won', 'His side won'], ['lost', 'His side lost'], ['drawn', 'Drawn or tied']],
    kind: [['', 'All bowling'], ['pace', 'Pace'], ['spin', 'Spin'], ['right-arm_pace', 'Right-arm pace'], ['left-arm_pace', 'Left-arm pace'], ['off-spin', 'Off spin'], ['leg-spin', 'Leg spin'], ['left-arm_spin', 'Left-arm spin']], how: [['', 'Out any way'], ['bowled', 'Bowled'], ['caught', 'Caught'], ['lbw', 'Lbw'], ['stumped', 'Stumped'], ['run_out', 'Run out'], ['hit_wicket', 'Hit wicket']],
    pos: [['', 'Batting anywhere'], ['1-2', 'Opening'], ['1-3', 'Top three'], ['4-7', 'Numbers 4 to 7'], ['8-11', 'Numbers 8 to 11'], ...[3, 4, 5, 6, 7, 8, 9, 10, 11].map((i) => [`${i}-${i}`, `Number ${i}`])], sides: [['', 'Every national side'], ['full', 'Only the 12 full members']],
    by: [['', 'All together'], ['year', 'By year'], ['against', 'By opponent'], ['in', 'By country'], ['ground', 'By ground'], ['at', 'Home and away'], ['inn', 'By innings'], ['result', 'Won and lost'], ['phase', 'By part of the innings'], ['kind', 'By kind of bowling'], ['pos', 'By batting place'], ['event', 'By tournament'], ['vs', 'By the man he faced']]};
  const NAME = {what: 'What', man: 'Man', vs: 'Facing', fmt: 'Cricket', team: 'Side', against: 'Against', from: 'From', to: 'To', overs: 'Overs', inn: 'Innings', kind: 'Bowling', event: 'Tournament', stage: 'Round', ground: 'Ground', in: 'Country', at: 'Where', pos: 'Batting place', how: 'How out', result: 'Result', sides: 'Sides', min: 'At least', order: 'Order', by: 'Split'};
  const UNIT = {i: 'innings', b: 'balls', r: 'runs', w: 'wickets', m: 'matches'}, least = (m) => `${n0(parseInt(m, 10))} ${UNIT[m.slice(-1)]}`, stand = (p) => { const n = +p.split('-')[0]; return `${n}${['th', 'st', 'nd', 'rd'][n] || 'th'} wicket`; };

  /** [[value, words]] for one choice, the one in use included even when it's an odd one. */
  function options(k, q, words) {
    const fmt = q.fmt, group = fmt === 'TEST' || fmt === 'ODI' ? fmt : fmt ? 'T20' : null;
    let l;
    if (k === 'order') { const up = (C.WHAT[q.what] || {better: 1}).better > 0; l = [['', up ? 'Highest first' : 'Lowest first'], ['low', up ? 'Lowest first' : 'Highest first']]; } else if (k === 'what') l = [['', 'His whole record'], ...Object.entries(WHAT).map(([a, b]) => [a, b[0]])];
    else if (k === 'team' || k === 'against') { const s = fmt && fmt !== 'T20' ? words.sides[fmt] : words.sides.T20I.slice(0, 40); l = [['', k === 'team' ? 'Any side' : 'Anybody'], ...s.slice().sort().map((t) => [under(t), t])]; } else if (k === 'from' || k === 'to') {
      const last = +words.span.cards.ODI[1].slice(0, 4), first = fmt && fmt !== 'T20' ? +((words.span.cards[fmt] || words.span.balls[fmt])[0].slice(0, 4)) : fmt ? 2005 : 1877;
      l = [['', k === 'from' ? 'The start' : 'Now']]; for (let y = last; y >= first; y--) l.push([String(y), String(y)]);
    } else if (k === 'ground') l = [['', 'Anywhere'], ...words.grounds.filter((g) => g[4] >= 8).map((g) => [g[0], g[2] && !g[1].includes(g[2]) ? `${g[1]}, ${g[2]}` : g[1]]).sort((a, b) => (a[1] < b[1] ? -1 : 1))];
    else if (k === 'in') { const m = new Map(); for (const g of words.grounds) m.set(g[3], (m.get(g[3]) || 0) + g[4]); l = [['', 'Anywhere'], ['Asia', 'Asia'], ...[...m].filter((x) => x[1] >= 8 && x[0]).map((x) => x[0]).sort().map((c) => [under(c), c])]; } else if (k === 'overs') {
      l = [['', 'Every over']];
      if (group === 'T20') l.push(['1-6', '1 to 6, powerplay'], ['7-15', '7 to 15, middle'], ['16-20', '16 to 20, death'], ['1-10', '1 to 10'], ['11-20', '11 to 20'], ['20-20', 'The 20th']);
      else if (group === 'ODI') l.push(['1-10', '1 to 10, powerplay'], ['11-40', '11 to 40, middle'], ['41-50', '41 to 50, death'], ['1-25', '1 to 25'], ['26-50', '26 to 50']);
      else if (group === 'TEST') l.push(['1-20', '1 to 20, new ball'], ['21-80', '21 to 80'], ['81-100', '81 to 100']);
      else l.push(['powerplay', 'Powerplay'], ['middle', 'Middle overs'], ['death', 'Death overs']);
    } else if (k === 'min') { const w = C.WHAT[q.what], u = !w || !w.ratio ? (w && w.job === 'team' ? 'm' : 'i') : w.job === 'bat' && w.ratio[1] === 'o' ? 'i' : 'b'; l = [['', 'Our usual'], ...(u === 'b' ? [30, 60, 120, 300, 600, 1200, 3000, 6000] : [5, 10, 20, 30, 50, 100]).map((n) => [n + u, least(n + u)])]; } else l = LISTS[k].slice();
    if (k === 'pos' && q.what === 'stand') l = [['', 'Any wicket'], ...[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((i) => [`${i}-${i}`, stand(`${i}`)])];
    if (q[k] && !l.some((o) => o[0] === q[k])) l.push([q[k], k === 'overs' ? q[k].replace('-', ' to ') : k === 'pos' ? `Numbers ${q[k].replace('-', ' to ')}` : k === 'min' ? least(q[k]) : k === 'ground' ? (words.grounds.find((g) => g[0] === q[k]) || [0, q[k]])[1] : C.name(q[k])]);
    return l;
  }
  /** Which choices to show: the ones in use, and the ones that always matter. */
  function shown(q) {
    const men = q.ids && q.ids.length, w = C.WHAT[q.what], on = new Set(['what', 'fmt', ...R.KEYS.filter((k) => q[k] && !['man', 'vs'].includes(k))]);
    if (!men) { on.add('order'); if (w && w.ratio || q.what === 'winpct') on.add('min'); }
    return R.KEYS.filter((k) => on.has(k));
  }

  // ---- the answer ----
  const who0 = (who, i) => who[i][0], man = (who, i) => (who[i][2] ? `<a href="../player/#${esc(who[i][2])}">${esc(who[i][0])}</a>` : esc(who[i][0]));
  function figure(r, what) {
    const d = WHAT[what][2];
    if (what === 'bbi') return `${r.o} for ${r.r}`;
    if (what === 'hs') return `${n0(r.v)}${r.o ? '' : '*'}`;
    if (what === 'stand') return `${n0(r.v)}${r.out ? '' : '*'}`;
    if (['total', 'chase', 'defended'].includes(what)) return r.w >= 10 ? n0(r.v) : `${n0(r.v)} for ${r.w}`;
    return d ? r.v.toFixed(d) : n0(r.v);
  }
  /** Whether a group has nothing in it. */
  const empty = (g) => (g.shape === 'line' ? ![...g.bat || [], ...g.bowl || []].some((t) => t.inns) : !g.rows.length);
  const BLIND = 'For some old innings the balls weren’t written down. Those are left out of the balls, and of any rate per ball.';
  const span = (r, what) => (r.lo == null ? '' : `${r.lo.toFixed(WHAT[what][2] > 1 ? 1 : 0)} to ${r.hi.toFixed(WHAT[what][2] > 1 ? 1 : 0)}`);
  const PART = {powerplay: 'Powerplay', middle: 'Middle overs', death: 'Death overs', whole: 'All overs', home: 'Home', away: 'Away', neutral: 'Neutral', won: 'Won', lost: 'Lost', neither: 'Drawn, tied or no result'};
  function part(q, sub, who) {
    if (q.by === 'kind') return C.KINDS[sub]; if (q.by === 'vs') return who0(who, sub); if (q.by === 'inn') return sub ? `Innings ${sub}` : 'Innings not known';
    if (q.by === 'pos') return `Number ${sub}`; return PART[sub] || String(sub);
  }
  const SPLIT = {year: 'Year', against: 'Against', in: 'Country', ground: 'Ground', at: 'Where', inn: 'Innings', result: 'Result', phase: 'Overs', kind: 'Bowling', pos: 'Place', event: 'Tournament', vs: 'Facing'};

  /** The question as it was read, in a line. */
  function title(q, set, who, words) {
    const w = q.what && WHAT[q.what][0], men = (q.ids || []).map((i) => who0(who, i)), get = (k) => (options(k, q, words).find((o) => o[0] === q[k]) || [0, ''])[1], bits = [];
    if (men.length) bits.push(men.join(' and ') + (w ? `: ${w.toLowerCase()}` : '')); else bits.push(q.what === 'total' ? `${q.order === 'low' ? 'Lowest' : 'Highest'} team totals` : w + (q.order === 'low' ? `, ${C.WHAT[q.what].better > 0 ? 'lowest' : 'highest'} first` : ''));
    if (q.vsId != null) bits.push(`${C.WHAT[q.what] && C.WHAT[q.what].job === 'bowl' || !q.what && who[q.ids[0]][6] === 2 ? 'bowling to' : 'facing'} ${who0(who, q.vsId)}`);
    bits.push(cap(set.length > 1 ? LONG.T20 : LONG[set[0]]));
    if (q.event) bits.push(get('event')); if (q.stage) bits.push(get('stage').toLowerCase());
    if (q.team) bits.push(`for ${C.name(q.team)}`); if (q.against) bits.push(`against ${C.name(q.against)}`);
    if (q.kind) bits.push(`${(C.WHAT[q.what] || {}).job !== 'bowl' ? 'against ' : ''}${get('kind').toLowerCase()}`);
    if (q.overs) { const s = C.stretch(q.overs, set[0]); bits.push(s[0] === s[1] ? `over ${s[0]}` : `overs ${s[0]} to ${s[1]}`); }
    if (q.inn) bits.push(get('inn').replace(' (Tests)', '').toLowerCase()); if (q.pos) bits.push(q.what === 'stand' ? stand(q.pos) : get('pos').toLowerCase()); if (q.how) bits.push(get('how').toLowerCase());
    if (q.at) bits.push(get('at').toLowerCase()); if (q.in) bits.push(`in ${C.name(q.in)}`); if (q.ground) bits.push(`at ${get('ground')}`); if (q.result) bits.push(get('result').toLowerCase()); if (q.sides) bits.push('full members only');
    if (q.from || q.to) bits.push(q.from === q.to ? q.from : q.from && q.to ? `${q.from} to ${q.to}` : q.from ? `since ${q.from}` : `up to ${q.to}`);
    return bits.join(', ');
  }

  /** Our source leaves Afghanistan out, and other files fill only part of the gap (README, "Supplemental matches"). [a line over an answer about them, a note under any other]. */
  function lacking(q, g, who) {
    const AF = 'Afghanistan', to = +q.to || 9999, about = [...(q.ids || []), ...(q.vsId != null ? [q.vsId] : [])].some((i) => who[i][3] === AF) || q.team === AF || q.against === AF, c = g.set[0], out = [];
    const cups = q.event === 'T20_World_Cup' && +q.from >= 2016 && to <= 2024;             // those four are all on file
    if (g.set.includes('T20I') && to >= 2010 && !cups) {
      if (!about) return ['', q.team && q.against ? '' : `We have only 29 of Afghanistan’s T20Is. So ${g.shape === 'line' ? 'a man who played against them can be a little short here' : 'its men are missing or far too low here, and others who played them can be a little short'}.`];
      out.push('We have only 29 of Afghanistan’s T20Is, about a fifth, and 26 of those are from World Cups or 2024. So these aren’t full totals.');
    } else if (about && c === 'ODI') {
      if (C.source(q, c) === 'balls') out.push('This needs every ball, and we have that for only 18 of Afghanistan’s ODIs, all since October 2023.');
      else if (to >= 2024) out.push('We lack 15 of Afghanistan’s ODIs since September 2024, so recent figures are short.');
    } else if (about && c === 'TEST') {
      if (C.source(q, c) === 'balls') out.push('This needs every ball, and we have that for none of Afghanistan’s Tests.');
      else if (to >= 2024) out.push('We lack Afghanistan’s Tests since March 2024: seven of them.');
    }
    return [out.join(' '), ''];
  }

  /** One group of an answer (one format, or all the T20s) as a card. */
  function card(q, g, who, words, most = 10) {
    const [gone, few] = lacking(q, g, who), w = C.WHAT[q.what], old = g.set.find((c) => (c === 'TEST' || c === 'ODI') && C.source(q, c) === 'balls'), start = old && words.span.balls[old][0], late = old && !(+q.from > +start.slice(0, 4)) && (q.to && +q.to < +start.slice(0, 4) ? 'none' : 'some');
    const head = `<h2 class="tc-h2">${esc(title(q, g.set, who, words))}</h2>${late ? `<p class="ask-late">This needs every ball, and ours start on ${day(start)}. ${late === 'none' ? 'So there’s nothing to count.' : 'Nothing earlier is counted.'}</p>` : ''}${gone ? `<p class="ask-late">${gone}</p>` : ''}`, none = (why) => `<section class="tc-card ask-card">${head}<p class="ask-none">${why}</p></section>`;
    const table = (cols, rows) => `<div class="ask-wide"><table class="ask-t"><thead><tr>${cols.map((c, i) => `<th scope="col"${i > 1 || cols[0] !== '#' && i ? ' class="n"' : ''}>${c}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
    const more = (n) => (n > most ? `<button type="button" class="tc-btn ask-more">Show more</button>` : '');
    if (g.shape === 'line') {
      const out = [], jobs = w ? [w.job === 'bowl' ? 'bowl' : 'bat'] : ['bat', 'bowl'], men = q.ids || [];
      if (!w && men.length && who[men[0]][6] === 2) jobs.reverse();
      for (const job of jobs) {
        const rows = g[job].filter((t) => t.inns && (job === 'bat' || t.b)).sort((a, b) => men.indexOf(a.man) - men.indexOf(b.man) || (q.by === 'year' || typeof a.sub === 'number' && q.by !== 'vs' ? (a.sub < b.sub ? -1 : 1) : b.b - a.b));
        if (!rows.length) continue;
        const v = (t, k) => { const x = C.value(t, k); return x.v == null ? '–' : `${x.v.toFixed(WHAT[k][2])}${x.lo == null ? '' : `<small>${span(x, k)}</small>`}`; };
        const vs = q.vs || q.kind || q.how || q.overs || ['phase', 'kind', 'vs'].includes(q.by), first = q.by ? [men.length > 1 ? 'Man' : '', SPLIT[q.by]].filter(Boolean).join(', ') : 'Man';
        const top = rows[0], lead = !q.by && w && !w.one ? rows.map((t) => { const x = {...t, ...C.value(t, q.what)}; return `<p class="ask-big"><b>${x.v == null ? 'None' : figure(x, q.what)}</b> ${x.v == null ? 'he was never out, or never bowled' : WHAT[q.what][1]} <span>${man(who, t.man)}</span></p>`; }).join('') : '';
        const gap = !q.by && rows.length === 2 && w && w.ratio ? (() => { const [a, b] = rows.map((t) => C.value(t, q.what)); return a.se == null || b.se == null ? 'One of them has too few innings here to compare.' : Math.abs(a.v - b.v) < 1.645 * Math.hypot(a.se, b.se) ? 'Too close to call between them: the gap could be luck.' : ''; })() : '';
        const name = (t) => [men.length > 1 || !q.by ? man(who, t.man) : '', q.by ? (q.by === 'vs' ? man(who, t.sub) : esc(part(q, t.sub, who))) : ''].filter(Boolean).join(', ');
        const cut = rows.slice(0, Math.max(most, 25));
        out.push(`${lead}${gap ? `<p class="ask-close">${gap}</p>` : ''}${jobs.length > 1 ? `<h3 class="ask-h3">${job === 'bat' ? 'Batting' : 'Bowling'}</h3>` : ''}` + (job === 'bat'
          ? table([first, 'Runs', 'Average', 'Strike rate', 'Inns', 'Balls', 'Out', ...(vs ? ['4s', '6s'] : ['Best', '100s', '50s'])], cut.map((t) => `<tr><th scope="row">${name(t)}</th><td>${n0(t.r)}</td><td>${v(t, 'avg')}</td><td>${v(t, 'sr')}</td><td>${n0(t.inns)}</td><td>${n0(t.b)}</td><td>${t.o}</td>${vs ? `<td>${t.four}</td><td>${t.six}</td>` : `<td>${t.best}${t.no ? '*' : ''}</td><td>${t.n100}</td><td>${t.n50}</td>`}</tr>`))
          : table([first, 'Wickets', 'Average', 'Economy', 'Balls a wicket', 'Inns', 'Balls', 'Runs', ...(vs ? [] : ['Best'])], cut.map((t) => `<tr><th scope="row">${name(t)}</th><td>${n0(t.o)}</td><td>${v(t, 'bavg')}</td><td>${v(t, 'econ')}</td><td>${v(t, 'bsr')}</td><td>${n0(t.inns)}</td><td>${n0(t.b)}</td><td>${n0(t.r)}</td>${vs ? '' : `<td>${t.fig ? t.fig.join(' for ') : '–'}</td>`}</tr>`))));
        void top;
      }
      return out.length ? `<section class="tc-card ask-card">${head}${out.join('')}<p class="ask-foot">Small figures are ranges: how far the luck of a few innings could move it, nine times in ten. There’s none under five innings or five wickets.${[...g.bat || [], ...g.bowl || []].some((t) => t.blind) ? ` ${BLIND}` : ''}${few ? ` ${few}` : ''}</p></section>` : none('He has nothing here. Loosen a choice above.');
    }
    const rows = g.rows, top = rows[0];
    if (!top) return none(g.asked ? `Nobody has ${least(g.min)} here. Ask for fewer.` : 'Nothing fits all of that. Loosen a choice above.');
    const list = rows.slice(0, most), rank = (r) => rows.findIndex((x) => x.v === r.v) + 1, close = top.se != null ? rows.filter((r) => r.close).length : 0, level = rows.filter((r) => r.v === top.v).length - 1, sorted = !(q.by === 'year' && (q.ids && q.ids.length || w.job === 'team' && q.team));
    let lead, body, foot = '';
    const alone = q.by && (q.ids && q.ids.length === 1 || w.job === 'team' && q.team), subject = (r) => (g.shape === 'stands' ? r.men.map((m) => man(who, m)).join(' and ') : r.man != null ? man(who, r.man) : esc(r.team)), sub = (r) => (q.by && r.sub !== '' && r.sub != null ? (q.by === 'vs' ? man(who, r.sub) : esc(part(q, r.sub, who))) : '');
    const label = (r) => (sub(r) ? (alone ? sub(r) : `${subject(r)}, ${sub(r)}`) : subject(r)), over = (x) => (sub(top) ? (alone ? SPLIT[q.by] : `${x}, ${SPLIT[q.by].toLowerCase()}`) : x);
    const says = (r) => `${figure(r, q.what)}</b> ${WHAT[q.what][1]}`;
    const one = ['best', 'totals', 'stands'].includes(g.shape);
    if (sorted) {
      lead = `<p class="ask-big"><b>${says(top)} <span>${label(top)}</span></p>`;
      const more = close ? (() => { const run = rows.slice(1).findIndex((r) => !r.close); return `<p class="ask-close">${close === 1 ? 'One man' : `${close} others`} can’t be told apart from the top: the gap could be luck.${run === 0 ? '' : close === 1 ? ' Marked ≈.' : ' They’re marked ≈.'}</p>`; })() : level && !one ? `<p class="ask-close">Level with ${level} ${level === 1 ? 'other' : 'others'}.</p>` : '';
      lead += (w.job === 'team' ? more.replace('One man', 'One side') : more);
    } else lead = '';
    const mark = (r) => (r.close ? '<abbr title="Too close to the top to tell apart">≈</abbr>' : '');
    if (one) {
      body = table(['#', g.shape === 'totals' ? 'Side' : g.shape === 'stands' ? 'Partners' : 'Man', '', 'Where and when'], list.map((r) => `<tr><td>${rank(r)}</td><th scope="row">${subject(r)}${g.set.length > 1 ? `<small>${esc(cap(LONG[r.comp]))}</small>` : ''}</th><td class="v">${figure(r, q.what)}${q.what === 'hs' && r.b ? `<small>${r.b} balls</small>` : g.shape === 'stands' && !q.pos ? `<small>${stand(String(r.wk))}</small>` : ''}</td><td class="w">${g.shape === 'totals' ? `${esc(r.res)} v` : `${g.shape === 'stands' || r.team ? `${esc(r.team)} v` : 'v'}`} ${esc(r.foe)}<small>${esc(r.ground)}, ${short(r.day)}</small></td></tr>`));
      foot = q.what === 'total' && q.order === 'low' ? 'Only innings that ran their course, in matches rain didn’t shorten.' : q.what === 'defended' ? 'Matches rain shortened are left out.' : g.shape === 'stands' ? 'A star means they were still together. Extras are counted, as they are on a scorecard.' : 'These are single performances, so they have no range.';
    } else if (g.shape === 'record') {
      body = table(['#', over('Side'), 'Won %', 'Range', 'Played', 'Won', 'Lost', 'Drawn or tied'], list.map((r) => { const s = q.what === 'winpct' ? r : (() => { const [lo, hi] = C.wilson(r.w, r.m); return {lo, hi}; })(); return `<tr><td>${sorted ? rank(r) : ''}${mark(r)}</td><th scope="row">${label(r)}</th><td class="v">${(100 * r.w / r.m).toFixed(1)}</td><td>${s.lo.toFixed(0)} to ${s.hi.toFixed(0)}</td><td>${n0(r.m)}</td><td>${n0(r.w)}</td><td>${n0(r.l)}</td><td>${n0(r.d)}</td></tr>`; }));
      foot = `${g.min ? `At least ${least(g.min)}${g.asked ? '' : ', our choice'}. ` : ''}Matches with no result are left out. The range is nine times in ten.`;
    } else {
      const bowl = g.job === 'bowl', all = [['Inns', 'inns', 'innings'], ['Balls', 'b', 'balls'], ['Runs', 'r', 'runs'], [bowl ? 'Wickets' : 'Out', 'o', bowl ? 'wkts' : 'outs']].filter((c) => q.what !== 'matches' && c[2] !== q.what), cols = [...(w.ratio ? ['Range'] : []), ...all.map((c) => c[0])];
      body = table(['#', over('Man'), WHAT[q.what][0], ...cols], list.map((r) => `<tr><td>${sorted ? rank(r) : ''}${mark(r)}</td><th scope="row">${label(r)}</th><td class="v">${figure(r, q.what)}</td>${w.ratio ? `<td>${span(r, q.what) || '–'}</td>` : ''}${all.map((c) => `<td>${n0(r[c[1]])}</td>`).join('')}</tr>`));
      foot = `${g.min ? `At least ${least(g.min)}${g.asked ? '' : ', our choice. Change it above'}. ` : ''}${w.ratio ? 'The range is how far the luck of single innings could move it, nine times in ten.' : 'This is a count, so it has no range.'}${list.some((r) => r.blind) ? ` ${BLIND}` : ''}`;
    }
    return `<section class="tc-card ask-card">${head}${lead}${body}${more(rows.length)}<p class="ask-foot">${foot}${few ? ` ${few}` : ''}</p></section>`;
  }
  /** Where the figures start and end. */
  const since = (spans) => (spans.length > 3 ? [`T20Is and ${spans.length - 1} leagues, ball by ball: T20Is from ${day(spans[0].first)}, each league from its first season on file, up to ${day(spans.map((s) => s.last).sort().pop())}.`] : spans.map((s) => `${cap(LONG[s.comp])}: ${s.source === 'cards' ? 'scorecards' : 'ball by ball'}, ${day(s.first)} to ${day(s.last)}.`));
  root.AskSay = {empty, WHAT, JOBS, NAME, options, shown, title, card, since, esc, cap, least};
  if (typeof module !== 'undefined') module.exports = root.AskSay;
}(typeof window !== 'undefined' ? window : globalThis));
