"""The forecasting frame shared by every measure in scripts/deserved.py: running ratings that see only earlier matches, and a plain win forecast."""
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize



OUT = Path(__file__).resolve().parent.parent / '.refresh' / 'deserved'


def matches(name):
    """The decided matches of a format, in order, with who won (1 for a) and whose ground it was (1 a's, -1 b's): a ground belongs to a side
    that plays in at least half of all matches there. Only the fixture list says so, never a result."""
    m = pd.read_parquet(OUT / f'{name}.parquet').sort_values(['date', 'mid']).reset_index(drop=True)
    at = Counter()
    for v, a, b in m[['venue', 'a', 'b']].itertuples(index=False):
        at[v, a] += 1
        at[v, b] += 1
        at[v] += 1
    own = [[at[v, t] / at[v] >= .5 and at[v] >= 5 for t in (a, b)] for v, a, b in m[['venue', 'a', 'b']].itertuples(index=False)]
    m['home'] = [float(x) - float(y) for x, y in own]
    m['won'] = np.where(m.winner == m.a, 1., np.where(m.winner == m.b, 0., .5))
    y, mo = m.date.str[:4].astype(int), m.date.str[5:7].astype(int)
    m['year'] = y
    m['season'] = np.where(m.comp.isin(['BBL', 'BPL', 'SAT', 'ILT']), y - (mo <= 6), y)              # summers that cross New Year
    return m


def ratings(a, b, X, season, K, carry, X0=None):
    """Before each match, a's rating less b's, a column for each column of X (a's gain over b that day). Every rating moves by K times what surprised it,
    so an easy opponent counts for less. Between seasons ratings shrink to `carry` of themselves."""
    X = np.asarray(X, float).reshape(len(a), -1)
    r, last, out = defaultdict(lambda: np.zeros(X.shape[1])), {}, np.zeros_like(X)
    for i in range(len(a)):
        for t in (a[i], b[i]):
            if t in last and last[t] != season[i]:
                r[t] = r[t] * carry ** min(int(season[i]) - int(last[t]), 3)
            last[t] = season[i]
        out[i] = r[a[i]] - r[b[i]]
        step = K * (X[i] - out[i]) / 2
        r[a[i]], r[b[i]] = r[a[i]] + step, r[b[i]] - step
    return out


def record(a, b, won, season, K, carry):
    """The bare record: wins less defeats so far, lately counting for more, with no eye to the opponents."""
    r, last, out = defaultdict(float), {}, np.zeros((len(a), 1))
    for i in range(len(a)):
        for t in (a[i], b[i]):
            if t in last and last[t] != season[i]:
                r[t] *= carry ** min(int(season[i]) - int(last[t]), 3)
            last[t] = season[i]
        out[i] = r[a[i]] - r[b[i]]
        for t, s in ((a[i], won[i]), (b[i], -won[i])):
            r[t] += K * (s - r[t])
    return out


def logistic(Z, y, prior=None, ridge=0., w=None):
    """No intercept: the first to bat is not told apart. prior: the weights ridge pulls to."""
    prior = np.zeros(Z.shape[1]) if prior is None else prior
    w = np.ones(len(Z)) if w is None else w
    f = lambda p: ((w * np.logaddexp(0, -(2 * y - 1) * (Z @ p))).sum() + ridge * ((p - prior) ** 2).sum(), -Z.T @ (w * (y - 1 / (1 + np.exp(-Z @ p)))) + 2 * ridge * (p - prior))
    return minimize(f, prior, jac=True, method='L-BFGS-B').x


def loss(p, y):
    p = np.clip(p, .001, .999)
    return -np.log(np.where(y > 0, p, 1 - p))


def boot(x, n=4000, q=(2.5, 97.5), seed=1):
    g = np.random.default_rng(seed)
    m = np.concatenate([x[g.integers(0, len(x), (n // 8, len(x)))].mean(1) for _ in range(8)])
    return [float(x.mean()), *map(float, np.percentile(m, q))]
