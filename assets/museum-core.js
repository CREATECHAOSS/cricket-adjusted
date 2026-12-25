// The Long Room's floor plan and how a visitor moves through it: where each room and exhibit is, where to stand, the way there, what a tap hits.
// No drawing and no page code, so Node can test it (scripts/test_museum.js). assets/museum-build.js makes the shapes, assets/museum-scene.js draws
// them, assets/museum.js runs the page.
//
// Space: metres. The front door is at z = 0 and the rooms run away from it along -z, so walking on through time is walking forward. x is to the
// right, y is up. A view is {x, y, z, yaw, pitch}: yaw 0 looks along -z, and turns right as it grows.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.MuseumCore = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const EYE = 1.66, LONG = 28, MARGIN = 1.5, DOOR = {w: 3.4, h: 3.7, deep: 0.9}, DARK = {w: 4.2, h: 3.6, long: 8}, HALL = {r: 12.4, ring: 8.3, roof: 4.8}, YARD = 26;
  // Size of each room; the last one is used again for any room that opens later. The years on the walls take a metre each, so every room is as long.
  const SIZES = [{w: 15, h: 5.6}, {w: 14.4, h: 6.6}, {w: 16, h: 7.2}, {w: 16.4, h: 5.8}, {w: 16, h: 6}, {w: 16.8, h: 7}, {w: 17, h: 9}];
  // Furniture a visitor walks round, room by room: x across, s along from the entrance, and the space it takes. The two at 12.6 are the ropes round
  // the statues. scripts/test_museum.js finds anything modelled that is missing here.
  const ROPES = [[-4.9, 12.6, 1.6], [4.9, 12.6, 1.6]], sides = (x, r = 0.55) => [[-x, 16.3, r], [x, 9.1, r], [-x, 9.1, r], [x, 16.3, r]].flatMap(([a, b, c]) => [[a, b - 0.5, c], [a, b + 0.5, c]]);
  const PROPS = {
    1877: [...ROPES, ...sides(7.08), [-6.8, 0.85, 1], [6.8, 0.85, 1], [-6.85, 27.2, 1], [6.75, 22.4, 1], [-4.9, 27.8, 1.1], [3.1, 27.8, 0.5]],
    1902: [...ROPES, ...sides(6.78), [-6.4, 0.95, 1], [6.4, 0.95, 1], [-6.4, 27.1, 1], [6.4, 27.1, 1], [6.35, 22.4, 1], [-4.9, 25.6, 0.7]],
    1920: [...ROPES, ...sides(7.58), [-4.9, 27.0, 0.8], [-6.3, 25.3, 0.7], [-3.4, 24.9, 0.7]],
    1946: [...ROPES, ...sides(7.75), [-7.4, 0.9, 0.7], [7.4, 0.9, 0.7], [7.4, 27.1, 0.7], [7.2, 22.6, 0.7], [-4.6, 27.2, 1.4], [-6.6, 25.4, 0.6], [-3, 25, 0.6], [-5, 25, 0.7]],
    1971: [...ROPES, ...sides(7.5), [-6.5, 27.3, 1], [-4.7, 27.3, 1], [-6.35, 25.2, 0.55], [-5.6, 25.2, 0.55], [-4.87, 25.2, 0.55], [-7.5, 26.9, 0.5], [7.45, 0.8, 0.5], [-7.45, 0.8, 0.5], [7.4, 22.6, 0.5]],
    1996: [...ROPES, ...sides(7.9), [-7.5, 0.95, 0.6], [7.5, 0.95, 0.6], [7.45, 27.1, 0.6], [7.4, 22.4, 0.6], [-5, 25, 1.65]],
    2021: [...ROPES, ...sides(8.05), [-5.2, 25.4, 1.3]],
  };
  // Where things stand: x across, s along from the room's entrance, the height of the middle, the space it takes (wide, tall), and its foot.
  const PLACES = {
    bat: {x: -4.7, s: 5, y: 1.85, w: 1.9, t: 3.5, foot: 0.75}, scales: {x: 4.7, s: 5.6, y: 1.7, w: 2.8, t: 3.2, foot: 0.8},
    floor: {x: 0, s: 12.6, y: 0, w: 5.4, t: 3.6, foot: 0}, batter: {x: -4.9, s: 12.6, y: 1.95, w: 2.3, t: 3.4, foot: 0.85}, bowler: {x: 4.9, s: 12.6, y: 2.05, w: 2.3, t: 3.7, foot: 0.85},
    tower: {x: -4.8, s: 20, y: 1.9, w: 1.9, t: 4, foot: 1}, balls: {x: 4.8, s: 20, y: 2.35, w: 2.5, t: 3.6, foot: 0}, own: {x: 5, s: 25, y: 1.5, w: 2.6, t: 3, foot: 1.2},
  };
  const GAPS = [2.6, 9.1, 16.3];                                                 // where nothing stands in front of a wall: of these, the one nearest the middle of its years
  const ORDER = ['bat', 'scales', 'floor', 'batter', 'bowler', 'stars', 'studs', 'tower', 'balls', 'own', 'board'], TOUR = ['bat', 'batter', 'stars', 'tower', 'balls', 'own', 'board'];
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, ease = (t) => t * t * (3 - 2 * t);
  const turnTo = (a, b) => { const d = (b - a) % (2 * Math.PI); return a + (d > Math.PI ? d - 2 * Math.PI : d < -Math.PI ? d + 2 * Math.PI : d); };   // b, by the shorter way from a
  const heading = (dx, dz) => Math.atan2(dx, -dz);

  // Repeatable random numbers, 0 to 1
  function dice(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

  // ---------- the plan ----------
  // Every space a visitor can be in, front to back: {kind: 'yard' | 'room' | 'dark' | 'hall', id, z0 (front), z1 (back), w, h, exhibits}
  function plan(museum) {
    const spaces = [{kind: 'yard', id: 'door', z0: YARD, z1: 0, w: 18, h: 30, title: 'The front door', exhibits: []}];
    let z = -DOOR.deep;
    museum.rooms.forEach((r, n) => {
      const gap = museum.gaps.find((g) => g.before === n);
      if (gap) { spaces.push({kind: 'dark', id: gap.id, z0: z, z1: z - DARK.long, w: DARK.w, h: DARK.h, gap, title: gap.title, exhibits: []}); z -= DARK.long + DOOR.deep; }
      const size = SIZES[Math.min(n, SIZES.length - 1)], room = {kind: 'room', id: r.id, n, z0: z, z1: z - LONG, w: size.w, h: size.h, start: r.start, data: r, title: r.years, exhibits: []};
      for (const kind of ORDER) {
        const e = r.exhibits.find((x) => x.id === kind);
        if (!e) continue;
        const at = stand(room, kind), tall = e.v.what === 'candle' ? e.v.value / 100 + 0.7 : 0;   // the candle is as tall as it needs to be
        room.exhibits.push({...at, ...(tall ? {y: tall / 2, t: tall + 0.4} : {}), kind, id: `${r.id}-${kind}`, room, data: e});
      }
      spaces.push(room); z -= LONG + DOOR.deep;
    });
    const list = museum.hall.records, hall = {kind: 'hall', id: 'hall', z0: z, z1: z - 2 * HALL.r, w: 2 * HALL.r, h: 40, title: 'The unbroken', exhibits: [], cx: 0, cz: z - HALL.r};
    list.forEach((e, i) => {                                                      // round the ring from left of the door to right of it, the oldest first
      const a = Math.PI + (i + 1) / (list.length + 1) * 2 * Math.PI, x = Math.sin(a) * HALL.ring, zz = hall.cz - Math.cos(a) * HALL.ring, tall = HALL.roof * (1 + e.v.lead);
      hall.exhibits.push({kind: 'column', id: `hall-${e.id}`, room: hall, data: e, x, z: zz, y: tall * 0.55, w: 2.2, t: tall * 0.92 + 0.6, foot: 0.75, tall, from: [-Math.sin(a), Math.cos(a)]});
    });
    spaces.push(hall);
    return {spaces, museum, rooms: spaces.filter((s) => s.kind === 'room'), hall, exhibits: spaces.flatMap((s) => s.exhibits), length: -hall.z1};
  }
  function stand(room, kind) {
    const half = room.w / 2, full = MARGIN + (+room.data.years.slice(-4) + 1 - room.start) / 2, mid = room.z0 - GAPS.reduce((a, b) => (Math.abs(b - full) < Math.abs(a - full) ? b : a));
    if (kind === 'stars') return {x: -half, z: mid, y: 2.8, w: 6.4, t: 3.6, foot: 0, from: [1, 0]};
    if (kind === 'studs') return {x: half, z: mid, y: 2.2, w: 6.4, t: 3.6, foot: 0, from: [-1, 0]};
    if (kind === 'board') return {x: 0, z: room.z1, y: DOOR.h + 1.1, w: 6.4, t: 5.4, foot: 0, from: [0, 1]};
    const p = PLACES[kind];
    return {x: p.x, z: room.z0 - p.s, y: p.y, w: p.w, t: p.t, foot: p.foot, from: p.x ? [-Math.sign(p.x) * 0.86, 0.5] : [0, 1]};
  }

  // ---------- where to stand ----------
  const fov = (aspect) => (aspect < 0.8 ? 72 : aspect < 1.2 ? 64 : 56);
  // A view of an exhibit that fits it on a screen of this shape, inside the room and clear of other exhibits.
  function viewOf(p, e, aspect) {
    const v = Math.tan(fov(aspect) * Math.PI / 360), len = Math.hypot(...e.from), dir = e.from.map((x) => x / len);
    let far = Math.max(e.t / 2 / v, e.w / 2 / (v * aspect)) * 1.12 + (e.kind === 'floor' ? 1.4 : 0.6);
    let best = null;
    for (let k = 0; k < 24 && !best; k++, far *= 0.94) {
      const x = e.x + dir[0] * far, z = e.z + dir[1] * far;
      if (open(p, x, z, e.room, 0.35) && (k > 20 || !blocked(e.room, e, x, z))) best = {x, z};
    }
    best = best || nearest(e.room, e.x + dir[0] * 3, e.z + dir[1] * 3);
    const d = Math.hypot(e.x - best.x, e.z - best.z) || 1;
    return {x: best.x, y: EYE, z: best.z, yaw: heading(e.x - best.x, e.z - best.z), pitch: clamp(Math.atan2(e.y - EYE, d), -0.75, 0.6)};
  }
  const blocked = (room, e, x, z) => room.exhibits.some((o) => o !== e && o.foot && away(o, x, z, e.x, e.z) < o.foot + 0.25);
  function away(o, x, z, x1, z1) { const dx = x1 - x, dz = z1 - z, t = clamp(((o.x - x) * dx + (o.z - z) * dz) / (dx * dx + dz * dz || 1), 0, 1); return Math.hypot(o.x - x - t * dx, o.z - z - t * dz); }
  // Just inside a space, looking down it
  function entry(p, s, aspect = 1.6) {
    if (s.kind === 'yard') return {x: 0, y: EYE, z: aspect < 0.8 ? 24 : 19, yaw: 0, pitch: aspect < 0.8 ? 0.1 : 0.13};
    if (s.kind === 'dark') return {x: 0, y: EYE, z: s.z0 - 0.6, yaw: 0, pitch: -0.02};
    if (s.kind === 'hall') return {x: 0, y: EYE, z: s.z0 - 2.6, yaw: 0, pitch: 0.2};
    return {x: 0, y: EYE, z: s.z0 - 0.9, yaw: 0, pitch: aspect < 0.8 ? 0.02 : 0.05};
  }

  // ---------- walking ----------
  const at = (p, z) => p.spaces.find((s) => z <= s.z0 && z > s.z1 - DOOR.deep) || (z > 0 ? p.spaces[0] : p.hall);
  function within(s, x, z, r) {                                                   // in the space itself, r metres from its walls
    if (s.kind === 'hall') return Math.hypot(x - s.cx, z - s.cz) < HALL.r - r;
    if (s.kind === 'yard') return Math.abs(x) < s.w / 2 && z < YARD - r && z > 2.2 + r;
    return Math.abs(x) < s.w / 2 - r && z < s.z0 - r && z > s.z1 + r;
  }
  function open(p, x, z, s = at(p, z), r = 0.45) {                                // can a visitor stand here?
    if (s.exhibits.some((e) => e.foot && Math.hypot(e.x - x, e.z - z) < e.foot + r)) return false;
    if ((PROPS[s.id] || []).some(([px, along, size]) => Math.hypot(px - x, s.z0 - along - z) < size + r)) return false;
    if (within(s, x, z, r)) return true;
    return Math.abs(x) < DOOR.w / 2 - r && z < 6 && z > p.hall.z0 - 2 * r;       // the line of doors
  }
  function nearest(s, x, z) {
    if (s.kind === 'hall') { const d = Math.hypot(x - s.cx, z - s.cz), k = Math.min(1, (HALL.r - 0.7) / (d || 1)); return {x: s.cx + (x - s.cx) * k, z: s.cz + (z - s.cz) * k}; }
    return {x: clamp(x, -s.w / 2 + 0.7, s.w / 2 - 0.7), z: clamp(z, s.z1 + 0.7, s.z0 - 0.7)};
  }
  // A step from a to b, sliding along what is in the way
  function step(p, a, b) {
    if (open(p, b.x, b.z)) return b;
    if (open(p, b.x, a.z)) return {x: b.x, z: a.z};
    if (open(p, a.x, b.z)) return {x: a.x, z: b.z};
    return {x: a.x, z: a.z};
  }
  function clear(p, a, b) { const n = Math.ceil(Math.hypot(b.x - a.x, b.z - a.z) / 0.25); for (let k = 1; k < n; k++) if (!open(p, mix(a.x, b.x, k / n), mix(a.z, b.z, k / n), undefined, 0.3)) return false; return true; }
  // The way from one place to another: straight if nothing stands in it, otherwise by the middle of the rooms, where nothing does
  function route(p, a, b) {
    if (clear(p, a, b)) return [a, b];
    const s = Math.sign(b.z - a.z) || 1, k = Math.min(1.5, Math.abs(b.z - a.z) / 3), out = [a];
    for (const q of [{x: 0, z: a.z + s * k}, {x: 0, z: b.z - s * k}]) if (Math.hypot(q.x - out[out.length - 1].x, q.z - out[out.length - 1].z) > 0.3) out.push(q);
    out.push(b);
    return out;
  }
  // A walk from view a to view b: {ms, at(t from 0 to 1)}. Corners are rounded, and the eyes go ahead of the feet. A long way is a cut, `far`.
  function walk(p, a, b) {
    const pts = route(p, a, b), legs = [0];
    for (let k = 1; k < pts.length; k++) legs.push(legs[k - 1] + Math.hypot(pts[k].x - pts[k - 1].x, pts[k].z - pts[k - 1].z));
    const long = legs[legs.length - 1], yaw = turnTo(a.yaw, b.yaw), turn = Math.abs(yaw - a.yaw);
    const on = (d) => { let k = 1; while (k < legs.length - 1 && legs[k] < d) k++; const t = (d - legs[k - 1]) / (legs[k] - legs[k - 1] || 1); return [mix(pts[k - 1].x, pts[k].x, t), mix(pts[k - 1].z, pts[k].z, t)]; };
    const soft = (d) => { const r = Math.min(1.1, long / 6, d, long - d), n = 5; let x = 0, z = 0; for (let k = 0; k < n; k++) { const q = on(clamp(d + (k / (n - 1) * 2 - 1) * r, 0, long)); x += q[0]; z += q[1]; } return [x / n, z / n]; };
    return {
      far: long > 48, long, ms: clamp(900 + 330 * long ** 0.8, 700 + 420 * turn, 6500),
      at(t) {
        if (t >= 1) return {...b, yaw: b.yaw};
        const k = ease(clamp(t, 0, 1)), [x, z] = soft(k * long);
        let look = mix(a.yaw, yaw, ease(clamp((t - 0.05) / 0.9, 0, 1)));
        if (long > 5) {                                                           // look where you are going, then at what you came for
          const [x1, z1] = soft(Math.min(long, k * long + 1.6)), [x0, z0] = soft(Math.max(0, k * long - 0.2)), go = turnTo(a.yaw, heading(x1 - x0, z1 - z0)), end = turnTo(go, b.yaw);
          look = t < 0.5 ? mix(a.yaw, go, ease(clamp(t / 0.35, 0, 1))) : mix(go, end, ease(clamp((t - 0.5) / 0.45, 0, 1)));
        }
        const level = long > 5 ? Math.sin(Math.PI * clamp(t, 0, 1)) * 0.7 : 0;
        return {x, z, y: mix(a.y, b.y, k), yaw: look, pitch: mix(mix(a.pitch, b.pitch, ease(clamp(t, 0, 1))), 0, level)};
      },
    };
  }

  // ---------- the walls: one star for each player, one stud for each Test, a metre to a year ----------
  const yearZ = (room, year) => room.z0 - MARGIN - (year - room.start) - 0.5;
  function starsOf(room, players) {                                               // [{i, x, y, z, r}], spread over the wall so that few touch
    const roll = dice(+room.data.start), low = 1.62, high = Math.min(room.h - 0.7, 5.3), by = new Map();
    return players.map(([, year, tests], i) => {
      const r = 0.045 + 0.0118 * Math.sqrt(tests), here = by.get(year) || by.set(year, []).get(year), others = [...(by.get(year - 1) || []), ...here];
      let best = null;
      for (let k = 0; k < 40 && !(best && best.gap > 0.05); k++) {
        const z = yearZ(room, year) + (roll() - 0.5) * (1 - 1.2 * r), y = mix(low + r, high - r, roll()), gap = Math.min(9, ...others.map((o) => Math.hypot(o.z - z, o.y - y) - o.r - r));
        if (!best || gap > best.gap) best = {i, x: -room.w / 2, y, z, r, gap};
      }
      here.push(best);
      return best;
    });
  }
  const ROWS = 4, STUD = 0.215;
  function studsOf(room, tests) {                                                 // columns of studs, four abreast, from the bottom up
    const n = new Map();
    return tests.map((t, i) => { const year = +t[0].slice(0, 4), k = n.get(year) || 0; n.set(year, k + 1); return {i, x: room.w / 2, z: yearZ(room, year) + (1.5 - k % ROWS) * STUD, y: 1.42 + Math.floor(k / ROWS) * STUD, r: 0.082}; });
  }

  // ---------- what a tap hits ----------
  const ray = (view, x, y, aspect) => {                                           // x and y from -1 to 1 across and up the screen
    const v = Math.tan(fov(aspect) * Math.PI / 360), cp = Math.cos(view.pitch), sp = Math.sin(view.pitch), cy = Math.cos(view.yaw), sy = Math.sin(view.yaw);
    const f = [sy * cp, sp, -cy * cp], r = [cy, 0, sy], u = [-sy * sp, cp, cy * sp], d = f.map((q, i) => q + r[i] * x * v * aspect + u[i] * y * v), l = Math.hypot(...d);
    return {o: [view.x, view.y, view.z], d: d.map((q) => q / l)};
  };
  function hitTube(R, x, z, r, y0, y1) {                                          // an upright cylinder
    const ox = R.o[0] - x, oz = R.o[2] - z, a = R.d[0] ** 2 + R.d[2] ** 2, b = ox * R.d[0] + oz * R.d[2], c = ox * ox + oz * oz - r * r, q = b * b - a * c;
    if (q < 0 || !a) return null;
    const t = (-b - Math.sqrt(q)) / a, y = R.o[1] + t * R.d[1];
    return t > 0 && y > y0 && y < y1 ? t : null;
  }
  // {kind: 'star' | 'stud', i, room} on a wall, {kind: 'exhibit', e}, {kind: 'go', space} through a door, or {kind: 'floor', x, z}
  function pick(p, R, marks) {
    const s = at(p, R.o[2]);
    let best = null;
    const take = (t, hit) => { if (t !== null && t > 0.2 && (!best || t < best.t)) best = {t, ...hit}; };
    const seen = p.spaces.filter((o) => Math.abs(p.spaces.indexOf(o) - p.spaces.indexOf(s)) <= 1);
    for (const o of seen) for (const e of o.exhibits) if (e.foot || e.kind === 'balls') take(hitTube(R, e.x, e.z, Math.max(0.6, e.w * 0.42), 0, e.y + e.t / 2), {kind: 'exhibit', e});
    if (s.kind === 'room') {
      for (const [side, kind] of [[-1, 'star'], [1, 'stud']]) {
        const t = (side * s.w / 2 - R.o[0]) / R.d[0], y = R.o[1] + t * R.d[1], z = R.o[2] + t * R.d[2];
        if (!(t > 0) || y < 0 || y > s.h || z > s.z0 || z < s.z1) continue;
        const reach = Math.max(0.1, t * 0.018), list = ((marks && marks[s.id]) || {})[kind] || [];
        let near = null;
        for (const m of list) { const d = Math.hypot(m.z - z, m.y - y) - m.r; if (d < reach && (!near || d < near.d)) near = {d, m}; }
        const e = s.exhibits.find((o) => o.kind === kind + 's');
        if (near) take(t, {kind, i: near.m.i, mark: near.m, room: s}); else if (e && y > 1.2) take(t, {kind: 'exhibit', e});
      }
      const t = (s.z1 - R.o[2]) / R.d[2], x = R.o[0] + t * R.d[0], y = R.o[1] + t * R.d[1], next = p.spaces[p.spaces.indexOf(s) + 1], board = s.exhibits.find((o) => o.kind === 'board');
      if (t > 0 && y > 0) {
        if (Math.abs(x) < DOOR.w / 2 && y < DOOR.h) take(t, {kind: 'go', space: next}); else if (board && Math.abs(x) < 3.2 && y >= DOOR.h) take(t, {kind: 'exhibit', e: board});
      }
    }
    if (s.kind === 'yard') { const t = -R.o[2] / R.d[2], x = R.o[0] + t * R.d[0], y = R.o[1] + t * R.d[1]; if (t > 0 && Math.abs(x) < 9 && y > 0 && y < 9) take(t, {kind: 'go', space: p.rooms[0]}); }
    if (s.kind === 'dark') { const t = (s.z1 - R.o[2]) / R.d[2]; if (t > 0 && Math.abs(R.o[0] + t * R.d[0]) < s.w / 2) take(t, {kind: 'go', space: p.spaces[p.spaces.indexOf(s) + 1]}); }
    if (R.d[1] < 0) {
      const t = -R.o[1] / R.d[1], x = R.o[0] + t * R.d[0], z = R.o[2] + t * R.d[2], f = s.exhibits.find((o) => o.kind === 'floor');
      if (f && Math.hypot(x - f.x, z - f.z) < 2.6 && Math.hypot(R.o[0] - f.x, R.o[2] - f.z) > 3) take(t, {kind: 'exhibit', e: f}); else if (t < 40) take(t, {kind: 'floor', x, z});
    }
    return best;
  }

  // ---------- links, the tour, the plan ----------
  const find = (p, id) => { const e = p.exhibits.find((x) => x.id === id); return e ? {space: e.room, e} : (() => { const s = p.spaces.find((x) => x.id === id); return s ? {space: s, e: null} : null; })(); };
  // Every stop of the guided tour: the front door, each room and some of what is in it, the passages, the hall and its columns
  const tour = (p) => p.spaces.flatMap((s) => [{space: s, e: null}, ...s.exhibits.filter((e) => e.kind === 'column' || TOUR.includes(e.kind)).map((e) => ({space: s, e}))]);
  // The plan of the building lying on its side, front door on the left, for a strip `wide` across: [{space, x, w, h}] with h from 0 to 1
  function strip(p, wide, gap = 3) {
    const list = p.spaces.filter((s) => s.kind !== 'yard'), share = (s) => (s.kind === 'dark' ? 0.32 : s.kind === 'hall' ? 0.9 : 1), k = (wide - gap * (list.length - 1)) / list.reduce((a, s) => a + share(s), 0);
    let x = 0;
    return list.map((space) => { const w = share(space) * k, out = {space, x, w, h: space.kind === 'dark' ? 0.4 : space.kind === 'hall' ? 1 : 0.62 + 0.38 * (space.w - 14) / 3}; x += w + gap; return out; });
  }
  const spot = (list, z) => { const s = list.find((r) => z <= r.space.z0 + DOOR.deep && z >= r.space.z1); return s ? s.x + s.w * clamp((s.space.z0 - z) / (s.space.z0 - s.space.z1), 0, 1) : z > 0 ? 0 : list[list.length - 1].x + list[list.length - 1].w; };

  return {EYE, LONG, MARGIN, DOOR, PROPS, DARK, HALL, YARD, ORDER, TOUR, SIZES, STUD, plan, viewOf, entry, fov, at, open, step, route, walk, clear, yearZ, starsOf, studsOf, ray, pick, find, tour, strip, spot, dice, clamp, mix, ease, turnTo, heading};
});
