// Myth Lab: what the page says about a trial, which trials it shows and which it asks about. No page code, so Node can test it.
// Everything comes from data/myths/results.json (scripts/myth_verdicts.py).
(function (root) {
  'use strict';
  const FORMATS = {TEST: 'Tests', ODI: 'ODIs', T20: 'T20s'};
  const VERDICTS = {                        // key in the results: [class, mark, word]
    'true': ['yes', '✓', 'True'], 'true but tiny': ['tiny', '≈', 'True but tiny'], 'false': ['no', '✕', 'False'],
    'backwards': ['back', '⇄', 'Backwards'], "can't tell": ['open', '?', 'Can’t tell'],
  };
  const ANSWERS = [['true', 'True'], ['false', 'Nothing in it'], ['backwards', 'The other way round']];
  const UNITS = {wkt: '%', avg: '%', repeat: '%', r100: ' runs per 100 balls', win: ' points', pts: ' points', runs: ' runs', pair: '%'};

  const num = (x) => { x = Math.abs(x); return x >= 9.95 ? x.toFixed(0) : x.toFixed(1); };
  const signed = (x) => (num(x) === '0.0' ? '0' : (x < 0 ? '−' : '+') + num(x));
  const settled = (t) => t.verdict !== "can't tell";
  const matters = (t) => (settled(t) && t.win != null ? Math.abs(t.win) : 0);

  /** What it adds up to, in runs and win chance. */
  function size(t) {
    if (t.win == null) return '';
    const w = Math.abs(t.win), r = Math.abs(t.runs), best = settled(t) ? (t.verdict === 'false' ? 'Our best guess: ' : '') : 'A rough guess, which may well be wrong: ';
    const say = (s) => (best ? best + s[0].toLowerCase() + s.slice(1) : s);
    if (t.gap) return say(`${num(w)} points of win chance separate the two.`);
    if (t.unit === 'repeat') return say(`For the men who seem to have most of it, it is worth ${w < .05 ? 'next to nothing' : `about ${num(w)} points of win chance a match`}.`);
    if (t.unit === 'pair') return say(`For a pair that good, it is worth ${w < .05 ? 'next to nothing' : `about ${num(w)} points of win chance a match`}.`);
    if (w < .05) return say('Over a match it adds up to next to nothing.');
    return say(`Over an average match it adds up to ${num(w)} points of win chance${r >= .05 ? `, or ${num(r)} runs` : ''}.`);
  }
  const range = (t) => {
    const cap = (x) => (UNITS[t.unit] === ' points' ? Math.max(-100, Math.min(100, x)) : x);
    return `The real size is probably somewhere between ${signed(cap(t.range[0]))} and ${signed(cap(t.range[1]))}${UNITS[t.unit]}${t.equal ? '' : ', where above zero is the way they say'}.`;
  };

  /** Why the verdict is what it is. */
  function why(t, cut, tests) {
    const line = `${t.tiny}${UNITS[t.unit]}`;
    if (t.verdict === 'true') return 'It showed up in both halves of the matches, and is too clear to be one of the flukes you would expect from this many tests.';
    if (t.verdict === 'true but tiny') return `It is there, but under the ${line} we had said would be worth having.`;
    if (t.verdict === 'backwards') return 'The opposite showed up in both halves of the matches, too clearly to be a fluke.';
    if (t.verdict === 'false') return `If there is anything in it, it is less than the ${line} we had said would be worth having.`;
    if (t.used) return 'A rough test had already looked at these matches, and there are no fresh ones to settle it.';
    if (t.equal) return `The range crosses the line we drew before looking, ${line}.`;
    if (t.p <= cut) return 'The two halves of the matches disagreed.';
    if (t.p < .05) return `On its own this might convince you. With ${tests} tests at once, a few like it turn up by luck.`;
    return `Not enough cricket. We could easily have missed anything smaller than ${num(t.missed)}${UNITS[t.unit]}.`;
  }

  /** How many of the well-known pairs chance can account for. */
  function lucky(t) {
    const past = t.pairs.filter(([, , did, due, luck]) => Math.abs(did - due) > luck).length, n = t.pairs.length;
    return past ? `Chance covers ${n - past} of these ${n}.` : `Chance covers all ${n} of these.`;
  }

  /** Where a number falls on the small drawing, 0 to 100. The middle fifth is what we had called too small to matter. */
  const REACH = 5;
  const place = (x, tiny) => 50 + 50 * Math.max(-1, Math.min(1, x / tiny / REACH));

  /** The slices behind a trial, as percentages across a drawing, with round numbers for the axis. */
  function slices(t) {
    if (!t.bars.length) return null;
    const flat = t.zero === false, ends = t.bars.flatMap(([, v, se, x]) => [v - 1.96 * se, v + 1.96 * se, ...(x == null ? [] : [x])]);
    // one slice with very few balls must not squash the rest
    const mids = t.bars.flatMap(([, v, , x]) => (x == null ? [v] : [v, x])), spread = Math.max(...mids.map((v) => Math.abs(v)), 1e-9);
    let lo = flat ? Math.min(...ends) : Math.min(0, ...ends), hi = flat ? Math.max(...ends) : Math.max(0, ...ends);
    if (!flat) { lo = Math.max(lo, Math.min(...mids, 0) - 1.5 * spread); hi = Math.min(hi, Math.max(...mids, 0) + 1.5 * spread); }
    const step = [1, 2, 5, 10, 20, 50, 100, 200, 500, .5, .2, .1, .05].sort((a, b) => a - b).find((s) => (hi - lo) / s <= 5) || 1000;
    lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
    const at = (x) => 100 * Math.max(0, Math.min(1, (x - lo) / (hi - lo)));
    const ticks = []; for (let i = 0; i <= Math.round((hi - lo) / step); i++) { const v = +(lo + i * step).toFixed(6); ticks.push({v, at: at(v)}); }
    const digits = step < 1 || spread < 10 ? 1 : 0, show = (v) => (flat ? v.toFixed(digits) : `${+v.toFixed(digits) === 0 ? '' : v < 0 ? '−' : '+'}${Math.abs(v).toFixed(digits)}`);
    return {zero: flat ? null : at(0), ticks: ticks.map((k) => ({...k, text: `${k.v < 0 ? '−' : ''}${Math.abs(k.v)}`})),
      rows: t.bars.map(([name, v, se, x]) => ({name, v, text: show(v), at: at(v), lo: at(v - 1.96 * se), hi: at(v + 1.96 * se), before: x == null ? null : at(x), beforeText: x == null ? '' : show(x)}))};
  }

  /** The same shuffle for the same seed, in every browser. */
  function dice(seed) {
    let a = seed >>> 0;
    return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  function shuffle(l, rnd) {
    l = l.slice();
    for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; }
    return l;
  }

  function Myths(data) {
    const trials = data.claims.flatMap((c) => c.trials.map((t) => Object.assign(t, {of: c})));
    const byId = Object.fromEntries(data.claims.map((c) => [c.id, c]));
    const find = (id, fmt) => byId[id].trials.find((t) => t.fmt === fmt);
    const costly = data.costly.map(([id, fmt]) => find(id, fmt)), told = new Set(costly.map((t) => t.claim));
    const bySize = (l) => l.slice().sort((a, b) => matters(b) - matters(a));

    /** Questions with a clear answer: one to a saying, none the page gives away at the top, no "false" that nearly came out backwards. */
    const askable = trials.filter((t) => ['true', 'false', 'backwards'].includes(t.verdict) && !told.has(t.claim) && !(t.verdict === 'false' && t.p < .05));
    function ask(seed, n) {
      const rnd = dice(seed), want = {backwards: Math.round(n * .3), 'false': Math.round(n * .3)}, used = new Set(), out = [];
      want['true'] = n - want.backwards - want['false'];
      for (const v of ['backwards', 'false', 'true']) {
        for (const t of shuffle(askable.filter((x) => x.verdict === v), rnd)) {
          if (want[v] > 0 && !used.has(t.claim)) { used.add(t.claim); out.push(t); want[v]--; }
        }
      }
      return shuffle(out, rnd);
    }
    /** What to show on the wall: [{claim, trials}], the trials that pass, most important first. */
    function wall(f) {
      const words = (f.text || '').toLowerCase().replace(/['’]/g, '’').trim().split(/\s+/).filter(Boolean);
      const out = [];
      for (const c of data.claims) {
        if (f.section && c.section !== f.section) continue;
        const text = c.say.toLowerCase().replace(/['’]/g, '’');
        if (!words.every((w) => text.includes(w))) continue;
        const l = c.trials.filter((t) => (!f.fmt || t.fmt === f.fmt) && (!f.verdict || t.verdict === f.verdict) && matters(t) >= (f.least || 0));
        if (l.length) out.push({claim: c, trials: l, top: Math.max(...l.map(matters)), clear: l.some(settled)});
      }
      return f.sort === 'section' ? out : out.map((x, i) => [x, i]).sort(([a, i], [b, j]) => b.clear - a.clear || b.top - a.top || i - j).map(([x]) => x);
    }
    return {
      data, trials, byId, find, costly, askable, ask, wall,
      /** Backwards, but nothing a side does on purpose. */
      heard: bySize(trials.filter((t) => t.verdict === 'backwards' && !told.has(t.claim) && t.win != null)),
      /** Things sides do that came to nothing, once each. */
      wasted: bySize(trials.filter((t) => t.verdict === 'false' && t.of.act)).filter((t, i, l) => l.findIndex((x) => x.claim === t.claim) === i),
      /** The biggest things that turned out true. */
      worth: bySize(trials.filter((t) => t.verdict === 'true')),
      why: (t) => why(t, data.cut, trials.length),
    };
  }
  const share = (right, url) => `Myth Lab: I got ${right.filter(Boolean).length} of ${right.length} cricket sayings right.\n${right.map((x) => (x ? '🟩' : '🟥')).join('')}\n${url}`;

  const api = {FORMATS, VERDICTS, ANSWERS, UNITS, Myths, num, signed, size, range, why, lucky, place, slices, settled, matters, share};
  if (typeof module !== 'undefined') module.exports = api; else root.MythsCore = api;
})(typeof window === 'undefined' ? globalThis : window);
