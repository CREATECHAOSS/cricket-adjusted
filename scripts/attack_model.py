"""What each bowler would cost in each over of a T20, from earlier matches only.

    log(runs a ball)              = state of the game + batter in this phase + batter against pace or spin + bowler in this phase
    log(chance of a wicket)       = the same, with numbers of its own

State: over, wickets down, balls the batter has faced, his place, innings, the rate a chase needs, competition, year, ground,
and pace or spin in each phase. So a man who bowls to good batters at the death isn't blamed for it. A bowler has three numbers
(overs 1-6, 7-15, 16-20) pulled towards each other and towards the average by as much as the past says.
"""
import numpy as np
from scipy.optimize import minimize

PH = np.array([0] * 6 + [1] * 9 + [2] * 5)
J = 3


def design(d):
    n, o, ph = len(d['tot']), d['over'], PH[d['over']]
    c = [np.ones(n), *[o == j for j in range(1, 20)]]
    c += [(d['down'] / 5.) * (ph == j) for j in range(J)] + [d['down'] >= 7]
    t = np.log1p(d['bf'])
    c += [np.clip(t, 0, 1.6) / 1.6, np.clip(t - 1.6, 0, 1.4) / 1.4, np.clip(t - 3., 0, 1.5)]
    c += [d['slot'] == j for j in range(2, 12) if j != 4]
    p = np.where(d['inn'] == 1, d['need'] / 8.3 - 1, 0)
    c += [d['inn'] == 1, np.clip(p, 0, 1.5), np.clip(p, None, 0)]
    c += [d['comp'] == j for j in range(1, 12)]
    c += [np.clip((d['year'] - 2016) / 5., -2, 2)]
    # a bowler whose style isn't on file counts as the usual mix: who is on file is hindsight, so it must say nothing about him
    c += [((d['kind'] == 1) + .4 * (d['kind'] == 2)) * (ph == j) for j in range(J)]
    return np.column_stack([np.asarray(x, 'float32') for x in c])


def newton(X, y, w, off, beta=None, ridge=3., rounds=8):
    b = np.zeros(X.shape[1]) if beta is None else beta.copy()
    if beta is None:
        b[0] = np.log((w * y).sum() / (w * np.exp(off)).sum())
    R = np.full(len(b), ridge)
    R[0] = 1e-6
    for _ in range(rounds):
        mu = w * np.exp(X @ b.astype('float32') + off)
        G, H = np.zeros(len(b)), np.zeros((len(b), len(b)))
        for s in range(0, len(y), 200000):
            q = slice(s, s + 200000)
            G += X[q].T @ (w[q] * y[q] - mu[q])
            H += (X[q] * mu[q, None]).T @ X[q]
        step = np.linalg.solve(H + np.diag(R), G - R * b)
        b += step
        if np.abs(step).max() < 1e-4:
            break
    return b


def pulled(Y, E, S, rounds=15):
    """Each man's log multipliers from what he gave (Y) and what was expected (E) in each cell, prior spread S. Also log evidence."""
    P, A = np.linalg.inv(S), np.zeros(Y.shape)
    k = Y.shape[1]
    for _ in range(rounds):
        mu = E * np.exp(A)
        H = P + mu[:, :, None] * np.eye(k)
        step = np.linalg.solve(H, (Y - mu - A @ P)[..., None])[..., 0]
        A += np.clip(step, -1, 1)
        if np.abs(step).max() < 1e-5:
            break
    mu = E * np.exp(A)
    H = P + mu[:, :, None] * np.eye(k)
    ev = (Y * A - mu + E).sum() - .5 * np.einsum('ij,jk,ik', A, P, A) - .5 * (np.linalg.slogdet(H)[1] + np.linalg.slogdet(S)[1]).sum()
    return A, np.linalg.inv(H), ev


def prior(x):
    """Spread in each phase and one correlation between phases."""
    s, r = np.exp(x[:-1]), 1 / (1 + np.exp(-x[-1]))
    return np.outer(s, s) * (r + (1 - r) * np.eye(len(s)))


def spread(Y, E, x0=None):
    k = E.sum(1) > 0
    f = lambda x: -pulled(Y[k], E[k], prior(x))[2] + .02 * (x[-1] - 1) ** 2
    r = minimize(f, np.r_[np.full(Y.shape[1], np.log(.12)), 1.] if x0 is None else x0, method='Nelder-Mead', options=dict(maxiter=260, xatol=.02, fatol=.02))
    return r.x, prior(r.x)


def apart(s):
    """Prior for a batter's two numbers, against pace and against spin: s apart, and their average already counted elsewhere."""
    return s * s / 4 * np.array([[1, -1], [-1, 1]]) + 1e-6 * np.eye(2)


def table(who, ph, v, n):
    return np.bincount(who * J + ph, v, n * J).reshape(n, J)


