"""Perfect Innings, step 2: how a ball usually ends for this batter and bowler, in this over, with this score on the board.

    python scripts/heavy.py --need 3 scripts/perfect_usual.py T20 WORK 2022     # judged seasons 2022 on, fitted only on earlier ones
    python scripts/heavy.py --need 3 scripts/perfect_usual.py T20 WORK 9999     # every season, for the page: each match from the other half

Writes WORK/<g>_usual_<year>.npy: the chances of dot, 1, 2-3, 4, 6 and a bowler's wicket on every ball that isn't a wide.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier


def table(d, F, g):
    chase = d.inn.to_numpy() == 1
    left = d.left.clip(lower=1).to_numpy()
    X = dict(inn=d.inn, over=d.over, left=left, down=d.down, bf=d.bf, year=d.year, comp=d.comp.cat.codes, sc=d.sc, blen=d.blen,
             need=np.where(chase, d.tgt - d.sc, np.nan), rr=np.where(chase, (d.tgt - d.sc) / left * 6, np.nan), nB=F['nB'], nW=F['nW'],
             depth=F['depth'], ven0=F['ven'][:, 0], ven1=F['ven'][:, 1],
             pit0=np.where(chase, F['pit'][:, 0], np.nan), pit1=np.where(chase, F['pit'][:, 1], np.nan))   # only a chase knows the other innings
    for n in 'BW':
        for c in range(7):
            X[f'{n}{c}'] = F[n][:, c]
    return np.stack([np.asarray(v, 'float32') for v in X.values()], 1)


def usual(d, F, g, judged, seed=1):
    X, y = table(d, F, g), d.k.to_numpy()
    live, new = d.faced.to_numpy() == 1, d.year.to_numpy() >= judged
    fold = np.random.default_rng(seed).integers(0, 2, d.m.max() + 1)[d.m]
    P = np.zeros((len(d), 6), 'float32')
    kw = dict(max_iter=45, learning_rate=.13, min_samples_leaf=800, max_leaf_nodes=24, max_bins=127, early_stopping=False, random_state=0)
    for a in (0, 1):
        fit = HistGradientBoostingClassifier(**kw).fit(X[live & ~new & (fold != a)], y[live & ~new & (fold != a)])
        P[live & ~new & (fold == a)] = fit.predict_proba(X[live & ~new & (fold == a)])
        P[live & new] += fit.predict_proba(X[live & new]) / 2 if (live & new).any() else 0
    return P


if __name__ == '__main__':
    g, work, judged = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3])
    d, F = pd.read_parquet(work / f'{g}.parquet'), dict(np.load(work / f'{g}.npz'))
    P = usual(d, F, g, judged)
    np.save(work / f'{g}_usual_{judged}.npy', P)
    live = d.faced.to_numpy() == 1
    ll = np.log(P[np.arange(len(d)), d.k])
    for name, q in (('fitted seasons', d.year < judged), ('judged seasons', d.year >= judged)):
        q = q.to_numpy() & live
        if q.any():
            flat = np.bincount(d.k[q], minlength=6) / q.sum()
            print(g, name, q.sum(), 'balls; log-lik a ball', ll[q].mean().round(5), 'flat', np.log(flat[d.k[q]]).mean().round(5),
                  'wickets expected/actual', P[q, 5].sum().round(), (d.k[q] == 5).sum(), flush=True)
