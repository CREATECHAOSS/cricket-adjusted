"""World Cup 2027: how good each ODI side is likely to be six to twelve months from now, tested on matches the forecast never saw.

    python scripts/worldcup_data.py                              # first: every men's ODI as tables
    python scripts/heavy.py scripts/worldcup.py tune             # choose the settings on ODIs to 2006 (writes data/world-cup/settings.json)
    python scripts/heavy.py scripts/worldcup.py check            # the one look at 2007 on (writes data/world-cup/check.json)
    python scripts/worldcup_build.py                             # the forecast, the past World Cups and the page's data

The sum. Everything is a margin, as a share of the match's usual total, so 0.1 is about 25 runs.

1. The side. A running rating moved by each result's margin, against how good the other side was and who was at home. The longer a side
   hasn't played, the less sure the rating and the more the next result moves it.
2. The men. Each man's runs and wickets against the match, in the same units, on top of what the opposition was worth; older matches count
   for less and he is pulled towards his side's level. The likely eleven is who has been picked lately, each man counted by how often.
3. The forecast. Both of those, the bare results rating (Elo) and home advantage go into a chance of winning. Their weights are fitted only
   on forecasts of earlier matches made from just as far away, so the shrinking needed months ahead is learned and not assumed.

A forecast stands on 1 January or 1 July and covers matches 6 to 12 months later. Each ODI is forecast once.
"""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / '.refresh' / 'worldcup', ROOT / 'data' / 'world-cup'
FULL = {'Australia', 'England', 'India', 'Pakistan', 'New Zealand', 'South Africa', 'West Indies', 'Sri Lanka', 'Zimbabwe', 'Bangladesh', 'Afghanistan', 'Ireland'}
START = dict(q=.004, v0=.03, new=-.35, home=.08, vnew=.03, eloFast=1., half=1500., pull=15., pick=200., eloK=20., eloHome=60., eloNew=-200.)
NOISE = .30 ** 2                              # one match's luck in margin, squared
KNOWN = 8                                     # both sides need this many earlier ODIs for the match to count in the test


def load(until='2006-12-31'):
    m, x = pd.read_parquet(DATA / 'match.parquet'), pd.read_parquet(DATA / 'man.parquet')
    m = m[m.date <= until].reset_index(drop=True)
    m['day'] = pd.to_datetime(m.date).to_numpy().astype('datetime64[D]').astype(int)
    x = x[x.mk.isin(m.mk)]
    men = [([], []) for _ in range(len(m))]
    at = dict(zip(m.mk, range(len(m))))
    for mk, s, p, a, b in zip(x.mk, x.side, x.pid, x.bat, x.bowl):
        men[at[mk]][s].append((p, a, b))
    return m, men


