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


def eleven(G, K=12., half=6., debut=-.02, both=False):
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
    return lev if both else lev[:, 0] - lev[:, 1]


def kalman(G, xi, q=.004, r=.12, p0=.05, w=.6, beta=.5, vb=.02, h0=.05, vh=.002, qh=.0, back=1., cap=9., new=0., join=1., see=None):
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
        if see:
            see(i, m, P)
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


# ---- what the page shows (only the groups that passed sides_check.py) ----

TOP, KNOWN = 8, 20                                                                      # an ODI side is set against the average of the eight strongest; it is ranked after 20 matches
SHOWN = {'ODI': 1980, 'LEAGUES': 2011}                                                  # odds beforehand exist from here on


def track(name):
    """Run the rating over every match, keeping what a page needs: odds beforehand, and each side's strength with its doubt."""
    s = dict(SET[name])
    F = Games(name)
    lev = eleven(F, *s.pop('elevens'), both=True)[F.on]
    H = F.only()
    S, L = len(H.teams), len(H.lands)
    usual, count, last = np.zeros((S, 5)), np.zeros(S, int), np.full(S, -10 ** 6)
    keep = []

    def see(i, m, P):
        for t, v in ((H.a[i], lev[i, 0]), (H.b[i], lev[i, 1])):
            usual[t] = np.r_[usual[t, 1:], v] if count[t] else v
            count[t] += 1
            last[t] = H.day[i]
        if name == 'ODI':
            k = np.flatnonzero((count >= KNOWN) & (last > H.day[i] - 730))            # still playing: a match in the last two years
        else:
            k = np.flatnonzero((count > 0) & (last > H.day[i] - 300) & np.isin(np.arange(S), np.r_[H.a[H.comp == H.comp[i]], H.b[H.comp == H.comp[i]]]))
        if len(k) < 4:
            return
        u = usual[k].mean(1)
        v = m[k] + m[-1] * u
        top = np.argsort(-v)[:TOP] if name == 'ODI' else np.arange(len(k))
        W = np.zeros((len(k), len(m)))                                                  # each side minus the average of the sides it is set against
        W[np.arange(len(k)), k] = 1
        W[:, k[top]] -= 1 / len(top)
        W[:, -1] = u - u[top].mean()
        idx = np.r_[k, len(m) - 1]
        A = W[:, idx]
        keep.append((i, k, W @ m, np.sqrt(np.einsum('ij,jk,ik->i', A, P[np.ix_(idx, idx)], A))))
        see.end = m.copy(), P.copy()

    mu, var = kalman(H, lev[:, 0] - lev[:, 1], **s, see=see)
    y = s['w'] * 9 * np.tanh(H.z / 9) + (1 - s['w']) * (H.res - .5)
    on = H.year >= SHOWN[name]
    size = float(np.sqrt(np.mean(((y - mu) ** 2 / (var + s['r']))[on])))               # the doubt, made as wide as the misses were
    c = float(learn(mu, None, H.res, H.year >= SHOWN[name] - 5)[0])
    P = forecast(H, mu, None, range(SHOWN[name], H.year.max() + 1), SHOWN[name] - (6 if name == 'ODI' else 3))
    m, V = see.end
    e = [S + L, *range(S, S + L)]
    home = {'common': [float(m[S + L]), size * float(np.sqrt(V[S + L, S + L]))]}
    if name != 'ODI':                                                                   # a league side's usual ground is home by degrees: what it is usually worth
        far = np.abs(H.home)
        home['common'] = [float(np.mean(far[far > .15])) * v for v in home['common']]
    for j, land in enumerate(H.lands):
        h = np.array([S + j, S + L]) if len(H.comps) == 1 else None
        if h is not None:
            home[land] = [float(m[h].sum()), size * float(np.sqrt(V[np.ix_(h, h)].sum()))]
    return H, P, [(i, k, v, size * d) for i, k, v, d in keep], c, home


