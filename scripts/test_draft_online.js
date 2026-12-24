// Checks for assets/draft-online.js with two made-up devices. Run by test_draft_engine.py, or: node scripts/test_draft_online.js
'use strict';
const assert = require('assert'), path = require('path');
const {Room, Wire, code, valid} = require(path.join(__dirname, '..', 'assets', 'draft-online.js')), same = assert.deepStrictEqual;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
// Waits for something to happen rather than for a set time, which a busy computer can overrun.
async function until(done, what) { const end = Date.now() + 8000; while (!done()) { assert(Date.now() < end, `never happened: ${what || done}`); await wait(4); } }

// A room for a toy game: the sides take turns to say the next number.
function device(host, extra) {
  const d = {seen: [], states: [], busy: false, out: [], saved: null};
  d.room = Room(Object.assign({host, who: host ? 'host' : 'guest', version: '1', name: host ? 'A' : 'B', send: (m) => d.out.push(JSON.parse(JSON.stringify(m))), busy: () => d.busy, saved: (l) => { d.saved = JSON.parse(JSON.stringify(l)); },
    state: (x) => d.states.push(x), apply: (e, live) => d.seen.push(e.t === 'say' ? e.n : e.t + (live ? '' : '*')),
    ok: (e, side) => (e.t === 'join' ? side === 1 : e.t === 'say' && e.n === d.seen.filter((x) => typeof x === 'number').length && e.n % 2 === side)}, extra));
  return d;
}
function carry(a, b) { while (a.out.length || b.out.length) { if (a.out.length) b.room.hear(a.out.shift()); if (b.out.length) a.room.hear(b.out.shift()); } }
function pair() { const a = device(true), b = device(false); b.room.hello(); carry(a, b); return [a, b]; }

// Stands in for PeerJS: names on one server, lines between them that can be cut.
function network() {
  const names = new Map(), net = {up: true, peers: []};
  class Bus { constructor() { this.f = {}; } on(k, f) { (this.f[k] = this.f[k] || []).push(f); } emit(k, x) { (this.f[k] || []).forEach((f) => f(x)); } }
  class Line extends Bus {
    send(m) { const o = this.other; if (!this.open) throw new Error('not open'); const x = JSON.stringify(m); setTimeout(() => { if (o.open) o.emit('data', JSON.parse(x)); }, 1); }
    close() { if (!this.open) return; this.open = false; const o = this.other; setTimeout(() => { if (o.open) { o.open = false; o.emit('close'); } this.emit('close'); }, 1); }
  }
  net.Peer = class extends Bus {
    constructor(id) {
      super();
      if (typeof id !== 'string') id = 'p' + Math.random();
      this.id = id; net.peers.push(this);
      setTimeout(() => {
        if (this.destroyed) return;
        if (!net.up) { this.emit('error', {type: 'network'}); return; }
        if (names.has(id)) { this.emit('error', {type: 'unavailable-id'}); return; }
        names.set(id, this); this.emit('open', id);
      }, 1);
    }
    connect(id) {
      const a = new Line(), b = new Line(); a.other = b; b.other = a;
      setTimeout(() => { const p = names.get(id); if (!p || p.destroyed) { this.emit('error', {type: 'peer-unavailable'}); return; } if (net.walled) { if (net.walled === 'fast') a.emit('error', {type: 'negotiation-failed'}); return; } p.line = b; p.emit('connection', b); a.open = b.open = true; b.emit('open'); a.emit('open'); this.line = a; }, 1);
      return a;
    }
    reconnect() { this.disconnected = false; names.set(this.id, this); }
    destroy() { this.destroyed = true; if (names.get(this.id) === this) names.delete(this.id); if (this.line) this.line.close(); }
  };
  return net;
}
const times = {retry: 8, dial: 100, beat: 10, quiet: 250};
function end(net, host, extra) {
  const e = Object.assign({ups: 0, downs: [], heard: []}, extra);
  e.wire = Wire(Object.assign({Peer: net.Peer, id: 'xi-room', host, vet: (m) => m.who === 'guest', times, up: () => { e.ups++; if (!host) e.wire.send({k: 'hello', who: e.who || 'guest'}); }, down: (w) => e.downs.push(w), hear: (m) => e.heard.push(m)}));
  return e;
}

