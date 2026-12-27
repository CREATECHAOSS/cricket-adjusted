"""Getting In: does knowing how batters settle foretell innings that hadn't happened yet?

    python scripts/heavy.py --need 3 scripts/settle_test.py WORK practice|final TEST|ODI|T20 scores

THE RULE FOR PUBLISHING, written on 28 December 2026 before anything from 2022 on was scored. Formats pass or fail alone.
The state of the game and the shared curve are fitted on matches before 2022; each batter's numbers use the years before
the one being judged. Four models know the same state of the game: `shared` (his own level on everybody's settling curve),
`flat` (his own level, a constant chance of getting out), `same` (everybody's curve, no levels) and `full` (his own settling
as well).
 1. Getting in. `shared` must beat both `flat` and `same`, 95% ranges from redrawing whole matches clear of zero, on
    a) the chance of getting out ball by ball, which is the likelihood of every innings' length, not-outs included; and
    b) the score foretold as he walks in (chances of 0, 1-9, 10-24, 25-49, 50-99, 100 or more; ranked probability score).
    Balls faced, foretold the same way, are printed and must not be clearly worse.
 2. Do batters DIFFER in how they settle? Differences learnt before 2022 must carry over to 2022-26 (`carry`, range clear of
    zero), `full` must be ahead of `shared` on a) on the average, and not clearly worse on b). If not, the page may show each
    man's level but no "worst starters" and no curve of his own.

Practice, 2017-21 (used to choose how fast a man's own start fades): 1 passed in all three formats. 2: ODI carried over 2.1
(0.8 to 3.5); Tests only with a very short start (4 balls), 3.1 (0.9 to 5.2), the best of four tried, so it flatters; T20
0.1 (-0.7 to 0.9), nothing there. My first run said batters don't differ at all; made-up batters who did showed the
estimate was too timid because old seasons counted for less, and it now counts them in full.

THE FINAL LOOK, 2022-26, taken once on 28 December 2026. Gains per 100 innings (a) and in the score's miss x1000 (b):
            innings   shared over flat: a, b                         shared over same: a, b
    T20     47,587    0.37 (0.29 to 0.44), 1.45 (1.24 to 1.64)       0.69 (0.61 to 0.78), 2.33 (1.79 to 2.88)     1 PASSED
    ODI      6,245    0.09 (-0.04 to 0.22), 0.96 (0.46 to 1.45)      0.58 (0.36 to 0.80), 2.02 (0.18 to 3.67)     1 not passed
    TEST     7,334    0.18 (-0.01 to 0.36), 0.12 (-0.45 to 0.66)     0.58 (0.37 to 0.80), 0.48 (-1.08 to 2.15)    1 not passed
 2 not passed anywhere. Own settling carried over: Tests 0.86 (-0.12 to 1.85), ODI 0.67 (-1.13 to 2.51), T20 0.56 (-0.26
 to 1.36). All three lean the right way, so batters may differ a little; it can't be shown, and no man gets a curve of his own.
"""
import sys

import numpy as np
from settle_model import Model, batters, cut, early, read

LOOKS = {'practice': (2017, 2021), 'final': (2022, 2026)}
KINDS = ('full', 'shared', 'flat', 'same')


def fitted(d, g, first, last, kinds=KINDS):
    """Chances for every ball of the judged years: the curve from before `first`, each batter's numbers up to the year before."""
    old = cut(d, d['year'] < first)
    out, models = {}, {}
    new = cut(d, (d['year'] >= first) & (d['year'] <= last))
    for k in kinds:
        m = models[k] = Model(old, g, k)
        off, p = m.offset(new), np.zeros(len(new['t']))
        for y in range(first, last + 1):
            if k != 'same' and y > first:
                past = cut(d, d['year'] < y)
                m.now = y
                m.learn(past, m.offset(past))
            j = new['year'] == y
            p[j] = m.chance(cut(new, j), off[j])
        out[k] = p
    return new, out, models


def loglik(y, p):
    return y * np.log(p) + (1 - y) * np.log1p(-p)


def compare(new, out, a, b, seed=0):
    """Gain of a over b per 100 innings, with whole matches redrawn."""
    x = loglik(new['out'], out[a]) - loglik(new['out'], out[b])
    _, m = np.unique(new['m'], return_inverse=True)
    s, n = np.bincount(m, x), np.bincount(m, new['t'] == 0)
    r = np.random.default_rng(seed)
    q = r.integers(0, len(s), (2000, len(s)))
    v = 100 * s[q].sum(1) / n[q].sum(1)
    return 100 * s.sum() / n.sum(), *np.percentile(v, [2.5, 97.5])


# ---- scores, foretold when he walks in ------------------------------------------------------------------------------

EDGES = {'score': [1, 10, 25, 50, 100], 'balls': [2, 10, 25, 50, 100]}


