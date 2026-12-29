"""Which of The Rain Rule's T20 chances may The Second Screen show, ball by ball?

    python scripts/heavy.py --need 1.5 scripts/watch_check.py        # one look -> data/watch/check.json. Needs .refresh/great (great_model.py states)

No new model. The Rain Rule (rain_rule.py, rain_test.py) passed on who leads, on new targets and on first-innings totals, at the
end of overs. The page shows its chance after every ball, so that is what is checked here, on the same held-out years, each read by a
rule fitted on earlier years only. The final years have been scored before, by The Rain Rule and The Greatest Matches; what is new is
only where in a match the chance is shown.

THE RULE, written on 29 December 2026 before this was run. It is The Greatest Matches' rule for a chance shown live. Five stretches,
each on its own: a first innings from the 5th over on; a chase with 61 to 120 balls left, 31 to 60, 13 to 30, and 1 to 12.
A stretch is shown if all of these hold on T20s of 2022-26:
  1. better (log-loss) than what sides in the same spot did in earlier years (overs left, wickets, runs wanted), 95% range clear of 0
  2. chasers win as often as said: the 99% range of the miss holds 0 and the miss is under 5 points
  3. big and small chances mean what they say: the 99% range of the slope holds 1
Where it fails the page shows no chance, only the score, what is needed and the look-alikes.
A first innings: the chance the side batting second gets the total this one is heading for (the calculator's own sum).

AFTER THE LOOK, 29 December 2026. Only the last 12 balls of a chase passed. Everywhere the chances beat the past, but the chasers won 1.7 to 4.7
points more often than said, and a first innings was too sure of itself as well. Then a closer look at those 12 balls, by balls left, found the last
three wrong: a bell curve gives a side that wants one run from the last ball 76%, and such sides won 93% (a tie counts half). So the page also stops for
the last QUIET balls. That was decided after seeing the answers, and it only takes chances away.

The range on a total: the middle 80% of how far these held-out totals were missed, by overs gone. Nothing is given before the 5th over.
"""
import json
import sys
from pathlib import Path

import numpy as np

from great_model import read
from great_test import lookup, loss, slope, span
from rain_rule import chance
from rain_test import first_yearly, total_from, yearly

FIRST, LAST = 2022, 2026
QUIET = 3
PARTS = {'first': None, '61-120': (61, 120), '31-60': (31, 60), '13-30': (13, 30), '1-12': (1, 12)}


def held_out():
    """Every ball of 2022-26 with the chasers' chance and, in a first innings, the total to expect, from rules that saw earlier years only."""
    d, _ = read('T20')
    d = d[d.fair == 1].reset_index(drop=True)
    p, total = np.full(len(d), np.nan), np.full(len(d), np.nan)
    get = lambda x: dict(year=x.year.to_numpy(), left=x.left.to_numpy(), u=x.left.to_numpy() / 6, down=x.down.to_numpy(), match=x.m.to_numpy(), score=x.score.to_numpy(float))
    whole = d[d.left % 6 == 0]
    a, b = whole[(whole.inn == 0) & (whole.left < 120)], whole[(whole.inn == 1) & (whole.won2 != .5) & (whole.s + 1 > whole.score)]
    firsts = first_yearly(dict(get(a), total=a.s.to_numpy(float)), 'T20', FIRST, LAST)
    rules = yearly(dict(get(b), need=(b.s + 1 - b.score).to_numpy(float), target=(b.s + 1).to_numpy(float), won=b.won2.to_numpy()), 'T20', FIRST, LAST)
    for y in range(FIRST, LAST + 1):
        k = ((d.year == y) & (d.inn == 0) & (d.left <= 90)).to_numpy()
        x = d[k]
        total[k] = total_from(firsts[y][0], 'T20', x.left.to_numpy() / 6, x.down.to_numpy(), x.score.to_numpy(float))
        t = total[k] + 1
        p[k] = chance(rules[y], np.full(len(t), 20.), np.zeros(len(t), int), t, t, 'T20')
        k = ((d.year == y) & (d.inn == 1)).to_numpy()
        x = d[k]
        t = (x.s + 1).to_numpy(float)
        p[k] = chance(rules[y], x.left.to_numpy() / 6, x.down.to_numpy(), t - x.score.to_numpy(), t, 'T20')
    d['p'], d['total'], d['rival'] = p, total, lookup(d, 'T20', FIRST, LAST)
    return d[d.p.notna()].reset_index(drop=True)


def main():
    d, out = held_out(), {}
    for name, part in PARTS.items():
        x = d[d.inn == 0] if part is None else d[(d.inn == 1) & d.left.between(*part)]
        p, y, m = x.p.to_numpy(), x.won2.to_numpy(float), x.m.to_numpy()
        lead, miss, s = span(loss(x.rival.to_numpy(), y) - loss(p, y), m), span(100 * (y - p), m, 99), slope(p, y, m)
        ok = bool(lead[1] > 0 and miss[1] <= 0 <= miss[2] and abs(miss[0]) < 5 and s[1] <= 1 <= s[2])
        out[name] = dict(matches=int(x.m.nunique()), lead=lead, miss=miss, slope=[float(v) for v in s], shown=ok)
        print(name, {k: np.round(v, 3).tolist() if isinstance(v, list) else v for k, v in out[name].items()})
    x = d[(d.inn == 1) & (d.left <= 12) & d.p.between(.02, .98)]
    ends = [[int(b), round(float(100 * (v.won2 - v.p).mean()), 1), len(v)] for b, v in x.groupby('left')]
    print(ends)
    x, bands = d[d.inn == 0], []
    for o in range(5, 20):
        e = (x.s - x.total)[(x.left == 120 - 6 * o)].to_numpy()
        bands.append([o, *np.round(np.percentile(e, [10, 90]), 1).tolist(), round(float((e ** 2).mean() ** .5), 1), len(e)])
        print(bands[-1])
    path = Path(__file__).parent.parent / 'data/watch/check.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(dict(years=[FIRST, LAST], parts=out, quiet=QUIET, ends=ends, bands=bands), separators=(',', ':')), encoding='utf8', newline='\n')


if __name__ == '__main__':
    sys.exit(main())
