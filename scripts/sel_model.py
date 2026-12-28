"""The Selection Room: what an eleven is worth, from what each man was known to do before the day.

A man's figures are One Cricket's: how often he is out, takes ones and twos, hits fours and sixes (or is hit for them, or takes wickets)
against par, in this very competition, from earlier matches of every format. Here they become runs a match: his batting for the balls a
man in his place in the order usually faces, his bowling for the balls he usually bowls, and the eleven's is the sum.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
WORK = HERE.parent / '.refresh' / 'selection'
OPT = dict(k=6, tau=12., ridge=30., rounds=40, pool=1000., pf=1., g=1)          # One Cricket's own settings
FACED = np.array([19.3, 19.0, 18.1, 16.6, 13.3, 9.7, 6.7, 4.3, 2.6, 1.5, .7])     # balls faced by place in the order, not batting counted, T20s to 2020
PAR = np.array([.052, .62, .115, .05])                                            # a ball: wickets, runs from ones, twos and threes, fours, sixes
FADE = .93                                                                       # a match ago counts for this much less, in where he bats and how much he bowls


class Usual:
    """Where each man bats and how many balls he bowls, from his T20s so far."""

    def __init__(self, n):
        self.ps, self.pn, self.bs, self.bn = np.full(n, 8.5 * 3), np.full(n, 3.), np.zeros(n), np.full(n, .5)

    def add(self, p, place, balls):
        if place is not None:
            self.ps[p], self.pn[p] = self.ps[p] * FADE + place, self.pn[p] * FADE + 1
        self.bs[p], self.bn[p] = self.bs[p] * FADE + balls, self.bn[p] * FADE + 1

    def place(self, men):
        return self.ps[men] / self.pn[men]

    def balls(self, men):
        return self.bs[men] / self.bn[men]


def shares(place, balls):
    """Balls each man of an eleven faces and bowls: the order by where they usually bat, the overs by who usually bowls, 24 at most."""
    n = len(place)
    faced = np.zeros(n)
    faced[np.argsort(place, kind='stable')[:11]] = FACED[:min(n, 11)]
    bowl = np.minimum(balls, 24.)
    for _ in range(5):
        bowl = np.minimum(bowl * 120 / max(bowl.sum(), 1.), 24.)
    return faced, bowl


def known(month, n):
    """The figures of a month: (where each man is, rates over par, a newcomer's) for batting and bowling."""
    z = np.load(WORK / 'figures' / f'{month}.npz')
    out = []
    for q in ('bat', 'bowl'):
        at, eta = np.full(n + 1, -1), z[q + '_eta']
        at[z[q + '_i']] = np.arange(len(eta))
        out.append((at, np.exp(eta) - 1, np.exp(eta[z[q + '_all'] < 300].mean(0)) - 1))
    return out


def eleven_runs(men, man, U, F, c):
    """Wickets, ones and twos, fours and sixes above par, batting and bowling, and how many men have no figures at all."""
    share, out, new = shares(U.place(men), U.balls(men)), [], 0
    for (at, E, fresh), w in zip(F, share):
        k = at[man[men]]
        out.append(w @ np.where((k >= 0)[:, None], E[k, c], fresh[c]) * PAR)
        new = new + (k < 0)
    return np.array(out), int((new == 2).sum())


def figures(cut, now, where):
    """One Cricket's log rates against par on a day: (players, 12 T20 competitions, 4 outcomes) for batting and for bowling, balls, and the
    variance of the rates."""
    import one_cricket_backtest as B
    from one_cricket import Skills
    B.root = lambda: where
    out = []
    for who in ('bat', 'bowl'):
        n = len(B.IDS)
        phi = np.array(PHI[who])
        sty = B.styles(B.IDS)
        o, e, raw, g, gv = B.table(cut, who, OPT['tau'], now, n)
        balls = raw[..., 8]
        x = np.ones((n, 1)) if who == 'bat' else np.stack([np.ones(n), sty == 1, sty == 2], 1).astype(float)
        i = np.flatnonzero(balls.sum(1) > 0)
        O, E, ph = o[i].reshape(len(i), -1), e[i].reshape(len(i), -1), np.tile(phi, B.T)
        m = Skills(OPT['k'], OPT['rounds'], OPT['ridge'], B.LIKE, OPT['pool']).fit(O, E, ph, x[i], g[i], gv[i])
        eta, var = (v.reshape(len(i), B.T, B.M)[:, 2:].astype('float32') for v in m.predict(O, E, ph, x[i], g[i], gv[i])[:2])
        out.append((i, eta, balls[i][:, 2:].sum(1), balls[i].sum(1), var))
    return out


PHI = dict(bat=[.909, 1.544, 1.063, 1.221], bowl=[.890, 1.460, 1.042, 1.100])            # how much more the counts scatter than chance: One Cricket's, from before 2010


def rate(G, X, b0, vb, q=.0009, r=.47, p0=.232, w=.72, h0=.0828, vh=.0008, back=.984, new=0., join=1., cap=9., keep=None):
    """sides.kalman with more to learn: a strength for every side, a home edge, and what each column of X (one eleven's figures less the other's)
    is worth. Everything is learnt match by match, so the odds of a match rest on earlier ones alone. Returns the lead, and its worth per column."""
    S, L, C, K = len(G.teams), len(G.lands), len(G.comps), X.shape[1]
    N = S + L + C + K
    m, P, d = np.zeros(N), np.zeros((N, N)), np.arange(N)
    P[d[:S], d[:S]] = p0 * (1 + (join - 1) * G.late)
    m[:S] = new * G.late
    P[d[S:S + L], d[S:S + L]] = vh
    m[S + L:S + L + C], P[d[S + L:S + L + C], d[S + L:S + L + C]] = h0, .003
    m[S + L + C:], P[d[S + L + C:], d[S + L + C:]] = b0, vb
    mu, B = np.zeros(G.M), np.zeros((G.M, K))
    y = w * cap * np.tanh(G.z / cap) + (1 - w) * (G.res - .5)
    t, fade = G.day[0], np.ones(N)
    for i in range(G.M):
        dt = (G.day[i] - t) / 365.25
        if dt > 0:
            if back < 1:
                fade[:S] = back ** dt
                m *= fade
                P *= fade[:, None] * fade
            P[d[:S], d[:S]] += q * dt
            t = G.day[i]
        k = np.r_[G.a[i], G.b[i], S + G.land[i], S + L + G.comp[i], np.arange(S + L + C, N)]
        h = np.r_[1., -1., G.home[i], G.home[i], X[i]]
        Ph = P[:, k] @ h
        mu[i], B[i] = h @ m[k], m[S + L + C:]
        g = Ph / (h @ Ph[k] + r)
        m += g * (y[i] - mu[i])
        P -= np.outer(g, Ph)
        if keep:
            keep(i, m, P)
    return mu, B


def month(y, k):
    return (np.datetime64(f'{y}-{k:02d}-01') - np.datetime64('2000-01-01')).astype(int)


def tables(d, y, k):
    """One Cricket's tables on the first of a month: T20 balls up to that day, ODIs and Tests up to that 1 January."""
    from every_ball import root
    from one_cricket import outcomes, par, phase
    from one_cricket_tables import grouped, styles
    n = np.searchsorted(d['day'], month(y, k))                                    # d: T20 balls alone, in order of day
    d = {c: v if c in ('ids', 'comps') else v[:n] for c, v in d.items()}
    live, style, ph = ~d['wide'], styles(d['ids']), phase(d)
    bat, bowl = par(d)
    out = [np.where(live, o, 0) for o in outcomes(d)]
    season = (d['day'] // 365).astype('int32')
    inn = d['match'].astype('int64') * 4 + d['inn']
    first, spell = np.zeros(n, bool), np.zeros(n, bool)
    first[np.unique(inn * len(d['ids']) + d['bat'], return_index=True)[1]] = True
    spell[np.unique(inn * len(d['ids']) + d['bowl'], return_index=True)[1]] = True
    kb, vb = grouped([d['bat'], d['task'], season, style[d['bowl']], ph], [*out, *bat, live, first, first * d['down']])
    kw, vw = grouped([d['bowl'], d['task'], season, ph], [*out, *bowl, live, spell, d['extra'] * 1.])
    z = np.load(root() / 'one_cricket' / f'upto_{y}.npz')
    a, b = z['kb'][:, 1] < 2, z['kw'][:, 1] < 2
    f = WORK / 'one_cricket' / f'upto_{y}-{k:02d}.npz'
    f.parent.mkdir(parents=True, exist_ok=True)
    np.savez(f, kb=np.r_[z['kb'][a], kb], vb=np.r_[z['vb'][a], vb], kw=np.r_[z['kw'][b], kw], vw=np.r_[z['vw'][b], vw])


def monthly(first, last):
    from one_cricket import balls
    d = balls()
    t = d['task'] >= 2
    o = np.argsort(d['day'][t], kind='stable')
    d = {c: v if c in ('ids', 'comps') else v[t][o] for c, v in d.items()}
    for y in range(first, last + 1):
        for k in range(1, 13):
            f = WORK / 'figures' / f'{y}-{k:02d}.npz'
            if f.exists():
                continue
            tables(d, y, k)
            bat, bowl = figures(f'{y}-{k:02d}', month(y, k) / 365, WORK)
            f.parent.mkdir(exist_ok=True)
            np.savez_compressed(f, **{a + b: v for a, r in (('bat', bat), ('bowl', bowl)) for b, v in zip(('_i', '_eta', '_t20', '_all'), r)})
            (WORK / 'one_cricket' / f'upto_{y}-{k:02d}.npz').unlink()
            print(f.stem, flush=True)


if __name__ == '__main__':
    monthly(int(sys.argv[2]), int(sys.argv[3]))                                   # figures 2012 2026