class Side:
    """One of the two models (`tot` or `wkt`): fitted on `d`, then brought up to date year by year with `learn`."""

    def __init__(self, d, y, memory=5.):
        self.y, self.memory, self.now = y, memory, d['year'].max() + 1
        X, w, v = design(d), self.weight(d), d[y].astype('float32')
        n, self.n = len(v), {k: int(d['n_' + k]) for k in ('bowler', 'bat', 'venue')}
        self.beta, off = newton(X, v, w, np.zeros(n, 'float32')), np.zeros(n, 'float32')
        mu = np.exp(X @ self.beta.astype('float32'))
        self.phi = float(((v - mu) ** 2 / mu).mean()) if y == 'tot' else 1.
        self.x = {}
        for r in range(3):
            z = np.exp(X @ self.beta.astype('float32'))
            self.learn(d, z, spreads=True, w=np.ones(n, 'float32') if r < 2 else None, keep=r == 2)
            self.beta = newton(X, v, w, self.own(d) + self.A['day'][np.unique(d['i'], return_inverse=True)[1], 0].astype('float32'), self.beta, rounds=3)

    def weight(self, d):
        return (.5 ** ((self.now - 1 - d['year']) / self.memory)).astype('float32')

    def learn(self, d, z, spreads=False, w=None, keep=False, rounds=4):
        """z: what the state alone says for each ball. Batters, bowlers and grounds are fitted in turns."""
        w = self.weight(d) if w is None else w
        ph, y = PH[d['over']], d[self.y]
        w = w / self.phi
        if not hasattr(self, 'S'):
            self.S, self.extra = {}, {}
        one = ('venue', 'day')                               # one number each; the rest have one a phase
        A = self.A = {k: np.zeros((self.n[k], 1 if k in one else J)) for k in ('bat', 'bowler', 'venue')}
        # the day: how that innings went for everybody, so a good pitch isn't credited to whoever bowled on it
        ids, day = np.unique(d['i'], return_inverse=True)
        A['day'] = np.zeros((len(ids), 1))
        A['taste'] = np.zeros((self.n['bat'], 2))
        known = d['kind'] < 2
        on = {k: known if k == 'taste' else 1. for k in A}
        self.V = {}
        cell = {'taste': d['bat'].astype('int64') * 2 + (d['kind'] == 1), 'day': day, **{k: d[k].astype('int64') * (1 if k in one else J) + (0 if k in one else ph) for k in ('bat', 'bowler', 'venue')}}
        spell = None
        for r in range(rounds):
            for k in A:
                rest = z * np.exp(sum(A[q].ravel()[cell[q]] * on[q] for q in A if q != k))
                m = A[k].size
                f = 1.
                if k in ('bat', 'bowler'):                   # a man's balls in one innings go together more than luck: count them for less
                    if spell is None:
                        spell = {}
                    if k not in spell:
                        spell[k] = np.unique(day * 100000 + d[k], return_inverse=True)[1]
                    if k not in self.extra:
                        mu = rest * np.exp(A[k].ravel()[cell[k]])
                        a, b = np.bincount(spell[k], (y - mu)), np.bincount(spell[k], mu)
                        self.extra[k] = max(1., float((a * a).sum() / b.sum()) / self.phi)
                    f = 1 / self.extra[k]
                Y, E = np.bincount(cell[k], on[k] * f * w * y, m).reshape(A[k].shape), np.bincount(cell[k], on[k] * f * w * rest, m).reshape(A[k].shape)
                if spreads and not keep and r in (0, rounds - 1) or k not in self.S:
                    if k == 'taste':
                        self.S[k] = max((apart(v) for v in (.02, .05, .08, .11, .15, .2)), key=lambda T: pulled(Y, E, T)[2])
                    elif k in one:
                        self.S[k] = np.array([[max((pulled(Y, E, np.array([[s * s]]))[2], s) for s in (.01, .02, .04, .06, .09, .13, .17, .22))[1] ** 2]])
                    else:
                        self.x[k], self.S[k] = spread(Y, E, self.x.get(k))
                A[k], self.V[k], _ = pulled(Y, E, self.S[k])

    def own(self, d, bowler=True):
        ph = PH[d['over']]
        v = self.A['bat'][d['bat'], ph] + self.A['venue'][d['venue'], 0] + self.A['taste'][d['bat'], (d['kind'] == 1) * 1] * (d['kind'] < 2)
        return (v + self.A['bowler'][d['bowler'], ph] if bowler else v).astype('float32')

    def state(self, d):
        return np.exp(design(d) @ self.beta.astype('float32'))


def read(work):
    d = dict(np.load(f'{work}/attack.npz'))
    for k in ('bowler', 'bat', 'venue'):
        d['n_' + k] = np.array(d[k].max() + 1)
    return d


def cut(d, k):
    return {q: v[k] if v.ndim else v for q, v in d.items()}


if __name__ == '__main__':
    import sys
    import time
    t = time.time()
    d = read(sys.argv[1])
    old = cut(d, d['year'] < int(sys.argv[2]))
    for y in ('tot', 'wkt'):
        m = Side(old, y)
        print(y, 'phi', round(m.phi, 2), 'seconds', round(time.time() - t))
        for k in ('bat', 'bowler'):
            s = np.sqrt(np.diag(m.S[k]))
            print('  ', k, 'spread by phase', s.round(3), 'correlation', round(m.S[k][0, 1] / s[0] / s[1], 2))
        print('   ground', np.sqrt(m.S['venue'][0, 0]).round(3), 'day', np.sqrt(m.S['day'][0, 0]).round(3), 'pace or spin', np.sqrt(4 * m.S['taste'][0, 0]).round(3), 'extra', m.extra, 'spin by phase', m.beta[-3:].round(3), 'overs', m.beta[1:20].round(2))
