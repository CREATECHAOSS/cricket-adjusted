// A small stand-in for the Claude dashboard runtime, so the pages' own code runs unchanged on a static site.
// It loads each page's JSON data files (listed in window.DASH_SOURCES), then runs every registered drawing,
// again whenever a data file arrives and when the window width changes.
(function () {
  const sources = window.DASH_SOURCES || {};
  const store = {};
  // A source is a URL, or {url, lazy: true} to fetch only when a drawing first asks for it.
  const urlOf = (id) => (typeof sources[id] === 'string' ? sources[id] : sources[id].url);
  const lazy = (id) => typeof sources[id] === 'object' && sources[id].lazy;
  const localFile = location.protocol === 'file:';
  const asked = new Set();
  const failed = new Set();
  Object.keys(sources).forEach((id) => { store[id] = {status: localFile ? 'error' : 'loading', data: []}; });
  function showNotice() {
    const notice = document.querySelector('#dashboard-notice');
    if (!notice) return;
    notice.hidden = !localFile && !failed.size;
    notice.querySelector('p').textContent = localFile
      ? 'To load the charts, run python preview.py in the project folder and use the browser tab it opens.'
      : 'Some dashboard data could not load.';
    notice.querySelector('button').hidden = localFile;
  }
  function load(id) {
    if (localFile || asked.has(id)) return;
    asked.add(id);
    fetch(urlOf(id))
      .then((r) => { if (!r.ok) throw new Error(r.status + ' ' + urlOf(id)); return r.json(); })
      .then(window.unpack || ((j) => j)).then((j) => { store[id] = {status: 'ok', data: Array.isArray(j) ? j : (j.rows || j), meta: j.meta}; })
      .catch((e) => { failed.add(id); console.error(e); store[id] = {status: 'error', data: [], message: String(e)}; })
      .then(() => { showNotice(); runAll(); });
  }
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
    data(id) { if (started && store[id] && !asked.has(id)) load(id); return store[id] || {status: 'missing', data: []}; },
    draw(name, fn) {
      if (typeof fn === 'function') {
        if (!draws[name]) order.push(name);
        draws[name] = fn;
        if (started) runOne(name);
      } else {
        runOne(name);
      }
    },
    // Text inside a <button> cannot be dragged over and copied, so a player's name never lives in one. A row or name
    // that opens something is a plain element made keyboard-reachable here: Tab focuses it, Enter or Space presses it.
    // (Its click handler still skips the click when the reader has just highlighted text.)
    pressable(el, press, role) {
      el.tabIndex = 0;
      if (role) el.setAttribute('role', role);
      el.addEventListener('keydown', (event) => {
        if (event.target !== el || (event.key !== 'Enter' && event.key !== ' ')) return;
        event.preventDefault();
        press();
      });
      return el;
    },
    onData(fn) { fn(); },
    params() { return {}; }, setParams() {}, resetParams() {}, setLink() {}, refresh() {}, calc() {}, loader() {}
  };

  document.addEventListener('DOMContentLoaded', () => {
    started = true;
    showNotice();
    document.querySelector('#dashboard-retry')?.addEventListener('click', () => {
      const retry = [...failed];
      failed.clear();
      retry.forEach((id) => { asked.delete(id); store[id] = {status: 'loading', data: []}; load(id); });
      showNotice();
      runAll();
    });
    runAll();
    Object.keys(sources).forEach((id) => { if (!lazy(id)) load(id); });
    let w = window.innerWidth, t = null;
    window.addEventListener('resize', () => {
      clearTimeout(t);
      t = setTimeout(() => { if (window.innerWidth !== w) { w = window.innerWidth; runAll(); } }, 150);
    });
  });
})();
