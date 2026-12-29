"""Tests for The Greatest Matches: The Long Game's chances before every ball, with the end of a chase played out as a race.

    python scripts/heavy.py scripts/great_tests.py           # needs .refresh/long/balls_<year>.parquet (long_page.py balls)

The Long Game counts runs in fours and treats a last pair much like any other, so close to the target it was far too kind to the
side batting (2009-2016: sides given about 70% with 50 or fewer to get won half of the time). There the fourth innings becomes a
race: runs wanted against wickets left, a ball at a time, from how often balls at that number of wickets down brought each.
The chance of a draw stays The Long Game's.
"""
import numpy as np
import pandas as pd

from great_model import HERE, OUT

LONG = HERE.parent / '.refresh' / 'long'
NEAR, FAR = 50, 100                                  # runs wanted: all race under the first, all Long Game over the second


def read():
    d = pd.concat([pd.read_parquet(f) for f in sorted(LONG.glob('balls_*.parquet'))], ignore_index=True)
    d['year'], d['gone'] = d.date.str[:4].astype(int), d.kind.ne('')
    return d


def race(c, most=FAR):
    """Chance of getting there first: rows are wickets down (10: all out, where one short is a tie), columns runs wanted."""
    c = c[c.wkts < 10]
    t = np.minimum(c.runs + c.extras, 6).to_numpy()
    n = np.zeros((10, 2, 7))
    np.add.at(n, (c.wkts.to_numpy(), c.gone.to_numpy().astype(int), t), 1.)
    n /= n.sum((1, 2), keepdims=True)
    P = np.zeros((11, most + 1))
    P[:, 0], P[10, 1] = 1, .5
    for want in range(1, most + 1):
        for w in range(9, -1, -1):
            to = np.maximum(want - np.arange(7), 0)
            stay = n[w, 0, 0]
            P[w, want] = (n[w, 0, 1:] @ P[w, to[1:]] + n[w, 1] @ P[w + 1, to]) / (1 - stay)
    return P


def finish(d, mix=1., balls=None):
    """d: positions to put right. balls: every ball, to count from, if d isn't that itself (scripts/long_chase.py). The chances with the race put in. Each year's race is counted on earlier years (2001-2008 share 2009's)."""
    d, balls = d.copy(), d if balls is None else balls
    need = (1 - d['lead']).to_numpy()
    k = ((d.inn == 3) & (need <= FAR) & (need > 0) & (d.wkts < 10)).to_numpy()
    past = balls.inn.isin([2, 3])
    for y in sorted(d.year.unique()):
        j = k & (d.year == y).to_numpy()
        P = race(balls[past & (balls.year < max(y, 2009))])
        x = d[j]
        w = mix * np.clip((FAR - need[j]) / (FAR - NEAR), 0, 1)
        first = (x.side == 0).to_numpy()
        old = np.where(first, x.a, x.b)
        new = (1 - w) * old + w * (1 - x.d.to_numpy()) * P[x.wkts.to_numpy(), need[j]]
        other = 1 - x.d.to_numpy() - new
        d.loc[j, 'a'], d.loc[j, 'b'] = np.where(first, new, other), np.where(first, other, new)
    return d


if __name__ == '__main__':
    b = read()
    d = finish(b[b.a.notna()], balls=b)                      # after long_page.py new, only the years with something new have odds
    d.to_parquet(OUT / 'TEST_p.parquet')
    print(d.mid.nunique(), 'Tests,', len(d), 'balls')
