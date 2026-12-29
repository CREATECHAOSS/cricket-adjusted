// The page's own shortest chains for the first N daily puzzles, both ways of counting, for scripts/degrees_check.py to look up in the source files
'use strict';
const fs = require('fs'), path = require('path'), zlib = require('zlib');
const C = require('../assets/degrees-core.js');
const w = C.read(new Uint8Array(zlib.gunzipSync(fs.readFileSync(path.join(__dirname, '../data/degrees/web.bin')))));
const show = (c) => ({men: c.men.map((p) => ({n: w.names[p]})), links: c.links.map((x) => { const m = w.list[x[0].match]; return {f: m.format, d: new Date(m.day).toISOString().slice(0, 10), t: m.sides.map((s) => w.sides[s]), same: x[0].same}; })});
process.stdout.write(JSON.stringify(w.puzzles.slice(0, +process.argv[2]).flatMap(([a, b]) => [show(C.chain(w, a, b, false)), show(C.chain(w, a, b, true))])));
