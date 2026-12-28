"""The Lost Years: what a man would probably have done in years he missed, from his record on either side of them.

    from lost_model import Tests, windows, Filler
    c = Tests()                         # every man's Tests by calendar year
    f = Filler(c, men)                  # learns from hidden stretches of those men's real careers
    f.fill(q, case, 'runs')                    # draws of matches and runs (or wickets) for rows like windows()

A hidden stretch is 3 to 8 calendar years of a real career, blanked out. What is known then comes in three cases:
  back   he played again afterwards, and that record is known too
  gone   his side played on afterwards and he never did
  blind  nothing afterwards is used: for men who died, or whose side or ban meant nobody could have seen them play

For every stretch: `level` is what he makes a match, from the known years nearest to it, allowing for his age then and now and for the
scoring of the day. A forest of hidden stretches then finds the men most like him, and each of them gives one draw: the share of his
side's matches he really played, and what he really made against his level. So a man dropped, hurt or retired is in the draws too, as a
real career would have it.
"""
from types import SimpleNamespace

import numpy as np
import pandas as pd

from career_data import load

CASES, LONG = ('back', 'gone', 'blind'), range(3, 9)
FAR, THIN = 4., 4.                                 # years over which a known year loses its say; matches of the average man mixed in


def smooth(top, low, width):
    """top/low along a line of years, each year borrowing from its neighbours; gaps are bridged."""
    i = np.arange(len(top))
    K = np.exp(-.5 * ((i[:, None] - i) / width) ** 2) + 1e-6 * np.exp(-abs(i[:, None] - i) / 5)
    return K @ top / (K @ low)


def Tests():
    c = load('test')
    m = c.y['m']
    par = {k: smooth(c.y[k].sum(0), m.sum(0), 2.5) for k in ('runs', 'w')}               # a man's usual runs and wickets a match that year
    side = np.where(c.team[:, :, None] >= 0, 1, 0)[..., 0]
    age = c.y0 + np.arange(m.shape[1]) + .5 - c.born[:, None]
    ok = np.isfinite(c.born) & (c.team[:, -1] >= 0) & c.full[c.team[:, -1]]
    return SimpleNamespace(names=c.names, ids=c.ids, teams=c.teams, y0=c.y0, y1=c.y1, m=m, runs=c.y['runs'], w=c.y['w'], n=c.n, team=c.team, par=par, age=age, ok=ok, born=c.born, last=c.last_date, side=side)


def windows(c, men, long=LONG, least=3):
    """Every stretch to hide: he had `least` Tests, one in the last two years, and his side had matches in it."""
    out = []
    Y = c.m.shape[1]
    for p in men:
        cum = np.cumsum(c.m[p])
        for a in range(2, Y - min(long)):
            if cum[a - 1] < least or c.m[p, a - 2:a].sum() == 0:
                continue
            t = c.team[p, a - 1]
            for L in long:
                b = a + L
                if b >= Y - 1 or t < 0:                                                   # leave a year to come back in
                    continue
                n = c.n[t, a:b]
                if n.sum() < L or (n > 0).mean() < .6 or c.n[t, b:b + 4].sum() < 3 or c.n[t, max(a - 5, 0):a].sum() < 3:
                    continue
                out.append((p, t, a, b, n.sum(), c.m[p, a:b].sum(), c.runs[p, a:b].sum(), c.w[p, a:b].sum(), c.m[p, b:].sum() > 0))
    q = pd.DataFrame(out, columns=['p', 't', 'a', 'b', 'N', 'M', 'R', 'W', 'back'])
    q['weight'] = 1 / q.groupby('p').p.transform('size')
    return q


def ageing(c, men, k):
    """How a man's rate moves with age: each man against himself, by turns, on the men given."""
    A, ages = c.age[men], np.arange(15, 53)
    x, m = c.__dict__[k][men], c.m[men] * c.par[k]
    i = np.clip(np.nan_to_num(np.floor(A), nan=30).astype(int) - 15, 0, len(ages) - 1)
    f = np.ones(len(ages))
    for _ in range(25):
        g = (x.sum(1) + THIN) / ((m * f[i]).sum(1) + THIN)
        f = smooth(np.bincount(i.ravel(), x.ravel(), len(ages)) + 1e-3, np.bincount(i.ravel(), (m * g[:, None]).ravel(), len(ages)) + 1e-3, 1.5)
        f /= f[12:15].mean()
    return f