class Scores:
    """Balls and runs he will make, from what is known at his first ball. The other end moves at the usual speed: overs go
    by, wickets fall, and some innings are cut off (declared, all out, overs gone). Only the chance of getting out differs
    between the models; scoring speed, shared by all of them, is his own past speed pulled towards the average."""

    def __init__(self, old, g):
        self.g = g
        o = old['over']
        self.oc = np.minimum(o // {'TEST': 10, 'ODI': 5, 'T20': 1}[g], {'TEST': 14, 'ODI': 9, 'T20': 19}[g])
        last = np.zeros(old['key'].max() + 1, int)
        last[old['key']] = np.arange(len(o))
        stop = np.zeros(len(o), bool)
        stop[last[np.unique(old['key'])]] = True
        cutoff = stop & (old['out'] == 0)
        shape = (self.oc.max() + 1, 11)
        i = self.oc * 11 + old['down']
        n = np.bincount(i, minlength=shape[0] * 11)
        self.cut = ((np.bincount(i, cutoff, shape[0] * 11) + 20 * cutoff.mean()) / (n + 20)).reshape(shape)
        first = old['t'] == 0
        # wickets lost at the other end and overs gone by, per ball he faces
        a, b = np.unique(old['key'], return_index=True)[1], last[np.unique(old['key'])]
        balls = old['t'][b] + 1
        self.fall = (old['down'][b] - old['down'][a]).sum() / balls.sum()
        self.pace = (old['over'][b] - old['over'][a]).sum() / balls.sum()
        self.T = {'TEST': 400, 'ODI': 180, 'T20': 80}[g]
        tb = np.minimum(old['t'], self.T - 1)
        # runs a ball by time in and stage
        self.tk = np.searchsorted([5, 15, 40, 100], np.arange(self.T), 'right')
        j = self.tk[tb] * shape[0] + self.oc
        self.rpb = ((np.bincount(j, old['run'], 5 * shape[0]) + 50 * old['run'].mean()) / (np.bincount(j, minlength=5 * shape[0]) + 50)).reshape(5, -1)
        e = self.rpb[self.tk[tb], self.oc]
        self.speed = (np.bincount(old['bat'], old['run'], int(old['people'])) + 100) / (np.bincount(old['bat'], e, int(old['people'])) + 100)
        self.phi = {'TEST': 3.2, 'ODI': 3.0, 'T20': 3.0}[g]

    def __call__(self, new, model):
        """Chance of each band of scores and of balls faced, for every innings starting in `new`."""
        g, k = self.g, new['t'] == 0
        s = cut(new, k)
        n, T = k.sum(), self.T
        alive = np.ones(n)
        P = {q: np.zeros((n, len(v) + 1)) for q, v in EDGES.items()}
        M = np.zeros(n)
        full = {'TEST': 200, 'ODI': 49, 'T20': 19}[g]
        x = dict(s)
        x['bowlq'], x['pitch'] = np.full(n, self.meanq, 'float32'), s['pitch']
        for t in range(T):
            x['t'] = np.full(n, t, 'int16')
            over = s['over'] + self.pace * t
            x['over'] = np.minimum(over, full).astype(int)
            x['down'] = np.minimum(np.round(s['down'] + self.fall * t), 9).astype(int)
            oc = np.minimum(x['over'] // {'TEST': 10, 'ODI': 5, 'T20': 1}[g], self.rpb.shape[1] - 1)
            if t < 12 or t % 4 == 0:
                h = model.chance(x)
            c = np.where(over > full, 1., self.cut[oc, x['down']])
            step = self.rpb[self.tk[t], oc] * self.speed[s['bat']]
            # out on this ball: the last ball itself adds nothing
            ends = alive * (h + (1 - h) * c)
            for q, mean in (('score', M + step * c / (h + c)), ('balls', None)):
                if q == 'balls':
                    P[q][:, np.searchsorted(EDGES[q], t + 1, 'right')] += ends
                else:
                    sd = np.sqrt(self.phi * mean + .05)
                    F = [_area((e - .5 - mean) / sd) for e in EDGES[q]]
                    F = np.stack([np.zeros(n)] + F + [np.ones(n)], 1)
                    P[q] += ends[:, None] * np.diff(F, axis=1)
            M = M + step
            alive = alive - ends
        for q in P:
            P[q][:, -1] += alive
        return P


def _area(z):
    from scipy.special import ndtr
    return ndtr(z)


def scores(d, new, models, g, first, last, seed=0):
    """Ranked probability score of the bands (lower is better), model by model, and gains with matches redrawn."""
    old = cut(d, d['year'] < first)
    S = Scores(old, g)
    S.meanq = float(new['bowlq'].mean())
    k = new['t'] == 0
    n = new['key'].max() + 1
    total, faced = np.bincount(new['key'], new['run'], n)[new['key'][k]], np.bincount(new['key'], minlength=n)[new['key'][k]]
    res = {}
    for name, m in models.items():
        P = {q: np.zeros((k.sum(), len(v) + 1)) for q, v in EDGES.items()}
        yr = new['year'][k]
        for y in range(first, last + 1):
            if name != 'same':
                past = cut(d, d['year'] < y)
                m.now = y
                m.learn(past, m.offset(past))
            j = new['year'] == y
            for q, v in S(cut(new, j), m).items():
                P[q][yr == y] = v
        res[name] = P
    _, mi = np.unique(new['m'][k], return_inverse=True)
    r = np.random.default_rng(seed).integers(0, mi.max() + 1, (2000, mi.max() + 1))
    out = {}
    for q, x in (('score', total), ('balls', faced)):
        real = np.searchsorted(EDGES[q], x, 'right')
        rps = {a: ((P[q].cumsum(1)[:, :-1] - (real[:, None] <= np.arange(len(EDGES[q])))) ** 2).sum(1) for a, P in res.items()}
        print(' ', q, 'miss (x1000):', {a: float(round(1000 * v.mean(), 2)) for a, v in rps.items()})
        print('     bands real  ', (np.bincount(real, minlength=6) / len(real)).round(3))
        print('     bands called', res['shared'][q].mean(0).round(3))
        for a, b in (('full', 'flat'), ('full', 'same'), ('full', 'shared'), ('shared', 'flat'), ('shared', 'same')):
            if a in rps and b in rps:
                z = 1000 * (rps[b] - rps[a])
                c, w = np.bincount(mi, z), np.bincount(mi)
                v = c[r].sum(1) / w[r].sum(1)
                out[q, a, b] = z.mean(), *np.percentile(v, [2.5, 97.5])
                print(f'     {a} over {b}: %.2f (%.2f to %.2f)' % out[q, a, b])
    return out


def carry(new, models, d, g, first, last, seed=0):
    """Do a batter's own settling differences, learnt before `first`, show up later? 1 = in full, 0 = not at all."""
    m, old = models['full'], cut(d, d['year'] < first)
    one, n = np.ones(len(old['t']), 'float32'), int(d['people'])
    off = m.offset(old)
    off += np.float32(np.log(old['out'].sum() / np.exp(off).sum()))
    S = m.S.copy()
    S[1, 1] = max(S[1, 1], .15 ** 2)
    A, _ = batters(old['bat'], old['out'], one, off, early(old['t'], g) - m.centre, n, S)
    a = A[new['bat']]
    mu, z = np.exp(m.offset(new) + a[:, 0]), a[:, 1] * (early(new['t'], g) - m.centre)
    _, k = np.unique(new['m'], return_inverse=True)
    s, h = np.bincount(k, (new['out'] - mu) * z), np.bincount(k, mu * z * z)
    q = np.random.default_rng(seed).integers(0, len(s), (2000, len(s)))
    return s.sum() / h.sum(), *np.percentile(s[q].sum(1) / h[q].sum(1), [2.5, 97.5])


if __name__ == '__main__':
    work, look, g = sys.argv[1:4]
    import time
    t0 = time.time()
    d = read(work, g)
    new, out, models = fitted(d, g, *LOOKS[look])
    print(look, g, (new['t'] == 0).sum(), 'innings, balls', len(new['t']), 'out', round(new['out'].mean(), 4), {k: round(float(p.mean()), 4) for k, p in out.items()})
    for a, b in (('full', 'flat'), ('full', 'same'), ('full', 'shared'), ('shared', 'flat'), ('shared', 'same')):
        print(f'  {a} over {b}: %.2f (%.2f to %.2f) per 100 innings' % compare(new, out, a, b))
    S = models['full'].S
    print('  spread: level', np.sqrt(S[0, 0]).round(3), 'settling', np.sqrt(S[1, 1]).round(3), 'log likelihood by settling spread', models['full'].table)
    b = models['full'].beta
    print('  own settling carried over: %.2f (%.2f to %.2f)' % carry(new, models, d, g, *LOOKS[look]))
    print('  seconds', round(time.time() - t0))
    n = 9 if g == 'TEST' else 8
    print('  curve', b[-n:].round(2), 'bowler, ground, pitch', b[-n - 3:-n].round(2))
    q = np.digitize(new['t'], [1, 3, 6, 10, 20, 40, 80])
    print('  real/called by balls faced', [(int((q == j).sum()), round(float(new['out'][q == j].mean() / out['full'][q == j].mean()), 2), round(float(new['out'][q == j].mean() / out['flat'][q == j].mean()), 2)) for j in np.unique(q)])
    if 'scores' in sys.argv:
        scores(d, new, models, g, *LOOKS[look])
        print('  seconds', round(time.time() - t0))
