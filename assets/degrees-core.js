// Six Degrees of Bradman: unpacks the web of teams (scripts/degrees.py says how it is packed) and finds the shortest chains. No page code
(function (root, make) { if (typeof module === 'object' && module.exports) module.exports = make(); else root.DegreesCore = make(); })(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const DAY = 86400000;

  async function unpack(bytes) {
    return read(new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()));
  }
  function read(b) {
    const two = (i) => b[i] * 256 + b[i + 1], size = two(0) * 65536 + two(2), head = JSON.parse(new TextDecoder().decode(b.subarray(4, 4 + size)));
    const n = head.matches, m = 4 + size, matches = [], men = head.names.length;
    let day = Date.parse(head.start), at = m + 7 * n, next = 0;
    // teams: team[t] .. team[t + 1] are the places in who[] of side t's men; match i has the sides 2i and 2i + 1
    const team = new Int32Array(2 * n + 1), who = new Uint16Array(2 * n * 14), lists = head.sides.map(() => []);
    let k = 0;
    for (let i = 0; i < n; i++) {
      day += two(m + 2 * i) * DAY;
      const sides = [b[m + 3 * n + i], b[m + 4 * n + i]];
      matches.push({day, format: b[m + 2 * n + i], sides, ground: two(m + 5 * n + 2 * i)});
      sides.forEach((s, j) => {
        const mine = lists[s], here = [], took = new Set();
        let was = -1;
        for (let left = b[at++]; left; left--) {
          const c = b[at++];
          let p;
          if (c === 254) p = next++;
          else if (c === 253) { p = two(at); at += 2; } else {
            was += 1 + (c === 255 ? two(at) : c);
            if (c === 255) at += 2;
            p = mine[was]; took.add(p);
          }
          here.push(p);
          who[k++] = p;
        }
        team[2 * i + j + 1] = k;
        lists[s] = here.concat(mine.filter((p) => !took.has(p)));
      });
    }
    // and the other way round: his sides, oldest first
    const from = new Int32Array(men + 1), his = new Int32Array(k), put = new Int32Array(men);
    for (let i = 0; i < k; i++) from[who[i] + 1]++;
    for (let p = 0; p < men; p++) { from[p + 1] += from[p]; put[p] = from[p]; }
    for (let t = 0; t < 2 * n; t++) for (let i = team[t]; i < team[t + 1]; i++) his[put[who[i]]++] = t;
    return {...head, men, list: matches, team, who, from, his};
  }

  const caps = (w, p) => w.from[p + 1] - w.from[p];
  const sidesOf = (w, p) => {
    const n = new Map();
    for (let i = w.from[p]; i < w.from[p + 1]; i++) { const t = w.his[i], s = w.list[t >> 1].sides[t & 1]; n.set(s, (n.get(s) || 0) + 1); }
    return [...n].sort((a, b) => b[1] - a[1]).map((x) => w.sides[x[0]]);
  };
  const years = (w, p) => [w.his[w.from[p]], w.his[w.from[p + 1] - 1]].map((t) => new Date(w.list[t >> 1].day).getUTCFullYear());
  const span = (w, p) => { const [a, b] = years(w, p); return a === b ? `${a}` : `${a}–${b}`; };

  // How many steps from one man to everybody: -1 where no chain leads. opp: men who met count as well as men who shared a side
  function far(w, a, opp, room) {
    const d = room ? room.d.fill(-1) : new Int16Array(w.men).fill(-1), seen = room ? room.seen.fill(0) : new Uint8Array(w.team.length), line = room ? room.line : new Uint16Array(w.men);
    let end = 1;
    d[a] = 0; line[0] = a;
    for (let i = 0; i < end; i++) {
      const p = line[i];
      for (let j = w.from[p]; j < w.from[p + 1]; j++) {
        let t = w.his[j], last = t;
        if (opp) { t &= ~1; last = t + 1; }
        for (; t <= last; t++) {
          if (seen[t]) continue;
          seen[t] = 1;
          for (let q = w.team[t]; q < w.team[t + 1]; q++) if (d[w.who[q]] < 0) { d[w.who[q]] = d[p] + 1; line[end++] = w.who[q]; }
        }
      }
    }
    return d;
  }
  // The men one step from him, each with how many matches they were in together
  function near(w, a, opp) {
    const out = new Map();
    for (let j = w.from[a]; j < w.from[a + 1]; j++) {
      const t = w.his[j];
      for (const s of opp ? [t, t ^ 1] : [t]) for (let q = w.team[s]; q < w.team[s + 1]; q++) if (w.who[q] !== a) out.set(w.who[q], (out.get(w.who[q]) || 0) + 1);
    }
    return out;
  }
  // The matches two men were in together. same: on the same side
  function met(w, a, b, opp) {
    const hers = new Set(w.his.subarray(w.from[b], w.from[b + 1])), out = [];
    for (let j = w.from[a]; j < w.from[a + 1]; j++) {
      const t = w.his[j];
      if (hers.has(t)) out.push({match: t >> 1, same: true}); else if (opp && hers.has(t ^ 1)) out.push({match: t >> 1, same: false});
    }
    return out;
  }
  // One shortest chain, through the men who played most, and how many there are. null if nothing joins them
  function chain(w, a, b, opp) {
    const d = far(w, b, opp);
    if (d[a] < 0) return null;
    const men = [a];
    for (let p = a; p !== b;) {
      let best = -1;
      for (const q of near(w, p, opp).keys()) if (d[q] === d[p] - 1 && (best < 0 || caps(w, q) > caps(w, best) || (caps(w, q) === caps(w, best) && q < best))) best = q;
      men.push(p = best);
    }
    let edge = new Map([[a, 1]]);
    for (let k = d[a]; k > 0; k--) {
      const on = new Map();
      for (const [p, n] of edge) for (const q of near(w, p, opp).keys()) if (d[q] === k - 1) on.set(q, (on.get(q) || 0) + n);
      edge = on;
    }
    return {men, steps: men.length - 1, ways: edge.get(b), links: men.slice(1).map((q, i) => met(w, men[i], q, opp))};
  }

  const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[.'’]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
  const NICK = {don: 'donald', bill: 'william', wg: 'w g'};
  // Men whose names have every word typed, each at the start of one of theirs; those who played most first
  function search(w, text, most = 8) {
    const words = plain(text).split(' ').filter(Boolean);
    if (!words.length) return [];
    w.plain = w.plain || w.names.map(plain);
    const out = [];
    for (let p = 0; p < w.men; p++) {
      const his = w.plain[p].split(' ');
      if (words.every((x) => his.some((y) => y.startsWith(x) || (NICK[x] && y === NICK[x])))) out.push(p);
    }
    const whole = words.join(' ');
    return out.sort((a, b) => (w.plain[b] === whole) - (w.plain[a] === whole) || caps(w, b) - caps(w, a) || a - b).slice(0, most);
  }

  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  // Day 1 is head.first; the day changes at the reader's own midnight. After the last day the list goes round again
  const dayNo = (first, day) => Math.max(1, Math.round((Date.parse(day) - Date.parse(first)) / DAY) + 1);
  const puzzle = (w, no) => w.puzzles[(no - 1) % w.puzzles.length];
  // done: {steps, wrong, hints}. par: the fewest steps there are
  const share = (no, par, done, url) => [`Six Degrees of Bradman ${no}: ${done.steps} steps, ${done.steps === par ? 'the fewest there are' : `fewest ${par}`}`,
    '🟩'.repeat(par) + '🟨'.repeat(done.steps - par) + (done.wrong ? ` ✖${done.wrong}` : '') + (done.hints ? ` 💡${done.hints}` : ''), url].join('\n');
  // Your record: days played in a row, and how often in the fewest steps without a hint
  function tally(old, no, par, done) {
    const s = {played: 0, days: 0, most: 0, perfect: 0, last: 0, ...old};
    if (s.last >= no) return s;
    const days = s.last === no - 1 ? s.days + 1 : 1;
    return {played: s.played + 1, days, most: Math.max(s.most, days), perfect: s.perfect + (done.steps === par && !done.hints ? 1 : 0), last: no};
  }
  return {unpack, read, caps, sidesOf, years, span, far, near, met, chain, search, plain, iso, dayNo, puzzle, share, tally};
});
