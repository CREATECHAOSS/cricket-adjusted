// Writes data/replay/famous.json: the last balls the home page acts out, read from the published IPL matches.
// Run by hand after changing LIST: node scripts/famous_balls.js. scripts/test_famous_balls.js checks the file against the matches.
'use strict';
const fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const {Engine} = require(path.join(root, 'assets', 'draft-engine.js')), {Replay, KIND} = require(path.join(root, 'assets', 'replay-engine.js'));
const read = (f) => JSON.parse(fs.readFileSync(path.join(root, 'data', 'replay', f), 'utf8'));
// id, how many balls from the end, the button, what was at stake, and how a wicket fell (the matches here don't say).
const LIST = [
  ['1181768', 1, 'Malinga wins the final', 'IPL final, 2019. Chennai need 2 from the last ball.', 'lbw'],
  ['1359487', 5, 'Rinku Singh’s five sixes', 'Ahmedabad, 2023. Kolkata need 28 from 5 balls.'],
  ['1082650', 1, 'Run out for the title', 'IPL final, 2017. Pune need 4 from the last ball.'],
  ['981005', 1, 'Dhoni finishes it', '2016. Pune need 6 from the last ball.'],
  ['1254101', 1, 'Bharat clears the rope', '2021. Bangalore need 5 from the last ball.'],
  ['548368', 1, 'Bravo at Eden Gardens', '2012. Chennai need 5 from the last ball.'],
];
const data = read('matches.json'), R = Replay(Engine(data.tables), data);
function moments() {
  return LIST.map(([id, count, title, stake, how]) => {
    const m = data.matches.find((x) => x.id === id), g = R.open(m, read(`${m.year}.json`)[id]), list = g.balls.slice(-count), team = m.sides[1];
    const screen = (x, done) => { const need = x.target - x.runs; return {side: 1, team, score: `${x.runs}/${x.wickets}`, note: need <= 0 ? 'Target reached' : done ? (need === 1 ? 'Scores level' : `Fell ${need - 1} short`) : `Need ${need} from ${120 - x.balls}`}; };
    const balls = list.map((b, i) => {
      const x = b.before, after = i + 1 < list.length ? list[i + 1].before : g.ends[1], out = b.out > 0;
      const e = {kind: b.kind === KIND.WICKET ? 'wicket' : out ? 'runout' : b.kind === KIND.WIDE ? 'wide' : b.kind === KIND.NOBALL ? 'noball' : b.kind === KIND.BYE ? 'bye' : 'run', bat: b.bat, runs: b.bat + b.extra};
      if (how && e.kind === 'wicket') e.how = how;
      const what = e.kind === 'wicket' ? 'OUT!' : e.kind === 'runout' ? 'RUN OUT!' : {4: 'FOUR', 6: 'SIX'}[e.bat] || `${e.runs}`;
      return {e, before: screen(x), info: {...screen(after, i + 1 === list.length), bowler: x.bowlers[x.bowler].id, text: `${x.bowlers[x.bowler].name} to ${x.bat[x.striker].name}: ${what}`}};
    });
    const [a, b] = m.totals, by = m.won ? `${10 - b[1]} wickets` : `${a[0] - b[0]} run${a[0] - b[0] === 1 ? '' : 's'}`;
    return {id, n: g.balls.length - 1, title, stake, winner: m.won, result: `${m.sides[m.won]} win by ${by === '1 wickets' ? '1 wicket' : by}.`, balls};
  });
}
module.exports = {moments};
if (require.main === module) {
  const list = moments();
  fs.writeFileSync(path.join(root, 'data', 'replay', 'famous.json'), JSON.stringify(list, null, 1) + '\n');
  for (const m of list) console.log(m.title, '|', m.stake, '|', m.balls.map((b) => `${b.before.note} → ${b.info.text} → ${b.info.score}`).join(' ; '), '|', m.result);
}
