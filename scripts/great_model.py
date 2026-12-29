"""The chances after every ball of a limited-overs match, for The Greatest Matches. The rules it is judged by are in great_test.py.

    python scripts/heavy.py scripts/great_model.py states      # one row per ball, from raw/every_ball -> .refresh/great/
    python scripts/heavy.py --need 3 scripts/great_model.py fresh      # the same for matches with a side below full membership
    python scripts/heavy.py scripts/great_model.py T20 before  # and ODI: each year read by a model of earlier years. Failed (great_test.py)
    python scripts/heavy.py scripts/great_model.py T20 around  # each match read by a model of other matches from the years around it

1. A chase: The Rain Rule's formula (rain_rule.py), with runs counted against what the ground and competition usually bring.
2. The end of a chase: played out ball by ball, from how often balls in such a spot brought a wicket, 0, 1, 2, 4, 6 or a wide.
   A bell curve can't see that 3 from one ball needs a boundary.
3. A first innings: the runs still to come by the same formula, and the chance of defending each total it could end at.
4. A small correction from other matches read the same way, which also knows the two sides' earlier results.
Tests come from The Long Game as they stand.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rain_rule import OVERS, USUAL, fit, start, to_come, unpack, z_score  # noqa: E402
from scipy.special import expit, logit, ndtr  # noqa: E402

OUT = HERE.parent / '.refresh' / 'great'
FIRST = {'T20': 2010, 'ODI': 2008}                  # the first year with enough before it; older matches are read by EARLY's model
EARLY = {'T20': 2016, 'ODI': 2013}
END = {'T20': (18, 36), 'ODI': (30, 60)}            # balls left: played out in full under the first, not at all over the second
MEMORY = 6.                                         # years for a season to count half
# what a ball can bring: runs, a wicket, and whether it counts as one of the overs (a wide or no-ball doesn't)
OUTCOMES = [(0, 1, 1), (1, 1, 1), (0, 0, 1), (1, 0, 1), (2, 0, 1), (3, 0, 1), (4, 0, 1), (6, 0, 1), (1, 0, 0), (2, 0, 0), (5, 0, 0), (1, 1, 0)]
STAGES = [0, 1, 3, 6, 12, 24, 999]
RATES = [0, .35, .6, .85, 1.1, 1.4, 1.75, 2.2, 3, 4, 6.01, 999]
DOWN = np.array([0, 0, 0, 0, 1, 1, 1, 2, 2, 3])


# ---------------------------------------------------------------- the state before each ball
def states(g, tag=''):
    from every_ball import FULL_MEMBERS, load
    full = OVERS[g] * 6
    cols = 'comp mid date venue inn bat bowl over ball legal runs extras wide nb kind winner target_runs target_overs overs'.split()
    if tag:
        d = pd.read_parquet(OUT / f"fresh/{'T20I' if g == 'T20' else g}.parquet", columns=cols)
        d = d[~(d.bat.isin(FULL_MEMBERS) & d.bowl.isin(FULL_MEMBERS))]
    else:
        d = load(g, cols)
    d = d[(d.inn < 2) & (d.overs == OVERS[g])]
    k = ['comp', 'mid', 'inn']
    d['tot'], d['wkt'] = (d.runs + d.extras).astype('int16'), (d.kind != '').astype('int8')
    by = d.groupby(k, sort=False)
    d['score'], d['down'] = by.tot.cumsum() - d.tot, by.wkt.cumsum() - d.wkt
    d['done'] = d.legal.astype('int16')
    d['fair'] = ~(d.wide | d.nb)
    e = d.drop_duplicates(k, keep='last').set_index(k)
    e = e.assign(s=e.score + e.tot, w=e.down + e.wkt, n=e.done + e.fair)
    a, b = e.xs(0, level='inn'), e.xs(1, level='inn')
    m = a.join(b[['s', 'w', 'n', 'bat', 'target_runs', 'target_overs']], rsuffix='2', how='inner').reset_index()
    m['target'] = m.target_runs2.fillna(m.s + 1).astype(int)
    m['cap'] = (m.target_overs2.fillna(OVERS[g]) * 6).round().astype(int)
    over = lambda n, w, s=None: (n >= full) | (w >= 10)
    m['whole'] = over(m.n, m.w) & (m.target == m.s + 1) & (m.cap == full) & (over(m.n2, m.w2) | (m.s2 > m.s))      # no rain in it
    m['won2'] = np.where(m.s2 >= m.target, 1., np.where(m.s2 == m.target - 1, .5, 0.))
    m = m.sort_values(['date', 'comp', 'mid']).reset_index(drop=True)
    odd = m.whole & (m.won2 != .5) & (m.winner != np.where(m.won2 == 1, m.bat2, m.bat))
    print(g, len(d.drop_duplicates(['comp', 'mid'])), 'matches;', m.whole.sum(), 'whole;', (m.whole & (m.won2 == .5)).sum(), 'ties; result and score disagree:', odd.sum())
    (OUT / f'{g}{tag}_on_file.txt').write_text(str(len(d.drop_duplicates(['comp', 'mid']))))
    m = m[m.whole & ~odd].reset_index(drop=True)
    m['year'] = m.date.str[:4].astype(int)
    m['m'] = np.arange(len(m))
    m = usual(ratings(m, g), g)
    d = d.merge(m[['comp', 'mid', 'm']], on=['comp', 'mid'])
    d['left'] = full - d.done
    d = d[d.left > 0].sort_values(['m', 'inn'], kind='stable')
    d[['m', 'inn', 'left', 'down', 'score', 'tot', 'wkt', 'fair']].astype('int32').reset_index(drop=True).to_parquet(OUT / f'{g}{tag}_balls.parquet')
    m[['m', 'comp', 'mid', 'date', 'year', 'venue', 'bat', 'bat2', 's', 'w', 'n', 's2', 'w2', 'n2', 'won2', 'par', 'edge']].to_parquet(OUT / f'{g}{tag}_matches.parquet')


def ratings(m, g):
    """The chasing side's lead in Elo that morning, in units of 400 points."""
    r, seen, edge = {}, {}, []
    for c, d, a, b, w in zip(m.comp, m.year, m.bat, m.bat2, m.won2):
        for t in ((c, a), (c, b)):
            if c not in ('ODI', 'T20I') and seen.get(t, d) != d:
                r[t] *= .6                                             # a league's squads change every season
            r.setdefault(t, 0.), seen.__setitem__(t, d)
        x = r[c, b] - r[c, a]
        edge.append(x / 400)
        step = 25 * (w - 1 / (1 + 10 ** (-x / 400)))
        r[c, b] += step
        r[c, a] -= step
    return m.assign(edge=edge)


