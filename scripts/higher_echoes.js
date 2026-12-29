/* Higher or Lower's match questions: for each score on standard input (an array of what a reader could type into Echoes), how many of the 50 matches most like it
   the batting side won, by Echoes' own sums. scripts/higher.py runs it. Prints [won, of, how many of them were really two wickets or more off, furthest distance]. */
'use strict';
const fs = require('fs'), path = require('path'), C = require('../assets/echoes-core.js');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data/echoes', `${f}.json`), 'utf8')), W = read('weights'), D = {};
const out = JSON.parse(fs.readFileSync(0, 'utf8')).map((text) => {
  const q = C.parse(text);
  if (q.error) throw new Error(`${text}: ${q.error}`);
  D[q.fmt] = D[q.fmt] || C.open(read(q.fmt));
  const list = C.nearest(D[q.fmt], q, W[q.fmt].w);
  return [C.count(list), list.length, list.filter((b) => Math.abs(b.down - q.down) > 1).length, +list[list.length - 1].d.toFixed(2)];
});
process.stdout.write(JSON.stringify(out));
