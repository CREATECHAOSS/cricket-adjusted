// Pictures to save or send: an eleven, a champion squad or a match-up, drawn on a canvas in the reader's own browser. Nothing is uploaded.
// Used by assets/timeless.js, assets/draft.js and assets/draft-season-page.js. window.POSTER_DATA has the backdrop's address.
(function () {
  'use strict';
  const W = 1080, H = 1350, PAD = 76, PEACH = '#ffb27a', WHITE = '#ffffff', SOFT = '#c9d3ea';
  const CSS = `.po{display:grid;gap:12px;justify-items:start;margin:0}
.po img{display:block;width:min(100%,420px);height:auto;border-radius:12px}
:root .po a.tc-btn-primary{color:#fff;text-decoration:none}
.po div{display:flex;flex-wrap:wrap;gap:10px;align-items:center}`;
  const font = (name, otherwise) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || otherwise;
  function picture(src) { return new Promise((done) => { const i = new Image(); i.onload = () => done(i); i.onerror = () => done(null); i.src = src; }); }
  const clip = (g, text, wide) => { let t = text; while (t.length > 1 && g.measureText(t).width > wide) t = `${t.slice(0, -2).trimEnd()}…`; return t; };
  function lines(g, text, wide) {
    const out = [''];
    for (const w of text.split(' ')) { const t = `${out[out.length - 1]} ${w}`.trim(); if (g.measureText(t).width <= wide || !out[out.length - 1]) out[out.length - 1] = t; else out.push(w); }
    return out;
  }

  // o: {kicker, title, line, cols: [heading, heading], sides: one or two {name, share, rows: [{name, note, a, b}]}, old: sepia backdrop}
  async function draw(o) {
    const serif = font('--font-anthropic-serif', 'Georgia, serif'), sans = font('--font-anthropic-sans', 'system-ui, sans-serif'), c = document.createElement('canvas'), g = c.getContext('2d');
    c.width = W; c.height = H;
    const [back] = await Promise.all([picture(window.POSTER_DATA.back), ...[`600 80px ${serif}`, `400 30px ${sans}`, `600 30px ${sans}`].map((f) => (document.fonts ? document.fonts.load(f).catch(() => null) : null))]);
    g.fillStyle = '#0a1024'; g.fillRect(0, 0, W, H);
    if (back) {
      const k = Math.max(W / back.width, H / back.height);
      if (o.old) g.filter = 'grayscale(1) sepia(.75)';
      g.drawImage(back, (W - back.width * k) / 2, (H - back.height * k) / 2, back.width * k, back.height * k);
      g.filter = 'none';
    }
    const shade = g.createLinearGradient(0, 0, 0, H);
    for (const [at, a] of [[0, 0.62], [0.3, 0.7], [0.5, 0.86], [1, 0.94]]) shade.addColorStop(at, `rgba(8,13,32,${a})`);
    g.fillStyle = shade; g.fillRect(0, 0, W, H);
    const say = (text, x, y, f, col, right) => { g.font = f; g.fillStyle = col; g.textAlign = right ? 'right' : 'left'; g.fillText(text, x, y); };

    say(o.kicker, PAD, 104, `600 27px ${sans}`, PEACH);
    let size = 88, l;
    do { size -= 4; g.font = `600 ${size}px ${serif}`; l = lines(g, o.title, W - 2 * PAD); } while ((l.length > 2 || l.some((x) => g.measureText(x).width > W - 2 * PAD)) && size > 44);
    let y = 122;
    for (const x of l) { y += size * 1.08; say(x, PAD, y, `600 ${size}px ${serif}`, WHITE); }
    y += size * 0.12;   // clear of the heading's tails
    if (o.line) for (const x of ((g.font = `400 31px ${sans}`), lines(g, o.line, W - 2 * PAD)).slice(0, 2)) { y += 48; say(x, PAD, y, `400 31px ${sans}`, SOFT); }

    const two = o.sides.length > 1, wide = two ? (W - 2 * PAD - 48) / 2 : W - 2 * PAD, top = y + 56, most = Math.max(...o.sides.map((s) => s.rows.length)), step = Math.min(two ? 74 : 72, (H - 118 - top - 84) / most);
    o.sides.forEach((s, k) => {
      const x = PAD + k * (wide + 48), end = x + wide, col = two ? 62 : 92, tall = Math.min(two ? 27 : 33, step * 0.56);
      g.fillStyle = k ? '#7f91b8' : PEACH; g.fillRect(x, top, wide, 5);
      if (s.name) say(clip(g, ((g.font = `600 30px ${serif}`), s.name), wide - 92), x, top + 49, `600 30px ${serif}`, WHITE);
      if (s.share) say(s.share, end, top + 52, `600 40px ${serif}`, k ? SOFT : PEACH, true);
      else o.cols.forEach((t, i) => say(t, end - (1 - i) * col, top + 48, `400 21px ${sans}`, SOFT, true));
      s.rows.forEach((r, i) => {
        const at = top + 78 + (i + 0.5) * step;
        g.fillStyle = 'rgba(255,255,255,.14)'; g.fillRect(x, at + step / 2 - 1, wide, 1);
        const note = r.note && step > 46, room = wide - (s.share ? 0 : 2 * col) - 12;
        g.font = `600 ${tall}px ${sans}`;
        say(clip(g, r.name, room), x, at + (note ? 0 : tall * 0.36), `600 ${tall}px ${sans}`, WHITE);
        if (note) { g.font = `400 20px ${sans}`; say(clip(g, r.note, room), x, at + 25, `400 20px ${sans}`, SOFT); }
        if (!s.share) [r.a, r.b].forEach((v, j) => say(v == null ? '–' : String(v), end - (1 - j) * col, at + tall * 0.36, `600 ${tall}px ${sans}`, v == null ? SOFT : PEACH, true));
      });
    });
    say(`${location.host}${location.pathname}`.replace(/\/$/, ''), PAD, H - 52, `400 23px ${sans}`, SOFT);
    return c;
  }

  // A button that draws the poster under itself, with ways to save and send it. get() returns draw()'s argument when it is pressed.
  function poster(get, text) {
    if (!document.getElementById('po-css')) { const s = document.createElement('style'); s.id = 'po-css'; s.textContent = CSS; document.head.append(s); }
    const add = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
    const box = add('figure', {className: 'po', hidden: true}), open = add('button', {type: 'button', className: 'tc-btn', onclick: go}, text || 'Make a poster');
    let url = null;
    async function go() {
      open.disabled = true;
      try {
        const o = get(), c = await draw(o), blob = await new Promise((done, no) => c.toBlob((b) => (b ? done(b) : no(new Error('No picture'))), 'image/png'));
        if (url) URL.revokeObjectURL(url);
        url = URL.createObjectURL(blob);
        const name = `${o.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'poster'}.png`, file = new File([blob], name, {type: 'image/png'});
        const said = [o.title, (o.line || '').replace(/\.$/, ''), ...o.sides.map((s) => `${s.name ? `${s.name}: ` : ''}${s.rows.map((r) => r.name).join(', ')}`)].filter(Boolean).join('. ');
        const save = add('a', {className: 'tc-btn tc-btn-primary', href: url, download: name}, 'Save the picture');
        const send = navigator.canShare && navigator.canShare({files: [file]}) && add('button', {type: 'button', className: 'tc-btn', onclick: () => navigator.share({files: [file], title: o.title}).catch(() => null)}, 'Send it');
        box.replaceChildren(add('img', {src: url, alt: said, width: W, height: H}), add('div', {}, save, ...(send ? [send] : [])));
      } catch (err) { console.error(err); box.replaceChildren(add('p', {className: 'tc-note'}, 'The poster couldn’t be drawn in this browser.')); }
      box.hidden = false; open.disabled = false;
      box.scrollIntoView({block: 'nearest'});
    }
    return {open, box};
  }
  window.Poster = {draw, poster};
})();