def usual(m, g):
    """The first-innings total to expect here, from earlier matches only: the competition lately, and the ground."""
    day = pd.to_datetime(m.date).to_numpy().astype('datetime64[D]').astype(int)
    s, comp, venue = m.s.to_numpy(float), m.comp.to_numpy(), m.venue.str.split(',').str[0].to_numpy()
    level, par = np.empty(len(m)), np.empty(len(m))
    for i in range(len(m)):
        j = np.searchsorted(day, day[i])
        if not j:
            level[i] = par[i] = USUAL[g]
            continue
        w = .5 ** ((day[i] - day[:j]) / 730)
        every = (w @ s[:j] + 10 * USUAL[g]) / (w.sum() + 10)
        w2 = w * (comp[:j] == comp[i])
        level[i] = (w2 @ s[:j] + 15 * every) / (w2.sum() + 15)
        h = (venue[:j] == venue[i]) * .5 ** ((day[i] - day[:j]) / 1825)
        par[i] = level[i] + h @ (s[:j] - level[:j]) / (h.sum() + 12)
    return m.assign(par=par)


def read(g, tag=''):
    d, m = pd.read_parquet(OUT / f'{g}{tag}_balls.parquet').reset_index(drop=True), pd.read_parquet(OUT / f'{g}{tag}_matches.parquet')
    for c in ('year', 's', 'par', 'edge', 'won2'):
        d[c] = m[c].to_numpy()[d.m]
    return d, m


def steps(d):
    """What each ball did to the chasing side's chance, in points. d: every ball of whole matches, in order, with p."""
    v = 100 * d.p.to_numpy(float)
    nxt = np.r_[v[1:], 0.]
    last = np.r_[d.m.to_numpy()[1:] != d.m.to_numpy()[:-1], True]
    return np.where(last, 100 * d.won2.to_numpy(), nxt) - v