def facts(c, q, case, curve):
    """What is known about each stretch, and nothing from inside it. N must be on the row: the side's matches, real or guessed."""
    out = []
    for r in q.itertuples():
        p, a, b = r.p, r.a, r.b
        Y = c.m.shape[1]
        yr = np.arange(Y)
        know = (yr < a) | ((yr >= b) if case == 'back' else False)
        i = np.clip(np.floor(c.age[p]).astype(int) - 15, 0, 37)
        far = np.where(yr < a, a - yr, yr - b + 1)
        s = know * np.exp(-(far - 1) / FAR / 2)
        x = dict(age=c.age[p, a], long=b - a, N=r.N, each=r.N / (b - a), before=np.log(c.m[p, :a].sum()))
        for k in ('runs', 'w'):
            v, m, par = c.__dict__[k][p], c.m[p], c.par[k] * curve[k][i]
            got = lambda z: ((v * z).sum() + THIN * c.par[k][a]) / ((m * par * z).sum() + THIN * c.par[k][a])
            here = par[a:b].mean()
            x['level_' + k] = got(s) * here
            x['now_' + k] = got((yr < a) & (yr >= a - 3)) / got(yr < a)                   # going up or down before it
            if case == 'back':
                x['then_' + k] = got((yr >= b) & (yr < b + 4)) / got(yr < a)
        t = r.t
        share = lambda z: c.m[p, z].sum() / max(c.n[t, z].sum(), c.m[p, z].sum(), 1)
        x['in1'], x['in3'], x['since'] = share(slice(a - 1, a)), share(slice(max(a - 3, 0), a)), a - np.argmax(c.m[p] > 0)
        first, end = np.argmax(c.m[p] > 0), np.flatnonzero(c.m[p] * know > 0)[-1] + 1           # how much of his side's cricket he played, all told
        x['used'] = (c.m[p] * know).sum() / max((c.n[t] * know)[first:end].sum(), (c.m[p] * know).sum(), 1)
        if case == 'back':
            f = b + np.argmax(c.m[p, b:] > 0)
            x['wait'], x['after3'], x['after'] = f - b, share(slice(b, b + 3)), np.log(c.m[p, b:].sum())
        out.append(x)
    return pd.DataFrame(out, index=q.index)


class Filler:
    def __init__(self, c, men, leaf=12, trees=200, cases=CASES, seed=0):
        from sklearn.ensemble import RandomForestRegressor                                  # not on GitHub's checker, which only reads the results
        self.c, self.curve = c, {k: ageing(c, men, k) for k in ('runs', 'w')}
        self.at = {}
        q = windows(c, men)
        q = q[np.random.default_rng(seed).random(len(q)) < np.minimum(1, 12 * q.weight)]    # about a dozen stretches a man
        for case in cases:
            h = q if case == 'blind' else q[q.back == (case == 'back')]
            Z = facts(c, h, case, self.curve)
            for k, x, least in (('runs', 'R', 12), ('w', 'W', .7)):                         # batters learn from batters, bowlers from bowlers
                X, g = Z[Z['level_' + k] >= least], h[Z['level_' + k] >= least]
                w = 1 / g.groupby('p').p.transform('size').to_numpy()
                real = np.column_stack([g.M / g.N, g[x] / g.N / X['level_' + k]])
                f = RandomForestRegressor(trees, min_samples_leaf=leaf, max_features=.5, max_samples=.5, n_jobs=4, random_state=seed)
                f.fit(X.to_numpy(np.float32), real / real.std(0) / [2, 1], sample_weight=w * len(w) / w.sum())
                self.at[case, k] = SimpleNamespace(f=f, real=real, w=w, leaf=f.apply(X.to_numpy(np.float32)), cols=list(X), p=g.p.to_numpy(), a=g.a.to_numpy(), b=g.b.to_numpy())

    def like(self, q, case, k):
        """For each row, how much each hidden stretch counts, and his level."""
        s = self.at[case, k]
        X = facts(self.c, q, case, self.curve)[s.cols]
        for j, v in enumerate(s.f.apply(X.to_numpy(np.float32))):
            w = (s.leaf == v) * s.w[:, None]
            w = (w / np.maximum(w.sum(0), 1e-12)).mean(1)
            yield X.iloc[j], np.where(s.p == q.p.iloc[j], 0, w)                             # never his own career

    def fill(self, q, case, k, n=2000, seed=0, N=None):
        """Draws [rows, n, 2]: his matches, and his runs (k 'runs') or wickets ('w'). N: draws of the side's matches [rows, n] where nobody
        knows them."""
        r, out = np.random.default_rng(seed), []
        for j, (x, w) in enumerate(self.like(q, case, k)):
            i = np.searchsorted(np.cumsum(w) / w.sum(), (r.permutation(n) + r.random(n)) / n).clip(0, len(w) - 1)
            out.append(self.at[case, k].real[i] * (N[j][:, None] if N is not None else x.N) * [1, x['level_' + k]])
        return np.array(out)


def guess(c, t, a, b, open_after=True):
    """A side's likely matches in years nobody played them: its own rate either side; or, with no afterwards, its rate before
    against the other sides', times what the others played meanwhile."""
    before = c.n[t, max(a - 6, 0):a].mean()
    if open_after:
        return (b - a) * (before + c.n[t, b:b + 6].mean()) / 2
    big = [c.teams.index(x) for x in ('Australia', 'England', 'India', 'New Zealand', 'Pakistan', 'West Indies') if c.teams.index(x) != t]
    return (b - a) * before * c.n[big, a:b].mean() / max(c.n[big, max(a - 6, 0):a].mean(), .5)
