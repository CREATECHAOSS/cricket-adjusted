"""Perfect Innings, step 1: every ball of a full-length T20 or ODI with what was known before it was bowled.

    python scripts/heavy.py scripts/perfect_data.py T20 WORK      # WORK/T20.parquet + WORK/T20.npz, about half a minute
    python scripts/heavy.py scripts/perfect_data.py ODI WORK
    python scripts/heavy.py scripts/perfect_data.py T20A WORK     # T20 internationals with an associate side, for the second rule

Unlike every_ball.expected(), nothing here looks ahead: a batter's or bowler's record is made only of earlier matches, and is
measured against the three seasons before the match. So the output can be used to test a forecast.
"""
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from every_ball import BOWLERS, COLS, FILES, GROUPS, load, root

FULL = {'T20': 20, 'ODI': 50}
ENDS = ['dot', 'one', 'two', 'four', 'six', 'wicket']          # two = 2 or 3; four = 4 or 5
WORTH = {'T20': 7., 'ODI': 18.}                                # runs a wicket costs, only for ranking who is still to bat


def elevens(g, comps=None):
    rows = []
    for c in comps or GROUPS[g]:
        with zipfile.ZipFile(root() / FILES.get(c, f'leagues/{c.lower()}_male_json.zip')) as z:
            for n in z.namelist():
                if n.endswith('.json'):
                    i = json.loads(z.read(n))['info']
                    who = i.get('registry', {}).get('people', {})
                    rows += [(c, n[:-5], t, who.get(p, p), p) for t, ps in i.get('players', {}).items() for p in ps]
    return pd.DataFrame(rows, columns='comp mid team pid name'.split())


def fresh():
    """Men's T20 internationals with at least one side that is not a full member: in no other file of this project."""
    import every_ball
    with zipfile.ZipFile(root() / FILES['T20I']) as z:
        names = [n for n in z.namelist() if n.endswith('.json')]
        teams = {t for n in names for t in json.loads(z.read(n))['info']['teams']}
    known, write, got = every_ball.FULL_MEMBERS, pd.DataFrame.to_parquet, []
    every_ball.FULL_MEMBERS = teams                                   # let everybody in, catch the table instead of writing it
    pd.DataFrame.to_parquet = lambda d, *_, **__: got.append(d)
    try:
        every_ball.build('T20I')
    finally:
        every_ball.FULL_MEMBERS, pd.DataFrame.to_parquet = known, write
    d = got[0]
    return d[~(d.bat.isin(known) & d.bowl.isin(known))].assign(comp='T20A')


