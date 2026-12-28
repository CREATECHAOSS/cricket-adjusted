"""What an order of bowlers is worth, before the innings: each bowler's cost in each over, and the best way to share out 20 overs.

Cost of an over = runs given away less what its wickets are worth in runs still to come. Only the part that depends on WHO
bowls WHEN is timing: his cost in that over, less his own average over, less what everybody finds hard about that over.
"""
import numpy as np
from attack_model import PH, cut, design

BALLS = 6.2                          # deliveries an over, wides and no-balls included


class Costs:
    def __init__(self, d, runs, wkt):
        """The usual state at each over and what a wicket costs there, from the matches the two models were fitted on."""
        k = d['inn'] == 0
        d = cut(d, k)
        n = len(d['tot'])
        cell = d['over'].astype(int) * 10 + d['down']
        z = {q: m.state(d) * np.exp(m.own(d)) for q, m in (('tot', runs), ('wkt', wkt))}
        N = np.bincount(cell, minlength=200).reshape(20, 10)
        # smooth the few-ball cells with a log-linear surface
        o, w = np.meshgrid(np.arange(20), np.arange(10), indexing='ij')
        B = np.column_stack([np.ones(200), o.ravel() / 10, (o.ravel() / 10) ** 2, w.ravel() / 5, (w.ravel() / 5) ** 2, (o * w).ravel() / 50, (o.ravel() < 6) * 1., (o.ravel() == 19) * 1.])
        self.par = {}
        for q in z:
            raw = np.bincount(cell, z[q], 200) / np.maximum(N.ravel(), 1)
            s = np.sqrt(N.ravel()) * (raw > 0)
            fit = np.exp(B @ np.linalg.lstsq(B * s[:, None], np.log(np.maximum(raw, 1e-3)) * s, rcond=None)[0])
            self.par[q] = ((raw * N.ravel() + fit * 60) / (N.ravel() + 60)).reshape(20, 10)
        fell = d['fell'].sum() / d['wkt'].sum()                      # run-outs come on top
        V = np.zeros((21, 11))
        self.W = np.zeros((20, 10))
        for t in range(19, -1, -1):
            v = V[t + 1].copy()
            for b in range(6):                                       # back through the over, a ball at a time
                p, r = np.minimum(self.par['wkt'][t] * fell * BALLS / 6, .9), self.par['tot'][t] * BALLS / 6
                new = np.zeros(11)
                new[:10] = r + (1 - p) * v[:10] + p * v[1:]
                if b == 3:
                    self.W[t] = v[:10] - v[1:]
                v = new
            V[t] = v
        self.V = V
        down = np.bincount(d['over'], d['down'], 20) / np.bincount(d['over'], minlength=20)
        lo = np.minimum(down.astype(int), 8)
        f = down - lo
        at = lambda T: T[np.arange(20), lo] * (1 - f) + T[np.arange(20), lo + 1] * f
        self.mu, self.q, self.w = at(self.par['tot']) * BALLS, at(self.par['wkt']) * BALLS, at(self.W)
        share = np.stack([np.bincount(PH[d['over']], d['kind'] == j, 3) / np.bincount(PH[d['over']], minlength=3) for j in range(3)])
        self.kind = {}
        for q, m in (('tot', runs), ('wkt', wkt)):
            e = np.outer([0, 1, .4], m.beta[-3:])
            self.kind[q] = e - (share * e).sum(0)                    # pace, spin, unknown against the usual mix, by phase

    def effect(self, m, q, bowlers, kinds):
        return self.kind[q][kinds] + m.A['bowler'][bowlers]

    def table(self, runs, wkt, bowlers, kinds, parts=False):
        """Cost of an over from each bowler in each over, against an average man there: bowlers x 20."""
        a = self.mu * (np.exp(self.effect(runs, 'tot', bowlers, kinds))[:, PH] - 1)
        b = -self.w * self.q * (np.exp(self.effect(wkt, 'wkt', bowlers, kinds))[:, PH] - 1)
        return (a, b) if parts else a + b


def best(C, order, sign=1, rounds=60):
    """Swap overs until no swap helps: same men, same number of overs each, nobody twice in a row. `order`: row of C for each over."""
    o, n = np.array(order), len(order)
    for _ in range(rounds):
        now = C[o, np.arange(n)]
        gain = sign * (now[:, None] + now[None] - C[o][:, :n] - C[o][:, :n].T)       # swap over i with over j
        for f in np.argsort(-gain, axis=None):
            i, j = divmod(int(f), n)
            if gain[i, j] < 1e-9:
                return o
            p = o.copy()
            p[i], p[j] = o[j], o[i]
            if all(p[x] != p[x + 1] for y in (i, j) for x in (y - 1, y) if 0 <= x < n - 1):
                o = p
                break
        else:
            return o
    return o


def share(C, order, most=4, rounds=80):
    """The best plan for these men: anybody up to 4 overs, nobody twice in a row. Starts from the order used and changes or swaps overs."""
    o, n, x = np.array(order), len(order), np.arange(len(order))
    for _ in range(rounds):
        now, got = C[o, x], np.bincount(o, minlength=len(C))
        gain = now[None] - C                                           # give over x to man b
        gain[got >= most] = -np.inf
        gain[o, x] = -np.inf
        near = np.zeros(C.shape, bool)
        near[o[:-1], x[1:]] = near[o[1:], x[:-1]] = True
        gain[near] = -np.inf
        b, i = np.unravel_index(np.argmax(gain), gain.shape)
        two = now[:, None] + now[None] - C[o] - C[o].T                 # swap overs i and j
        j = np.argmax(np.where(_apart(o), two, -np.inf))
        if max(gain[b, i], two.flat[j]) < 1e-9:
            return o
        if gain[b, i] >= two.flat[j]:
            o[i] = b
        else:
            u, v = divmod(int(j), n)
            o[u], o[v] = o[v], o[u]
    return o


def _apart(o):
    """Which swaps leave nobody bowling two overs running."""
    n = len(o)
    pad = np.r_[-1, o, -2]
    L, R = pad[:-2], pad[2:]
    bad = (o[None] == L[:, None]) | (o[None] == R[:, None])             # the man of over j next to over i
    ok = ~(bad | bad.T)
    for i in range(n - 1):                                             # neighbours changing places
        ok[i, i + 1] = ok[i + 1, i] = L[i] != o[i + 1] and R[i + 1] != o[i]
    np.fill_diagonal(ok, False)
    return ok
