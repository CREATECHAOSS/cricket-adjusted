"""How likely was that, for him, that day? Against All Odds. After odds_data.py.

    python scripts/heavy.py --need 2 scripts/odds_model.py TEST tune       # also ODI, T20: marks the even years only, to settle the options
    python scripts/heavy.py --need 2 scripts/odds_model.py TEST judge      # marks the odd years, once -> .refresh/odds/TEST.json, days_TEST.parquet

THE RULE, written on 29 December 2026 before any result was seen.

What is asked. How likely was a day at least this good for this man, given what was known before his first ball?
  An innings   at least as many runs, out or not out.
  A spell      more wickets, or as many for no more runs (one innings, as bowling figures are always ranked).
  A match with bat and ball   see "both" below.
What the odds know. His own innings and spells before that day, set against what men in his place in the order made at the time, all of it and lately;
his usual place, and his place that day; how many innings he has had; the other side's bowling (or batting) in its earlier matches; which innings of the
match it is; what men in that place have been making lately. T20 internationals and leagues share a man's record. One thing is only known on the
day: his place in the order that innings. Without it nobody could say what a man on debut was picked for. A day's own pitch, toss, weather, the scores
around him and everything later are never used.
How. (1) An expected score, from a Poisson regression on those facts. (2) The whole spread around it: the chance an innings stops at each score, given
that it got there, fitted to counts, by score, expected score, place, and whether he is new. Spells likewise, wicket by wicket, and the runs given up for
that many wickets. (3) Below 1 in 20, one more turn, by place: how fast rare days really thinned out in earlier years, beside what (2) had said of them.
(Step 3 was added after the even years showed 1 in 1,000 batting days coming about 1.4 times too often. The odd years hadn't been looked at.) Every year is read by a model fitted on earlier years only. A format starts once 2,000 innings are behind it; earlier days get no odds.

The test. Options are settled on even years. The odd years are marked once. Each of these stands or falls alone: batting and bowling in Tests, ODIs,
T20 internationals and T20 leagues; and the match with bat and ball in each.
  1. SPREAD   A better score per innings (the log of the chance given to what happened) than both rivals, 95% range by match above nought:
              own     a plain spread around his own average (runs: geometric; wickets: Poisson), with ten innings at the format's average mixed in
              shape   our own spread, but around that same average, knowing nothing else
  2. HONEST   Days called 1 in 10 or rarer, and 1 in 100 or rarer, happened between 0.8 and 1.25 times as often as they should. 1 in 1,000: between 0.5
              and 2 times, if five or more were due. (Runs and wickets come in whole numbers, so what should happen is added up from the odds themselves.)
  3. EVERYWHERE  The same by place in the order (1 to 3, 4 and 5, 6 to 8, 9 to 11; bowlers 1 and 2, 3 and 4, the rest) and by era (Tests: to 1945, 1946 to 1979,
              1980 to 1999, 2000 on; ODIs: to 1989, 1990s, 2000s, 2010 on; T20: to 2012, 2013 to 2018, 2019 on), at 1 in 10 and 1 in 100, wherever ten or more were
              due: the 95% Poisson range of what happened must touch 0.8 to 1.25.
  If 1 fails, or 2 at 1 in 10 or 1 in 100, that part has no odds on the page. If only 3 fails, the group that failed gets none and the page says so.
The cap. The furthest of 1 in 100, 200, 500, 1,000, 2,000, 5,000 at which, on the odd years, at least five days were due and between 0.5 and 2 times as many
came, with every step before it passing too. Nothing rarer is ever printed: it reads "rarer than 1 in N, as far as we can check".
Order. Days are ranked by the model's own chance. Beyond the cap that order is the model's opinion and hasn't been checked, and the page says so.
Luck. For each list: how many days as rare as the cap luck alone should give, beside how many there were. For a man: the chance that somebody with
his days would have at least one as rare as his rarest.
Both. For men who batted and bowled in a match: runs and wickets in the match, over the innings he had. Each half must be a 1 in 5 day or rarer. The day is ranked by the two
chances multiplied, and its odds are the chance that both halves are 1 in 5 or rarer and multiply to so little, the two halves taken as unrelated. The same tests 2 and the cap.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '.refresh' / 'odds'
START = 2000
STEPS = [100, 200, 500, 1000, 2000, 5000]
# settled on even years: half-lives in years (what a place makes, a man lately, the other side), innings mixed in, ridge, how fast old years count for less
OPT = dict(place=4., late=2., side=3., k=12., ks=150., ridge=1., mem=12.)
RUNS = [0, 1, 2, 3, 5, 10, 15, 20, 30, 40, 50, 60, 75, 100, 125, 150, 200, 1000]
WKTS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 100]
PLACES = {'bat': [0, 3, 5, 8, 99], 'bowl': [0, 2, 4, 99]}
ERAS = {'TEST': [0, 1945, 1979, 1999, 2100], 'ODI': [0, 1989, 1999, 2009, 2100], 'T20': [0, 2012, 2018, 2100]}
A = .2


def features(d, role, o):
    """What was known before each match. One walk through the matches in order of date; a day's matches are read before any of them is added."""
    v = d.runs.to_numpy(float) if role == 'bat' else d.wkts.to_numpy(float)
    most = 11 if role == 'bat' else 8
    day = pd.to_datetime(d.date).to_numpy().astype('datetime64[D]').astype(int)
    slot = np.minimum(d.place.to_numpy(), most) - 1
    pid, opp, comp = d.pid.to_numpy(), (d.comp + d.opp).to_numpy(), d.comp.to_numpy()
    start = dict(bat=[30, 30, 30, 28, 25, 22, 18, 14, 10, 8, 5], bowl=[1.8, 1.8, 1.5, 1.3, 1, .6, .4, .3])[role]
    P, man, side, C = {}, {}, {}, {}
    fade = lambda s, t, h: .5 ** ((t - s) / 365.25 / h)
    X = np.zeros((len(d), 9))
    edge = np.flatnonzero(np.r_[True, day[1:] != day[:-1], True])
    for a, b in zip(edge[:-1], edge[1:]):
        t = day[a]
        for i in range(a, b):
            c, s = comp[i], slot[i]
            if (c, s) not in P:                                # a competition's first days lean on the format so far
                P[c, s] = [t, 5. * (P['all', s][1] / P['all', s][2] if ('all', s) in P else start[s]), 5.]
            p = P[c, s]
            par = p[1] / p[2]
            m = man.get(pid[i])
            if m is None:
                X[i, :6] = par, 0, 0, 0, 0, s + 1
            else:
                f = fade(m[0], t, o['late'])
                X[i, :6] = par, m[1], m[2], m[3] * f, m[4] * f, m[5] / m[6]
                X[i, 7] = m[7]
                X[i, 8] = m[8]
            q = side.get(opp[i])
            X[i, 6] = 1 if q is None else (q[1] * fade(q[0], t, o['side']) + o['ks'] / 4) / (q[2] * fade(q[0], t, o['side']) + o['ks'] / 4)
        for i in range(a, b):
            c, s, par = comp[i], slot[i], X[i, 0]
            for key in ((c, s), ('all', s)):
                p = P.setdefault(key, [t, 5. * start[s], 5.])
                f = fade(p[0], t, o['place'])
                P[key] = [t, p[1] * f + v[i], p[2] * f + 1]
            m = man.setdefault(pid[i], [t, 0, 0, 0, 0, 0, 0, 0, 0])
            f = fade(m[0], t, o['late'])
            m[0], m[1], m[2], m[3], m[4] = t, m[1] + v[i], m[2] + par, m[3] * f + v[i], m[4] * f + par
            m[5], m[6], m[7], m[8] = m[5] * .85 + s + 1, m[6] * .85 + 1, m[7] + 1, m[8] + v[i]
            q = side.setdefault(opp[i], [t, 0, 0])
            f = fade(q[0], t, o['side'])
            side[opp[i]] = [t, q[1] * f + v[i], q[2] * f + par]
    par, sv, sp, lv, lp, usual, opp_, n, tot = X.T
    k = o['k'] * np.maximum(par, .2 if role == 'bowl' else 4.)
    F = pd.DataFrame(dict(par=par, usual=usual, n=n, tot=tot, opp=np.log(opp_), own=np.log((sv + k) / (sp + k)), late=np.log((lv + k) / (lp + k))))
    F['slot'], F['new'] = slot + 1, n < 10
    F['shift'] = np.where(n > 0, np.log((usual + 2) / (F.slot + 2)), 0.)
    return F


