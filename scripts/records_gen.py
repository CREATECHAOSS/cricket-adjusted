"""The Record Book's generator of men's cricket history (scripts/records.py uses it).

A player has a kind (batter, all-rounder, bowler), a side, an age, a true level with the bat (runs an out against the usual rate of the day) and with
the ball (wickets a match against the usual rate). Each year he plays some share of his side's matches, drawn from what men of his age, record and
share so far really did next. Newcomers fill whatever places are left in each eleven. An innings ends by a dismissal, whose chance falls once he
is in, or because the side's innings closed on him. A bowler takes up to ten wickets an innings.

    d = data('test')                    # every innings and spell on file: test, odi, t20i, ipl
    f = Fit(d, 1996)                    # everything learnt from matches up to the end of 1996
    replay(f, sims)                     # history again from the first match, over the real fixture list
    forward(f, years, sims)             # the years after the cut-off, from the men then playing
"""
import json
import re
from functools import lru_cache
from types import SimpleNamespace

import numpy as np

from career_data import ROOT, load

SCORES = np.array([0, 1, 5, 10, 20, 35, 50, 75, 100, 130, 170, 220, 300, 1e4])
AGES = np.array([0, 21, 24, 27, 30, 33, 36, 39, 99])
OPT = dict(form=.15, since=60, k=8.)
# name: (what it is, whether it is a rate). Career, year, match and innings bests are kept as the replay goes along
CAREER = ('runs', 'hundreds', 'caps', 'wickets', 'fifers', 'ducks', 'doubles', 'average', 'nohundred')
YEAR = ('yruns', 'yhundreds', 'ywickets')
ONCE = ('score', 'mruns', 'spell', 'mwickets')
KEYS = CAREER + YEAR + ONCE
BUSY = dict(test=(6, 11), odi=(10, 20), t20i=(8, 16), ipl=(30, 40))          # matches a side a year: quiet, usual, crowded
MIN_INNS = dict(test=20, odi=20, t20i=20, ipl=20)


def _ints(s):
    return [int(x) for x in re.findall(r'\d+', str(s))]


@lru_cache(None)
def data(fmt):
    """Flat arrays. Innings: who, match, runs, out. Spells: who, match, wickets. Matches: year, sides."""
    path = dict(test='tests/hist_tests_box.json', odi='white-ball/hist_odi_box.json', t20i='white-ball/wb_ml_T20I.json', ipl='white-ball/wb_ml_IPL.json')[fmt]
    d = json.loads((ROOT / 'data' / path).read_text(encoding='utf-8'))
    mc = d['match_cols']
    b, w = ({k: i for i, k in enumerate(d[f'{x}_cols'])} for x in ('bat', 'bowl'))
    year = np.array([int(r[mc.index('year')]) for r in d['matches']])
    side = np.array([(r[mc.index('t1')], r[mc.index('t2')]) for r in d['matches']])
    I, S = [], []
    for r in d['bat']:
        if fmt == 'test':
            for x in str(r[b['sc']]).split('&'):
                v = _ints(x)
                if v:
                    I.append((r[0], r[1], r[2], v[0], '*' not in x))
        else:
            I.append((r[0], r[1], r[2], r[b['runs']], r[b['outs']] > 0))
    for r in d['bowl']:
        if fmt == 'test':
            for x in str(r[w['fig']]).split(' & '):
                S.append((r[0], r[1], r[2], int(x.split('/')[0])))
        else:
            S.append((r[0], r[1], r[2], r[w['wkts']]))
    I, S = np.array(I, int), np.array(S, int)
    if fmt == 'ipl':
        born, show = np.full(len(d['players']), np.nan), list(d['players'])
        d['teams'] = [SAME.get(t, t) for t in d['teams']]
        first = [d['teams'].index(t) for t in d['teams']]
        I[:, 2], S[:, 2] = np.array(first)[I[:, 2]], np.array(first)[S[:, 2]]
        side = np.array(first)[side]
        c = load('t20i')
        age = {n: v for n, v in zip(c.names, c.born)}
        born = np.array([age.get(n, np.nan) for n in d['players']])
    else:
        c = load(fmt)
        born, show = c.born, c.show
    return SimpleNamespace(fmt=fmt, names=d['players'], show=show, teams=d['teams'], born=born, year=year, side=side, I=I, S=S, y0=int(year.min()), y1=int(year.max()))


