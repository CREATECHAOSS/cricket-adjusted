// The home page's famous balls still match the published matches, and each "need" in the words is true. node scripts/test_famous_balls.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), {moments} = require('./famous_balls.js');
const list = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'replay', 'famous.json'), 'utf8'));
assert.deepStrictEqual(list, JSON.parse(JSON.stringify(moments())), 'run node scripts/famous_balls.js');
for (const m of list) {
  const [, need, balls] = /need (\d+) from (?:the last ball|(\d+) balls)\.$/.exec(m.stake);
  assert.strictEqual(m.balls[0].before.note, `Need ${need} from ${balls || 1}`, m.title);
}
console.log(`famous balls: ${list.length} ok`);
