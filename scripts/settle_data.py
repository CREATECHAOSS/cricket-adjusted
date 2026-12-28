"""One row for every ball a batter has faced, with how long he had been in and what was known before it was bowled.

    python scripts/heavy.py scripts/settle_data.py TEST|ODI|T20 WORK      # WORK/settle_<fmt>.npz and settle_<fmt>_people.json

The last ball of an innings carries the dismissal, run-outs included (`out`). An innings that ends without one is cut off
there. Wides are not balls faced; a man run out without facing is left out. Bowler and ground records count earlier dates only.
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from every_ball import load


def earlier(key, date, hit, exp, k):
    """log of (hits + k) / (expected + k) for `key` over all earlier dates."""
    d = pd.DataFrame(dict(key=key, date=date, hit=hit, exp=exp)).groupby(['key', 'date'], sort=True).sum()
    c = d.groupby(level=0).cumsum() - d
    v = np.log((c.hit + k) / (c.exp + k)).astype('float32')
    return v.reindex(pd.MultiIndex.from_arrays([key, date])).to_numpy()


def main(g, work):
    os.makedirs(work, exist_ok=True)
    d = load(g, 'comp mid date venue inn over ball legal striker_id non_id striker bowler_id runs extras wide kind out winner target_runs overs'.split())
    d['date'] = pd.to_datetime(d.date)
    d['inn'] = d.inn.astype('int8')
    d = d.sort_values(['date', 'comp', 'mid', 'inn', 'over', 'ball'], kind='stable').reset_index(drop=True)
    d['m'] = d.groupby(['comp', 'mid'], sort=False).ngroup().astype('int32')
    d['i'] = d.m * 5 + d.inn
    gone = (d.kind != '') & (d.kind != 'retired out')
    gi = d.groupby('i', sort=False)
    d['down'] = (gone.astype('int16').groupby(d.i).cumsum() - gone).astype('int8')
    tot = (d.runs + d.extras).astype('int32')
    d['score'] = tot.groupby(d.i).cumsum() - tot
    first = d.groupby(['m', 'inn']).score.max()
    # who is out: names inside a match are unique enough, ids come from the ball he faced or watched
    lost = d.loc[gone, ['i', 'out', 'striker', 'striker_id', 'non_id', 'kind']]
    who = np.where(lost.out == lost.striker, lost.striker_id, lost.non_id)
    dead = pd.MultiIndex.from_arrays([lost.i, who]).unique()
    bowled = gone & ~d.kind.isin(['run out', 'obstructing the field', 'timed out', 'retired hurt', 'handled the ball'])
    d = d[~d.wide].copy()
    bowled = bowled[d.index]
    d['key'] = d.groupby(['i', 'striker_id'], sort=False).ngroup().astype('int32')
    c = d.groupby('key', sort=False)
    d['t'] = c.cumcount().astype('int16')
    d['r'] = (c.runs.cumsum() - d.runs).astype('int16')
    last = ~d.duplicated('key', keep='last')
    d['done'] = last & pd.MultiIndex.from_arrays([d.i, d.striker_id]).isin(dead)
    # batting slot: order of first appearance at either end, near enough from wickets down at his first ball
    d['slot'] = d.groupby('key').down.transform('first').astype('int8') + 2
    opened = d.groupby('key').over.transform('first') == 0
    d.loc[(d.slot == 2) & opened, 'slot'] = 1
    phase = (d.over // {'TEST': 10, 'ODI': 5, 'T20': 2}[g]).clip(upper={'TEST': 8, 'ODI': 9, 'T20': 9}[g])
    rate = bowled.groupby([phase, d.slot]).transform('mean').to_numpy()
    d['bowlq'] = earlier(d.bowler_id.to_numpy(), d.date.to_numpy(), bowled.to_numpy(float), rate, {'TEST': 25., 'ODI': 20., 'T20': 20.}[g])
    d['ground'] = earlier(d.venue.fillna('?').to_numpy(), d.date.to_numpy(), bowled.to_numpy(float), rate, 40.)
    # the pitch today: how the innings already finished in this match went, against what was expected; and this innings so far,
    # everyone but him
    y, e = d.done.to_numpy(float), rate * d.done.mean() / bowled.mean()
    z = pd.DataFrame(dict(m=d.m, inn=d.inn, y=y, e=e)).groupby(['m', 'inn']).sum()
    z = z.groupby(level=0).cumsum() - z
    at = pd.MultiIndex.from_arrays([d.m, d.inn])
    d['pitch'] = np.log((z.y + 8) / (z.e + 8)).reindex(at).to_numpy('float32')
    sofar = lambda v, k: pd.Series(v, index=d.index).groupby(k).cumsum().to_numpy() - v
    d['today'] = np.log((sofar(y, d.i) - sofar(y, d.key) + 4) / (sofar(e, d.i) - sofar(e, d.key) + 4)).astype('float32')
    full = {'TEST': 0, 'ODI': 300, 'T20': 120}[g]
    f = first.xs(0, level='inn').reindex(d.m).to_numpy()
    left = np.maximum(full - d.legal, 1)
    need = np.where((d.inn == 1) & (full > 0), (np.nan_to_num(f) + 1 - d.score) * 6 / left, 0)
    people = d.groupby('striker_id').striker.last()
    code = pd.Categorical(d.striker_id, categories=people.index)
    np.savez(f'{work}/settle_{g}.npz', bat=code.codes.astype('int32'), key=d.key.to_numpy(), m=d.m.to_numpy(), inn=d.inn.to_numpy(), year=d.date.dt.year.to_numpy('int16'),
             day=((d.date - pd.Timestamp('2000-01-01')).dt.days).to_numpy('int32'), t=d.t.to_numpy(), r=d.r.to_numpy(), run=d.runs.to_numpy('int8'), out=d.done.to_numpy('int8'),
             over=d.over.to_numpy('int16'), down=d.down.to_numpy(), slot=d.slot.to_numpy(), need=need.astype('float32'), bowlq=d.bowlq.to_numpy('float32'),
             ground=d.ground.to_numpy('float32'), today=d.today.to_numpy('float32'), pitch=d.pitch.to_numpy('float32'), comp=d.comp.astype('category').cat.codes.to_numpy('int8'))
    json.dump(dict(ids=list(people.index), names=list(people), comps=list(d.comp.astype('category').cat.categories)), open(f'{work}/settle_{g}_people.json', 'w'))
    n = d.key.nunique()
    print(g, len(d), 'balls', n, 'innings', round(d.done.sum() / n, 3), 'out; mean balls', round(len(d) / n, 1), 'people', len(people))
    q = d.groupby(pd.cut(d.t, [-1, 0, 2, 5, 9, 19, 29, 49, 99, 199, 999]), observed=True).done.agg(['mean', 'size'])
    print((q['mean'] * 100).round(2).to_dict())


if __name__ == '__main__':
    main(*sys.argv[1:])
