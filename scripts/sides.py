"""How strong was every side, match by match? A rating that moves, for Tests, ODIs, T20Is and eleven T20 leagues.

    python scripts/heavy.py scripts/sides.py            # after sides_data.py

Every side has a hidden strength that drifts from match to match. Before a match its odds come from the two strengths, the home edge (one for
the game, one more for each country), and the records of the men picked. After the match both strengths move, by how much the result and its
margin differed from what was expected (a Kalman filter). Settings were chosen on the years before FINAL; sides_check.py has the test.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wins  # noqa: E402
from wins import Table, value  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / '.refresh' / 'sides'
FORMATS = {'TEST': ('TEST', ['TEST']), 'ODI': ('ODI', ['ODI']), 'T20I': ('T20', ['T20I']), 'LEAGUES': ('T20', 'IPL BBL PSL CPL NTB SMA SAT ILT MLC BPL LPL'.split())}
# elevens: matches' worth of an unknown man in every record, and the years in which a record halves. The rest: kalman().
SET = {'TEST': dict(elevens=(6, 4), q=.0267, r=8.11, p0=.0073, w=.834, beta=.843, vb=.0065, h0=.0916, vh=.0008, new=-.268, join=.868),
       'ODI': dict(elevens=(12, 2), q=.0021, r=.141, p0=.0107, w=.747, beta=.273, vb=.0031, h0=.208, vh=.0018, new=-.635, join=2.53),
       'T20I': dict(elevens=(25, 4), q=.0693, r=.958, p0=.007, w=.904, beta=.673, vb=.0831, h0=.0135, vh=.105, new=-1.377, join=.896),
       'LEAGUES': dict(elevens=(25, 2), q=.0009, r=.47, p0=.232, w=.72, beta=1.205, vb=.0047, h0=.0828, vh=.0008, back=.984, new=-.0145, join=.134)}
ELO = {'TEST': dict(K=33.4, home=83.1, new=-379), 'ODI': dict(K=36.1, home=102.8, new=-728), 'T20I': dict(K=114.6, home=32, new=-815), 'LEAGUES': dict(K=43.4, home=79, new=-123)}
FINAL = {'TEST': 2021, 'ODI': 2021, 'T20I': 2023, 'LEAGUES': 2021}          # the years kept for one last look

SAME = {'Royal Challengers Bengaluru': 'Royal Challengers Bangalore', 'Kings XI Punjab': 'Punjab Kings', 'Delhi Daredevils': 'Delhi Capitals', 'Rising Pune Supergiants': 'Rising Pune Supergiant'}


class Games:
    """One format's matches in order of play: sides, result, margin (as a share of a win) and who played."""

    def __init__(self, name, until=9999):
        table, comps = FORMATS[name]
        wins.DATA = DATA
        T = Table(table)
        self.name = name
        V = value(T, price=(T.m.year < FINAL[name]).to_numpy())                 # what a margin is worth: from the earlier years only
        o = T.order
        back = np.empty(T.M, int)
        back[o] = np.arange(T.M)
        m = T.m.iloc[o].reset_index(drop=True)
        m['country'] = hosts(m)
        self.M, self.m = T.M, m
        name = lambda s: s.map(lambda t: SAME.get(t, t))
        both = pd.concat([m.comp + '|' + name(m.t0), m.comp + '|' + name(m.t1)])
        code, self.teams = pd.factorize(both)
        self.a, self.b = code[:T.M], code[T.M:]
        self.day = (pd.to_datetime(m.date) - pd.Timestamp('1877-01-01')).dt.days.to_numpy()
        self.year, self.res = m.year.to_numpy(), m.res.to_numpy()
        self.z = V['z'][o]
        self.comp, self.comps = pd.factorize(m.comp)
        self.land, self.lands = pd.factorize(m.country)
        self.home = self.grounds()
        # what each man did, before allowing for who he played against
        x = T.x[['m', 'side', 'pid']].copy()
        key, c = x.m.to_numpy() * T.P + T.x.p.to_numpy(), 0
        for d, v in ((T.b, V['ub']), (T.w, V['uw'])):
            c = c + pd.Series(v).groupby(d.m.to_numpy() * T.P + d.p.to_numpy()).sum().reindex(key).fillna(0).to_numpy()
        x['c'], x['m'] = c, back[x.m]
        x['i'], self.pids = pd.factorize(x.pid)
        x = x.sort_values(['m', 'side'])
        self.x = x
        cut = np.searchsorted(x.m * 2 + x.side, np.arange(2 * T.M + 1))
        pi, pc = x.i.to_numpy(), x.c.to_numpy()
        self.men = [(pi[cut[2 * i]:cut[2 * i + 1]], pi[cut[2 * i + 1]:cut[2 * i + 2]]) for i in range(T.M)]
        self.did = [(pc[cut[2 * i]:cut[2 * i + 1]], pc[cut[2 * i + 1]:cut[2 * i + 2]]) for i in range(T.M)]

        self.on = m.comp.isin(comps).to_numpy() & (self.year <= until)

    def only(self):
        """The matches of this format alone. Records of the men come from every T20 they played, so those are worked out before this."""
        H, i = object.__new__(Games), np.flatnonzero(self.on)
        H.name, H.M, H.m, H.keep = self.name, len(i), self.m.iloc[i].reset_index(drop=True), i
        for k in ('day', 'year', 'res', 'z', 'home'):
            setattr(H, k, getattr(self, k)[i])
        u, c = np.unique(np.r_[self.a[i], self.b[i]], return_inverse=True)
        H.teams, H.a, H.b = [self.teams[j] for j in u], c[:H.M], c[H.M:]
        u, H.comp = np.unique(self.comp[i], return_inverse=True)
        H.comps = [self.comps[j] for j in u]
        u, H.land = np.unique(self.land[i], return_inverse=True)
        H.lands = [self.lands[j] for j in u]
        first = pd.Series(np.r_[H.year, H.year]).groupby(np.r_[H.a, H.b]).min().to_numpy()
        start = pd.Series(H.year).groupby(H.comp).min().to_numpy()
        side = pd.Series(np.r_[H.comp, H.comp]).groupby(np.r_[H.a, H.b]).first().to_numpy()
        H.late = (first > start[side] + 3).astype(float)                       # sides that joined later
        return H

    def grounds(self):
        """In a league or a T20I: how much more this ground has been one side's than the other's, from matches already played."""
        m = self.m
        out = (m.country == m.t0).to_numpy(float) - (m.country == m.t1).to_numpy(float)
        g = pd.factorize(m.venue.str.split(',').str[0])[0]
        seen, last = {}, {}
        for i in range(self.M):
            if m.comp[i] in ('T20I', 'ODI', 'TEST'):
                continue
            v = []
            for t in (self.a[i], self.b[i]):
                h = last.setdefault(t, [])
                v.append(sum(k == g[i] for k in h[-20:]) / (len(h[-20:]) + 3))
                h.append(g[i])
            out[i] = v[0] - v[1]
        return out


