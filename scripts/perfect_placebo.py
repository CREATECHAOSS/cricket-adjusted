"""Perfect Innings, step 6, written after both rules had been judged: was the push really luck?

    python scripts/perfect_placebo.py WORK 2022

The push is what the first side made in its last overs beyond what its score before them says. If that is luck, it can't know how good
the chasing side is in its OTHER matches that season and the season before. This says how many runs weaker the chasers are elsewhere
(runs an innings against their opponents, home league average 0) for every 10 runs of push. It changes no verdict.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from perfect_test import luck_of

if __name__ == '__main__':
    work, judged = Path(sys.argv[1]), int(sys.argv[2])
    for name, src, keep in (('T20 before the judged seasons', 'T20', lambda y: y < judged), ('T20 judged seasons', 'T20', lambda y: y >= judged),
                            ('T20 with an associate side', 'T20A', lambda y: y > 0)):
        d = pd.read_parquet(work / f'{src}.parquet', columns='m i inn over runs fell first final year comp bat bowl faced sc tgt blen legal left'.split())
        d = d[keep(d.year)]
        luck = luck_of(d[d.faced == 1], 'T20').luck
        t = d.groupby('i').agg(m=('m', 'first'), inn=('inn', 'first'), bat=('bat', 'first'), bowl=('bowl', 'first'), comp=('comp', 'first'), year=('year', 'first'),
                               runs=('final', 'first'), balls=('legal', 'max'))
        t['net'] = 120 * t.runs / (t.balls + 1).clip(lower=30)               # innings as a rate, so that a won chase isn't a low score
        a = t.pivot(index='m', columns='inn', values='net').dropna()
        info = t[t.inn == 0].set_index('m').loc[a.index]
        gap = (a[1] - a[0]).clip(-80, 80)                                    # the chasing side's margin
        side = pd.concat([pd.DataFrame({'m': a.index, 'team': info.comp.astype(str) + info.bowl.astype(str), 'y': info.year, 'g': gap}),
                          pd.DataFrame({'m': a.index, 'team': info.comp.astype(str) + info.bat.astype(str), 'y': info.year, 'g': -gap})])
        look = {k: v for k, v in side.groupby('team')}
        rows = []
        for m, r in info.iterrows():
            e = []
            for team in (str(r.comp) + str(r.bowl), str(r.comp) + str(r.bat)):
                s = look[team]
                q = s.g[(s.m != m) & s.y.isin((r.year, r.year - 1))]
                e.append(q.sum() / (len(q) + 2) if len(q) else np.nan)
            rows.append(e)
        e = pd.DataFrame(rows, index=info.index, columns=['chasers', 'setters']).join(luck).dropna()
        for who in ('chasers', 'setters'):
            x, y = e.luck - e.luck.mean(), e[who] - e[who].mean()
            b = (x * y).sum() / (x**2).sum()
            se = ((x**2 * (y - b * x)**2).sum())**.5 / (x**2).sum()
            print(f'{name}: {len(e)} matches; {who} are {b:+.2f} ± {se:.2f} runs better elsewhere for every 10 runs of push (spread between sides {e[who].std():.0f})')