# ---------------------------------------------------------------- the end of a chase
def cells(b, down, need):
    return np.digitize(b, STAGES[1:-1], right=True), DOWN[down], np.digitize(need / b, RATES[1:-1], right=True)


def frequencies(c, wt, lean=12.):
    """How often each outcome came, by balls left, wickets down and the rate wanted; thin cells lean on fuller ones."""
    legal, out, t = c.fair.to_numpy() == 1, c.wkt.to_numpy() == 1, c.tot.to_numpy()
    o = np.select([~legal & out, ~legal & (t <= 1), ~legal & (t <= 3), ~legal, out & (t == 0), out, t <= 4, t == 5], [11, 8, 9, 10, 0, 1, np.minimum(t, 4) + 2, 6], 7)
    i, j, k = cells(c.left.to_numpy(), c.down.to_numpy(), (c.s + 1 - c.score).to_numpy())
    n = np.zeros((len(STAGES) - 1, 4, len(RATES) - 1, len(OUTCOMES)))
    np.add.at(n, (i, j, k, o), wt)
    share = lambda n, up: (n + lean * up) / (n.sum(-1, keepdims=True) + lean)
    top = n.sum((0, 1)) + .5
    top = share(top, top.sum(0) / top.sum())
    return share(n, share(n.sum(1), top[None])[:, None])


def play_out(f, balls, most):
    """Chance of winning (a tie counts half) with b balls left, w wickets down and n wanted, back from the last ball."""
    P = np.zeros((balls + 1, 11, most + 1))
    P[:, :, 0] = 1
    P[0, :, 1] = P[:, 10, 1] = .5
    N, w = np.arange(most + 1), np.arange(10)
    hit = [np.maximum(N - r, 0) for r, _, _ in OUTCOMES]
    for b in range(1, balls + 1):
        i, j, k = cells(b, np.repeat(w[:, None], most, 1), N[None, 1:])
        q = np.concatenate([np.zeros((10, 1, len(OUTCOMES))), f[np.broadcast_to(i, k.repeat(10, 0).shape), j, k.repeat(10, 0)]], 1)
        now = sum(q[..., x] * P[b - 1, out:10 + out][:, hit[x]] for x, (_, out, legal) in enumerate(OUTCOMES) if legal)
        for n in range(1, most + 1):                                    # the ball is bowled again, with fewer to get
            P[b, :10, n] = now[:, n] + sum(q[:, n, x] * P[b, out:10 + out, hit[x][n]] for x, (_, out, legal) in enumerate(OUTCOMES) if not legal and not out)
            P[b, :10, n] += q[:, n, 11] * P[b, 1:11, n - 1]
    return P


