// Plays the championships that scripts/wtc.py hands over (a file name) and prints the chances. Same code as the page.
const W = require('../assets/wtc-core.js'), fs = require('fs');
const out = {};
for (const [k, j] of Object.entries(JSON.parse(fs.readFileSync(process.argv[2], 'utf8')))) out[k] = { table: W.table(j.C), ...(j.n ? W.play(j.C, j.n, 2027) : {}) };
process.stdout.write(JSON.stringify(out));
