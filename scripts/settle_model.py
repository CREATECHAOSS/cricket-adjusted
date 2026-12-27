"""How likely a batter is to get out on each ball, as he settles.

    log(chance on this ball) = state of the game + shared settling curve(balls faced) + his level a + his settling b * early(balls faced)

State: over, wickets down, batting place, innings, the rate a chase needs, the bowler's and the ground's earlier record, and
how easily everybody else has been getting out in the innings before this one. Tail-enders and middle order have settling of their own.
a and b are pulled towards the average for his place in the order; how hard is learned from the spread between batters.
"""
import numpy as np

KNOTS = {'TEST': [0, 3, 8, 20, 40, 80, 160, 300], 'ODI': [0, 3, 8, 20, 40, 80, 130], 'T20': [0, 2, 5, 10, 18, 30, 50]}
TAU = {'TEST': 4., 'ODI': 18., 'T20': 8.}        # balls over which a man's own start fades, chosen on seasons before 2022
OVERS = {'TEST': [0, 6, 12, 25, 45, 65, 80, 86, 100, 130], 'ODI': [0, 5, 10, 15, 20, 25, 30, 35, 40, 44, 47, 49], 'T20': [0, 1, 2, 4, 6, 8, 10, 12, 14, 16, 17, 18, 19]}


def hinges(t, g):
    """Straight lines between knots, in log(1 + t); the first knot is the level itself."""
    x, k = np.log1p(np.asarray(t, 'float32')), np.log1p(np.array(KNOTS[g], 'float32'))
    out = np.zeros((len(x), len(k) - 1), 'float32')
    for j in range(1, len(k)):
        out[:, j - 1] = np.clip((x - k[j - 1]) / (k[j] - k[j - 1]), 0, 1)
    return out


def early(t, g):
    return np.exp(-np.asarray(t, 'float32') / TAU[g])


def context(d, g):
    n = len(d['t'])
    cols = [np.ones(n, 'float32')]
    o = np.searchsorted(OVERS[g], d['over'], 'right') - 1
    cols += [(o == j) for j in range(1, len(OVERS[g]))]
    cols += [d['slot'] == j for j in range(1, 12) if j != 4]
    cols += [d['down'] / 5., d['down'] >= 7, d['down'] >= 9]
    cols += [d['inn'] == j for j in range(1, 4 if g == 'TEST' else 2)]
    if g != 'TEST':
        usual = {'ODI': 5.5, 'T20': 8.3}[g]
        p = np.where(d['inn'] == 1, np.clip(d['need'], 0, 3 * usual) / usual - 1, 0)
        cols += [np.clip(p, 0, None), np.clip(p, None, 0)]
        cols += [d['comp'] == j for j in range(1, int(d['comp'].max()) + 1)]
    cols += [d['bowlq'], d['ground'], d['pitch']]
    return np.column_stack([np.asarray(c, 'float32') for c in cols])


def settling(d, g):
    h, e = hinges(d['t'], g), early(d['t'], g)
    return np.column_stack([h, e * (d['slot'] >= 8), e * ((d['slot'] >= 5) & (d['slot'] < 8))]).astype('float32')


def newton(X, y, w, off=0., ridge=3., rounds=7, beta=None):
    """Weighted Poisson regression; dismissals are rare enough for that to be the odds of getting out on a ball."""
    b = np.zeros(X.shape[1]) if beta is None else beta.copy()
    if beta is None:
        b[0] = np.log((w * y).sum() / (w * np.exp(off)).sum())
    R = np.full(X.shape[1], ridge)
    R[0] = 1e-6
    for _ in range(rounds):
        mu = w * np.exp(np.clip(X @ b.astype('float32') + off, -12, 0))
        G, H = np.zeros(len(b)), np.zeros((len(b), len(b)))
        for s in range(0, len(y), 200000):
            x, m = X[s:s + 200000], mu[s:s + 200000]
            G += x.T @ (w[s:s + 200000] * y[s:s + 200000] - m)
            H += (x * m[:, None]).T @ x
        step = np.linalg.solve(H + np.diag(R), G - R * b)
        b += step
        if np.abs(step).max() < 1e-4:
            break
    return b


def batters(bat, y, w, off, e, n, S, shape=True, rounds=12):
    """Each batter's (a, b) with prior spread S, and how sure we are of them. e is his early(t) less its average."""
    A, P = np.zeros((n, 2)), np.linalg.inv(S)
    base = w * np.exp(off)
    sy, sye = np.bincount(bat, w * y, n), np.bincount(bat, w * y * e, n)
    for _ in range(rounds):
        mu = base * np.exp(A[bat, 0] + (A[bat, 1] * e if shape else 0))
        g = np.stack([sy - np.bincount(bat, mu, n), sye - np.bincount(bat, mu * e, n)], 1) - A @ P
        m1 = np.bincount(bat, mu * e, n)
        H = np.zeros((n, 2, 2)) + P
        H[:, 0, 0] += np.bincount(bat, mu, n)
        H[:, 0, 1] += m1
        H[:, 1, 0] += m1
        H[:, 1, 1] += np.bincount(bat, mu * e * e, n)
        if not shape:
            H[:, 0, 1] = H[:, 1, 0] = 0
            g[:, 1] = 0
        step = np.linalg.solve(H, g[..., None])[..., 0]
        A += np.clip(step, -1, 1)
        if np.abs(step).max() < 1e-4:
            break
    V = np.linalg.inv(H)
    if not shape:
        V[:, 1, 1] = 0
    return A, V


