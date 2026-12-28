"""The Arms Race: T20 season by season, from every ball on file (raw/every_ball, or the folder in ARMS_BALLS).

    from arms_data import balls, seasons
    d = balls()          # the first two innings of every T20 between full members and in the 11 leagues, with a few extra columns
    s = seasons(d)       # one row a competition, season and measure: value, its error from the luck of the matches, matches

A season is the year it ends in: the Big Bash of 2025-26 is 2026. Internationals go by calendar year.
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd

from every_ball import GROUPS, root

COMPS = GROUPS['T20']
NAMES = dict(T20I='Internationals', IPL='IPL', BBL='Big Bash', PSL='PSL', CPL='CPL', NTB='T20 Blast', SMA='Syed Mushtaq Ali', SAT='SA20', ILT='ILT20',
             MLC='Major League Cricket', BPL='BPL', LPL='Lanka Premier League')
WINTER = {'BBL', 'SMA', 'SAT', 'ILT', 'BPL'}                                          # leagues whose seasons run over New Year
USE = ['comp', 'mid', 'date', 'venue', 'inn', 'bat', 'bowl', 'over', 'ball', 'striker_id', 'bowler_id', 'runs', 'extras', 'byes', 'wide', 'nb', 'kind', 'out',
       'toss_won', 'target_overs', 'overs']
PHASES = {'pp': (0, 6), 'mid': (6, 15), 'death': (15, 20)}
# name: (what is counted, what it is counted over, times)
RATES = {'rr': ('t', 'legal', 6), 'six': ('six', 'legal', 120), 'wk': ('w', 'legal', 120)}
MEASURES = [f'{r}{p}' for r in RATES for p in ('', '_pp', '_mid', '_death')] + ['par']


def balls(last=None, comps=COMPS, columns=USE):
    """last: leave out every season after this one."""
    folder, out = Path(os.environ.get('ARMS_BALLS') or root() / 'every_ball'), []
    for c in comps:
        d = pd.read_parquet(folder / f'{c}.parquet', columns=columns)
        y, m = d.date.str[:4].astype('int16'), d.date.str[5:7].astype('int8')
        d['season'] = (y + (m >= 7) if c in WINTER else y).astype('int16')
        d = d[(d.inn < 2) & (d.overs.fillna(20) == 20)]
        if last:
            d = d[d.season <= last]
        d['mid'] = c + d.mid
        d['legal'], d['w'], d['six'] = ~(d.wide | d.nb), d.kind != '', d.runs == 6
        d['t'] = (d.runs + d.extras).astype('int16')
        out.append(d)
    return pd.concat(out, ignore_index=True)


def ratio(top, low, times):
    """A rate over a season's matches, and its error: how much it would move with another draw of matches like these."""
    r = top.sum() / low.sum()
    n = len(top)
    return times * r, times * np.sqrt(((top - r * low) ** 2).sum() * n / max(n - 1, 1)) / low.sum(), n


def firsts(d):
    """Totals of first innings that had all their 20 overs to bat."""
    f = d[d.inn == 0].groupby(['comp', 'season', 'mid'], observed=True).agg(t=('t', 'sum'), b=('legal', 'sum'), w=('w', 'sum'), over=('over', 'max')).reset_index()
    return f[(f.b >= 118) | (f.w >= 10)]


def seasons(d, least=10):
    g = {'': d}
    g.update({f'_{p}': d[(d.over >= a) & (d.over < b)] for p, (a, b) in PHASES.items()})
    out = []
    for p, x in g.items():
        m = x.groupby(['comp', 'season', 'mid'], observed=True)[['t', 'legal', 'six', 'w']].sum().astype(float)
        for (c, y), k in m.groupby(level=[0, 1], observed=True):
            if len(k) >= least:
                for r, (top, low, times) in RATES.items():
                    out.append((c, y, r + p, *ratio(k[top].to_numpy(), k[low].to_numpy(), times)))
    for (c, y), k in firsts(d).groupby(['comp', 'season'], observed=True):
        if len(k) >= least:
            out.append((c, y, 'par', k.t.mean(), k.t.std() / len(k) ** .5, len(k)))
    return pd.DataFrame(out, columns=['comp', 'season', 'measure', 'value', 'se', 'n'])
