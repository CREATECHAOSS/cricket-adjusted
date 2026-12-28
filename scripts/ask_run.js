// Reads questions from stdin, a line each, and writes how assets/ask-read.js takes them: for ask_test.py and test_ask.py.
const fs = require('fs'), path = require('path'), A = path.join(__dirname, '..'), R = require('../assets/ask-read.js');
const rd = (n) => JSON.parse(fs.readFileSync(path.join(A, 'data/ask', `${n}.json`), 'utf8')), who = rd('who'), words = rd('words'), read = R.reader(who, words);
const ground = Object.fromEntries(words.grounds.map((g) => [g[0], g[1]]));
for (const line of fs.readFileSync(0, 'utf8').split('\n').filter(Boolean)) {
  const r = read(line), q = r.q || {}, out = r.cant ? {no: r.cant} : {...q};
  if (!r.cant) {
    if (q.ids) out.man = q.ids.map((i) => who[i][0].replace(/ /g, '_')).join('+');
    if (q.vsId != null) out.vs = who[q.vsId][0].replace(/ /g, '_');
    if (q.ground) out.ground = ground[q.ground].replace(/ /g, '_');
    delete out.ids; delete out.vsId;
  }
  // what the page would show, through its own link and back: nothing may be lost on the way
  const back = r.cant ? null : R.unlink(R.link(q, who), who), same = r.cant || JSON.stringify(Object.entries(back).sort()) === JSON.stringify(Object.entries(q).sort());
  console.log(JSON.stringify({got: out, shown: same, said: r.said, left: r.left, why: r.why}));
}
