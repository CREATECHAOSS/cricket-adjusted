"""How much of "getting set" is only the better days surviving?

    python scripts/heavy.py scripts/settle_fake.py WORK TEST|ODI|T20

A man still in after 50 balls is more often a man in form on an easy pitch, so the danger seems to fall even if nobody
settles. If a day has a hidden factor z on the chance of getting out (average 1, variance v), it shows up twice: two innings of
the same man close together go the same way more than his record says. v is fitted from such pairs (both innings of a Test;
innings within ten days in white-ball cricket), and from pairs of team-mates in the same innings. The curve without the
survivors' help is then  h(t) x exp(v x danger lived through so far). A factor that belongs to one innings alone leaves no
second trace, so this takes out what can be seen and no more.
"""
import sys

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.special import gammaln
from settle_model import Model, cut, read


def pair_loglik(v, L1, d1, L2, d2):
    """Two innings sharing one gamma factor; L are dangers lived through as seen from outside, which already hide the factor."""
    if v < 1e-6:
        return np.zeros(len(L1))
    H = (np.exp(v * L1) + np.exp(v * L2) - 2) / v
    D, k = d1 + d2, 1 / v
    both = gammaln(k + D) - gammaln(k) + D * np.log(v) - (k + D) * np.log1p(v * H) + v * (d1 * L1 + d2 * L2)
    return both + L1 + L2                       # less the two innings taken as strangers


GRID = np.array([1e-7, .01, .02, .035, .05, .07, .1, .14, .19, .25, .33, .43, .55, .7])


def variance(L1, d1, L2, d2, match, draws=2000):
    """The likeliest variance, with a 95% range from redrawing matches. Can't go below zero, so a range from 0 means none seen."""
    ids, i = np.unique(match, return_inverse=True)
    T = np.stack([np.bincount(i, pair_loglik(v, L1, d1, L2, d2)) for v in GRID])
    fine = np.linspace(0, GRID[-1], 1401)
    best = lambda t: fine[np.argmax(CubicSpline(GRID, t)(fine))]
    r = np.random.default_rng(0)
    b = [best(T[:, r.integers(0, len(ids), len(ids))].sum(1)) for _ in range(draws)]
    return best(T.sum(1)), *np.percentile(b, [2.5, 97.5])


def main(work, g, last=2021, draws=1000):
    d = read(work, g)
    d = cut(d, d['year'] <= last)
    m = Model(d, g, 'shared', memory=40.)
    p = m.chance(d)
    n = d['key'].max() + 1
    L, out = np.bincount(d['key'], p, n), np.bincount(d['key'], d['out'], n)
    first = np.unique(d['key'], return_index=True)[1]
    bat, mt, inn, day = (d[q][first] for q in ('bat', 'm', 'inn', 'day'))
    o = np.lexsort((inn, mt, day, bat))
    a, b = o[:-1], o[1:]
    same = bat[a] == bat[b]
    ok = same & ((mt[a] == mt[b]) if g == 'TEST' else ((mt[a] != mt[b]) & (day[b] - day[a] <= 10)))
    v = variance(L[a][ok], out[a][ok], L[b][ok], out[b][ok], mt[a][ok], draws)
    print(g, 'same man, close together:', ok.sum(), 'pairs, variance %.3f (%.3f to %.3f)' % v)
    if g == 'TEST':
        far = same & (mt[a] != mt[b])
        print('   same man, next Test:', far.sum(), 'pairs, %.3f (%.3f to %.3f)' % variance(L[a][far], out[a][far], L[b][far], out[b][far], mt[a][far], draws))
    o = np.lexsort((np.arange(n), inn, mt))
    a, b = o[:-1:1], o[1::1]
    ok = (mt[a] == mt[b]) & (inn[a] == inn[b])
    w = variance(L[a][ok], out[a][ok], L[b][ok], out[b][ok], mt[a][ok], draws)
    print('   team-mates, one after another:', ok.sum(), 'pairs, %.3f (%.3f to %.3f)' % w)
    # the curve, state of the game held still
    t = np.array([0, 5, 10, 20, 40, 80, 150] if g == 'TEST' else [0, 5, 10, 20, 40, 80] if g == 'ODI' else [0, 3, 6, 10, 20, 30])
    from settle_model import hinges
    s = hinges(np.arange(t.max() + 1), g) @ m.beta[-9 if g == 'TEST' else -8:-2]
    base = np.average(p[d['t'] == 0]) * np.exp(s - s[0])
    seen = base / base[0]
    H = base.cumsum() - base
    for name, x in (('as seen', 0), ('less a man\'s day', v[0]), ('same, top of range', v[2])):
        q = seen * np.exp(x * H)
        print('   danger against first ball,', name, dict(zip(t.tolist(), q[t].round(2).tolist())))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], *map(int, sys.argv[3:4]))