# ---------------------------------------------------------------- one year's model
class Model:
    def __init__(self, g, d, at, memory=MEMORY):
        """d: the balls it may learn from. at: the year they count in full, less the further away."""
        self.g, self.full = g, OVERS[g] * 6
        c = d[d.inn == 1]
        age = .5 ** (np.abs(at - c.year.to_numpy()) / memory)
        k = ((c.left % 6 == 0) & ((c.left // 6 + c.m) % (2 if g == 'T20' else 4) == 0) & c.fair.astype(bool) & (c.won2 != .5)).to_numpy()
        x, r = c[k], (USUAL[g] / c.par[k]).to_numpy()
        n = x.groupby('m').m.transform('size').to_numpy()
        self.p = unpack(fit(g, x.left.to_numpy() / 6, x.down.to_numpy(), ((x.s + 1 - x.score) * r).to_numpy(), ((x.s + 1) * r).to_numpy(), x.won2.to_numpy() == 1, 5. / n * age[k])[0])
        e = c.left.to_numpy() <= END[g][1]
        self.f = frequencies(c[e], age[e])
        self.P = play_out(self.f, END[g][1], 6 * END[g][1])
        a = d[(d.inn == 0) & (d.left % 6 == 0) & (d.fair == 1)]
        r = (USUAL[g] / a.par).to_numpy()
        m, over = self.rest(a.left.to_numpy(), a.down.to_numpy(), a.score.to_numpy() * r)
        gone, w = ((a.s - a.score) * r).to_numpy(), .5 ** (np.abs(at - a.year.to_numpy()) / memory)
        X = np.stack([m, m * over, m * np.maximum(over, 0)], 1)
        self.b = np.linalg.solve((X * w[:, None]).T @ X + np.diag([1., 5e4, 5e4]), (X * w[:, None]).T @ gone + np.array([1., 0, 0]))
        miss = gone - X @ self.b
        V = np.stack([m, m * m], 1)
        self.v = np.maximum(np.linalg.lstsq(V * w[:, None] ** .5, miss ** 2 * w ** .5, rcond=None)[0], [.3, 1e-4])

    def rest(self, left, down, score):
        """Runs to come from an ordinary side, and how far ahead of the usual score this one is on course to be."""
        m = to_come(self.p, left / 6, down, 1., 1.)
        whole = to_come(self.p, OVERS[self.g], 0, 1., 1.)
        return m, (1 - left / self.full) * ((score + m) / whole - 1)

    def formula(self, left, down, need, target, par):
        r = USUAL[self.g] / par
        return ndtr(z_score(self.p, left / 6, np.minimum(down, 10), need * r, target * r, USUAL[self.g], OVERS[self.g]))

    def chase(self, left, down, need, target, par):
        lo, hi = END[self.g]
        out = self.formula(left, down, need, target, par)
        k = left < hi
        end = self.P[left[k], down[k], np.clip(need[k], 0, self.P.shape[2] - 1)]
        w = np.clip((hi - left[k]) / (hi - lo), 0, 1)
        out[k] = w * end + (1 - w) * out[k]
        return np.where(need <= 0, 1., np.where((down >= 10) | (left <= 0), .5 * (need == 1), out))

    def defend(self, left, down, score, par):
        """The chasers' chance while the first innings is still on."""
        r = USUAL[self.g] / par
        m, over = self.rest(left, down, score * r)
        mean = np.maximum(m * (self.b[0] + self.b[1] * over + self.b[2] * np.maximum(over, 0)), 0)
        s = np.sqrt(self.v[0] * m + self.v[1] * m * m)
        x, w = np.polynomial.hermite_e.hermegauss(9)
        total = score * r + mean + x[:, None] * s
        total = np.maximum(total, score * r) + 1
        z = z_score(self.p, OVERS[self.g], 0, total, total, USUAL[self.g], OVERS[self.g])
        return (w[:, None] * ndtr(z)).sum(0) / w.sum()

    def raw(self, d):
        """The chasing side's chance before each ball, sides not known."""
        out, one = np.empty(len(d)), (d.inn == 0).to_numpy()
        a, b = d[one], d[~one]
        out[one] = self.defend(*(a[c].to_numpy() for c in ('left', 'down', 'score', 'par')))
        out[~one] = self.chase(b.left.to_numpy(), b.down.to_numpy(), (b.s + 1 - b.score).to_numpy(), (b.s + 1).to_numpy(), b.par.to_numpy())
        return out


# ---------------------------------------------------------------- the correction
def terms(p, inn, left, edge, full):
    z = logit(np.clip(p, 1e-6, 1 - 1e-6))
    on = np.sqrt(left / full / 2 + (inn == 0) / 2)                       # how much of the match is still to come
    return z, np.stack([on * z * (inn == 0), on * z * (inn == 1), on * (inn == 0), on * (inn == 1), on * edge], 1)        # nothing by the last ball


def correct(z, X, y, wt, ridge=20.):
    b = b0 = np.array([0., 0, 0, 0, 1.5])
    for _ in range(15):
        p = expit(z + X @ b)
        A = (X * (wt * p * (1 - p))[:, None]).T @ X + ridge * np.eye(5)
        b = b + np.linalg.solve(A, X.T @ (wt * (y - p)) - ridge * (b - b0))
    return b


def before(g):
    d, m = read(g)
    full, last = OVERS[g] * 6, int(m.year.max())
    raw = np.full(len(d), np.nan)
    models = {}
    for y in range(FIRST[g], last + 1):
        models[y] = Model(g, d[d.year < y], y - 1)
        k = ((d.year == y) | ((d.year < FIRST[g]) & (y == EARLY[g]))).to_numpy()
        raw[k] = models[y].raw(d[k])
        print(g, y, k.sum(), flush=True)
    z, X = terms(raw, d.inn.to_numpy(), d.left.to_numpy(), d.edge.to_numpy(), full)
    p, n = np.empty(len(d)), d.groupby('m').m.transform('size').to_numpy()
    some = (d.left % 6 == 0).to_numpy() & (d.year >= FIRST[g]).to_numpy()
    coef = {}
    for y in range(FIRST[g], last + 1):
        k, past = ((d.year == y) | ((d.year < FIRST[g]) & (y == EARLY[g]))).to_numpy(), some & (d.year < y).to_numpy()
        coef[y] = correct(z[past], X[past], d.won2.to_numpy()[past], 6. * 10 / n[past] * .5 ** ((y - 1 - d.year.to_numpy()[past]) / MEMORY))
        p[k] = expit(z[k] + X[k] @ coef[y])
    pd.DataFrame(dict(raw=raw, p=p)).astype('float32').to_parquet(OUT / f'{g}_before.parquet')
    print({y: b.round(2).tolist() for y, b in coef.items()})


def fresh(m):
    """The years with a match that isn't on the page yet."""
    have = {r[1] for r in json.loads((HERE.parent / 'data/greatest-matches/index.json').read_text(encoding='utf-8'))['rows']}
    return sorted({int(y) for c, k, y in zip(m.comp, m.mid, m.year) if f'{c}-{k}' not in have})


def around(g, tag='', until=2100, memory=3., folds=3, new=False):
    """Each match read by a model that never saw it, but did see others from the same years: for telling what happened, not what will.
    new: only the years with a match the page hasn't got; the rest are left empty."""
    d, m = read(g, tag)
    d, full = d[d.year <= until].reset_index(drop=True), OVERS[g] * 6
    fold = np.random.default_rng(11).integers(0, folds, len(m))[d.m.to_numpy()]
    y, inn, left, edge, year = (d[c].to_numpy() for c in ('won2', 'inn', 'left', 'edge', 'year'))
    n = d.groupby('m').m.transform('size').to_numpy()
    raw, p = np.full(len(d), np.nan), np.full(len(d), np.nan)
    some = left % 6 == 0
    for t in fresh(m) if new else np.unique(year):
        near = np.abs(year - t) <= 4 * memory
        now = year == t
        one = [Model(g, d[(fold != f) & near], t, memory) for f in range(folds)]
        # the correction for a third of the matches is learnt on the other two thirds, read by models that saw neither them nor it
        two = {(f, h): Model(g, d[(fold != f) & (fold != h) & near], t, memory) for f in range(folds) for h in range(f)}
        for f in range(folds):
            z, X, j = [], [], []
            for h in range(folds):
                k = np.flatnonzero(some & near & (fold == h))
                if h != f:
                    a, b = terms(two[max(f, h), min(f, h)].raw(d.iloc[k]), inn[k], left[k], edge[k], full)
                    z, X, j = z + [a], X + [b], j + [k]
            j = np.concatenate(j)
            b = correct(np.concatenate(z), np.concatenate(X), y[j], 60. / n[j] * .5 ** (np.abs(year[j] - t) / memory))
            k = now & (fold == f)
            raw[k] = one[f].raw(d[k])
            a, X = terms(raw[k], inn[k], left[k], edge[k], full)
            p[k] = expit(a + X @ b)
        print(g + tag, t, now.sum(), b.round(2), flush=True)
    return d, p, raw


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == 'states':
        for g in OVERS:
            states(g)
    elif sys.argv[1] == 'fresh':
        from every_ball import build
        for g, c in (('T20', 'T20I'), ('ODI', 'ODI')):
            (OUT / f'fresh/{c}.parquet').exists() or print(build(c, everyone=True, out=OUT / 'fresh'))
            states(g, '_fresh')
    elif sys.argv[2] == 'before':
        before(sys.argv[1])
    elif sys.argv[2] == 'new':                                             # what the refresh runs
        _, p, raw = around(sys.argv[1], new=True)
        pd.DataFrame(dict(raw=raw, p=p)).astype('float32').to_parquet(OUT / f'{sys.argv[1]}_p.parquet')
    else:
        _, p, raw = around(sys.argv[1], *sys.argv[3:4])
        pd.DataFrame(dict(raw=raw, p=p)).astype('float32').to_parquet(OUT / f"{sys.argv[1]}{''.join(sys.argv[3:4])}_p.parquet")