def hosts(m):
    """The country of a ground nobody has placed: the side that played most of the internationals there, if it played in at least 60% of them."""
    out = m.country.copy()
    n = m[m.comp.isin(['T20I', 'ODI', 'TEST']) & (m.country == '')]
    for v, g in n.groupby('venue'):
        c = pd.concat([g.t0, g.t1]).value_counts()
        if c.iloc[0] >= .6 * len(g) and len(g) >= 3:
            out[g.index] = c.index[0]
    return out


def eleven(G, K=12., half=6., debut=-.02):
    """Before each match: how much better one eleven's records are than the other's. A man's record fades (half: years) and is pulled to a newcomer's."""
    n, s, when = np.zeros(len(G.pids)), np.zeros(len(G.pids)), np.zeros(len(G.pids))
    out, fade = np.zeros(G.M), np.log(2) / (half * 365.25)
    lev = np.zeros((G.M, 2))
    for i in range(G.M):
        t, r = G.day[i], []
        for p in G.men[i]:
            f = np.exp(-fade * (t - when[p]))
            n[p] *= f
            s[p] *= f
            when[p] = t
            r.append((s[p] + K * debut) / (n[p] + K))
        q = r[0].sum(), r[1].sum()
        lev[i] = q
        for k, p in enumerate(G.men[i]):
            s[p] += G.did[i][k] + q[1 - k] / max(len(p), 1)
            n[p] += 1
    return lev[:, 0] - lev[:, 1]