def scored(H, i):
    """The match as a row: date, the two sides, ground, result."""
    r = H.m.iloc[i]
    return dict(d=str(r.date)[:10], a=H.teams[H.a[i]].split('|')[1], b=H.teams[H.b[i]].split('|')[1], at=r.venue.split(',')[0], land=r.country)


def upsets(H, P, n=25, comp=None):
    """The wins that were least likely beforehand."""
    ok = np.isfinite(P[:, 0]) & (H.res != .5) & np.isfinite(H.res) & (True if comp is None else H.comp == comp)
    p = np.where(H.res == 1, P[:, 0], P[:, 2])
    out = []
    for i in np.flatnonzero(ok)[np.argsort(p[ok], kind='stable')][:n]:
        r = scored(H, i)
        if H.res[i] != 1:
            r['a'], r['b'] = r['b'], r['a']
        out.append(dict(d=r['d'], won=r['a'], lost=r['b'], at=r['at'], land=r['land'], p=round(float(p[i]), 3)))
    return out


def reigns(H, keep, least=180):
    """Spells at number one, by the rating after every match. sure: the share of the spell's days on which it led by more than the doubt in both."""
    top = [(H.day[i], k[np.argsort(-v)[0]], v, d) for i, k, v, d in keep]
    out, start = [], 0
    for j in range(1, len(top) + 1):
        if j == len(top) or top[j][1] != top[start][1]:
            end = top[j][0] if j < len(top) else H.day[-1]
            days = np.diff([*[t[0] for t in top[start:j]], end])
            lead = []
            for _, _, v, d in top[start:j]:
                a, b = np.argsort(-v)[:2]
                lead.append(v[a] - v[b] > 1.645 * np.hypot(d[a], d[b]))
            if end - top[start][0] >= least:
                out.append(dict(t=H.teams[top[start][1]].split('|')[1], a=day(top[start][0]), b=day(end), days=int(end - top[start][0]),
                                sure=round(float(np.average(lead, weights=np.maximum(days, 1e-9))), 2), now=j == len(top)))
            start = j
    return sorted(out, key=lambda r: -r['days'])


def day(n):
    return str((pd.Timestamp('1877-01-01') + pd.Timedelta(days=int(n))).date())


def series(H, keep, P, gap=21, least=3):
    """Three or more meetings of two sides in one country, none more than three weeks after the last: how strong the weaker side was, and how it went."""
    at = {i: (dict(zip(k, v)), dict(zip(k, d))) for i, k, v, d in keep}
    g, out = {}, []
    for i in range(H.M):
        a, b = sorted((H.a[i], H.b[i]))
        key = (a, b, H.m.country[i])
        if key in g and H.day[i] - H.day[g[key][-1]] <= gap:
            g[key].append(i)
        else:
            if key in g:
                out.append((key, g[key]))
            g[key] = [i]
    out += list(g.items())
    rows = []
    for (a, b, land), n in out:
        done = [i for i in n if np.isfinite(H.res[i])]
        before = at.get(n[0] - 1)
        if len(done) < least or not before or a not in before[0] or b not in before[0]:
            continue
        won = sum(H.res[i] == (H.a[i] == a) for i in done if H.res[i] != .5)
        lost = sum(H.res[i] != (H.a[i] == a) for i in done if H.res[i] != .5)
        p = [P[i, 0] if H.a[i] == a else P[i, 2] for i in done if np.isfinite(P[i, 0])]
        name = lambda t: H.teams[t].split('|')[1]
        rows.append(dict(a=name(a), b=name(b), land=land, d=day(H.day[n[0]]), e=day(H.day[n[-1]]), won=int(won), lost=int(lost), tied=int(len(done) - won - lost),
                         sa=float(before[0][a]), sb=float(before[0][b]), exp=round(float(sum(p)), 2) if len(p) == len(done) else None))
    return rows