class World:
    """What is known on a day. Fed matches in order; read at any time."""

    def __init__(self, S):
        self.S, self.R, self.v, self.seen, self.n = S, {}, {}, {}, defaultdict(int)
        self.E, self.V, self.pick, self.last = {}, {}, defaultdict(dict), {}
        self.book_day = {}

    def side(self, t):
        if t not in self.R:
            old = t in ('Australia', 'England', 'India', 'Pakistan', 'New Zealand', 'South Africa', 'West Indies')          # Test sides when ODIs began, or on return
            self.R[t], self.v[t], self.E[t] = 0. if old else self.S['new'], self.S['v0'] if old else self.S['vnew'], 0. if old else self.S['eloNew']
        return self.R[t]

    def add(self, day, t, res, margin, home, men):
        S = self.S
        for s in t:
            self.side(s)
            self.v[s] = max(self.v[s], min(self.v[s] + S['q'] * (day - self.seen.get(s, day)) / 365, S['v0']))
            self.seen[s] = day
        for s, k in ((0, 1), (1, -1)):                                     # the men first, against what was thought before the match
            a, b = t[s], t[1 - s]
            for p in [p for p, *_ in men[s]]:
                self.last[p] = (day, a)
            lift, own = (self.R[b] - k * home * S['home']) / 11, self.R[a] / 11
            if res == res:
                for p, bat, bowl in men[s]:
                    c = self.V.get(p) or [0., 0., 0., day, own]
                    f = .5 ** ((day - c[3]) / S['half'])
                    self.V[p] = [c[0] * f + 2 * bat + lift / 2, c[1] * f + 2 * bowl + lift / 2, c[2] * f + 1, day, own]
            book = self.pick[a]
            f = .5 ** ((day - self.book_day.get(a, day)) / S['pick'])
            f *= .5 ** (1 / 25)                                            # a side that plays a lot forgets a little by matches too
            for p in list(book):
                book[p] *= f
                if book[p] < .01:
                    del book[p]
            for p, *_ in men[s]:
                book[p] = book.get(p, 0) + 1
            self.book_day[a] = day
            self.n[a] += 1
        if res != res:
            return
        a, b = t
        got = margin - (self.R[a] - self.R[b] + home * S['home'])
        tot = self.v[a] + self.v[b] + NOISE
        self.R[a] += self.v[a] / tot * got
        self.R[b] -= self.v[b] / tot * got
        self.v[a], self.v[b] = self.v[a] * (1 - self.v[a] / tot), self.v[b] * (1 - self.v[b] / tot)
        p = 1 / (1 + 10 ** (-(self.E[a] - self.E[b] + home * S['eloHome']) / 400))
        for s, k in ((a, 1), (b, -1)):
            self.E[s] += k * S['eloK'] * (S['eloFast'] if self.n[s] <= 20 else 1) * (res - p)

    def man(self, p, side):
        """(batting, bowling): his worth a match, pulled to an even share of his side's level."""
        own, K = self.R.get(side, self.S['new']) / 22, self.S['pull']
        c = self.V.get(p, [0., 0., 0., 0, 0.])
        return (c[0] + K * own) / (c[2] + K), (c[1] + K * own) / (c[2] + K)

    def eleven(self, side):
        """Who is likely to play, each with his chance of it: 11 men's worth in all."""
        book = self.pick.get(side)
        if not book:
            return {}
        k = sorted(book.items(), key=lambda q: (-q[1], q[0]))
        w = np.array([q[1] for q in k])
        lo, hi = 0., 1e4
        for _ in range(50):                                                # scaled so the chances add to 11 with none above .95
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if np.minimum(w * mid, .95).sum() < 11 else (lo, mid)
        return dict(zip([q[0] for q in k], np.minimum(w * hi, .95)))

    def men(self, side):
        e = self.eleven(side)
        return sum(w * sum(self.man(p, side)) for p, w in e.items()) + max(0, 11 - sum(e.values())) * self.side(side) / 11

    def see(self, side):
        """The three numbers a forecast uses: side, men, Elo (in the same sort of size)."""
        return self.side(side), self.men(side), self.E[side] / 700


def fit(X, y, ridge=1.):
    """Chance of winning = 1 / (1 + exp(-Xb)); no constant, because which side is named first means nothing."""
    b = np.zeros(X.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-X @ b))
        step = np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + ridge * np.eye(len(b)), X.T @ (y - p) - ridge * b)
        b += step
        if abs(step).max() < 1e-7:
            break
    return b


def origins(first=1975, last=2026):
    return [(f'{y}-{a}', f'{y + k}-{b}', f'{y + k2}-{c}') for y in range(first, last + 1) for a, k, b, k2, c in (('01-01', 0, '07-01', 1, '01-01'), ('07-01', 1, '01-01', 1, '07-01'))]


def quarters(first=1975, last=2026):
    """The same from close up: standing on the first day of a quarter, that quarter's matches."""
    d = [f'{y}-{q}' for y in range(first, last + 2) for q in ('01-01', '04-01', '07-01', '10-01')]
    return [(a, a, b) for a, b in zip(d, d[1:])]


def ahead(m, men, S, when=origins):
    """Every match as it looked 6 to 12 months before (or, with quarters, up to three): the three differences and home."""
    W, rows, at = World(S), [], 0
    dates = m.date.to_numpy()
    for o, a, b in when(1974, int(dates[-1][:4])):
        end = np.searchsorted(dates, o)
        for i in range(at, end):
            W.add(DAY[i], (T0[i], T1[i]), RES[i], MAR[i], HOM[i], men[i])
        at = max(at, end)
        lo, hi = np.searchsorted(dates, a), np.searchsorted(dates, b)
        known = {}
        for i in range(lo, hi):
            t = T0[i], T1[i]
            if RES[i] != RES[i] or min(W.n[t[0]], W.n[t[1]]) < KNOWN:
                continue
            for s in t:
                if s not in known:
                    known[s] = W.see(s)
            rows.append((i, o, *(p - q for p, q in zip(known[t[0]], known[t[1]])), HOM[i], RES[i]))
    return pd.DataFrame(rows, columns='i origin side men elo home y'.split())


