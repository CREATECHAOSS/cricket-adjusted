// The Draft with a friend on another device. No page code in here, so scripts/test_draft_online.js can test it.
//
// A match is a list of events (a pick, a team sheet, who bowls the next over). Both devices play the same list through the same engine
// with the same dice, so only the events travel. The host keeps the list: the guest asks, the host checks and numbers each event.
// Room is that list; Wire is the line between the two browsers, over PeerJS (assets/peerjs.min.js): a free public server introduces
// them and after that they talk to each other directly.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.DraftOnline = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const LETTERS = 'abcdefghjkmnpqrstuvwxyz23456789', PAGE = 60;      // PAGE: events in one message; PeerJS refuses very long ones
  function code(n) {                                       // a name nobody can guess
    const a = new Uint8Array(n);
    globalThis.crypto.getRandomValues(a);
    return Array.from(a, (x) => LETTERS[x % LETTERS.length]).join('');
  }
  const valid = (id) => /^xi-[a-z0-9]{16}$/.test(id);

  // o: {host, who (this device's own code), version, name, log, send(message), apply(event, live), ok(event, side), busy(), saved(), state(text)}
  // An event is {t: its kind, s: the side it came from (0 host, 1 guest), ...}. live is false while catching up.
  function Room(o) {
    const log = (o.log || []).slice(), asks = [];
    let done = 0, guest = (log.find((e) => e.t === 'join') || {}).who || null, joined = false, running = false;
    const plain = (e) => e && typeof e === 'object' && !Array.isArray(e) && typeof e.t === 'string' && JSON.stringify(e).length < 2000;
    function number(e, side) {                             // host only: checks an event and adds it to the list
      if (!plain(e)) return false;
      const x = Object.assign({}, e, {s: side});
      let good = false;
      try { good = o.ok(x, side); } catch (err) { good = false; }
      if (!good) return false;
      log.push(x);
      o.saved(log);
      if (joined) o.send({k: 'events', from: log.length - 1, list: [x]});
      return true;
    }
    // Plays whatever is waiting, one event at a time, as long as the page isn't in the middle of an over.
    function pump() {
      if (running) return;
      running = true;
      try {
        for (;;) {
          if (o.busy()) break;
          if (done < log.length) { const e = log[done++]; o.apply(e, done === log.length); continue; }
          if (!o.host || !asks.length) break;
          const [e, side] = asks.shift();
          number(e, side);
        }
      } finally { running = false; }
    }
    function act(e) {                                      // this device's player does something
      if (o.host) { asks.push([e, 0]); pump(); } else o.send({k: 'ask', e});
    }
    const hello = () => o.send({k: 'hello', who: o.who, version: o.version, name: o.name, have: log.length});
    function share(from) {                                 // always answers, even with nothing new: it tells the guest he is in
      let i = from;
      do { o.send({k: 'events', from: i, list: log.slice(i, i + PAGE)}); i += PAGE; } while (i < log.length);
    }
    function hear(m) {
      if (!m || typeof m !== 'object') return;
      if (o.host) {
        if (m.k === 'hello') {
          if (!vet(m)) { o.send({k: 'no', why: 'full'}); return; }
          if (m.version !== o.version) { o.send({k: 'no', why: 'version'}); o.state('version'); return; }
          joined = true;
          o.state('together');
          share(Number.isInteger(m.have) && m.have >= 0 && m.have <= log.length ? m.have : 0);
          if (!guest) { guest = m.who; asks.push([{t: 'join', who: m.who, name: String(m.name || '').slice(0, 24)}, 1]); }
          pump();
        } else if (m.k === 'ask' && joined && asks.length < 50) { asks.push([m.e, 1]); pump(); }
        return;
      }
      if (m.k === 'no') { o.state(m.why === 'version' ? 'version' : 'full'); return; }
      if (m.k !== 'events' || !Array.isArray(m.list) || !Number.isInteger(m.from)) return;
      o.state('together');
      if (m.from > log.length) { hello(); return; }        // one went missing: ask for the rest
      const fresh = m.list.slice(log.length - m.from).filter(plain);
      if (!fresh.length) return;
      log.push(...fresh);
      o.saved(log);
      pump();
    }
    const vet = (m) => typeof m.who === 'string' && m.who.length < 40 && (!guest || m.who === guest);
    return {log, act, hear, hello, vet, pump, lost() { joined = false; }, together: () => joined};
  }

  // Each browser asks one of these for its own internet address, which the two need to reach each other. PeerJS's own list also names
  // two relays for networks that can't, but they no longer exist (checked December 2026), so a few pairs of networks never connect.
  const FIND = {iceServers: [{urls: ['stun:stun.l.google.com:19302', 'stun:stun.cloudflare.com:3478']}]};
  // Keeps one connection to the other browser alive, trying again for as long as it takes. o: {Peer, id, host, vet(hello) may he join (host), up(), down(why),
  // hear(m), times}
  // why: 'waiting' (nobody there yet), 'lost', 'blocked' (they can't reach each other), 'server' or 'browser'.
  function Wire(o) {
    const T = Object.assign({retry: 2500, dial: 15000, beat: 5000, quiet: 16000}, o.times);
    let peer = null, conn = null, open = false, over = false, heard = 0, failed = 0, again = null, dialling = null, ever = false;
    const later = (f) => { clearTimeout(again); if (!over) again = setTimeout(f, T.retry); };
    function drop(c, why) {
      if (c && c !== conn) return;
      const was = open;
      clearTimeout(dialling);
      open = false;
      if (conn) { const x = conn; conn = null; try { x.close(); } catch (e) { /* already closed */ } }
      if (!over) { if (was || why) o.down(why || 'lost'); if (!o.host) later(dial); }
    }
    const fail = (c) => { failed++; drop(c, failed > 1 ? 'blocked' : ''); };      // the friend is there, but the line wouldn't open
    function hold(c) {
      c.on('open', () => {
        if (over || o.host) return;                        // the host waits to hear who it is
        clearTimeout(dialling);
        open = ever = true; failed = 0; heard = Date.now();
        o.up();
      });
      c.on('data', (m) => {
        if (over) return;
        if (c !== conn) {
          if (!o.host || !m || m.k !== 'hello') return;
          if (!o.vet(m)) { try { c.send({k: 'no', why: 'full'}); } catch (e) { /* gone */ } return; }
          const x = conn;                                  // the guest, perhaps back again on a new line
          conn = c; open = ever = true;
          if (x) try { x.close(); } catch (e) { /* gone */ }
          o.up();
        }
        heard = Date.now();
        if (m && m.k !== 'beat') o.hear(m);
      });
      const gone = () => { if (o.host || open || c !== conn) drop(c); else fail(c); };
      c.on('close', gone);
      c.on('error', gone);
    }
    function dial() {
      if (over || open) return;
      if (!peer || peer.destroyed) { start(); return; }
      if (peer.disconnected) { try { peer.reconnect(); } catch (e) { start(); return; } later(dial); return; }
      conn = peer.connect(o.id, {reliable: true, serialization: 'json'});
      if (!conn) { later(dial); return; }
      hold(conn);
      const c = conn;
      clearTimeout(dialling);
      dialling = setTimeout(() => { if (!open && c === conn) fail(c); }, T.dial);
    }
    function start() {
      if (over) return;
      if (peer) { const x = peer; peer = null; try { x.destroy(); } catch (e) { /* gone */ } }
      const p = peer = o.host ? new o.Peer(o.id, {debug: 0, config: FIND}) : new o.Peer({debug: 0, config: FIND});
      p.on('open', () => { if (p !== peer) return; if (o.host) { if (!open) o.down(ever ? 'lost' : 'waiting'); } else dial(); });
      p.on('connection', (c) => { if (o.host && p === peer) hold(c); });
      p.on('disconnected', () => { if (p === peer && !p.destroyed && o.host) later(() => { try { if (p.disconnected && !p.destroyed) p.reconnect(); } catch (e) { start(); } }); });
      p.on('error', (e) => {
        if (p !== peer || over) return;
        if (e.type === 'browser-incompatible') { over = true; o.down('browser'); return; }
        if (e.type === 'peer-unavailable') { failed = 0; drop(conn, ever ? 'lost' : 'waiting'); return; }
        if (e.type === 'webrtc') { drop(conn, 'lost'); return; }
        if (open) return;                                  // the introduction server is only needed to start with
        o.down(e.type === 'unavailable-id' ? 'waiting' : 'server');
        later(start);
      });
    }
    const beat = setInterval(() => {
      if (!open) return;
      if (Date.now() - heard > T.quiet) { drop(conn, 'lost'); return; }
      send({k: 'beat'});
    }, T.beat);
    function send(m) { if (open && conn) try { conn.send(m); return true; } catch (e) { drop(conn, 'lost'); } return false; }
    start();
    return {
      send, up: () => open,
      wake() {                                             // the page is back on screen, perhaps after the phone put it to sleep
        if (over || !peer) return;
        if (open && Date.now() - heard > T.quiet) drop(conn, 'lost');
        if (peer.destroyed) start(); else if (peer.disconnected) try { peer.reconnect(); } catch (e) { start(); }
      },
      stop() { over = true; clearInterval(beat); clearTimeout(again); clearTimeout(dialling); if (peer) try { peer.destroy(); } catch (e) { /* gone */ } peer = conn = null; open = false; },
    };
  }
  return {Room, Wire, code, valid};
});
