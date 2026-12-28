// Plays the World Cups that scripts/worldcup_build.py hands over (a file name) and prints the chances. Same code as the page.
const WC = require('../assets/worldcup-core.js'), fs = require('fs');
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), out = {};
for (const [k, j] of Object.entries(jobs)) out[k] = { odds: WC.odds(j.cup, j.n, 2027), ...(j.worlds ? { ranges: WC.ranges(j.cup, j.worlds, j.each, 2028) } : {}) };
process.stdout.write(JSON.stringify(out));