def export():
    import json
    check = json.loads((DATA.parent.parent / 'data' / 'sides' / 'check.json').read_text(encoding='utf-8'))
    out = DATA.parent.parent / 'data' / 'sides'
    write = lambda f, o: (out / f).write_text(json.dumps(o, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    r3 = lambda v: round(float(v), 3)

    assert check['ODI']['passed'] and check['LEAGUES']['passed']
    H, P, keep, c, home = track('ODI')
    short = [t.split('|')[1] for t in H.teams]
    days = np.array([H.day[i] for i, *_ in keep])
    marks = pd.date_range('1975-01-01', pd.Timestamp('1877-01-01') + pd.Timedelta(days=int(H.day[-1])) + pd.offsets.QuarterBegin(startingMonth=1), freq='QS')
    line = {}
    for q, t in enumerate(marks):
        j = np.searchsorted(days, (t - pd.Timestamp('1877-01-01')).days) - 1
        if j < 0:
            continue
        _, k, v, d = keep[j]
        for a, b, e in zip(k, v, d):
            line.setdefault(short[a], []).append([q, r3(b), r3(e)])
    peak = {}
    for i, k, v, d in keep:
        for a, b, e in zip(k, v, d):
            if short[a] not in peak or b > peak[short[a]]['v']:
                peak[short[a]] = dict(v=r3(b), e=r3(e), d=day(H.day[i]))
    won = np.isfinite(H.res)
    rec = {short[t]: [int(((H.a == t) | (H.b == t))[won].sum()), int((((H.a == t) & (H.res == 1)) | ((H.b == t) & (H.res == 0))).sum())] for t in range(len(short))}
    S = series(H, keep, P)
    strong = sorted(S, key=lambda r: -min(r['sa'], r['sb']))[:15]
    turn = []
    for r in S:
        if r['exp'] is not None:
            n = r['won'] + r['lost'] + r['tied']
            up = r['won'] - r['exp'] if r['won'] > r['lost'] else r['lost'] - (n - r['exp']) if r['lost'] > r['won'] else -9
            turn.append((up, r))
    shock = [r for up, r in sorted(turn, key=lambda x: -x[0])[:15]]
    for r in S:
        r['sa'], r['sb'] = r3(r['sa']), r3(r['sb'])
    write('odi.json', dict(from_=1975, c=r3(c), n=H.M, first=str(H.m.date[0])[:10], last=str(H.m.date.iloc[-1])[:10], line=line, peak=peak, record=rec, reigns=reigns(H, keep)[:15],
                           upsets=upsets(H, P), strong=strong, shock=shock, home={k: [r3(v[0]), r3(v[1])] for k, v in home.items() if k == 'common' or (H.m.country == k).sum() >= 60}))

    H, P, keep, c, home = track('LEAGUES')
    short = [t.split('|')[1] for t in H.teams]
    got = {}
    for i, k, v, d in keep:
        played = {H.a[i], H.b[i]}
        for a, b, e in zip(k, v, d):
            if a in played:
                got.setdefault((H.m.comp[i], str(H.m.season[i]), a), []).append((b, e, i))
    L = {}
    for comp in H.comps:
        on = (H.m.comp == comp).to_numpy()
        seasons = list(dict.fromkeys(H.m.season[on].astype(str)))
        sides = {}
        for (cc, s, a), x in got.items():
            if cc == comp and len(x) >= 5:
                won = sum(H.res[i] == (H.a[i] == a) for _, _, i in x if H.res[i] != .5 and np.isfinite(H.res[i]))
                n = sum(np.isfinite(H.res[i]) for _, _, i in x)
                sides.setdefault(short[a], []).append([seasons.index(s), r3(np.mean([t[0] for t in x])), r3(np.mean([t[1] for t in x])), int(n), int(won)])
        L[comp] = dict(n=int(on.sum()), seasons=seasons, sides=sides, upsets=upsets(H, P, 10, H.comps.index(comp)))
    write('leagues.json', dict(c=r3(c), n=H.M, last=str(H.m.date.max())[:10], home=[r3(home['common'][0]), r3(home['common'][1])], comps=L))


if __name__ == '__main__':
    export()
