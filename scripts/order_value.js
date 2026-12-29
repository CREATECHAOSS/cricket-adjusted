// The runs still to come after each fall of a wicket, with each waiting man sent in next and the rest in their usual order.
//   node scripts/order_value.js .refresh/order/2022.json .refresh/order/2022.val.json
const fs = require('fs'), C = require('../assets/order-core.js'), [, , a, b] = process.argv, D = JSON.parse(fs.readFileSync(a)), out = [];
for (const g of D.innings) g.falls.forEach(([balls, down, old, seen, strike, came, wait, actual]) => {
  // [survivor, new man, the rest]; strike 1: the new man faces
  const v = wait.map((w) => Math.round(1000 * C.runs(D.tables, g.env, [old, w, ...wait.filter((x) => x !== w)].map((i) => g.f[i]), {balls, down, strike, seen: [seen, 0]})) / 1000);
  out.push({g: g.g, c: g.c, day: g.day, balls, down, came: wait.indexOf(came), v, actual, men: wait.map((i) => g.men[i])});
});
fs.writeFileSync(b, JSON.stringify(out));
