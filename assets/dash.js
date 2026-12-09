// A small stand-in for the Claude dashboard runtime, so the pages' own code runs unchanged on a static site.
// It loads each page's JSON data files (listed in window.DASH_SOURCES), then runs every registered drawing,
// again whenever a data file arrives and when the window width changes.
(function () {
  const sources = window.DASH_SOURCES || {};
  const store = {};
  Object.keys(sources).forEach((id) => { store[id] = {status: 'loading', data: []}; });
  const draws = {};
  const order = [];
  let started = false;

  function runOne(name) {
    const fn = draws[name];
    if (!fn) return;
    document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => {
      try { fn(el); } catch (e) { console.error('[draw ' + name + ']', e); }
    });
  }
  function runAll() { order.forEach(runOne); }

  window.dash = {
    colors: ['var(--series-1)', 'var(--series-2)', 'var(--series-3)', 'var(--series-4)'],
    data(id) { return store[id] || {status: 'missing', data: []}; },
    draw(name, fn) {
      if (typeof fn === 'function') {
        if (!draws[name]) order.push(name);
        draws[name] = fn;
        if (started) runOne(name);
      } else {
        runOne(name);
      }
    },
    onData(fn) { fn(); },
    params() { return {}; }, setParams() {}, resetParams() {}, setLink() {}, refresh() {}, calc() {}, loader() {}
  };

  document.addEventListener('DOMContentLoaded', () => {
    started = true;
    runAll();
    Object.entries(sources).forEach(([id, url]) => {
      fetch(url)
        .then((r) => { if (!r.ok) throw new Error(r.status + ' ' + url); return r.json(); })
        .then((j) => { store[id] = {status: 'ok', data: Array.isArray(j) ? j : j.rows, meta: j.meta}; })
        .catch((e) => { console.error(e); store[id] = {status: 'error', data: [], message: String(e)}; })
        .then(runAll);
    });
    let w = window.innerWidth, t = null;
    window.addEventListener('resize', () => {
      clearTimeout(t);
      t = setTimeout(() => { if (window.innerWidth !== w) { w = window.innerWidth; runAll(); } }, 150);
    });
  });
})();
