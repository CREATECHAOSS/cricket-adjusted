"""The model behind The Long Game (scripts/long_game.py has the rules it is judged by).

1. How overs go: chance of wickets and runs in an over, from the innings, wickets down, lead and overs left (two Poisson regressions),
   how often captains declare, and how many overs a Test in this country gets before time runs out.
2. Working backwards from the last over of the match: for every innings, lead, wicket and number of overs left, the chance that the
   side batting wins or draws. Done for easy and hard pitches and for uneven sides.
3. A correction: a small multinomial regression on those odds, from years already forecast the same way.
Everything for a year is fitted on earlier Tests only.
"""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

STEP, TOP, LAST = 4, 800, 460                # runs between grid points, the largest lead, the most overs in a Test
G = np.arange(-TOP, TOP + 1, STEP)
SCALE = np.array([-.4, 0., .4])              # log runs a wicket: pitch, and one side's edge over the other
LEAN = 80.                                   # Tests' weight a country's clock leans on every country's
HALF = 4.                                    # years for a Test to count half


def hinge(x, *at):
    return [np.maximum(x - a, 0) for a in at]


def features(p, lead, w, T):
    """What an over depends on. p: innings (0-3); arrays or numbers that broadcast."""
    lead, w, T = np.broadcast_arrays(np.asarray(lead, float), np.asarray(w), np.asarray(T, float))
    out = [np.ones(lead.shape)] + [(w == k) * 1. for k in range(1, 10)]
    L, t = lead / 100, np.minimum(T, 400) / 100
    if p == 0:
        out += [L, *hinge(L, 3, 5)]
    elif p == 1:
        out += [np.clip(L, -6, 6), *hinge(np.clip(L, -6, 6), -2, 0, 2), t, *hinge(-t, -1.5)]
    elif p == 2:
        c = np.clip(L, -4, 6)
        out += [c, *hinge(c, -2, 0, 1, 2, 3), t, *hinge(-t, -2, -1), (c > 1.5) * hinge(-t, -1.5)[0], (c < 0) * hinge(-t, -1)[0]]
    else:
        need = np.maximum(-lead, 0) + 1
        rate = need / np.maximum(T, 1)
        r = np.minimum(rate, 9)
        out += [np.minimum(need, 600) / 100, *hinge(-np.minimum(need, 600) / 100, -1, -.4), t, *hinge(-t, -1, -.4), r, *hinge(r, 2, 3, 4.5, 6), (w >= 6) * np.minimum(r, 6), (w >= 6) * hinge(r, 4)[0]]
    return np.stack(out, -1)


def poisson(X, y, wt, off=0., ridge=3., rounds=12):
    b = np.zeros(X.shape[1])
    b[0] = np.log(np.average(y, weights=wt))
    R = ridge * np.eye(len(b))
    R[0, 0] = 1e-6
    for _ in range(rounds):
        mu = np.exp(np.clip(X @ b + off, -9, 4))
        A = (X * (wt * mu)[:, None]).T @ X + R
        b = b + np.clip(np.linalg.solve(A, X.T @ (wt * (y - mu)) - R @ b), -1.5, 1.5)
    return b


def logistic(X, y, wt, ridge=3., rounds=25):
    b = np.zeros(X.shape[1])
    R = ridge * np.eye(len(b))
    R[0, 0] = 1e-6
    b[0] = np.log(max(np.average(y, weights=wt), 1e-5))
    for _ in range(rounds):
        q = 1 / (1 + np.exp(-np.clip(X @ b, -15, 15)))
        A = (X * (wt * q * (1 - q) + 1e-9)[:, None]).T @ X + R
        b = b + np.clip(np.linalg.solve(A, X.T @ (wt * (y - q)) - R @ b), -1.5, 1.5)
    return b


def calls(p, lead, w, T):
    """What a declaration depends on."""
    lead, w, T = np.broadcast_arrays(np.asarray(lead, float), np.asarray(w, float), np.asarray(T, float))
    L, t = np.clip(lead / 100, -4, 8), np.minimum(T, 400) / 100
    cut = {0: (4, 5, 6), 1: (0, 1, 2, 3), 2: (1, 2, 3, 4)}[p]
    par = t * 2.6 + .6                         # a target about as far off as the overs allow
    return np.stack([np.ones(L.shape), w / 5, (w >= 8) * 1., L, *hinge(L, *cut), t, *hinge(-t, -2, -1)] + ([np.minimum(L - par, 1), *hinge(L - par, -1, 0)] if p == 2 else []), -1)


