"""A fairer rain rule: how many runs an innings still holds, and the target that keeps a chase as likely as it was.

Runs still to come with u overs left and w wickets down, on a ground and day where the first side made `target - 1`:
    m = Z F(w) e (1 - exp(-b u / (F(w) e^n)))      e = (target / usual) ^ a, so a high-scoring day lifts what is to come
    s = sqrt(c0 m + c1 m^2 + 1)                    spread
    chance the chasers win = area under the bell curve up to (m + 1/2 - need) / s + d1 (u / full) + d2 (u / full)^2
Everything is fitted by maximum likelihood on whether real chases came off. The par is the score at which that chance is
one in two. When overs are lost the new target is the one that leaves the chance where it was.
"""
import sys

import numpy as np
from scipy.optimize import minimize
from scipy.special import log_ndtr, ndtr

OVERS = {'T20': 20, 'ODI': 50}
USUAL = {'T20': 160., 'ODI': 250.}
SHARES0 = np.array([.8824, .8613, .8296, .7929, .7507, .6981, .6263, .5417, .3948])      # each wicket's F over the last one's


def unpack(q):
    F = np.r_[1, np.cumprod(1 / (1 + np.exp(-q[2:11])))]
    return dict(Z=np.exp(q[0]), b=np.exp(q[1]), F=F, a=q[11], c0=np.exp(q[12]), c1=np.exp(q[13]), shift=q[14:16], flat=q[16])


def start(g):
    z = {'T20': (np.log(290.), np.log(.05)), 'ODI': (np.log(310.), np.log(.031))}[g]
    return np.r_[z, np.log(SHARES0 / (1 - SHARES0)), .7, np.log(1.5), np.log(.02), 0., 0., 0.]


def to_come(p, u, w, target, usual):
    F = np.append(p['F'], 1e-9)[np.minimum(w, 10)]
    lam = (target / usual) ** p['a']
    n = p['flat']                                   # on a high-scoring day the curve also straightens
    return np.where(np.asarray(w) >= 10, 0, p['Z'] * F * lam * (1 - np.exp(-p['b'] * u / (F * lam ** n))))


def z_score(p, u, w, need, target, usual, full):
    m = to_come(p, u, w, target, usual)
    s = np.sqrt(p['c0'] * m + p['c1'] * m * m + 1.)
    return (m + .5 - need) / s + p['shift'][0] * (u / full) + p['shift'][1] * (u / full) ** 2


def chance(p, u, w, need, target, g):
    return ndtr(z_score(p, u, w, need, target, USUAL[g], OVERS[g]))


def fit(g, u, w, need, target, won, weight):
    q0 = start(g)
    pull = np.r_[1, 1, np.full(9, .5), 1, 2, 2, 1, 1, 1.5]

    def loss(x):
        q = q0 + x * pull                           # every number on the scale of how far it may stray
        z = z_score(unpack(q), u, w, need, target, USUAL[g], OVERS[g])
        return -(weight * log_ndtr(np.where(won, z, -z))).sum() + .5 * (x ** 2).sum()

    r = minimize(loss, np.zeros(len(q0)), method='L-BFGS-B', options=dict(maxiter=120, maxfun=4000, ftol=1e-8))
    return q0 + r.x * pull, r.fun


def states(work, g):
    d = dict(np.load(f'{work}/rain_{g}.npz'))
    c = {k: v[d['inn'] == 1] for k, v in d.items()}
    c['u'], c['need'] = c['left'] / 6, c['target'] - c['score']
    keep = c['need'] > 0
    return {k: v[keep] for k, v in c.items()}, {k: v[d['inn'] == 0] for k, v in d.items()}


if __name__ == '__main__':
    import time
    work = sys.argv[1]
    from rain_dl import share
    for g, cut in (('T20', 2018), ('ODI', 2012)):
        t = time.time()
        c, _ = states(work, g)
        last = 2021 if g == 'T20' else 2019
        every = 2 if g == 'T20' else 4              # neighbouring overs say nearly the same thing
        old, new = (c['year'] < cut) & ((c['left'] // 6 + c['match']) % every == 0), (c['year'] >= cut) & (c['year'] <= last)
        n = np.bincount(c['match'][old], minlength=c['match'].max() + 1)[c['match']]
        # a match's overs are one result seen many times: each match weighs as about five looks
        q, f = fit(g, *(c[k][old] for k in ('u', 'down', 'need', 'target', 'won')), 5. / n[old])
        p = unpack(q)
        pr = chance(p, c['u'], c['down'], c['need'], c['target'], g)
        ll = lambda y, r: -np.mean(np.where(y, np.log(r), np.log(1 - r)))
        r = np.clip(pr[new], 1e-4, 1 - 1e-4)
        y = c['won'][new] == 1
        print(g, 'fit', old.sum(), 'judge', new.sum(), round(time.time() - t, 1), 's; log loss', ll(y, r).round(4), 'coin', ll(y, np.full(len(y), c['won'][old].mean())).round(4))
        print({k: np.round(v, 4).tolist() for k, v in p.items()})
        for a in np.arange(0, 1, .1):
            k = (r >= a) & (r < a + .1)
            print(round(a, 1), k.sum(), r[k].mean().round(3), y[k].mean().round(3), end=' | ')
        print('\nstart', chance(p, OVERS[g], 0, np.array([120, 140, 160, 180, 200, 240, 280, 320]), np.array([120, 140, 160, 180, 200, 240, 280, 320]), g).round(2))
        for w in (0, 2, 4, 5, 6, 7, 8, 9):
            us = np.array([50, 40, 30, 20, 10, 5]) if g == 'ODI' else np.array([20, 15, 10, 5, 2])
            print(w, (100 * to_come(p, us, w, USUAL[g], USUAL[g]) / to_come(p, OVERS[g], 0, USUAL[g], USUAL[g])).round(1), (100 * share(us * 6, w, OVERS[g] * 6)).round(1))
        for lab, col in (('down', c['down'][new]), ('stage', (c['u'][new] / OVERS[g] * 5).astype(int))):
            print(lab, [(int(v), int((col == v).sum()), round(float(y[col == v].mean() - r[col == v].mean()), 3)) for v in np.unique(col)])