const tests = {
  'codes are long, different and fit the link'() { const l = Array.from({length: 200}, () => `xi-${code(16)}`); same(new Set(l).size, 200); assert(l.every(valid)); assert(!valid('xi-short') && !valid('xi-<b>aaaaaaaaaaaaa') && !valid(null)); },
  'both devices end with the same list, whoever acts'() {
    const [a, b] = pair();
    same([a.seen, b.seen], [['join'], ['join']]);
    for (let n = 0; n < 7; n++) { (n % 2 ? b : a).room.act({t: 'say', n}); carry(a, b); }
    same(a.seen, ['join', 0, 1, 2, 3, 4, 5, 6]); same(b.seen, a.seen); same(a.room.log, b.room.log); same(b.saved, a.saved);
  },
  'the host refuses what isn’t allowed, and the guest can’t speak for the host'() {
    const [a, b] = pair();
    b.room.act({t: 'say', n: 0}); b.room.act({t: 'say', n: 0, s: 0}); b.room.act({t: 'nonsense'}); b.room.act(null); b.room.act('x'); b.room.act({t: 'say', n: 0, junk: 'x'.repeat(5000)}); a.room.act({t: 'say', n: 1});
    carry(a, b);
    same([a.seen, b.seen], [['join'], ['join']]);
    [null, 1, 'x', {}, {k: 'events'}, {k: 'events', from: 0, list: 7}, {k: 'events', from: 1, list: [null, 3]}, {k: 'ask'}].forEach((m) => { a.room.hear(m); b.room.hear(m); });
    a.room.act({t: 'say', n: 0}); carry(a, b);
    same(b.seen, ['join', 0]);
  },
  'events wait while an over is being shown'() {
    const [a, b] = pair();
    b.busy = true; a.room.act({t: 'say', n: 0}); carry(a, b);
    same(b.seen, ['join']);
    b.busy = false; b.room.pump(); same(b.seen, ['join', 0]);
    a.busy = true; b.room.act({t: 'say', n: 1}); carry(a, b); same(a.seen, ['join', 0]);
    a.busy = false; a.room.pump(); carry(a, b); same([a.seen, b.seen], [['join', 0, 1], ['join', 0, 1]]);
  },
  'a lost message is asked for again; a repeated one counts once'() {
    const [a, b] = pair();
    a.room.act({t: 'say', n: 0}); const first = a.out.pop();
    b.room.act({t: 'say', n: 1}); carry(a, b);
    same(b.seen, ['join', 0, 1]);
    b.room.hear(first); b.room.hear(first); same(b.seen, ['join', 0, 1]);
  },
  'either device can reload and carry on'() {
    let [a, b] = pair();
    for (let n = 0; n < 150; n++) { (n % 2 ? b : a).room.act({t: 'say', n}); carry(a, b); }
    b = device(false, {log: b.saved.slice(0, 20)}); b.room.pump(); b.room.hello(); carry(a, b); same(b.room.log, a.room.log); same(b.seen.length, 151);
    b = device(false); b.room.hello(); carry(a, b); same(b.room.log, a.room.log);
    b = device(false, {log: b.saved}); b.room.pump(); b.room.hello(); carry(a, b); same([b.states, b.seen.length], [['together'], 151]);      // nothing missed, but he still hears he's in
    a = device(true, {log: a.saved}); a.room.pump(); same(a.seen.length, 151);
    b.room.hello(); carry(a, b);
    b.room.act({t: 'say', n: 150}); a.room.act({t: 'say', n: 150}); carry(a, b); b.room.act({t: 'say', n: 151}); carry(a, b);
    same([a.seen.length, b.seen.length], [153, 153]);
  },
  'a third device is turned away, and so is an old copy of the page'() {
    const [a, b] = pair(), c = device(false, {who: 'stranger'}), old = device(true), d = device(false, {version: '0'});
    c.room.hello(); carry(a, c); same([c.states, c.seen], [['full'], []]);
    a.room.act({t: 'say', n: 0}); b.room.hear(a.out.shift()); same(b.seen, ['join', 0]);
    d.room.hello(); carry(old, d); same([d.states, old.states, old.seen], [['version'], ['version'], []]);
  },
  async 'the line: joins, survives a cut, and finds a host who comes back'() {
    const net = network(), b = end(net, false);
    await until(() => b.downs.includes('waiting')); assert(!b.ups, 'the guest waits for the host');
    let a = end(net, true);
    await until(() => a.ups && b.ups && a.heard[0]); same([a.ups, b.ups, a.heard[0].k, a.wire.up()], [1, 1, 'hello', true]);
    a.wire.send({k: 'x'}); await until(() => b.heard.length); same(b.heard, [{k: 'x'}]);
    net.peers.find((p) => p.line).line.close();
    await until(() => a.downs.includes('lost') && b.downs.includes('lost') && b.ups === 2 && a.wire.up(), 'back after a cut');
    a.wire.stop(); await until(() => !b.wire.up());
    a = end(net, true); await until(() => b.wire.up() && a.wire.up());
    await wait(400); assert(b.wire.up() && b.ups === 3, 'a quiet line stays up');
    a.wire.stop(); b.wire.stop();
  },
  async 'the line: a stranger can’t push the guest out, and silence counts as gone'() {
    const net = network(), a = end(net, true), b = end(net, false);
    await until(() => a.wire.up() && b.wire.up());
    const c = end(net, false, {who: 'stranger'});
    await until(() => c.heard[0]); same([a.ups, b.wire.up(), c.heard[0]], [1, true, {k: 'no', why: 'full'}]);
    c.wire.stop();
    net.peers.forEach((p) => { if (p.line) { p.line.send = () => {}; p.line.other.send = () => {}; } });      // the line goes dead without closing
    await until(() => a.downs.includes('lost') && b.ups >= 2 && b.wire.up(), 'silence counts as gone');
    a.wire.stop(); b.wire.stop();
  },
  async 'the line: says so when the service is down or the networks can’t meet'() {
    const net = network(); net.up = false;
    const a = end(net, true), b = end(net, false);
    await until(() => a.downs.includes('server') && b.downs.includes('server'));
    net.walled = true; net.up = true; await until(() => b.downs.includes('blocked')); assert(!b.ups);
    b.downs.length = 0; net.walled = 'fast'; await until(() => b.downs.includes('blocked')); assert(!b.downs.includes('waiting'));
    net.walled = false; await until(() => b.wire.up() && a.wire.up());
    a.wire.stop(); b.wire.stop();
  },
};
(async () => {
  let failed = 0;
  for (const [name, run] of Object.entries(tests)) { try { await run(); console.log(`ok  ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.stack.split('\n').slice(0, 14).join('\n')}`); } }
  process.exit(failed ? 1 : 0);
})();