def arrays(m):
    global DAY, T0, T1, RES, MAR, HOM
    DAY, T0, T1, RES, MAR, HOM = m.day.tolist(), m.t0.tolist(), m.t1.tolist(), m.res.tolist(), m.margin.tolist(), m.home.tolist()


SETS = {'elo': ['elo', 'home'], 'side': ['side', 'home'], 'men': ['men', 'home'], 'side+men': ['side', 'men', 'home'], 'all': ['side', 'men', 'elo', 'home']}


def walk(F, dates, cols, since='1983-01-01'):
    """Each half-year forecast with weights fitted on forecasts whose matches were over before the day it stands on."""
    p = np.full(len(F), np.nan)
    d = dates[F.i.to_numpy()]
    X, y = F[cols].to_numpy(float), F.y.to_numpy()
    for o in sorted(set(F.origin)):
        if o < since:
            continue
        old, now = d < o, (F.origin == o).to_numpy()
        if old.sum() >= 60:
            p[now] = 1 / (1 + np.exp(-X[now] @ fit(X[old], y[old])))
    return p


def loss(p, y):
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def tune():
    m, men = load()
    arrays(m)
    dates = m.date.to_numpy()

    def score(S, sets):
        F = ahead(m, men, S)
        return {k: float(np.nanmean(loss(walk(F, dates, SETS[k]), F.y.to_numpy()))) for k in sets}, F
    S = dict(START)
    grid = {'elo': dict(eloK=[8, 12, 16, 20, 28, 40], eloHome=[30, 60, 90, 120], eloNew=[-700, -550, -400, -300, -200], eloFast=[1., 2., 3.]),
            'side': dict(q=[.0005, .001, .002, .004, .008], v0=[.008, .015, .03, .06], vnew=[.01, .03, .06, .12], new=[-1.2, -1., -.8, -.6, -.45, -.35], home=[.04, .08, .12, .16]),
            'side+men': dict(half=[500., 1000., 1500., 2500., 5000.], pull=[1., 2., 3., 5., 10., 15., 25., 40., 80.], pick=[30., 60., 90., 120., 200., 400.])}
    for which, g in grid.items():
        best = score(S, [which])[0][which]
        for turn in range(2):
            for k, vs in g.items():
                for v in vs:
                    if v != S[k]:
                        l = score({**S, k: v}, [which])[0][which]
                        if l < best - 1e-5:
                            best, S = l, {**S, k: v}
        print(which, round(best, 5), {k: S[k] for k in g}, flush=True)
    s, F = score(S, SETS)
    y, n = F.y.to_numpy(), np.isfinite(walk(F, dates, SETS['elo'])).sum()
    print(n, 'matches', {k: round(v, 4) for k, v in s.items()}, 'even', .6931)
    for a, b in ((1983, 1992), (1993, 1999), (2000, 2006)):
        k = [(a <= int(q[:4]) <= b) for q in dates[F.i]]
        print(a, b, {c: round(float(np.nanmean(loss(walk(F, dates, SETS[c]), y)[k])), 4) for c in SETS})
    for c in ('elo', 'all'):
        print(c, dict(zip(SETS[c], np.round(fit(F[SETS[c]].to_numpy(float), y), 3))))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'settings.json').write_text(json.dumps(S, indent=1) + '\n', encoding='utf-8')


def spread(F, p, t0, t1):
    """How far a side's true chances stray, for a whole half-year at a time, from what was forecast (a standard deviation, on the scale of
    log odds). Seen in how often the surprises of one side in one half-year go the same way, over different opponents."""
    r, w = F.y.to_numpy() - p, p * (1 - p)
    up = down = 0.
    by = defaultdict(list)
    for j, (i, o) in enumerate(zip(F.i, F.origin)):
        if p[j] == p[j]:
            by[t0[i], o].append((r[j], w[j], t1[i]))
            by[t1[i], o].append((-r[j], w[j], t0[i]))
    for v in by.values():
        for a in range(len(v)):
            for b in range(a):
                if v[a][2] != v[b][2]:
                    up, down = up + v[a][0] * v[b][0], down + v[a][1] * v[b][1]
    return float(np.sqrt(max(up / down, 0)))


