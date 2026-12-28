// Puts the packed tables (tests_matchlevel, wb_ml_<format>, Match Winners) back into rows. They are kept column by column, which is lighter; scripts/packed.py says how.
(function (root) {
  'use strict';
  function column(c, n) {
    if (Array.isArray(c)) return c;
    if (c.up) { let s = 0; return c.up.map((x) => (s += x)); }
    if (c.v) return c.v.map((x) => x / c.by);
    const none = new Set(c.none ? column(c.none) : []), cols = c.cols.map((x) => column(x, n - none.size)), out = new Array(n);
    for (let i = 0, k = 0; i < n; i++) { if (none.has(i)) out[i] = null; else { out[i] = cols.map((x) => x[k]); k++; } }
    return out;
  }
  function rows({table, n}) {
    const cols = table.map((c) => (c.sum ? null : column(c, n)));
    table.forEach((c, j) => {
      if (!c.sum) return;
      const at = (p, i) => { const x = cols[p[0]] && cols[p[0]][i]; return x == null ? 0 : p.length > 1 ? x[p[1]] : x; };
      cols[j] = Array.from({length: n}, (_, i) => (Math.round(c.sum.reduce((s, p) => s + at(p, i), 0) * c.by) + (c.off ? c.off[i] : 0)) / c.by);
    });
    return Array.from({length: n}, (_, i) => { const r = cols.map((c) => c[i]); while (r[r.length - 1] === null) r.pop(); return r; });
  }
  const unpack = (d) => (Array.isArray(d) ? d : Object.fromEntries(Object.entries(d).map(([k, v]) => [k, v && v.table && v.n ? rows(v) : v])));
  if (typeof module !== 'undefined') module.exports = unpack; else root.unpack = unpack;
}(typeof window === 'undefined' ? globalThis : window));