class Clock:
    """How many overs a Test gets. A draw shows it; a result only says there were at least that many. Each country leans on all of them."""
    def __init__(self, m, wt, lean=LEAN):
        self.k = np.arange(0, LAST // 10 + 2)
        self.all = self.one(m, wt, None, 0)
        self.by = {c: self.one(m[m.country == c], wt[(m.country == c).to_numpy()], self.all, lean) for c in m.country.unique()}

    def one(self, m, wt, prior, lean):
        b, drawn = np.minimum(m.n.to_numpy() // 10, self.k[-1]), (m.end == 1).to_numpy()
        ends = np.bincount(b[drawn], wt[drawn], len(self.k))
        there = np.bincount(b, wt, len(self.k))[::-1].cumsum()[::-1]
        if prior is None:
            hz = (ends + .02) / (there + 1)
        else:
            hz = (ends + lean * prior * there / max(there[0], 1)) / (there + lean * there / max(there[0], 1) + 1e-9)
            hz = np.where(there > 0, hz, prior)
        hz[-1] = 1
        return hz

    def left(self, country, t):
        """Overs left from now: ten equally likely answers for each state, shape (len(t), 10)."""
        out = np.empty((len(t), 10))
        cs = np.asarray(country)
        for c in np.unique(cs):
            hz = self.by.get(c, self.all)
            j = np.flatnonzero(cs == c)
            for b in np.unique(t[j] // 10):
                i = j[t[j] // 10 == b]
                b = min(int(b), self.k[-1])
                alive = np.r_[1, np.cumprod(1 - hz[b:])]
                q = 1 - alive                                              # chance that time is up by the end of each ten
                at = np.interp((np.arange(10) + .5) / 10, q, np.arange(len(q)) * 10. + b * 10)
                out[i] = np.maximum(at[None, :] - t[i, None], .5)
        return np.minimum(out, LAST - 1)


def pmf_table(size=8.):
    """Runs in an over as steps along the grid, for average runs of 0.3 to 9: (100, steps). A negative binomial, whole runs split between grid points."""
    from scipy.stats import nbinom
    mu = np.linspace(.3, 9, 100)
    r = np.arange(0, 25)
    P = nbinom.pmf(r[None], size, size / (size + mu[:, None]))
    P /= P.sum(1, keepdims=True)
    K = np.zeros((100, 24 // STEP + 2))
    for x in r:
        a, f = divmod(x, STEP)
        K[:, a] += P[:, x] * (1 - f / STEP)
        K[:, a + 1] += P[:, x] * f / STEP
    return K.astype('f4')


class Overs:
    """Step 1, fitted on the Tests given (o: states, m: matches), counting recent ones more."""
    def __init__(self, o, m, year, half=HALF):
        age = year - m.date.str[:4].astype(int).to_numpy()
        self.wm = .5 ** (age / half)
        self.clock = Clock(m, self.wm)
        o = o[o.mid.isin(m.mid)]
        wt = o.mid.map(dict(zip(m.mid, self.wm))).to_numpy()
        T = overs_left(o, m, self.clock)
        self.wk, self.rn, self.dec = {}, {}, {}
        edge = np.where(o.side == 0, 1, -1) * o.mid.map(dict(zip(m.mid, m.edge))).to_numpy()
        self.off = {}
        ew, er = np.zeros(len(o)), np.zeros(len(o))
        for p in range(4):
            i = (o.inn == p).to_numpy()
            X = features(p, o['lead'][i], o.wkts[i], T[i])
            size = np.minimum(o.balls[i] / 6, 1.2).to_numpy()
            self.wk[p] = poisson(X, o.k[i].to_numpy(), wt[i], np.log(size))
            self.rn[p] = poisson(X, o.r[i].to_numpy(), wt[i], np.log(size), 10.)
            ew[i], er[i] = np.exp(X @ self.wk[p] + np.log(size)), np.exp(X @ self.rn[p] + np.log(size))
            if p < 3:
                gone = (o['last'][i] & ~o.over_match[i] & (o.wkts[i] + o.k[i] < 10)).to_numpy()
                full = (o.wkts[i] + o.k[i] < 10).to_numpy()
                lead = (o['lead'][i] + o.r[i]).to_numpy()[full]
                self.dec[p] = logistic(calls(p, lead, (o.wkts[i] + o.k[i]).to_numpy()[full], T[i][full] - 1), gone[full], wt[i][full])
        a = np.sum(wt * edge * (o.k.to_numpy() - ew)) / np.sum(wt * edge ** 2 * ew), np.sum(wt * edge * (o.r.to_numpy() - er)) / np.sum(wt * edge ** 2 * er)
        self.edge = a[1] - a[0]                      # log runs a wicket for one unit of rating edge
        self.batting(o, wt)
        end2 = o[(o.inn == 1) & o['last'] & ~o.over_match]
        far = end2[(end2['lead'] + end2.r) <= -200]
        again = far.mid.isin(o[(o.inn == 2) & o.follow].mid)
        self.enforce = float(np.average(again, weights=far.mid.map(dict(zip(m.mid, self.wm))))) if len(far) else .6

        r = pd.DataFrame(dict(mid=o.mid.to_numpy(), r=o.r.to_numpy(), er=er, k=o.k.to_numpy(), ew=ew)).groupby('mid').sum().reindex(m.mid)
        self.seen = pd.DataFrame(dict(venue=m.venue.to_numpy(), country=m.country.to_numpy(), wt=self.wm, rpw=np.log(r.r / r.er).to_numpy() - np.log((r.k + 3) / (r.ew + 3)).to_numpy(), speed=np.log(r.r / r.er).to_numpy()))

    def batting(self, o, wt):
        """Runs still to come in the innings for a better set of men left, and for two settled at the crease, from innings that were bowled out."""
        g = o.groupby(['mid', 'inn'])
        total, down = g.r.transform('sum'), g.k.transform('sum')
        i = (down >= 10).to_numpy()
        self.usual = {c: o.groupby('wkts')[c].mean() for c in ('left', 'set')}
        X = np.column_stack([(o.wkts[i] == k) * 1. for k in range(10)] + [(o.inn[i] == p) * 1. for p in range(1, 4)] + [o['lead'][i].clip(-300, 300) / 100] + [(o[c] - o.wkts.map(self.usual[c]))[i] for c in ('left', 'set')])
        y = (total - o.score)[i].to_numpy()
        A = (X * wt[i][:, None]).T
        self.more = np.linalg.solve(A @ X + 1e-6 * np.eye(X.shape[1]), A @ y)[-2:]

    def shift(self, o):
        """The same, as runs on the lead. In a chase never more than a third of what is needed."""
        x = sum(g * (o[c] - o.wkts.map(self.usual[c])) for g, c in zip(self.more, ('left', 'set'))).to_numpy()
        cap = np.where(o.inn == 3, np.maximum(-o['lead'], 0) / 3, 200)
        return np.clip(x, -cap, cap)

    def ground(self, now, mids, lean=(6., 4.)):
        """Log runs a wicket and log scoring rate at this ground beyond the usual: the country leans on all Tests, the ground on its country."""
        S, out = self.seen, []
        for c in ('rpw', 'speed'):
            total = lambda k: ((S[c] * S.wt).groupby(S[k]).sum(), S.wt.groupby(S[k]).sum())
            a, n = total('country')
            land = a / (n + lean[0])
            a, n = total('venue')
            v = {}
            for x in now.itertuples():
                l = land.get(x.country, 0.)
                v[x.Index] = (a.get(x.venue, 0.) + lean[1] * l) / (n.get(x.venue, 0.) + lean[1])
            out.append(mids.map(v).to_numpy())
        return out

    def expected(self, o, T):
        """Wickets and runs such positions usually bring in the over."""
        ew, er = np.zeros(len(o)), np.zeros(len(o))
        for p in range(4):
            i = (o.inn == p).to_numpy()
            X = features(p, o['lead'][i], o.wkts[i], T[i])
            ew[i], er[i] = np.exp(X @ self.wk[p]), np.exp(X @ self.rn[p])
        return ew, er

    def so_far(self, o, T):
        """Runs and wickets in this match before now, and what such positions usually bring."""
        ew, er = self.expected(o, T)
        c = pd.DataFrame(dict(gw=o.k.to_numpy(), ew=ew, gr=o.r.to_numpy(), er=er))
        g = c.groupby(o.mid.to_numpy())
        return {k: (g[k].cumsum() - c[k]).to_numpy() for k in c}


def overs_left(o, m, clock):
    """For fitting only: how long there was to go. Known for a draw; for a result, the average of what the clock allows."""
    n, d, c = (o.mid.map(dict(zip(m.mid, m[x]))) for x in ('n', 'end', 'country'))
    full = clock.left(m.country.to_numpy(), m.n.to_numpy()).mean(1) + m.n.to_numpy()
    full = np.where(m.end == 1, m.n, full)
    return np.maximum(o.mid.map(dict(zip(m.mid, full))).to_numpy() - o.t.to_numpy(), 1)


TABLE = pmf_table()


def backwards(M, pitch):
    """Step 2 on one kind of pitch: value[innings][overs left, side's edge, wickets, lead, (win, draw)] for the side batting."""
    n, S = len(G), TABLE.shape[1]
    V = [np.zeros((LAST, 3, 10, n, 2), 'f4') for _ in range(4)]
    for p in range(4):
        V[p][0, ..., 1] = 1
    V[3][:, :, :, G > 0] = (1, 0)
    w = np.arange(10)[:, None]
    at = np.arange(n)[:, None] + np.arange(S)[None]
    np.minimum(at, n - 1, out=at)
    flip = lambda A: np.stack([1 - A[..., 0] - A[..., 1], A[..., 1]], -1)[..., ::-1, :]        # the other side's odds at the other side's lead
    for p in (3, 2, 1, 0):
        for T in range(1, LAST):
            if T <= 40 or T % 5 == 1:                                                            # the overs' own odds barely move while there is plenty of time
                X = features(p, G[None], w, T)
                lam, mu = X @ M.wk[p], X @ M.rn[p]
                kern = []
                for e in range(3):
                    x = pitch + SCALE[e]
                    lk, mm = np.exp(lam - .67 * x), np.clip(np.exp(mu + .33 * x), .3, 9)
                    K = TABLE[np.rint((mm - .3) / 8.7 * 99).astype(int)]
                    kern.append((np.exp(-lk)[..., None], (lk * np.exp(-lk))[..., None], K))
                if p < 3:
                    q = 1 / (1 + np.exp(-np.clip(calls(p, G[None], w, T) @ M.dec[p], -15, 15)))[..., None]
            if p == 3:
                U = np.zeros((3, n, 2), 'f4')
                U[:, G == 0] = (.5, 0)                                                          # a tie: half a win each
                U[:, G > 0] = (1, 0)
            elif p == 2:
                U = flip(V[3][T - 1, ::-1, 0])
                U[:, G < 0] = 0
            elif p == 1:
                U = flip(V[2][T - 1, ::-1, 0])
                far = G <= -200
                U[:, far] = (1 - M.enforce) * U[:, far] + M.enforce * V[2][T - 1, :, 0][:, far]
            else:
                U = flip(V[1][T - 1, ::-1, 0])
            for e in range(3):
                B = np.concatenate([V[p][T - 1, e], np.repeat(U[e][None], 2, 0)])                 # wickets 0-9, then all out
                p0, p1, K = kern[e]
                near = B[:, at]                                                                  # wickets, lead, step, 2
                E = [np.einsum('wls,wlso->wlo', K, near[k:k + 10]) for k in range(3)]
                Z = p0 * E[0] + p1 * E[1] + (1 - p0 - p1) * E[2]
                if p < 3:
                    Z = (1 - q) * Z + q * U[e][None]
                V[p][T, e] = Z
            if p == 3:
                V[3][T][:, :, G > 0] = (1, 0)
    return V


def ask(V, o, T, more=0.):
    """Odds (win, draw) for each state on one kind of pitch and each of three edges, averaged over how long may be left: (states, 3, 2)."""
    out = np.zeros((len(o), 3, 2))
    L = np.clip((o['lead'].to_numpy() + more + TOP) / STEP, 0, len(G) - 1 - 1e-6)
    l0 = L.astype(int)
    lf = L - l0
    t0 = np.minimum(T.astype(int), LAST - 2)
    tf = np.minimum(T - t0, 1)
    w = o.wkts.to_numpy()
    for p in range(4):
        i = np.flatnonzero(o.inn.to_numpy() == p)
        for q in range(T.shape[1]):
            for b, fb in ((0, 1 - lf[i]), (1, lf[i])):
                for c, fc in ((0, 1 - tf[i, q]), (1, tf[i, q])):
                    for e in range(3):
                        out[i, e] += (fb * fc / T.shape[1])[:, None] * V[p][t0[i, q] + c, e, w[i], l0[i] + b]
    return out


def year(o, m, y, half=HALF):
    """Everything the correction needs for each state of year y: the odds on three pitches and three edges, how the match has gone against
    expectation, and what its ground, its country and recent Tests are like."""
    when = m.date.str[:4].astype(int)
    past, now = m[when < y], m[when == y].set_index('mid')
    M = Overs(o, past, y, half)
    s = o[o.mid.isin(now.index)].reset_index(drop=True)
    T = M.clock.left(s.mid.map(now.country).to_numpy(), s.t.to_numpy())
    more = M.shift(s)
    odds = np.stack([ask(backwards(M, x), s, T, more) for x in SCALE], 1)             # state, pitch, edge, (win, draw)
    for a in range(3):
        for b in range(3):
            s[f'w{a}{b}'], s[f'd{a}{b}'] = odds[:, a, b].T
    for k, v in M.so_far(s, T.mean(1)).items():
        s[k] = v
    s['rest'] = T.mean(1)
    for k in ('edge', 'country', 'venue'):
        s[k] = s.mid.map(now[k]).to_numpy()
    s['ground_rpw'], s['ground_speed'] = M.ground(now, s.mid)
    s['unit'] = M.edge
    return s, M


# ---------------------------------------------------------------- 3. the correction
NAMES = 'keep doubt ground edge edge_doubt sure_win draw draw_rest draw_speed draw_ground late_edge sure_draw sure_draw_rest first'.split()
START = np.array([2.4, -1.55, .75, 1.4, -1.9, 1.1, -.2, 0., .15, .1, .1, .85, -.3, .15])      # what the building years, 2005-2016, settled on
LOOSE = np.array([.7, .5, .5, .5, .6, .3, .5, 1., 1., 1., .2, .5, .8, .3])                    # how far each may drift from its start


def shares(mean, sd):
    """How a bell curve splits between the three kinds of pitch (or edge) in SCALE, straight lines between them."""
    c = [sd * norm.pdf((mean - a) / sd) + (mean - a) * norm.cdf((mean - a) / sd) for a in SCALE]
    up = (c[0] - c[1]) / SCALE[2], (c[1] - c[2]) / SCALE[2]
    return np.stack([1 - up[0], up[0] - up[1], up[1]], -1)


def ready(s):
    """The columns the correction uses, as arrays."""
    D = {k: s[k].to_numpy() for k in ('gr', 'er', 'gw', 'ew', 'ground_rpw', 'ground_speed', 'edge', 'unit')}
    D['odds'] = np.stack([np.stack([np.stack([s[f'w{a}{b}'], s[f'd{a}{b}']], -1) for b in range(3)], 1) for a in range(3)], 1)
    return dict(D, first=(s.side == 0).to_numpy(), rest=s.rest.to_numpy() / 400)


def odds(t, D):
    """(first side wins, draw, second side wins) for each state."""
    k = np.exp(t[0])
    pull = k / (k + D['ew'])
    pitch = np.log((D['gr'] + 32 * k) / (D['er'] + 32 * k)) - np.log((D['gw'] + k) / (D['ew'] + k)) + t[2] * D['ground_rpw'] * pull
    a = shares(pitch, np.exp(t[1]) * np.sqrt(pull) + 1e-3)
    b = shares(t[3] * np.where(D['first'], 1, -1) * D['edge'] * D['unit'], np.full(len(pull), np.exp(t[4])))
    win, draw = np.einsum('na,nb,nabo->no', a, b, D['odds']).T
    lose = 1 - win - draw
    P = np.stack([np.where(D['first'], win, lose), draw, np.where(D['first'], lose, win)], 1).clip(1.5e-3)
    P /= P.sum(1, keepdims=True)
    speed = np.log((D['gr'] + 60) / (D['er'] + 60))
    x = t[6] + t[7] * (D['rest'] - .4) + t[8] * speed + t[9] * D['ground_speed'] + (t[11] + t[12] * D['rest']) * np.log(P[:, 1] / (1 - P[:, 1]))
    w = t[5] * np.log(P[:, 0] / P[:, 2]) + (t[10] * D['edge'] + 2 * t[13]) * D['rest']
    d, w = 1 / (1 + np.exp(-x)), 1 / (1 + np.exp(-w))
    return np.stack([(1 - d) * w, d, (1 - d) * (1 - w)], 1)


def learn(s, y, start=None):
    """The correction for year y from states of earlier years (each forecast from years before it). Every fourth over, recent Tests counting more."""
    s = s[s.t % 4 == 1]
    D, end = ready(s), s.end.to_numpy()
    wt = .5 ** ((y - 1 - s.date.str[:4].astype(int).to_numpy()) / HALF) / s.groupby('mid').t.transform('size').to_numpy()
    i = np.arange(len(s))
    f = lambda t: -np.sum(wt * np.log(odds(t, D)[i, end].clip(1e-3))) + .5 * np.sum(((t - START) / LOOSE) ** 2)
    return minimize(f, START if start is None else start, method='L-BFGS-B', options=dict(maxiter=40)).x