def tally(who, val, n):
    return np.bincount(who, val, minlength=n)


def real(d, cut=9999, after=0):
    """Every record as it stood at the end of `cut`: {key: (value, player)}; ties go to whoever comes first on file."""
    P = len(d.names)
    I, S = d.I[(d.year[d.I[:, 1]] <= cut)], d.S[(d.year[d.S[:, 1]] <= cut)]
    who, m, r, o = I[:, 0], I[:, 1], I[:, 3], I[:, 4]
    out = {}
    def top(k, v, own=None):
        i = int(np.argmax(v))
        out[k] = (float(v[i]), int(own[i]) if own is not None else i)
    runs, outs, h = tally(who, r, P), tally(who, o, P), tally(who, r >= 100, P)
    pm = np.unique(np.concatenate([who * 10000 + m, S[:, 0] * 10000 + S[:, 1]]))
    top('runs', runs), top('hundreds', h), top('caps', np.bincount(pm // 10000, minlength=P))
    top('wickets', tally(S[:, 0], S[:, 3], P)), top('fifers', tally(S[:, 0], S[:, 3] >= 5, P)), top('ducks', tally(who, (r == 0) & (o > 0), P))
    top('doubles', tally(who, r >= 200, P)), top('nohundred', np.where(h == 0, runs, 0))
    top('average', np.where(tally(who, r >= 0, P) >= MIN_INNS[d.fmt], runs / np.maximum(outs, 1), 0))
    for k, w, v, g in (('yruns', who, r, d.year[m]), ('yhundreds', who, r >= 100, d.year[m]), ('ywickets', S[:, 0], S[:, 3], d.year[S[:, 1]]), ('mruns', who, r, m), ('mwickets', S[:, 0], S[:, 3], S[:, 1])):
        key, inv = np.unique(w * 10000 + g, return_inverse=True)
        top(k, np.bincount(inv, v), key // 10000)
    top('score', r, who), top('spell', S[:, 3], S[:, 0])
    return out


NODES = np.linspace(-2.5, 1.5, 81)
SAME = {'Delhi Daredevils': 'Delhi Capitals', 'Kings XI Punjab': 'Punjab Kings', 'Royal Challengers Bangalore': 'Royal Challengers Bengaluru', 'Rising Pune Supergiants': 'Rising Pune Supergiant'}


def prior(mu, lo, up):
    """Levels fall away from the commonest at different speeds: more men are far below it than far above."""
    w = np.exp(-.5 * ((NODES - mu) / np.where(NODES < mu, lo, up)) ** 2)
    return w / w.sum()


def spread(y, v):
    """(commonest level, spread below, spread above), by likelihood, from levels measured with noise."""
    L = np.exp(-.5 * (y[:, None] - NODES) ** 2 / v[:, None])
    best = (-np.inf,)
    at = (float(np.average(y, weights=1 / (v + .05))), .3, .2)
    for step in (.12, .06, .03, .015):
        while True:
            tries = [(float(np.clip(at[0] + a * step, -2, 1)), float(np.clip(at[1] + b * step, .02, 1.2)), float(np.clip(at[2] + c * step, .02, 1.2))) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
            got = max((float(np.log(L @ prior(*t) + 1e-300).sum()), t) for t in tries)
            if got[0] <= best[0] + 1e-9:
                break
            best = got
            at = got[1]
    return at


def draw(rng, mu, lo, up):
    """Levels for newcomers."""
    z = np.abs(rng.standard_normal(np.shape(mu)))
    return np.where(rng.random(np.shape(mu)) < lo / (lo + up), mu - z * lo, mu + z * up)


class Fit:
    def __init__(self, d, cut, **kw):
        self.d, self.cut, self.o = d, cut, SimpleNamespace(**{**OPT, **kw})
        P, T, E = len(d.names), len(d.teams), cut - d.y0 + 1
        I, S = d.I[d.year[d.I[:, 1]] <= cut], d.S[d.year[d.S[:, 1]] <= cut]
        self.per = 2 if d.fmt == 'test' else 1
        Mok = d.year <= cut
        self.n = np.zeros((T, E), int)
        for j in (0, 1):
            np.add.at(self.n, (d.side[Mok, j], d.year[Mok] - d.y0), 1)
        yi, ys = d.year[I[:, 1]] - d.y0, d.year[S[:, 1]] - d.y0
        made, outs = np.bincount(yi, I[:, 3], E), np.bincount(yi, I[:, 4], E)
        wk, mt = np.bincount(ys, S[:, 3], E), self.n.sum(0)
        w5 = lambda x: np.convolve(x, np.ones(5), 'same')                       # the usual rate of the day: five years round about
        self.par = np.where(w5(outs) > 0, w5(made) / np.maximum(w5(outs), 1), made.sum() / outs.sum())
        self.wpm = np.where(w5(mt) > 0, w5(wk) / np.maximum(w5(mt), 1), wk.sum() / mt.sum())    # bowlers' wickets a side a match
        self.par[-2:], self.wpm[-2:] = made[-5:].sum() / outs[-5:].sum(), wk[-5:].sum() / mt[-5:].sum()
        # who played when, for whom
        pm = np.unique(np.concatenate([I[:, :3], S[:, :3]]), axis=0)
        M = np.zeros((P, E))
        np.add.at(M, (pm[:, 0], d.year[pm[:, 1]] - d.y0), 1)
        team = np.zeros(P, int)
        o = np.argsort(d.year[pm[:, 1]], kind='stable')
        team[pm[o, 0]] = pm[o, 2]                                                # the side he last played for
        self.M, self.team, caps = M, team, M.sum(1)
        R, O, W = (np.zeros((P, E)) for _ in range(3))
        np.add.at(R, (I[:, 0], yi), I[:, 3]), np.add.at(O, (I[:, 0], yi), I[:, 4]), np.add.at(W, (S[:, 0], ys), S[:, 3])
        inn = np.bincount(I[:, 0], minlength=P)
        first = np.where(M.any(1), np.argmax(M > 0, 1), -1)
        age0 = d.y0 + first + .5 - d.born
        ok = np.isfinite(age0) & (first >= 0) & (age0 > 14) & (age0 < 48)
        self.debuts = age0[ok]
        rng = np.random.default_rng(0)
        self.born = np.where(ok, d.born, d.y0 + first + .5 - rng.choice(self.debuts, P))
        ages = d.y0 + np.arange(E)[None] + .5 - self.born[:, None]
        ab = np.clip(np.searchsorted(AGES, ages, 'right') - 1, 0, len(AGES) - 2)
        # levels: against the rate of the day, his age and (for newcomers) his side
        eO, eW = O * self.par, M * self.wpm / 11
        rel = np.where(caps > 0, W.sum(1) / np.maximum(eW.sum(1), 1e-9), 0)
        shr = (W.sum(1) + .6) / (eW.sum(1) + .6)
        self.kind = kind = np.where(shr > 1.7, 2, np.where(shr > .7, 1, 0))
        self.agef = np.ones((2, len(AGES) - 1))
        for _ in range(4):
            for q, (x, e) in enumerate(((R, eO), (W, eW))):
                f = self.agef[q][ab]
                lev = (x.sum(1) + 1) / ((e * f).sum(1) + 1)
                use = caps >= 15
                num, den = np.bincount(ab[use].ravel(), x[use].ravel(), len(AGES) - 1), np.bincount(ab[use].ravel(), (e * lev[:, None])[use].ravel(), len(AGES) - 1)
                self.agef[q] = (num + 200) / (den + 200)
        self.shape(I, R, eO, ab)
        self.levels = []
        for q, (x, e, noise) in enumerate(((R, eO, None), (W, eW, None))):
            X, Ex = x.sum(1), (e * self.agef[q][ab]).sum(1)
            amt = O if q == 0 else eW * np.maximum(rel, .3)[:, None]
            form = self.o.form ** 2 * (amt ** 2).sum(1) / np.maximum(amt.sum(1), .01) ** 2                # a good or bad year is not his level
            info = 1 / ((1.2 if q == 0 else 1.3) / np.maximum(amt.sum(1), .01) + form)
            a = SimpleNamespace(mu=np.zeros(3), lo=np.zeros(3), up=np.zeros(3), info=info)
            y = np.log((X + (12 if q == 0 else .5)) / (Ex + (15 if q == 0 else .5)))
            use = (info >= (4 if q == 0 else 1.5)) & (caps > 0)
            for k in range(3):
                g = use & (kind == k)
                a.mu[k], a.lo[k], a.up[k] = spread(y[g], 1 / info[g]) if g.sum() > 20 else (-.3 * k if q == 0 else (k - 1.5) * .8, .3, .2)
            sd = (a.lo + a.up) / 2
            res = np.where(use, y - a.mu[kind] - .8 * (a.up - a.lo)[kind], 0)
            wt = np.where(use, 1 / (sd[kind] ** 2 + 1 / np.maximum(info, .1)), 0)
            a.side = np.bincount(team, res * wt, T) / (np.bincount(team, wt, T) + 1 / .15 ** 2)
            L = np.exp(-.5 * ((y - a.side[team])[:, None] - NODES) ** 2 * np.where(caps > 0, info, 0)[:, None])
            L *= np.array([prior(a.mu[k], a.lo[k], a.up[k]) for k in range(3)])[kind]
            a.after = np.cumsum(L / L.sum(1, keepdims=True), 1)                   # what his record allows
            a.mean = (L @ NODES) / L.sum(1) + a.side[team]
            a.team = team
            self.levels.append(a)
        # wickets in an innings: how much they bunch beyond a coin tossed ten times
        g = (kind[S[:, 0]] == 2) & (caps[S[:, 0]] >= 10)
        self.bowls = [np.bincount(S[:, 0], minlength=P)[kind == k].sum() / max(caps[kind == k].sum() * self.per, 1) for k in range(3)]
        have = np.bincount(np.minimum(S[g, 3], 10), minlength=11).astype(float)
        for k in range(3, 11):                                                   # thin or empty at the top: carried on at the rate it was falling
            if have[k] < 5:
                have[k] = max(have[k] * .5, 0) + .5 * have[k - 1] * min(have[k - 1] / max(have[k - 2], 1e-9), .5)
        tilt = np.linspace(-6, 2, 161)
        lift = np.arange(11.) if d.fmt == 'test' else np.minimum(np.arange(11), 4) + .4 * np.maximum(np.arange(11) - 4, 0)   # a set number of overs
        pm_ = have * np.exp(tilt[:, None] * lift)
        pm_ /= pm_.sum(1, keepdims=True)
        self.wmean, self.wcum = pm_ @ np.arange(11), np.cumsum(pm_, 1)
        self.moves(M, R, eO, W, eW, ages, first, kind, team)
        self.tot = dict(R=R.sum(1), O=O.sum(1), inn=inn, W=W.sum(1), caps=caps, eO=eO.sum(1), eW=eW.sum(1))
        self.I, self.S, self.first = I, S, first
        self.even = np.ones(2)
        self.kindshare = np.array([caps[kind == k].sum() for k in range(3)]) / caps.sum() * 11
        for _ in range(2):                                                       # sides together make the runs and take the wickets they really did
            t = np.zeros(4)
            run(self, 12, 5, self.n, self.par, self.wpm, total=t)
            self.even *= (made.sum() / outs.sum() / (t[0] / t[1]), wk.sum() / mt.sum() / (t[2] / t[3]))

    def shape(self, I, R, eO, ab):
        """Chance of getting out, and of being left not out, a run, by score so far; each against what his level says."""
        d, k = self.d, self.o.k
        lev = (R.sum(1) + k * self.par.mean() * .8) / (eO.sum(1) + k * self.par.mean())
        th = lev[I[:, 0]] * self.par[d.year[I[:, 1]] - d.y0]
        self.bands = np.array([.35, .7, 1.05, 1.4])                              # levels, for being left not out and for getting to bat at all
        z = np.searchsorted(self.bands, lev)
        r, o = I[:, 3] + .5, I[:, 4] > 0
        J = len(SCORES) - 1
        j = np.clip(np.searchsorted(SCORES, I[:, 3], 'right') - 1, 0, J - 1)
        self.c = np.zeros((len(self.bands) + 1, J))
        self.g = np.ones((len(self.bands) + 1, J))
        zi = z[I[:, 0]]
        for b in range(J):
            sp = np.clip(r - SCORES[b], 0, SCORES[b + 1] - SCORES[b])
            allg = ((o & (j == b)).sum() + 4) / ((sp / th).sum() + 4)
            for q in range(len(self.bands) + 1):
                e = sp[zi == q].sum()
                self.g[q, b] = ((o & (j == b) & (zi == q)).sum() + 20 * allg) / ((sp / th)[zi == q].sum() + 20)
                base = self.c[q, b - 1] if b else .01
                self.c[q, b] = ((~o & (j == b) & (zi == q)).sum() + 5 * base) / (e + 5)
        self.Go = np.concatenate([np.zeros((len(self.g), 1)), np.cumsum(self.g * np.diff(SCORES), 1)], 1)
        self.Gc = np.concatenate([np.zeros((len(self.c), 1)), np.cumsum(self.c * np.diff(SCORES), 1)], 1)
        P = len(lev)
        inn, caps = np.bincount(I[:, 0], minlength=P), self.M.sum(1)
        self.bats = np.array([inn[z == q].sum() / max(caps[z == q].sum() * self.per, 1) for q in range(len(self.bands) + 1)])
        # one over the average innings of a man at the usual level: keeps runs an out where his level says they should be
        rng = np.random.default_rng(0)
        self.fix = np.ones(len(self.bands) + 1)
        for q, mid in enumerate((.25, .5, .9, 1.2, 1.6)):
            for _ in range(2):
                x = self.innings(rng, np.full(100000, self.par.mean() * mid), np.full(100000, q))
                self.fix[q] *= self.par.mean() * mid / (x[0].sum() / x[1].sum())

    def innings(self, rng, th, z):
        """Runs and whether out, for men whose true runs an out is th."""
        n = len(th)
        a, b = np.empty(n), np.empty(n)
        d, e = rng.standard_exponential(n) * th * self.fix[z], rng.standard_exponential(n)
        for q in range(len(self.c)):
            g = z == q
            a[g], b[g] = np.interp(d[g], self.Go[q], SCORES), np.interp(e[g], self.Gc[q], SCORES)
        return np.minimum(a, b).astype(np.int32), a <= b

    def quality(self, R, eO, W, eW, kind):
        """His record so far, pulled towards the middle: bat for batters, ball for bowlers, both for all-rounders. In four groups."""
        k = self.o.k * self.par.mean()
        a, b = np.log((R + .75 * k) / (eO + k)), np.log((W + 3 * np.array([.3, 1.1, 2.2])[kind]) / (eW + 3))
        s = np.where(kind == 0, a, np.where(kind == 2, b, (a + b) / 2))
        return s

    def moves(self, M, R, eO, W, eW, ages, first, kind, team):
        """What share of his side's matches men like him played next."""
        E = M.shape[1]
        n = self.n[team]
        share = np.where(n > 0, M / np.maximum(n, 1), np.nan)
        rows = []
        last, gap = np.zeros(len(M)), np.zeros(len(M), int)
        cR, cE, cW, cF = (np.cumsum(x, 1) for x in (R, eO, W, eW))
        for i in range(E):
            on = (first >= 0) & (first < i) & (n[:, i] > 0) & (gap < 3)
            if on.any() and i >= E - self.o.since:
                p = np.where(on)[0]
                q = self.quality(cR[p, i - 1], cE[p, i - 1], cW[p, i - 1], cF[p, i - 1], kind[p])
                rows.append(np.column_stack([kind[p], ages[p, i], last[p], gap[p], q, np.minimum(share[p, i], 1), n[p, i]]))
            new = first == i
            play = M[:, i] > 0
            has = n[:, i] > 0
            gap = np.where(new | play, 0, gap + (has & (first >= 0) & (first < i)))
            last = np.where(has & (first >= 0) & (first <= i) & play, np.minimum(np.nan_to_num(share[:, i]), 1), last)
        X = np.vstack(rows) if rows else np.zeros((0, 7))
        self.cuts = np.array([np.quantile(X[X[:, 0] == k, 4], (.35, .7, .9)) if (X[:, 0] == k).sum() > 50 else (-.1, .1, .3) for k in range(3)])
        self.pool = {}
        cell = self.cell(X[:, 0].astype(int), X[:, 1], X[:, 2], X[:, 3].astype(int), X[:, 4], X[:, 6])
        nxt = X[:, 5]
        order = np.argsort(cell, kind='stable')
        cs, ns = cell[order], nxt[order]
        self.pools, self.start, self.size = [], np.zeros(6 * 6 * 4 * 2 * 3, int), np.zeros(6 * 6 * 4 * 2 * 3, int)
        at = 0
        code = np.stack(np.unravel_index(np.arange(6 * 6 * 4 * 2 * 3), (6, 6, 4, 2, 3)), 1)
        for c, (a, s, q, k, z) in enumerate(code):
            g = ns[np.searchsorted(cs, c):np.searchsorted(cs, c, 'right')]
            if len(g) < 25:                                                      # too few men like him: add those of any kind, then the next ages, then any record
                near = np.where((code[:, 1] == s) & (abs(code[:, 0] - a) <= 1) & (abs(code[:, 2] - q) <= 1) & (abs(code[:, 4] - z) <= 1))[0]
                g = np.concatenate([g] + [ns[np.searchsorted(cs, x):np.searchsorted(cs, x, 'right')] for x in near])
            if len(g) < 5:
                g = np.array([0, 0, 0, .2, .5]) if s < 2 else np.array([0, .3, .6, .8, 1.])
            self.start[c], self.size[c] = at, len(g)
            self.pools.append(g)
            at += len(g)
        self.pools = np.concatenate(self.pools)
        f = (first >= max(0, E - self.o.since)) & (n[np.arange(len(M)), np.maximum(first, 0)] > 0)
        self.firsts = [np.minimum(share[g, first[g]], 1) for g in (f & (kind == k) for k in range(3))]
        self.last, self.gap = last, gap

    def cell(self, kind, age, last, gap, q, n):
        a = np.clip(np.searchsorted((23, 27, 31, 34, 37), age, 'right'), 0, 5)
        s = np.where(gap > 0, np.minimum(gap, 2) - 1, 2 + np.searchsorted((.35, .7, .95), last, 'right'))
        z = (q[:, None] > self.cuts[kind]).sum(1) if len(q) else np.zeros(0, int)
        return np.ravel_multi_index((a, s, z, (kind == 2).astype(int), np.searchsorted(BUSY[self.d.fmt], n)), (6, 6, 4, 2, 3))


FIELDS = ('u', 'id', 'team', 'kind', 'age', 'bat', 'ball', 'last', 'gap', 'R', 'O', 'inn', 'W', 'eO', 'eW', 'runs', 'hundreds', 'caps', 'wickets', 'fifers', 'ducks', 'doubles')


def run(f, sims, seed, fixtures, par, wpm, start=None, best=None, total=None, floor=None):
    """Plays the years in `fixtures` (side x year, or a function of the year) in `sims` universes. Returns {record: best in each universe}, {record: whose}."""
    rng = np.random.default_rng(seed)
    T, Y = len(f.d.teams), len(par)
    B = {k: np.full(sims, 0. if best is None else best[k]) for k in KEYS}
    who = {k: np.full(sims, -1) for k in KEYS}                                   # a player number; -2 a newcomer; -1 the old holder
    s = start or {k: np.zeros(0) for k in FIELDS}
    s = {k: v.astype(float if k in ('age', 'bat', 'ball', 'last', 'eO', 'eW') else np.int64) for k, v in s.items()}
    minn = MIN_INNS[f.d.fmt]
    bat, ball = f.levels
    bandlog = np.log(f.bands)

    kept, born, sides = {k: [] for k in floor or ()}, 0, []

    def keep(key, u, v, ids):
        if not len(u):
            return
        if floor:
            g = v >= floor[key]
            if g.any():
                kept[key].append(np.column_stack([u[g], ids[g], v[g], np.full(g.sum(), i)]))
        o = np.argsort(v, kind='stable')
        uu, vv, ii = u[o], v[o], ids[o]
        top, w = np.full(sims, -1.), np.full(sims, -1)
        top[uu], w[uu] = vv, ii                                                  # the last write is the biggest
        better = top > B[key]
        B[key][better], who[key][better] = top[better], w[better]

    for i in range(Y):
        n = np.broadcast_to(fixtures[:, i][:, None], (T, sims)) if not callable(fixtures) else fixtures(rng, i)
        s['age'] = s['age'] + 1
        N = n[s['team'], s['u']]
        q = f.quality(s['R'], s['eO'], s['W'], s['eW'], s['kind'])
        c = f.cell(s['kind'], s['age'], s['last'], s['gap'], q, N)
        share = f.pools[f.start[c] + (rng.random(len(c)) * f.size[c]).astype(int)]
        m = np.floor(share * N + rng.random(len(c))).astype(int)
        m = np.where((s['gap'] >= 3) | (N == 0), 0, np.minimum(m, N))
        # places left, by kind, filled by newcomers
        flat = (s['u'] * T + s['team']) * 3 + s['kind']
        full = np.bincount(flat, m, sims * T * 3).reshape(sims, T, 3)
        need = n.T[:, :, None] * f.kindshare - full
        need += np.minimum(need, 0).sum(2, keepdims=True) / 3 * (need > 0)       # too many of one kind: fewer newcomers of the others
        mean1 = np.array([np.maximum(x[:, None] * 6, 1).mean() / 6 for x in f.firsts])
        k = rng.poisson(np.maximum(need, 0) / (mean1 * np.maximum(n.T[:, :, None], 1)))
        uu, tt, kk = np.nonzero(k)
        rep = k[uu, tt, kk]
        uu, tt, kk = (np.repeat(x, rep) for x in (uu, tt, kk))
        Z = len(uu)
        sh = np.empty(Z)
        for j in range(3):
            g = kk == j
            sh[g] = rng.choice(f.firsts[j], g.sum())
        nn = n[tt, uu]
        new = {x: np.zeros(Z, s[x].dtype) for x in FIELDS}
        new.update(u=uu, id=-2 - born - np.arange(Z), team=tt, kind=kk, age=rng.choice(f.debuts, Z), bat=draw(rng, bat.mu[kk], bat.lo[kk], bat.up[kk]) + bat.side[tt], ball=draw(rng, ball.mu[kk], ball.lo[kk], ball.up[kk]) + ball.side[tt])
        born += Z
        if floor:
            sides.append(tt)
        s = {x: np.concatenate([s[x], new[x]]) for x in FIELDS}
        m = np.concatenate([m, np.clip(np.round(sh * nn), 1, nn).astype(int)])
        N = np.concatenate([N, nn])
        # the year's cricket
        p = np.where(m > 0)[0]
        if len(p):
            ab = np.clip(np.searchsorted(AGES, s['age'][p], 'right') - 1, 0, len(AGES) - 2)
            form = rng.normal(0, f.o.form, (2, len(p)))
            lb = s['bat'][p] + form[0]
            th = np.exp(lb) * f.agef[0][ab] * par[i] * f.even[0]
            zb = np.searchsorted(bandlog, s['bat'][p])
            mp = np.repeat(np.arange(len(p)), m[p])                              # one row a match a man
            L = len(mp)
            tot, dis, inns, hun, dbl, dk = (np.zeros(L, int) for _ in range(6))
            for _ in range(f.per):
                again = np.interp(tot, (60, 100, 145, 195, 260), (1, .9, .74, .6, .48)) if f.per > 1 else 1.   # big first innings, seldom a second (Tests to 1986)
                g = np.where(rng.random(L) < f.bats[zb[mp]] * again)[0]
                r, o = f.innings(rng, th[mp[g]], zb[mp[g]])
                keep('score', s['u'][p][mp[g]], r, s['id'][p][mp[g]])
                tot[g] += r; dis[g] += o; inns[g] += 1; hun[g] += r >= 100; dbl[g] += r >= 200; dk[g] += (r == 0) & o
            wb = np.array(f.bowls)[s['kind'][p]]
            mu = np.exp(s['ball'][p] + form[1]) * f.agef[1][ab] * wpm[i] * f.even[1] / 11 / f.per / wb                 # wickets an innings
            row = np.clip(np.searchsorted(f.wmean, mu), 0, len(f.wmean) - 1)
            wk, five = np.zeros(L, int), np.zeros(L, int)
            for _ in range(f.per):
                g = np.where(rng.random(L) < wb[mp])[0]
                e, c_ = rng.random(len(g)), row[mp[g]]
                x = np.zeros(len(g), int)
                live = np.arange(len(g))
                for w in range(10):
                    live = live[e[live] > f.wcum[c_[live], w]]
                    x[live] += 1
                keep('spell', s['u'][p][mp[g]], x, s['id'][p][mp[g]])
                wk[g] += x; five[g] += x >= 5
            keep('mruns', s['u'][p][mp], tot, s['id'][p][mp]), keep('mwickets', s['u'][p][mp], wk, s['id'][p][mp])
            a = lambda v: np.bincount(mp, v, len(p)).astype(int)
            yr, yh, yw, yo = a(tot), a(hun), a(wk), a(dis)
            u, ids = s['u'][p], s['id'][p]
            if total is not None:
                total += [yr.sum(), yo.sum(), yw.sum(), m.sum() / 11]
            keep('yruns', u, yr, ids), keep('yhundreds', u, yh, ids), keep('ywickets', u, yw, ids)
            for x, v in (('R', yr), ('runs', yr), ('O', yo), ('inn', a(inns)), ('W', yw), ('wickets', yw), ('hundreds', yh), ('doubles', a(dbl)), ('ducks', a(dk)), ('fifers', a(five)), ('caps', m[p]), ('eO', yo * par[i]), ('eW', m[p] * wpm[i] / 11)):
                s[x][p] += v
            for x in ('runs', 'hundreds', 'caps', 'wickets', 'fifers', 'ducks', 'doubles'):
                keep(x, u, s[x][p].astype(float), ids)
        play = m > 0
        s['gap'] = np.where(play, 0, s['gap'] + (N > 0))
        s['last'] = np.where(play, np.minimum(m / np.maximum(N, 1), 1), s['last'])
        done = (s['gap'] >= 3) | (i == Y - 1)
        if done.any():                                                           # careers over (or time up): averages, and runs without a hundred
            g = np.where(done)[0]
            av = np.where(s['inn'][g] >= minn, s['R'][g] / np.maximum(s['O'][g], 1), 0.)
            keep('average', s['u'][g], av, s['id'][g]), keep('nohundred', s['u'][g], np.where(s['hundreds'][g] == 0, s['runs'][g], 0).astype(float), s['id'][g])
            s = {x: v[~done] for x, v in s.items()}
    return (B, who, {k: np.vstack(v) if v else np.zeros((0, 4)) for k, v in kept.items()}, np.concatenate(sides)) if floor else (B, who)


def replay(f, sims, seed=1, floor=None):
    return run(f, sims, seed, f.n, f.par, f.wpm, floor=floor)


def nth(rows, sims, n):
    """The nth best man in each universe, from rows of (universe, man, number, year)."""
    o = np.lexsort((-rows[:, 2], rows[:, 1], rows[:, 0]))
    x = rows[o]
    x = x[np.r_[True, (x[1:, 0] != x[:-1, 0]) | (x[1:, 1] != x[:-1, 1])]] if len(x) else x
    x = x[np.lexsort((-x[:, 2], x[:, 0]))]
    at = np.searchsorted(x[:, 0], np.arange(sims)) + n - 1
    ok = (at < len(x)) & (np.append(x[:, 0], -1)[np.minimum(at, len(x))] == np.arange(sims))
    return np.where(ok, np.append(x[:, 2], 0)[np.minimum(at, len(x))], np.nan)


def today(f, sims, rng):
    """The men who had played within three years of the cut-off, a copy for each universe, each with a true level drawn from what his record allows."""
    c, t = f.tot, len(f.par) - 1
    p = np.where((f.first >= 0) & (f.gap < 3))[0]
    I, S, P = f.I, f.S, len(f.d.names)
    who, r = I[:, 0], I[:, 3]
    more = dict(hundreds=tally(who, r >= 100, P), doubles=tally(who, r >= 200, P), ducks=tally(who, (r == 0) & (I[:, 4] > 0), P), fifers=tally(S[:, 0], S[:, 3] >= 5, P))
    one = dict(id=p, team=f.team[p], kind=f.kind[p], age=f.d.y0 + t + .5 - f.born[p], last=f.last[p], gap=f.gap[p], runs=c['R'][p], caps=c['caps'][p], wickets=c['W'][p],
               **{k: v[p] for k, v in more.items()}, **{k: c[k][p] for k in ('R', 'O', 'inn', 'W', 'eO', 'eW')})
    s = {k: np.tile(v, sims) for k, v in one.items()}
    s['u'] = np.repeat(np.arange(sims), len(p))
    for k, a in zip(('bat', 'ball'), f.levels):
        e = rng.random((sims, len(p)))
        s[k] = levels(a, p, e).ravel()
    return s


def levels(a, p, e):
    out = np.empty(e.shape)
    for j, i in enumerate(p):
        out[:, j] = np.interp(e[:, j], a.after[i], NODES)
    return out + a.side[a.team[p]]


def forward(f, years, sims, seed=1):
    rng = np.random.default_rng(seed + 1000)
    back = min(5, f.n.shape[1])
    mean = f.n[:, -back:].mean(1)
    level = np.exp(rng.normal(.12, .22, sims))                                   # how much cricket there will be: nobody knew. As ten-year changes went before 1986
    fixtures = lambda g, i: g.poisson(mean[:, None] * level)
    best = {k: v[0] for k, v in real(f.d, f.cut).items()}
    B, who = run(f, sims, seed, fixtures, np.full(years, f.par[-1]), np.full(years, f.wpm[-1]), today(f, sims, rng), best)
    return best, B, who