def evidence(bat, y, w, off, e, n, S):
    """Log likelihood of a prior spread S with every batter's own numbers averaged out (Laplace)."""
    A, V = batters(bat, y, w, off, e, n, S)
    z = off + A[bat, 0] + A[bat, 1] * e
    fit = (w * (y * z - np.exp(z))).sum()
    seen = np.bincount(bat, minlength=n) > 0
    A, V = A[seen], V[seen]
    return fit - .5 * np.einsum('ij,jk,ik', A, np.linalg.inv(S), A) + .5 * (np.linalg.slogdet(V)[1] - np.linalg.slogdet(S)[1]).sum()


LEVELS, SHAPES = (.08, .12, .15, .18, .21, .25), (.001, .05, .1, .15, .2, .25, .3)


def spread(bat, y, w, off, e, n, shape=True):
    """How much batters really differ: the spreads of level and of settling that make the past likeliest, on a grid.
    Every ball counts the same here (w = 1): weighing old seasons down hides real differences, as made-up batters showed."""
    k = .001
    a = max(LEVELS, key=lambda v: evidence(bat, y, w, off, e, n, np.diag([v * v, k * k])))
    table = {}
    if shape:
        table = {v: evidence(bat, y, w, off, e, n, np.diag([a * a, v * v])) for v in SHAPES}
        k = max(table, key=table.get)
    S = np.diag([a * a, k * k])
    return S, *batters(bat, y, w, off, e, n, S, shape), {v: round(float(t - table[SHAPES[0]]), 1) for v, t in table.items()}


class Model:
    """kind: 'full' (level and settling of his own), 'shared' (own level, everyone's curve), 'flat' (own level, no
    settling at all), 'same' (everyone's curve, nobody's level)."""

    def __init__(self, d, g, kind, memory=8., now=None):
        self.g, self.kind = g, kind
        self.now = d['year'].max() + 1 if now is None else now
        self.memory = memory
        X = context(d, g) if kind == 'flat' else np.column_stack([context(d, g), settling(d, g)])
        w = self.weight(d)
        y = d['out'].astype('float32')
        self.centre = np.average(early(d['t'], g), weights=w * y.mean())
        self.beta = newton(X, y, w)
        self.S = None
        if kind != 'same':
            self.S = np.diag([.15 ** 2, .1 ** 2])
            for _ in range(2):
                self.learn(d, X @ self.beta.astype('float32'), w)
                self.beta = newton(X, y, w, self.own(d), beta=self.beta, rounds=3)
            self.learn(d, X @ self.beta.astype('float32'), w, True)

    def weight(self, d):
        return (.5 ** ((self.now - 1 - d['year']) / self.memory)).astype('float32')

    def learn(self, d, off, w=None, spreads=False):
        """(Re)estimate the batters, keeping the state of the game and the shared curve."""
        w = self.weight(d) if w is None else w
        n, e, shape = int(d['people']), early(d['t'], self.g) - self.centre, self.kind == 'full'
        if spreads:
            one = np.ones(len(w), 'float32')
            self.S, _, _, self.table = spread(d['bat'], d['out'], one, off + np.float32(np.log(d['out'].sum() / np.exp(off).sum())), e, n, shape)
            self.A, self.V = batters(d['bat'], d['out'], w, off, e, n, self.S, shape)
        else:
            self.A, self.V = batters(d['bat'], d['out'], w, off, e, n, self.S, shape)

    def own(self, d):
        a = self.A[d['bat']]
        # the average man of the prior is not the average chance: allow for what we don't know about him
        e = early(d['t'], self.g) - self.centre
        v = self.V[d['bat']]
        return (a[:, 0] + a[:, 1] * e + .5 * (v[:, 0, 0] + 2 * e * v[:, 0, 1] + e * e * v[:, 1, 1])).astype('float32')

    def offset(self, d):
        X = context(d, self.g) if self.kind == 'flat' else np.column_stack([context(d, self.g), settling(d, self.g)])
        return X @ self.beta.astype('float32')

    def chance(self, d, off=None):
        z = self.offset(d) if off is None else off
        return np.exp(np.clip(z if self.kind == 'same' else z + self.own(d), -12, -.05))


def read(work, g):
    d = dict(np.load(f'{work}/settle_{g}.npz'))
    d['people'] = np.array(d['bat'].max() + 1)
    return d


def cut(d, k):
    return {q: v[k] if v.ndim else v for q, v in d.items()}
