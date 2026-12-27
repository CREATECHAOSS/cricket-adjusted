"""Player tables for One Cricket, one per cut-off, each made only from matches before it.

    python scripts/heavy.py scripts/one_cricket_tables.py 2010 2012 2014    # raw/one_cricket/upto_2010.npz ... (1 January cut-offs)
    python scripts/heavy.py scripts/one_cricket_tables.py all               # raw/one_cricket/upto_all.npz and innings.npz, what really happened

A row is a player in one competition group, season, kind of opponent (batters: pace, spin; bowlers: none) and phase, with the counts of
MET that happened (o) and that par expected (e).
"""
import csv
import sys
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from every_ball import root
from one_cricket import balls, outcomes, par, phase


def day(year):
    return (date(year, 1, 1) - date(2000, 1, 1)).days


def styles(ids):
    s = {r['cricsheet_id']: r['style'] for r in csv.DictReader(open(Path(__file__).parent.parent / 'data' / 'bowler_styles.csv', encoding='utf8'))}
    return np.array([{'Pace': 0, 'Spin': 1}.get(s.get(i), 2) for i in ids], dtype='int8')


def grouped(key_cols, sums):
    key = np.zeros(len(key_cols[0]), 'int64')
    size = [int(c.max()) + 1 for c in key_cols]
    for c, s in zip(key_cols, size):
        key = key * s + c
    u, inv = np.unique(key, return_inverse=True)
    out, rest = [], u.copy()
    for s in reversed(size):
        out.append(rest % s)
        rest = rest // s
    return np.stack(out[::-1], 1).astype('int32'), np.stack([np.bincount(inv, s, len(u)) for s in sums], 1).astype('float32')


def tables(name, d):
    live = ~d['wide']
    style, ph = styles(d['ids']), phase(d)
    bat, bowl = par(d)
    y = [np.where(live, o, 0) for o in outcomes(d)]
    season = (d['day'] // 365).astype('int32')
    first = np.zeros(len(live), bool)                       # each batter's first ball of an innings, to know when he comes in
    key = d['match'].astype('int64') * 4 + d['inn']
    key = key * len(d['ids']) + d['bat']
    first[np.unique(key, return_index=True)[1]] = True
    spell = np.zeros(len(live), bool)
    key = (d['match'].astype('int64') * 4 + d['inn']) * len(d['ids']) + d['bowl']
    spell[np.unique(key, return_index=True)[1]] = True
    kb, vb = grouped([d['bat'], d['task'], season, style[d['bowl']], ph], [*y, *bat, live, first, first * d['down']])
    kw, vw = grouped([d['bowl'], d['task'], season, ph], [*y, *bowl, live, spell, d['extra'] * 1.])
    out = root() / 'one_cricket'
    np.savez(out / f'upto_{name}.npz', kb=kb, vb=vb, kw=kw, vw=vw)
    if name == 'all':                                       # innings by innings, for scoring what came after a cut-off
        r = {}
        for who, p in (('bat', bat), ('bowl', bowl)):
            split = style[d['bowl']] if who == 'bat' else ph * 0
            k, v = grouped([d[who], d['task'], d['day'], d['match'], d['inn'], split, ph], [*y, *p, live, d['runs'] * 1.])
            r[f'k_{who}'], r[f'v_{who}'] = k, v
        np.savez(out / 'innings.npz', **r)
    print(name, len(live), 'balls', len(kb), len(kw), 'rows', flush=True)


if __name__ == '__main__':
    for a in sys.argv[1:]:
        tables(a, balls(None if a == 'all' else day(int(a))))
