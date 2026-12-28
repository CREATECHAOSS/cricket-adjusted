"""The Gloves: who kept wicket? No scorecard on file says, so it is worked out, and checked where a stumping gives it away.

    python scripts/heavy.py scripts/gloves_who.py         # writes .refresh/gloves/kept.parquet and data/gloves/who.json

A match's own catches and stumpings are never used to say who kept in it: a man credited with an innings because he took a catch in it would look
better than he is. Only his other matches are used: how often he stumped and caught in those near in time, for this side and for any, against the
other men on the sheet. How to weigh those is learnt from matches in even-numbered years with a stumping (the stumper kept), and checked on odd ones.
A match counts only if the answer is at least SURE. One whose own stumping says otherwise is dropped, not corrected.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
WORK, DEST = HERE.parent / '.refresh' / 'gloves', HERE.parent / 'data' / 'gloves'
SURE = .8
NEAR = (45, 400)                                                                       # days: this series, and this year or two


def sheets():
    """Every man on every team sheet, with his catches and stumpings in the match."""
    X = pd.concat([pd.read_parquet(WORK / f'{f}_xi.parquet').assign(fmt=f) for f in ('TEST', 'ODI', 'T20')], ignore_index=True).drop_duplicates(['mk', 'side', 'pid'])
    O = pd.concat([pd.read_parquet(WORK / f'{f}_out.parquet', columns=['mk', 'side', 'kind', 'by', 'sub']) for f in ('TEST', 'ODI', 'T20')], ignore_index=True)
    O = O[~O['sub']]
    n = O.groupby(['mk', 'side', 'by', 'kind']).size().unstack(fill_value=0).rename(columns=dict(caught='ct', stumped='st')).reset_index().rename(columns=dict(by='pid'))
    X = X.merge(n, on=['mk', 'side', 'pid'], how='left').fillna(dict(ct=0, st=0))
    X['day'] = pd.to_datetime(X.date).to_numpy().astype('datetime64[D]').astype(int)
    X['team'] = X.comp + '|' + X.side
    return X.sort_values(['day', 'mk'], kind='stable').reset_index(drop=True)


def features(X):
    """For each man on each sheet: stumpings and catches a match in his other matches, near ones counting most, for this side and for any."""
    out = np.zeros((len(X), 9))
    day, ct, st, team, mk = (X[c].to_numpy() for c in ('day', 'ct', 'st', 'team', 'mk'))
    for ix in X.groupby('pid', sort=False).indices.values():
        d, c, s = day[ix], ct[ix], st[ix]
        for lo in range(0, len(ix), 400):
            a = ix[lo:lo + 400]
            gap = np.abs(day[a][:, None] - d[None])
            other, same = mk[a][:, None] != mk[ix][None], team[a][:, None] == team[ix][None]
            for j, (h, only) in enumerate(((NEAR[0], True), (NEAR[1], True), (NEAR[1], False), (4000, False))):
                w = np.exp(-gap / h) * other * (same if only else 1)
                m = w.sum(1)
                out[a, 2 * j], out[a, 2 * j + 1] = np.log((w @ s + .02) / (m + 1)), np.log((w @ c + .4) / (m + 1))
            out[a, 8] = np.log1p(m)
    return out


def fit(F, sheet, y, ridge=1.):
    """Which man of the eleven: a choice between those on the sheet."""
    start = np.flatnonzero(np.r_[True, sheet[1:] != sheet[:-1]])
    size = np.diff(np.r_[start, len(sheet)])

    def loss(b):
        u = F @ b
        top = np.maximum.reduceat(u, start)
        e = np.exp(u - np.repeat(top, size))
        p = e / np.repeat(np.add.reduceat(e, start), size)
        return -np.log(np.maximum(p[y], 1e-12)).sum() + ridge * b @ b / 2, F.T @ (p - y) + ridge * b
    return minimize(loss, np.zeros(F.shape[1]), jac=True, method='L-BFGS-B').x


def chances(F, sheet, b):
    u = pd.Series(F @ b)
    e = np.exp(u - u.groupby(sheet).transform('max'))
    return (e / e.groupby(sheet).transform('sum')).to_numpy()


def main():
    X = sheets()
    X['sheet'] = pd.factorize(X.mk + '|' + X.side)[0]
    X = X.sort_values('sheet', kind='stable').reset_index(drop=True)
    F = features(X)
    mean, sd = F.mean(0), F.std(0)
    F = (F - mean) / sd
    stumpers = X.st.gt(0).groupby(X.sheet).transform('sum').to_numpy()
    known, y, year = stumpers == 1, X.st.gt(0).to_numpy(), X.date.str[:4].astype(int).to_numpy()
    even = known & (year % 2 == 0)
    b = fit(F[even], X.sheet.to_numpy()[even], y[even])
    X['p'] = chances(F, X.sheet.to_numpy(), b)
    top = X.loc[X.groupby('sheet').p.idxmax()].set_index('sheet')
    top['truth'] = pd.Series(X.pid[known & y].to_numpy(), X.sheet[known & y])
    top['two'] = X.st.gt(0).groupby(X.sheet).sum() > 1
    out = {}
    for f in ('TEST', 'ODI', 'T20'):
        t = top[(top.fmt == f) & top.full]
        k = t[t.truth.notna() & (t.date.str[:4].astype(int) % 2 == 1)]
        sure = k[k.p >= SURE]
        out[f] = dict(sheets=len(t), sure=int((t.p >= SURE).sum()), known=len(k), right=round(float((k.pid == k.truth).mean()), 4),
                      sure_known=len(sure), sure_right=round(float((sure.pid == sure.truth).mean()), 4))
        print(f, out[f])
    wrong = top[(top.p >= SURE) & top.full & top.truth.notna() & (top.pid != top.truth)]
    print('sure and wrong', len(wrong))
    print(wrong[['mk', 'comp', 'date', 'side', 'pid', 'truth', 'p']].sample(min(12, len(wrong)), random_state=1).to_string())
    print('unsure', top[(top.p < SURE) & top.full].groupby('fmt').size().to_dict())
    keep = top[top.full & (top.p >= SURE) & ~top.two & (top.truth.isna() | (top.truth == top.pid))]
    keep[['mk', 'fmt', 'comp', 'side', 'pid', 'p', 'date']].reset_index(drop=True).to_parquet(WORK / 'kept.parquet')
    DEST.mkdir(exist_ok=True)
    (DEST / 'who.json').write_text(json.dumps(dict(sure=SURE, formats=out, dropped=int(((top.p >= SURE) & top.full).sum() - len(keep))), indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
