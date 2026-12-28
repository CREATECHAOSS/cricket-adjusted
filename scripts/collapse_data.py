"""The Collapse, the tables: how long ago each earlier wicket of the innings fell, at every ball faced.

    python scripts/heavy.py --need 2 scripts/settle_data.py TEST .refresh/collapse       # Getting In's table of balls first; also ODI and T20
    python scripts/heavy.py --need 2 scripts/collapse_data.py TEST                       # writes .refresh/collapse/fell_TEST.npz, row for row beside it

A new man comes in because a wicket fell, so the wicket that brought the striker in can't be told apart from his being new. It is left out of every
count here, and Getting In's settling curve carries it. What is counted is every OTHER wicket: for a set man, his partners' since he came in; for a new
man, the ones before his own.
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from every_ball import BOWLERS, load  # noqa: E402

WORK = Path(__file__).resolve().parent.parent / '.refresh' / 'collapse'
FADES = {'TEST': (12, 36, 120), 'ODI': (6, 18, 60), 'T20': (3, 9, 30)}         # balls over which an aftershock dies away: a couple of overs, a spell, longer
STEPS = {'TEST': (12, 30, 60, 120), 'ODI': (6, 18, 36, 60), 'T20': (3, 6, 12, 24)}


def main(g):
    d = load(g, 'comp mid date inn bat over ball striker_id non_id bowler_id wide kind'.split())
    d['date'] = pd.to_datetime(d.date)
    d['inn'] = d.inn.astype('int8')
    d = d.sort_values(['date', 'comp', 'mid', 'inn', 'over', 'ball'], kind='stable').reset_index(drop=True)
    i = d.groupby(['comp', 'mid', 'inn'], sort=False).ngroup().to_numpy()
    live = (~d.wide).to_numpy()
    c = live.cumsum()
    pos = c - pd.Series(c - live).groupby(i).transform('first').to_numpy()                      # balls of the innings so far, this one counted
    gone = ((d.kind != '') & ~d.kind.str.startswith('retired')).to_numpy()
    nth = pd.Series(gone).groupby(i).cumsum().to_numpy()
    n, bowler = i.max() + 1, pd.factorize(d.bowler_id)[0]
    P, RUN, BY = np.full((n, 11), np.inf, 'float32'), np.zeros((n, 11), bool), np.full((n, 11), -1)
    w = gone & (nth <= 10)
    P[i[w], nth[w]], BY[i[w], nth[w]] = pos[w], bowler[w]
    RUN[i[w], nth[w]] = (d.kind[w] == 'run out').to_numpy()
    before = nth - gone
    # which wicket brought the striker in: the number down when he is first seen at either end (openers 0)
    both = pd.DataFrame(dict(i=np.r_[i, i], p=np.r_[d.striker_id, d.non_id], b=np.r_[before, before], at=np.r_[np.arange(len(d)), np.arange(len(d))]))
    came = both.sort_values('at', kind='stable').drop_duplicates(['i', 'p']).set_index(['i', 'p']).b
    del both
    mine = came.reindex(pd.MultiIndex.from_arrays([i, d.striker_id])).to_numpy()
    k = live
    i, pos, before, mine, bowler, year = i[k], pos[k].astype('float32'), before[k], mine[k], bowler[k], d.date.dt.year.to_numpy()[k]
    out = {f'{a}{f}': np.zeros(len(i), 'float32') for a in ('same', 'other', 'run') for f in FADES[g]}
    last = np.full(len(i), np.inf, 'float32')
    top = np.zeros(len(i), 'float32')
    for j in range(1, 11):
        ago = pos - P[i, j]
        ok = (before >= j) & (ago >= 0)
        same, run = BY[i, j] == bowler, RUN[i, j]
        top += ok & same & ~run
        ok &= mine != j
        last = np.where(ok, np.minimum(last, ago), last)
        for f in FADES[g]:
            e = np.where(ok, np.exp(-np.maximum(ago - 1, 0) / f), 0).astype('float32')
            out[f'run{f}'] += e * run
            out[f'same{f}'] += e * (same & ~run)
            out[f'other{f}'] += e * (~same & ~run)
    sides = sorted(d.bat.unique())
    his = pd.DataFrame(dict(i=i, b=bowler)).groupby(['i', 'b']).cumcount().to_numpy('int16')
    np.savez(WORK / f'fell_{g}.npz', i=i.astype('int32'), pos=pos, before=before.astype('int8'), mine=mine.astype('int8'), last=last, top=top, his=his, bowler=bowler.astype('int32'),
             side=d.bat.map({s: n for n, s in enumerate(sides)}).to_numpy('int16')[k], **out)
    (WORK / f'sides_{g}.txt').write_text('\n'.join(sides), encoding='utf-8')
    d.loc[~d.duplicated(['comp', 'mid', 'inn']), ['comp', 'mid', 'date', 'inn', 'bat']].reset_index(drop=True).to_parquet(WORK / f'innings_{g}.parquet')
    s = np.load(WORK / f'settle_{g}.npz')
    assert len(s['t']) == len(i) and (s['year'] == year).all(), 'the two tables do not match'
    print(g, len(i), 'balls', n, 'innings; wickets down agree', (s['down'] == before).mean().round(4), '; a wicket other than his own in the last', STEPS[g][0], 'balls:', (last <= STEPS[g][0]).mean().round(3))


if __name__ == '__main__':
    for g in sys.argv[1:]:
        main(g)
