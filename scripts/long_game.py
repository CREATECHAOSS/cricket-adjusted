"""The Long Game: the chance of a win, a draw and a defeat after every over of a Test.

    python scripts/heavy.py scripts/long_game.py states         # one row per over of every Test on file -> .refresh/long/
    python scripts/heavy.py scripts/long_game.py dev            # 2009-2016, each year from earlier Tests only: for building
    python scripts/heavy.py scripts/long_game.py final          # 2017-2026, the same way, looked at once

What it may know at a moment: the innings, runs, wickets, overs bowled so far, whether sides declared, the ground's country, home
side, the date, both sides' results and players' records BEFORE the match, and what has happened in the match so far.
What the files don't say, so it can't know: overs lost to rain and light, the day of the match, the forecast.
The number of days in a file's date list is known only afterwards, so it is never used.

THE TEST, written on 28 December 2026 before any model was fitted or any lookup scored.
Building uses Tests up to 2016 only. The verdict is 2017-2026 (about 390 Tests), every year forecast from earlier years alone, with
the design frozen and committed first. It is looked at once. A second look would need Tests from 2027.
Every match counts the same, however long it lasted: a match's score is the mean over its overs (log-loss of win, draw, loss for the
side batting first). Ranges come from drawing whole matches again, 2,000 times. Ties and the forfeited Test of 2006 are left out.

Rivals, each with its bands and smoothing picked on 2009-2016, so that they are as good as they can be:
  lookup      how often a side in this position went on to win, draw or lose: innings, day (90 overs bowled is a day), lead, wickets
  frequency   the same knowing only the innings and the day
  ratings     the odds before the match from past results (Elo), which never move

It PASSES if all of these hold on 2017-2026:
  1. log-loss beats `lookup`, `frequency` and `ratings`, each with a 95% range above zero.
  2. it is ahead of `lookup` both early (the first 180 overs) and late (after them).
  3. on draws alone (draw or not), it beats `lookup` with a 95% range above zero, and is ahead both early and late.
  4. calibration. States at 45, 135, 225, 315 and 405 overs, those in progress. For each of draw, first side wins, second side wins,
     early (45, 135) and late (225 on): the slope's 99% range contains 1, the 99% range of (share that happened - mean chance given)
     contains 0, and that gap is at most 5 points. (99%, because with twelve ranges at 95% a perfect model would fail half the
     time.) The width of each range is published, so that a pass from too few matches shows as one.
All of it, or there is no page and the result is written up as a failure. Changes after this line are logged in CHANGES.
"""
CHANGES = ['28 December 2026, before any model: rule 4 first asked for twelve 95% ranges, which a perfect model would often fail. Now 99%, with a limit on the size of the miss.']

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from every_ball import root  # noqa: E402

OUT = HERE.parent / '.refresh' / 'long'
BUILD, FINAL = range(2009, 2017), range(2017, 2027)
DAY = 90
LEFT = {0: (1, 2), 1: (1, 1), 2: (0, 1), 3: (0, 0)}          # innings still to come after this one: own, the other side's


# ---------------------------------------------------------------- what happened
def results():
    """Every Test since 1877 in order: date, sides, winner ('' for a draw), country."""
    h = json.load(open(HERE.parent / 'data/tests/hist_tests_box.json', encoding='utf-8'))
    m = pd.DataFrame(h['matches'], columns=h['match_cols'])
    for t in ('t1', 't2'):
        m[t] = m[t].map(lambda i: h['teams'][i])
    m['winner'] = [next((t for t in (a, b) if str(r).startswith(t + ' won')), '') for a, b, r in zip(m.t1, m.t2, m.result)]
    m['tie'] = m.result.astype(str).str.contains('tie', case=False)
    return m


def states():
    """One row per over: the position before the next ball. An innings that has just ended shows as the next one, 0 for 0.
    The end of the match itself is left out."""
    d = pd.read_parquet(root() / 'every_ball/TEST.parquet', columns='mid date venue inn bat bowl over legal runs extras byes out winner kind bowler_id striker_id'.split())
    d['tot'] = d.runs + d.extras
    d['wkt'] = d.out.fillna('').ne('')
    o = d.groupby(['mid', 'inn', 'over'], sort=False).agg(date=('date', 'first'), venue=('venue', 'first'), bat=('bat', 'first'), bowl=('bowl', 'first'), winner=('winner', 'first'),
                                                         r=('tot', 'sum'), k=('wkt', 'sum'), balls=('legal', 'size')).reset_index()
    o = o.sort_values(['date', 'mid', 'inn', 'over'], kind='stable').reset_index(drop=True)
    o['t'] = o.groupby('mid').cumcount()                      # overs bowled before this one
    g = o.groupby(['mid', 'inn'])
    o['wkts'], o['score'] = g.k.cumsum() - o.k, g.r.cumsum() - o.r
    o['first'] = o.groupby('mid').bat.transform('first')
    home = o.bat == o['first']
    before = o.r.where(home, 0).groupby(o.mid).cumsum() - o.r.where(home, 0), o.r.where(~home, 0).groupby(o.mid).cumsum() - o.r.where(~home, 0)
    o['lead'] = np.where(home, before[0] - before[1], before[1] - before[0])
    o['side'] = (~home).astype(int)                           # 0: the side that batted first is batting
    last = o.groupby('mid').inn.transform('max')
    o['last'] = g.cumcount(ascending=False) == 0              # the innings ends with this over
    o['over_match'] = (o.inn == last) & o['last']
    o['n'] = o.groupby('mid').t.transform('max') + 1          # overs in the match
    o['end'] = np.where(o.winner.fillna('') == '', 1, np.where(o.winner == o['first'], 0, 2))      # 0 first side won, 1 drawn, 2 second side won
    prev = o[o.over == o.groupby(['mid', 'inn']).over.transform('min')].set_index(['mid', 'inn']).bat
    o['follow'] = [i == 2 and prev.get((m, 1)) == b for m, i, b in zip(o.mid, o.inn, o.bat)]
    return o


def matches(o):
    """One row per Test on file, joined to every result before it: Elo as it stood that morning, home side and country."""
    m = o.groupby('mid', sort=False).agg(date=('date', 'first'), first=('first', 'first'), other=('bowl', 'first'), venue=('venue', 'first'), end=('end', 'first'), n=('n', 'first'), winner=('winner', 'first')).reset_index()
    h = results()
    key = {(d, frozenset((a, b))): (c, t) for d, a, b, c, t in zip(h.date, h.t1, h.t2, h.country, h.tie)}
    got = [key.get((d, frozenset((a, b)))) for d, a, b in zip(m.date, m['first'], m.other)]
    m['country'], m['tie'] = [g and g[0] for g in got], [bool(g and g[1]) for g in got]
    return m


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == 'states':
        o = states()
        m = matches(o)
        o.to_parquet(OUT / 'states.parquet')
        m.to_parquet(OUT / 'matches.parquet')
        print(len(o), len(m), m.country.isna().sum(), m.tie.sum(), m.end.value_counts().to_dict(), o.follow.groupby(o.mid).any().sum())
