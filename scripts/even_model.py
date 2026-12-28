"""How far apart are the sides of a league, and how much of a T20 match is left to chance?

Every side of every season has a strength of its own, drawn afresh from a bell curve whose width is the league's. Width 0: every match is a coin
toss. A match's margin (scripts/wins.py, half of it if you like the result, half how clear it was) is the difference in strength, the home edge and
chance. The width is found from how much sides of one season differ beyond what chance gives, so luck in the table is not taken for strength.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / '.refresh' / 'even'
K = np.linspace(0, 1.6, 321)                 # width of the strengths, as a share of one match's chance
sig = lambda x: 1 / (1 + np.exp(-x))


def load():
    d = pd.read_parquet(WORK / 'matches.parquet')
    ipl = d.comp == 'IPL'
    d.loc[ipl, 'year'] = d.date[ipl].str[:4].astype(int)
    d['y'] = .72 * 9 * np.tanh(d.margin / 9) + .28 * (d.res - .5)
    return d.sort_values(['date', 'mk'], kind='stable').reset_index(drop=True)


def seasons(d):
    """Per league and season: who met whom, home edge, margin and result."""
    out = {}
    for (c, y), g in d.groupby(['comp', 'year'], sort=True):
        t = sorted(set(g.a) | set(g.b))
        at = {k: i for i, k in enumerate(t)}
        out[c, y] = dict(teams=t, a=g.a.map(at).to_numpy(), b=g.b.map(at).to_numpy(), home=g.home.to_numpy(float), y=g.y.to_numpy(float), res=g.res.to_numpy(float),
                         stage=g.stage.to_numpy(), won=g.won.to_numpy(), date=g.date.to_numpy())
    return out


def design(S):
    D = np.zeros((len(S['a']), len(S['teams'])))
    r = np.arange(len(D))
    D[r, S['a']], D[r, S['b']] = 1, -1
    return D


def pieces(S):
    """What a season adds, for every width: sums of squares with the home edge, and the determinant."""
    e, U = np.linalg.eigh(design(S) @ design(S).T)
    v = 1 / (1 + np.outer(K ** 2, np.maximum(e, 0)))
    x, y = U.T @ S['home'], U.T @ S['y']
    return dict(n=len(y), xx=v @ (x * x), xy=v @ (x * y), yy=v @ (y * y), ld=np.log(v).sum(1))


def fit(parts):
    """Chance of each width given these seasons, with the size of chance and the home edge left free; and both at each width."""
    n, xx, xy, yy, ld = (sum(p[k] for p in parts) for k in ('n', 'xx', 'xy', 'yy', 'ld'))
    s = yy - xy ** 2 / np.maximum(xx, 1e-9)
    l = .5 * ld - (n - 1) / 2 * np.log(s) - .5 * np.log(np.maximum(xx, 1e-9))
    w = np.exp(l - l.max())
    return w / w.sum(), xy / np.maximum(xx, 1e-9), np.sqrt(s / (n - 1))


def middle(w, x=K):
    c = np.cumsum(w)
    return [float(x[np.searchsorted(c, q)]) for q in (.5, .025, .975)]


def results_only(S, T, rng, n=1500):
    """Log chance of a season's results, for every width in T (on the log-odds scale), by sampling strengths round the likeliest ones."""
    k = S['res'] != .5
    D, r, h = design(S)[k], S['res'][k], S['home'][k]
    out = np.zeros(len(T))
    for j, t in enumerate(T):
        if t < .02:
            out[j] = np.log(sig(np.where(r == 1, 1, -1) * .2 * h)).sum()
            continue
        s = np.zeros(D.shape[1])
        for _ in range(12):
            p = sig(D @ s + .2 * h)
            A = D.T @ (D * (p * (1 - p))[:, None]) + np.eye(len(s)) / t ** 2
            s = s + np.linalg.solve(A, D.T @ (r - p) - s / t ** 2)
        L = np.linalg.cholesky(np.linalg.inv(A))
        z = rng.standard_normal((n, len(s)))
        x = s + z @ L.T
        q = np.where(r == 1, 1, -1) * (x @ D.T + .2 * h)
        lw = -np.logaddexp(0, -q).sum(1) - (x ** 2).sum(1) / 2 / t ** 2 - len(s) * np.log(t) + (z ** 2).sum(1) / 2 + np.log(np.diag(L)).sum()
        out[j] = np.log(np.exp(lw - lw.max()).mean()) + lw.max()
    return out


def hope(t, home, n=200_000, seed=1):
    """home: the home edge of each match, in log-odds. Best log-loss anyone could average who knew every side's strength exactly, and how often the better side wins."""
    rng = np.random.default_rng(seed)
    d = rng.normal(0, np.sqrt(2) * t, n)
    p = sig(d + rng.choice(home, n))
    return float(-(p * np.log(p) + (1 - p) * np.log(1 - p)).mean()), float(sig(np.abs(d)).mean())


def title(S, w, h, s, rng, n=8000):
    """The winner of the final, the chance that no side of that season was better, and the side likeliest to have been best."""
    f = np.flatnonzero(S['stage'] == 'Final')
    if not len(f) or S['won'][f[-1]] not in S['teams']:
        return None
    D, k = design(S), rng.choice(len(K), 200, p=w)
    top = np.zeros(len(S['teams']))
    for j in k:
        t2, v = max(K[j] * s[j], 1e-6) ** 2, s[j] ** 2
        C = np.linalg.inv(D.T @ D / v + np.eye(len(top)) / t2)
        x = C @ D.T @ (S['y'] - h[j] * S['home']) / v + rng.standard_normal((n // 200, len(top))) @ np.linalg.cholesky(C).T
        np.add.at(top, x.argmax(1), 1)
    top /= top.sum()
    return dict(won=S['won'][f[-1]], best=round(float(top[S['teams'].index(S['won'][f[-1]])]), 3), likeliest=S['teams'][top.argmax()], chance=round(float(top.max()), 3), sides=len(top))