def kalman(G, xi, q=.004, r=.12, p0=.05, w=.6, beta=.5, vb=.02, h0=.05, vh=.002, qh=.0, back=1., cap=9., new=0., join=1.):
    """Mean and variance of the lead before each match. State: every side, the common home edge, each country's own, and what the elevens' records are worth."""
    S, L, C = len(G.teams), len(G.lands), len(G.comps)
    N = S + L + C + 1
    m, P = np.zeros(N), np.zeros((N, N))
    d = np.arange(N)
    P[d[:S], d[:S]] = p0 * (1 + (join - 1) * G.late)
    m[:S] = new * G.late
    P[d[S:S + L], d[S:S + L]] = vh
    m[S + L:S + L + C], P[d[S + L:S + L + C], d[S + L:S + L + C]] = h0, .003
    m[-1], P[-1, -1] = beta, vb
    mu, var = np.zeros(G.M), np.zeros(G.M)
    y = w * cap * np.tanh(G.z / cap) + (1 - w) * (G.res - .5)
    t = G.day[0]
    grow = np.zeros(N)
    grow[:S], grow[S:S + L] = q, qh
    for i in range(G.M):
        dt = (G.day[i] - t) / 365.25
        if dt > 0:
            if back < 1:
                f = np.ones(N)
                f[:S] = back ** dt
                m *= f
                P *= f[:, None] * f
            P[d, d] += grow * dt
            t = G.day[i]
        k = np.array([G.a[i], G.b[i], S + G.land[i], S + L + G.comp[i], N - 1])
        h = np.array([1., -1., G.home[i], G.home[i], xi[i]])
        Ph = P[:, k] @ h
        v = h @ Ph[k]
        mu[i], var[i] = h @ m[k], v
        g = Ph / (v + r)
        m += g * (y[i] - mu[i])
        P -= np.outer(g, Ph)
    return mu, var


def elo(G, K=24., home=50., new=0.):
    r, out = new * G.late, np.zeros(G.M)
    for i in range(G.M):
        d = r[G.a[i]] - r[G.b[i]] + home * G.home[i]
        out[i] = d / 400
        s = K * (G.res[i] - 1 / (1 + 10 ** (-d / 400)))
        r[G.a[i]] += s
        r[G.b[i]] -= s
    return out


def draws(G, half=4., pull=12.):
    """How often matches were drawn lately, everywhere and in this country, on the log-odds scale."""
    L = len(G.lands)
    s, n, t = np.zeros(L), np.zeros(L), G.day[0]
    out = np.zeros((G.M, 2))
    for i in range(G.M):
        f = .5 ** ((G.day[i] - t) / 365.25 / half)
        s, n, t = s * f, n * f, G.day[i]
        a = (s.sum() + 3 * .3) / (n.sum() + 3)
        b = (s[G.land[i]] + pull * a) / (n[G.land[i]] + pull)
        out[i] = np.log(a / (1 - a)), np.log(b / (1 - b)) - np.log(a / (1 - a))
        s[G.land[i]] += G.res[i] == .5
        n[G.land[i]] += 1
    return out


def odds(c, d, D):
    """(win, draw, lose) from a lead. c: weight of the lead, then the draw's constants (none in one-day matches)."""
    if D is None:
        p = expit(c[0] * d)
        return np.c_[p, 0 * p, 1 - p]
    e = np.exp(np.clip(c[1] + D @ c[2:4], -3, 3))                                      # half the width of the draw's band
    a, b = expit(c[0] * d - e), expit(-c[0] * d - e)
    return np.c_[a, np.maximum(1 - a - b, 1e-9), b]


def loss(p, res):
    return -np.log(np.maximum(np.where(res == 1, p[:, 0], np.where(res == 0, p[:, 2], p[:, 1])), 1e-9))


def learn(d, D, res, on):
    on = on & ((res != .5) if D is None else True)
    dd, DD, rr = d[on], None if D is None else D[on], res[on]
    x0 = [1.] if D is None else [1., -.7, .5, .3]
    s = max(dd.std(), 1e-6)
    f = lambda c: loss(odds(c, dd / s, DD), rr).mean() + 1e-4 * np.sum(np.square(c))
    c = minimize(f, x0, method='BFGS' if D is not None else 'BFGS').x
    c[0] /= s
    return c


def forecast(G, d, D, years, fit_from):
    """Each year's odds, with the few constants learnt on the years before it."""
    p = np.full((G.M, 3), np.nan)
    for y in years:
        now = G.year == y
        if now.any():
            p[now] = odds(learn(d, D, G.res, (G.year >= fit_from) & (G.year < y)), d[now], None if D is None else D[now])
    return p