def balls(g, extra=None):
    keep = [c for c in COLS if c not in ('non', 'bowler', 'toss_won', 'ball', 'nb')]
    d = load(g, keep)
    if extra is not None:
        d = pd.concat([d, extra[keep]], ignore_index=True)
    d = d[(d.overs == FULL[g]) & (d.inn < 2)].sort_values(['date', 'comp', 'mid', 'inn'], kind='stable').reset_index(drop=True)
    d['m'] = pd.factorize(d.comp + d.mid.astype(str))[0]
    d['i'] = d.m * 2 + d.inn
    d['wkt'], d['fell'], d['faced'] = d.kind.isin(BOWLERS), d.kind != '', ~d.wide
    for c in ('wkt', 'fell', 'faced'):
        d[c] = d[c].astype('int8')
    d['tot'] = d.runs + d.extras
    gi = d.groupby('i', sort=False)
    d['down'], d['sc'] = gi.fell.cumsum() - d.fell, gi.tot.cumsum() - d.tot
    d['bf'] = d.groupby(['i', 'striker_id'], sort=False).faced.cumsum() - d.faced
    final = gi.tot.sum()
    d['final'] = d.i.map(final)
    d['first'] = d.m.map(final[final.index % 2 == 0].rename(lambda x: x // 2))
    d['tgt'] = np.where(d.inn == 1, d.target_runs.fillna(d['first'] + 1), 0)
    d['blen'] = np.where(d.inn == 1, (d.target_overs.fillna(FULL[g]) * 6).round(), FULL[g] * 6)
    d['left'] = d.blen - d.legal
    d['year'] = d.date.str[:4].astype(int)
    d['k'] = np.select([d.wkt == 1, d.runs == 0, d.runs == 1, d.runs < 4, d.runs < 6], [5, 0, 1, 2, 3], 4)
    return d.drop(columns=['target_runs', 'target_overs', 'overs'])


def before(key, m, x):
    """Running total of x for each key over earlier matches only. Rows are in match order."""
    t = pd.DataFrame({'k': key, 'm': m, 'x': x}).groupby(['k', 'm']).x.sum()
    prev = t.groupby(level=0).cumsum() - t
    return prev.reindex(pd.MultiIndex.from_arrays([key, m])).to_numpy()


def features(d, g):
    f, m, i = d.faced.to_numpy() == 1, d.m.to_numpy(), d.i.to_numpy()
    y, k, r = d.year.to_numpy(), d.k.to_numpy(), np.where(d.faced == 1, d.runs, 0).astype(float)
    Y = np.stack([(k == c) & f for c in range(6)] + [r], 1).astype(float)
    cell = ((d.over * 7 + d.down.clip(0, 6)) * 2 + d.inn).to_numpy()
    R = np.zeros_like(Y)                                              # result minus the usual one there in the last three seasons
    first = np.unique(y)[2]
    for yr in np.unique(y):
        use, now = f & ((y >= yr - 3) & (y < yr) if yr > first else y <= first), y == yr
        n = np.bincount(cell[use], minlength=cell.max() + 1) + 200.
        o, no = d.over.to_numpy(), np.bincount(d.over.to_numpy()[use], minlength=FULL[g])
        for c in range(7):
            base = np.bincount(o[use], Y[use, c], FULL[g]) / np.maximum(no, 1)
            R[now, c] = (Y[now, c] - ((np.bincount(cell[use], Y[use, c], cell.max() + 1) + 200 * base[np.arange(cell.max() + 1) // 14]) / n)[cell[now]]) * f[now]
    ids = pd.Index(pd.unique(pd.concat([d.striker_id, d.non_id, d.bowler_id])))
    s, b = ids.get_indexer(d.striker_id), ids.get_indexer(d.bowler_id)
    out = {}
    for name, key in (('B', s), ('W', b)):
        n = before(key, m, f * 1.)
        out[name] = np.stack([before(key, m, R[:, c]) / (n + 200) for c in range(7)], 1).astype('float32')
        out['n' + name] = n.astype('float32')
    left = R[:, 6:] - f[:, None] * (out['B'][:, 6:] + out['W'][:, 6:]), R[:, 5:6] - f[:, None] * (out['B'][:, 5:6] + out['W'][:, 5:6])
    left = np.concatenate(left, 1)
    v = d.venue.astype('category').cat.codes.to_numpy()
    nv = before(v, m, f * 1.)
    out['ven'] = np.stack([before(v, m, left[:, c]) / (nv + 600) for c in (0, 1)], 1).astype('float32')
    n = np.bincount(i, f, i.max() + 2)
    out['pit'] = np.stack([(np.bincount(i, left[:, c], i.max() + 2) / (n + 30))[i ^ 1] for c in (0, 1)], 1).astype('float32')   # the other innings
    # who is still to bat: the mean past record of the men of the eleven not seen yet
    low, prior = -.25 if g == 'T20' else -.2, 120.
    val = pd.DataFrame({'p': s, 'm': m, 'v': R[:, 6] - WORTH[g] * R[:, 5], 'n': f * 1.}).groupby(['p', 'm'])[['v', 'n']].sum()
    run = val.groupby(level=0).cumsum().reset_index().sort_values('m')
    x = elevens(g)
    if (d.comp == 'T20A').any():
        x = pd.concat([x, x[x.comp == 'T20I'].assign(comp='T20A')])
    mm = d.groupby(['comp', 'mid']).m.first()
    x['m'] = mm.reindex(pd.MultiIndex.from_frame(x[['comp', 'mid']])).to_numpy()
    x = x.dropna(subset='m').astype({'m': int})
    x['p'] = ids.get_indexer(x.pid)
    bat = d.groupby('i').bat.first()
    x['i'] = np.where(x.m.mul(2).map(bat) == x.team, x.m * 2, np.where(x.m.mul(2).add(1).map(bat) == x.team, x.m * 2 + 1, -1))
    x = x[x.i >= 0].sort_values('m')
    x = pd.merge_asof(x, run, on='m', by='p', allow_exact_matches=False)
    x['val'] = (x.v.fillna(0) + low * prior) / (x.n.fillna(0) + prior)
    t = np.arange(len(d))
    o = ids.get_indexer(d.non_id)
    seen = pd.concat([pd.DataFrame({'i': i, 'p': q, 't': t}) for q in (s, o)]).groupby(['i', 'p'], as_index=False).t.min()
    seen = seen.merge(x[['i', 'p', 'val']], on=['i', 'p'], how='left').fillna({'val': low})
    start = np.r_[0, np.flatnonzero(np.diff(i)) + 1]
    part = np.repeat(np.arange(len(start)), np.diff(np.r_[start, len(d)]))
    def upto(w):
        c = np.cumsum(np.bincount(seen.t, w, len(d)))
        return c - np.r_[0, c[start[1:] - 1]][part]
    N = i.max() + 1
    total, men = np.bincount(x.i, x.val, N)[i], np.bincount(x.i, minlength=N)[i]
    rest = men - upto(np.ones(len(seen)))
    out['depth'] = np.where((men == 11) & (rest > 0), (total - upto(seen.val)) / np.maximum(rest, 1), np.nan).astype('float32')
    out['s'], out['o'], out['b'] = s.astype('int32'), o.astype('int32'), b.astype('int32')
    names = x.drop_duplicates('p', keep='last').set_index('p').name
    return out, pd.DataFrame({'id': ids, 'name': [names.get(j, ids[j]) for j in range(len(ids))]})


if __name__ == '__main__':
    name, work = sys.argv[1], Path(sys.argv[2])                       # T20, ODI, or T20A: the matches with an associate side
    g = name[:3]
    work.mkdir(parents=True, exist_ok=True)
    d = balls(g, fresh() if name == 'T20A' else None)
    out, ids = features(d, g)
    if name == 'T20A':
        q = (d.comp == 'T20A').to_numpy()
        d, out = d[q].reset_index(drop=True), {k: v[q] for k, v in out.items()}
        d['m'] = pd.factorize(d.m)[0]
        d['i'] = d.m * 2 + d.inn
    g = name
    np.savez(work / f'{g}.npz', **out)
    ids.to_csv(work / f'{g}_ids.csv', index=False)
    small = {c: 'int16' for c in 'over legal runs extras byes down sc bf final first tgt blen left year k tot'.split()}
    d = d.drop(columns=['striker_id', 'non_id', 'bowler_id', 'striker', 'wide', 'out']).astype(small)
    d.astype({c: 'category' for c in ('comp', 'mid', 'date', 'venue', 'bat', 'bowl', 'kind', 'winner')}).to_parquet(work / f'{g}.parquet')
    print(g, d.m.nunique(), 'matches', len(d), 'balls; depth missing', np.isnan(out['depth']).mean().round(3))