def design(F, inn):
    lp = np.log(F.par.clip(.05))
    c = [np.ones(len(F)), lp, F.own, F.late, F.opp, F['shift'], F['shift'] ** 2, F.new, np.exp(-F.n / 10), F.own * F.new, F.own * lp, F.slot >= 9, F.slot * (F.slot >= 5)]
    c += [inn == i for i in range(2, 5)]
    return np.column_stack(c).astype(float)


def poisson(X, y, wt, ridge=1., rounds=12):
    b = np.zeros(X.shape[1])
    b[0] = np.log(np.average(y, weights=wt) + 1e-9)
    R = np.eye(len(b)) * ridge
    R[0, 0] = 0
    for _ in range(rounds):
        m = np.exp(np.clip(X @ b, -8, 6))
        step = np.linalg.solve(X.T @ (X * (wt * m)[:, None]) + R, X.T @ (wt * (y - m)) - R @ b)
        b += np.clip(step, -1.5, 1.5)
        if np.abs(step).max() < 1e-6:
            break
    return b


class Spread:
    """The chance an innings stops at each score, given it got there: logistic, on counts in cells of score, expected score, place and newness."""

    def __init__(self, edges, groups, unit, ridge):
        self.e, self.G, self.unit, self.ridge = np.array(edges), groups, unit, ridge

    def terms(self, j, lm, g, new):
        K = len(self.e) - 1
        c = np.minimum(j * 4 // K, 3)                          # four coarse stretches of score
        z = np.zeros((len(j), 2 * K + 4 + 4 * (self.G + 1)))
        i = np.arange(len(j))
        z[i, j] = 1
        z[i, K + j] = lm
        z[i, 2 * K + c] = lm ** 2
        z[i, 2 * K + 4 + 4 * g + c] = 1
        z[i, 2 * K + 4 + 4 * self.G + c] = new
        return z

    def fit(self, v, mu, g, new, wt):
        K = len(self.e) - 1
        q = np.unique(np.quantile(mu, np.linspace(0, 1, 26)[1:-1]))
        cell = np.searchsorted(q, mu) * 100 + g * 2 + new
        u, inv = np.unique(cell, return_inverse=True)
        lm = np.bincount(inv, wt * np.log(mu / self.unit)) / np.bincount(inv, wt)
        rows = []
        for j in range(K):
            lo, hi = self.e[j], self.e[j + 1]
            here = np.bincount(inv, wt * np.clip(v - lo + 1, 0, hi - lo), len(u))
            stop = np.bincount(inv, wt * ((v >= lo) & (v < hi)), len(u))
            rows.append((np.full(len(u), j), lm, u % 100 // 2, u % 2, here, stop))
        j, lm, g, new, here, stop = (np.concatenate(x) for x in zip(*rows))
        ok = here > 0
        Z, here, stop = self.terms(j[ok], lm[ok], g[ok], new[ok]), here[ok], stop[ok]
        # neighbours in score lean on each other; everything else leans on nought
        R = np.eye(Z.shape[1]) * self.ridge
        R[:2 * K, :2 * K] = np.eye(2 * K) * .01
        for s in (0, K):
            for a in range(1 if s == 0 else 0, K - 1):          # the nought is a case of its own
                R[np.ix_([s + a, s + a + 1], [s + a, s + a + 1])] += self.ridge * 4 * np.array([[1, -1], [-1, 1]])
        b = np.zeros(Z.shape[1])
        b[:K] = np.log(stop.sum() / here.sum())
        for _ in range(40):
            p = 1 / (1 + np.exp(-np.clip(Z @ b, -12, 12)))
            step = np.linalg.solve(Z.T @ (Z * (here * p * (1 - p))[:, None]) + R, Z.T @ (stop - here * p) - R @ b)
            b += np.clip(step, -1, 1)
            if np.abs(step).max() < 1e-5:
                break
        self.b, self.lo, self.hi = b, np.log(mu / self.unit).min(), np.log(mu / self.unit).max()
        return self

    def pmf(self, mu, g, new, most):
        """One row a man, one column a score. The last column holds everything from there up."""
        K, lm = len(self.e) - 1, np.clip(np.log(mu / self.unit), self.lo, self.hi)
        h = np.column_stack([1 / (1 + np.exp(-np.clip(self.terms(np.full(len(mu), j), lm, g, new) @ self.b, -12, 12))) for j in range(K)])
        h = h[:, np.searchsorted(self.e, np.arange(most), 'right') - 1].astype('float32')
        S = np.cumprod(np.column_stack([np.ones(len(mu), 'float32'), 1 - h]), 1)
        p = np.column_stack([S[:, :-1] * h, S[:, -1]])
        return p


def below(S):
    """S[r]: the chance of r or more."""
    return np.cumsum(S[:, ::-1], 1)[:, ::-1]


class Conceded:
    """Runs given up for that many wickets: ln(runs + 3) around a line, with the real spread of what was left over."""

    def x(self, w, mu, par):
        w = np.minimum(w, 7)
        return np.column_stack([w == i for i in range(8)] + [np.log(mu), np.log(par), np.log(mu) * (w == 0)]).astype(float)

    def fit(self, r, w, mu, par):
        X, y = self.x(w, mu, par), np.log(r + 3)
        self.b = np.linalg.solve(X.T @ X + np.eye(X.shape[1]), X.T @ y)
        e = y - X @ self.b
        self.e = [np.sort(e[np.abs(np.minimum(w, 7) - i) <= (0 if i < 5 else 1)]) for i in range(8)]
        return self

    def p(self, r, w, mu, par):
        """The chance of no more than r, given w wickets."""
        e = np.log(r + 3) - self.x(w, mu, par) @ self.b
        out = np.empty(len(r))
        for i in range(8):
            j = np.minimum(w, 7) == i
            out[j] = (np.searchsorted(self.e[i], e[j] + 1e-9, 'right') + .5) / (len(self.e[i]) + 1)
        return out


class Tail:
    """How much faster or slower the rare days really thin out than the spread says, from its own calls on earlier years. Below 1 in 20 only."""
    KNEE = .05

    def __init__(self, G):
        self.sum, self.n, self.G = np.zeros(G), np.zeros(G), G

    def add(self, S, w, g, rng):
        i = np.arange(len(w))
        hi, lo = S[i, w], np.where(w + 1 < S.shape[1], S[i, np.minimum(w + 1, S.shape[1] - 1)], 0)
        u = lo + (hi - lo) * rng.random(len(w))                      # a whole number of runs covers a stretch of chance: any point in it
        ok = u < self.KNEE
        self.sum += np.bincount(g[ok], np.log(self.KNEE / np.maximum(u[ok], 1e-12)), self.G)
        self.n += np.bincount(g[ok], minlength=self.G)

    def slope(self):
        every = (self.sum.sum() + 100) / (self.n.sum() + 100)
        return 1 / ((self.sum + 150 * every) / (self.n + 150))

    def bend(self, S, g):
        c = self.slope()[g][:, None]
        return np.where(S < self.KNEE, self.KNEE * (np.maximum(S, 1e-30) / self.KNEE) ** c, S)


def attain(S, N):
    """The rarest-is-allowed chance: the most likely 'r or more' that is still 1 in N or rarer."""
    return np.where(S <= 1 / N, S, 0).max(1)


def read(d, role, fmt, o, keep=False):
    """Every year by a model of the years before it. Returns one row an innings; with keep, the whole spread too."""
    F = features(d, role, o)
    v = (d.runs if role == 'bat' else d.wkts).to_numpy()
    year = d.date.str[:4].astype(int).to_numpy()
    X, g = design(F, d.inn.to_numpy()), np.searchsorted(PLACES[role], F.slot.to_numpy()) - 1
    new, par = F.new.to_numpy().astype(int), F.par.to_numpy()
    edges, unit, most = (RUNS, 20., 420 if fmt == 'TEST' else 280 if fmt == 'ODI' else 190) if role == 'bat' else (WKTS, 1., 10)
    out, spreads, tail, rng = [], {}, Tail(len(PLACES[role]) - 1), np.random.default_rng(5)
    for y in np.unique(year):
        tr, te = np.flatnonzero(year < y), np.flatnonzero(year == y)
        if len(tr) < START:
            continue
        wt = .5 ** ((y - year[tr]) / o['mem'])
        b = poisson(X[tr], v[tr].astype(float), wt)
        mu = np.exp(np.clip(X @ b, -5, 5))
        base = np.average(v[tr], weights=wt)
        own = ((F.tot + 10 * base) / (F.n + 10)).to_numpy()
        sp = Spread(edges, len(PLACES[role]) - 1, unit, o['ridge']).fit(v[tr], mu[tr], g[tr], new[tr], wt)
        rv = Spread(edges, len(PLACES[role]) - 1, unit, o['ridge']).fit(v[tr], own[tr], g[tr] * 0, new[tr] * 0, wt)
        p, q = sp.pmf(mu[te], g[te], new[te], most), rv.pmf(own[te], g[te] * 0, new[te] * 0, most)
        i, w = np.arange(len(te)), np.minimum(v[te], most)
        raw = below(p)
        S = tail.bend(raw, g[te])
        tail.add(raw, w, g[te], rng)
        p = S - np.column_stack([S[:, 1:], np.zeros(len(S))])
        r = pd.DataFrame(dict(row=te, year=y, mu=mu[te], g=g[te], own=own[te], ll=np.log(np.maximum(p[i, w], 1e-12)), shape=np.log(q[i, w])))
        if role == 'bat':
            r['plain'] = w * np.log(own[te] / (1 + own[te])) - np.log(1 + own[te])
            r['p'] = S[i, w]
            for N in (10, *STEPS):
                r[f'E{N}'] = attain(S, N)
        else:
            from scipy.stats import poisson as P
            r['plain'] = P.logpmf(w, own[te])
            c = Conceded().fit(d.conc.to_numpy()[tr], v[tr], mu[tr], par[tr])
            r['p'] = S[i, w] - p[i, w] * (1 - c.p(d.conc.to_numpy()[te], w, mu[te], par[te]))
            for N in (10, *STEPS):
                r[f'E{N}'] = 1 / N
        out.append(r)
        if keep:
            spreads[y] = p.astype('float32')
    return pd.concat(out, ignore_index=True), spreads


def poisson_range(k):
    from scipy.stats import chi2
    return (chi2.ppf(.025, 2 * k) / 2 if k else 0.), chi2.ppf(.975, 2 * k + 2) / 2


def honest(r, steps=(10, *STEPS)):
    out = {}
    for N in steps:
        e, k = float(r[f'E{N}'].sum()), int((r.p <= 1 / N).sum())
        lo, hi = poisson_range(k)
        out[N] = dict(due=round(e, 1), came=k, ratio=round(k / e, 3) if e else None, lo=round(lo / e, 3) if e else None, hi=round(hi / e, 3) if e else None)
    return out


def cap(h):
    best = 0
    for N in STEPS:
        if h[N]['due'] < 5 or not .5 <= h[N]['ratio'] <= 2:
            break
        best = N
    return best


def lead(r, mk, rival, sims=1000):
    """How far ahead per innings, with a 95% range from drawing whole matches again."""
    x = (r.ll - r[rival]).to_numpy()
    _, m = np.unique(mk, return_inverse=True)
    s, n = np.bincount(m, x), np.bincount(m)
    w = np.random.default_rng(1).poisson(1, (sims, len(s)))
    b = (w @ s) / (w @ n)
    return [round(float(z), 4) for z in (x.mean(), *np.quantile(b, [.025, .975]))]


def mark(r, d, role, fmt):
    h = honest(r)
    out = dict(innings=len(r), matches=int(d.mk.to_numpy()[r.row].shape[0] and len(np.unique(d.mk.to_numpy()[r.row]))), ll=round(float(r.ll.mean()), 4),
               own=lead(r, d.mk.to_numpy()[r.row], 'plain'), shape=lead(r, d.mk.to_numpy()[r.row], 'shape'), honest=h, cap=cap(h), groups={})
    for kind, codes in (('place', r.g), ('era', np.searchsorted(ERAS[fmt], r.year) - 1)):
        for c in np.unique(codes):
            x = honest(r[codes == c], (10, 100))
            out['groups'][f'{kind}{c}'] = dict(x=x, ok=all(z['due'] < 10 or (z['hi'] >= .8 and z['lo'] <= 1.25) for z in x.values()))
    out['rules'] = dict(spread=out['own'][1] > 0 and out['shape'][1] > 0, honest=all(.8 <= h[N]['ratio'] <= 1.25 for N in (10, 100)) and (h[1000]['due'] < 5 or .5 <= h[1000]['ratio'] <= 2),
                        everywhere=all(g['ok'] for g in out['groups'].values()))
    return out


# ---------------------------------------------------------------- the match with bat and ball
def halves(d, r, spreads, col):
    """A man's match: the spread of his total over the innings he had, and the total."""
    year0 = {y: i for i, y in enumerate(spreads)}
    first = r.groupby('year').row.transform('min').to_numpy()
    r = r.assign(mk=d.mk.to_numpy()[r.row], pid=d.pid.to_numpy()[r.row], v=d[col].to_numpy()[r.row], at=r.row - first)
    r['no'] = r.groupby(['mk', 'pid'], sort=False).cumcount()
    a = r[r.no == 0].reset_index(drop=True)
    b = r[r.no == 1][['mk', 'pid', 'year', 'at', 'v', 'row']]
    m = a.merge(b, on=['mk', 'pid'], how='left', suffixes=('', '2'))
    return m[m.year.isin(year0)]


def add(p, q):
    """The spread of the sum of two innings, row by row."""
    n = p.shape[1] + q.shape[1] - 1
    z = np.fft.irfft(np.fft.rfft(p.astype(float), n, 1) * np.fft.rfft(q.astype(float), n, 1), n, 1)
    return np.clip(z, 1e-15, None)


def together(SB, pb, SW, t):
    """The chance both halves are 1 in 5 or rarer and multiply to t or less. SB: chance of r or more; pb: spread of runs; SW, likewise for wickets."""
    pw = SW - np.column_stack([SW[:, 1:], np.zeros(len(SW))])
    tot = np.zeros(len(t))
    for w in range(1, SW.shape[1]):
        ok = SW[:, w] <= A
        if not ok.any():
            continue
        u = np.minimum(A, t[ok] / np.maximum(SW[ok, w], 1e-12)) * (1 + 1e-9)
        tot[ok] += pw[ok, w] * np.where(SB[ok] <= u[:, None], SB[ok], 0).max(1)
    return tot


def both(B, W, rb, rw, pb, pw, fmt, sims=12):
    b, w = halves(B, rb, pb, 'runs'), halves(W, rw, pw, 'wkts')
    m = b.merge(w, on=['mk', 'pid'], suffixes=('', '_w'))
    rng, out = np.random.default_rng(3), []
    for y, x in m.groupby('year'):
        for s in range(0, len(x), 1500):
            z = x.iloc[s:s + 1500]
            sides = []
            for P, at, at2 in ((pb[y], z['at'], z['at2']), (pw[y], z['at_w'], z['at2_w'])):
                one = P[at.to_numpy()]
                two = np.zeros_like(one)
                two[:, 0] = 1
                h = at2.notna().to_numpy()
                two[h] = P[at2[h].astype(int).to_numpy()]
                sides.append(add(one, two))
            p, S = sides[0], below(sides[0])
            SW = below(sides[1])
            i = np.arange(len(z))
            runs, wk = (z.v + z.v2.fillna(0)).astype(int).to_numpy(), (z.v_w + z.v2_w.fillna(0)).astype(int).to_numpy()

            def chance(r, k):
                a, c = S[i, r], SW[i, k]
                ok = (a <= A) & (c <= A)
                q = np.ones(len(r))
                if ok.any():
                    q[ok] = together(S[ok], p[ok], SW[ok], (a * c)[ok])
                return q, a * c
            q, t = chance(np.minimum(runs, S.shape[1] - 1), np.minimum(wk, SW.shape[1] - 1))
            r = pd.DataFrame(dict(mk=z.mk.to_numpy(), pid=z.pid.to_numpy(), year=y, runs=runs, wkts=wk, p=q, bat=S[i, np.minimum(runs, S.shape[1] - 1)], bowl=SW[i, np.minimum(wk, SW.shape[1] - 1)],
                                  row=z.row.to_numpy(), row_w=z.row_w.to_numpy(), g=z.g.to_numpy()))
            E = {N: np.zeros(len(z)) for N in (10, *STEPS)}
            for _ in range(sims):                              # what should happen: his day drawn again from the same odds
                dr = np.minimum((S > rng.random((len(z), 1))).sum(1) - 1, S.shape[1] - 1)
                dk = np.minimum((SW > rng.random((len(z), 1))).sum(1) - 1, SW.shape[1] - 1)
                e = chance(np.maximum(dr, 0), np.maximum(dk, 0))[0]
                for N in E:
                    E[N] += (e <= 1 / N) / sims
            for N in E:
                r[f'E{N}'] = E[N]
            out.append(r)
    return pd.concat(out, ignore_index=True)


def parts(fmt, d):
    """T20 internationals and leagues are read together and marked apart."""
    if fmt != 'T20':
        return {fmt: np.ones(len(d), bool)}
    t = (d.comp == 'T20I').to_numpy()
    return {'T20I': t, 'LEAGUE': ~t}


def show(name, m):
    h = m['honest']
    print(name, m.get('innings'), 'll', m.get('ll'), 'ahead of own', m.get('own'), 'shape', m.get('shape'), 'cap', m['cap'], m['rules'])
    print('   ', '  '.join(f'1/{N}: {x["came"]} for {x["due"]} ({x["ratio"]})' for N, x in h.items()))
    for k, g in m.get('groups', {}).items():
        print('      ', k, 'ok ' if g['ok'] else 'NO ', '  '.join(f'1/{N}: {x["came"]} for {x["due"]} ({x["ratio"]})' for N, x in g['x'].items()))


def main():
    fmt, job, o = sys.argv[1], sys.argv[2], dict(OPT)
    o.update({k: float(v) for k, v in (a.split('=') for a in sys.argv[3:])})
    turn = 0 if job == 'tune' else 1
    D = {r: pd.read_parquet(OUT / f'{fmt}_{r}.parquet') for r in ('bat', 'bowl')}
    res, R, P = {}, {}, {}
    for role, d in D.items():
        r, P[role] = read(d, role, fmt, o, keep=True)
        R[role] = r
        for name, on in parts(fmt, d).items():
            x = r[(r.year % 2 == turn) & on[r.row]]
            res[f'{name} {role}'] = mark(x.reset_index(drop=True), d, role, fmt)
            show(f'{name} {role}', res[f'{name} {role}'])
    R['both'] = both(D['bat'], D['bowl'], R['bat'], R['bowl'], P['bat'], P['bowl'], fmt)
    for name, on in parts(fmt, D['bat']).items():
        x = R['both'][(R['both'].year % 2 == turn) & on[R['both'].row]]
        h = honest(x)
        m = dict(matches=len(x), honest=h, cap=cap(h))
        m['rules'] = dict(honest=all(.8 <= h[N]['ratio'] <= 1.25 for N in (10, 100)) and (h[1000]['due'] < 5 or .5 <= h[1000]['ratio'] <= 2))
        res[f'{name} both'] = m
        show(f'{name} both', m)
    if job == 'judge':
        (OUT / f'{fmt}.json').write_text(json.dumps(dict(opt=o, res=res)), encoding='utf-8')
        for k, r in R.items():
            r.to_parquet(OUT / f'days_{fmt}_{k}.parquet')


if __name__ == '__main__':
    main()