def judge(first, last, until):
    """The test, on matches from `first` to `last`. See RULE."""
    S = json.loads((OUT / 'settings.json').read_text())
    m, men = load(until)
    arrays(m)
    dates, full = m.date.to_numpy(), np.array([a in FULL and b in FULL for a, b in zip(T0, T1)])
    out = {}
    for name, when in (('ahead', origins), ('close', quarters)):
        F = ahead(m, men, S, when)
        y, d = F.y.to_numpy(), dates[F.i.to_numpy()]
        k = (d >= first) & (d <= last)
        P = {'even': np.full(len(y), .5), **{c: walk(F, dates, v) for c, v in {**SETS, 'side+elo': ['side', 'elo', 'home']}.items()}}
        L = {c: loss(p, y) for c, p in P.items()}
        _, block = np.unique(np.array([q[:4] + 'ab'[q[5:7] > '06'] for q in d])[k], return_inverse=True)
        pick = np.random.default_rng(2027).multinomial(block.max() + 1, np.full(block.max() + 1, 1 / (block.max() + 1)), 10000)
        n = np.bincount(block)

        def gap(a, b):
            """How much lower a's loss is than b's a match, its 90% range over resampled half-years, and how often it is lower."""
            g = np.bincount(block, (L[b] - L[a])[k])
            q = pick @ g / (pick @ n)
            return [round(float(v), 4) for v in (g.sum() / n.sum(), *np.quantile(q, [.05, .95]), (q > 0).mean())]
        mid = f'{(int(first[:4]) + int(last[:4])) // 2 + 1}-01-01'
        lo = np.log(P['all'] / (1 - P['all']))[k]
        slope = float(fit(lo[:, None], y[k], 0.)[0])
        bins = []
        fav, won = np.maximum(P['all'], 1 - P['all'])[k], np.where(P['all'] >= .5, y, 1 - y)[k]
        for a, b in ((.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1.01)):
            z = (fav >= a) & (fav < b)
            bins.append([a, min(b, 1), int(z.sum()), round(float(fav[z].mean()), 3), round(float(won[z].mean()), 3)] if z.any() else [a, min(b, 1), 0, None, None])
        mean = lambda z: {c: round(float(v[z].mean()), 4) for c, v in L.items()}
        out[name] = dict(n=int(k.sum()), loss=mean(k), right={c: round(float(np.where(p[k] == .5, .5, (p[k] > .5) == (y[k] > .5)).mean()), 4) for c, p in P.items()},
                         vs_elo=gap('all', 'elo'), vs_even=gap('all', 'even'), men=gap('all', 'side+elo'), early=mean(k & (d < mid)), late=mean(k & (d >= mid)), split=mid[:4],
                         full=dict(n=int((k & full[F.i]).sum()), **mean(k & full[F.i])), slope=round(slope, 3), bins=bins, spread=round(spread(F[k], P['all'][k], T0, T1), 3))
    a = out['ahead']
    out['rule'] = dict(elo=a['vs_elo'][0] > 0 and a['vs_elo'][3] >= .9, even=a['vs_even'][0] > 0 and a['vs_even'][3] >= .9,
                       halves=a['early']['all'] < a['early']['elo'] and a['late']['all'] < a['late']['elo'], honest=.8 <= a['slope'] <= 1.25, men=a['men'][0] > 0 and a['men'][3] >= .9)
    out['passed'] = all(out['rule'][k] for k in ('elo', 'even', 'halves', 'honest'))
    out.update(first=first, last=last)
    return out


# The rule, written and committed before any forecast of a match from 2007 on had been scored.
RULE = """
Matches from 1 January 2007, each forecast 6 to 12 months before, both sides with at least 8 earlier ODIs. Log loss a match. The page is published if
  1. the forecast beats the results-only rating (Elo, tuned on the same early matches), and does so in at least 90% of 10,000 resamples of half-years;
  2. it beats equal chances the same way;
  3. it beats Elo both in 2007-16 and in 2017-26;
  4. its odds are honest: fitted again on the new matches, its log odds need multiplying by something between 0.8 and 1.25.
Swapping men in and out goes on the page only if the men's own ratings help on top of the side's and Elo's, again in at least 90% of the resamples.
Shown but not deciding: matches forecast from close up, full members only, and the five World Cups themselves. Five winners can't prove title odds.
One look. If it fails, there is a write-up and no page.
"""


def check():
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / 'check.json'
    if f.exists():
        sys.exit('The one look has been taken: data/world-cup/check.json')
    r = judge('2007-01-01', '2026-12-31', '2026-12-31')
    f.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(r))


if __name__ == '__main__':
    dict(tune=tune, check=check, rehearse=lambda: print(json.dumps(judge('1993-01-01', '2006-12-31', '2006-12-31'))))[sys.argv[1]]()
