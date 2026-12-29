"""Away From Home: what a tour does to a player, and whether his next one can be forecast. THE RULE, written before any odd year was scored.

    python scripts/heavy.py scripts/away_model.py tune TEST bat      # the choices, on tours that began in even years only
    python scripts/heavy.py scripts/away_model.py judge              # odd years, once -> .refresh/away/check.json

WHAT IS FORECAST. One man's average on one tour: runs over times out with the bat, runs over wickets with the ball. Men's Tests, and men's ODIs,
between full members, tours that began in 1950 (ODIs 1985) or later. Batters: usual place 1 to 7 and at least 10 innings before the tour. Bowlers: at
least 1,000 balls before it. Only what was known the day before the first match is used; the parts are fitted on tours that had ended by 1 January.
Only men who were picked and played are scored, so a forecast says "if he plays".
THE SCORE. How likely a forecast makes the tour if every run carries the same risk of the wicket: log-likelihood = -R/avg - K log(avg), a not out
counting as unfinished. Bowling is the same sum. Gains are given per 1,000 wickets.
THE TWO TO BEAT. (a) His overall average so far against the men of his time in his place in the order, pulled toward theirs, the latest counting most.
(b) That plus one flat home and away gap, the gap and the spread between good and ordinary men learned from earlier tours. Two versions, and both must be beaten: (b1) one gap on top of (a); (b2) every innings of his is measured
against what men of his time made at home, away or on neutral ground, and the forecast is for away.
THE PARTS, added to (b2) in this order, each kept only if it passes:
  country     how visitors have done in the country he goes to (its pitches and its side cannot be told apart, and the page says so)
  origin      which side he plays for, and that side in that country (the journey)
  own         his own past tours of that country, against what was forecast for them
  tours       whether it is his first tour there, his second or a later one, and his first tour anywhere
CHOICES (memory, pull) come from even years; the best on them is taken, even if the best is "leave it out" (then the smallest trial is scored in its
place, for the record, and the part stays out).
A PART PASSES if in odd years it adds to what is already in, with a 90% range above 0 whether whole team tours or whole men are drawn again, and
adds in the odd years since 2000 too.
A FORECAST IS PUBLISHED for that format and role if, in odd years, what is left beats (a), (b1) and (b2) with a 95% range above 0 both ways, beats each since
2000 too, at least the country part is in, and its ranges are honest: the 80% range holds 75% to 85% of tours (a bowler's is
given, and marked, only for 40 overs or more on a Test tour and 20 on an ODI one: in fewer, no wicket at all is too likely for a range), and when tours are put in five equal
groups by forecast, no group's real average is more than 10% from it.
FINDINGS that need no forecast (each country, each journey, easier or harder by ten years, second tour against first) are said only if the 95% range
leaves out "no difference" over all tours, and even and odd years agree on the direction. Second tours are measured against what the man's record before that tour led us
to expect, never against his first, because only men who did well are sent back.
With about 110 journeys some look special by luck, so for those the ranges are replaced by: at most one in ten of those named expected to be false
(Benjamini and Hochberg), and even and odd years agreeing. Easier or harder: what visitors average over what the home side averages in the same matches
(each innings against par for its place in the order), and its straight-line change every ten years, whole tours drawn again.
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import warnings

warnings.filterwarnings('ignore', category=FutureWarning)

ROOT = Path(__file__).resolve().parent.parent
IN = ROOT / '.refresh' / 'away'
START = {'TEST': 1950, 'ODI': 1985}
PARTS = ['country', 'origin', 'own', 'tours']
WHERE = {'home': 0, 'away': 1, 'neutral': 2}
SPAN = 10                                   # years that make "men of his time"
# settled on even years; see tune()
OPT = json.loads((ROOT / 'data' / 'away' / 'choices.json').read_text()) if (ROOT / 'data' / 'away' / 'choices.json').exists() else {}


def load(fmt, role):
    d = pd.read_parquet(IN / f'{fmt}_{role}.parquet')
    d['y'] = d.date.str[:4].astype(int)
    d['pl'] = np.minimum(d.place, 11) - 1 if role == 'bat' else 0
    d['wh'] = d['where'].map(WHERE)
    return d


def pars(d):
    """Average by place in the order over the ten years before, and how home, away and neutral differ from it. {year: (by place, three factors)}"""
    out = {}
    g = d.groupby(['y', 'pl', 'wh'])[['R', 'K']].sum().reset_index()
    for y in range(d.y.min() + 3, d.y.max() + 2):
        w = g[(g.y < y) & (g.y >= y - SPAN)]
        n = g.pl.max() + 1
        R, K = np.bincount(w.pl, w.R, n), np.bincount(w.pl, w.K, n)
        p = (R + 20 * R.sum() / K.sum()) / (K + 20)
        e = w.K * p[w.pl]
        f = (np.bincount(w.wh, w.R, 3) + 1000) / (np.bincount(w.wh, e, 3) + 1000)
        out[y] = (p, f)
    first = min(out)
    for y in range(d.y.min(), first): out[y] = out[first]     # the first three years only feed records, never a forecast
    return out


def table(d, fmt, role):
    """One row per man and tour, with his record the day before, ready for any memory. Memory and pull are applied in base()."""
    P = pars(d)
    d['p'] = [P[y][0][k] for y, k in zip(d.y, d.pl)]
    d['f'] = [P[y][1][w] for y, w in zip(d.y, d.wh)]
    men = {p: g for p, g in d.groupby('pid', sort=False)}
    t = d[d.tour > 0].groupby(['tour', 'pid'], sort=False).agg(team=('team', 'first'), at=('at', 'first'), start=('date', 'first'), R=('R', 'sum'), K=('K', 'sum'), n=('R', 'size'), balls=('balls', 'sum'), last=('date', 'max')).reset_index()
    began = d[d.tour > 0].groupby('tour').date.agg(['min', 'max'])
    t['start'], t['end'] = t.tour.map(began['min']), t.tour.map(began['max'])
    t['y'] = t.start.str[:4].astype(int)
    recs, rows = [], []
    for r in t.itertuples():
        g = men[r.pid]
        k = int(np.searchsorted(g.date.to_numpy(), r.start))
        if k < (10 if role == 'bat' else 1) or (role == 'bowl' and g.balls.to_numpy()[:k].sum() < 1000): continue
        pl = g.pl.to_numpy()[max(0, k - 10):k]
        if role == 'bat' and np.median(pl) > 6: continue
        rows.append(r.Index)
        recs.append((g.R.to_numpy()[:k] / g.p.to_numpy()[:k], g.K.to_numpy()[:k], g.f.to_numpy()[:k], np.mean(P[r.y][0][pl]), P[r.y][1][1]))
    t = t.loc[rows].reset_index(drop=True)
    t['par'], t['gap'] = [x[3] for x in recs], [x[4] for x in recs]
    t['order'] = t.start.rank(method='dense').astype(int)
    t = t.sort_values(['pid', 'start'])
    t['been'] = t.groupby(['pid', 'at']).cumcount()
    t['away'] = t.groupby('pid').cumcount()
    return t.sort_index(), recs


def first_tours(t, d):
    """How often he had toured there, and anywhere, counting tours too early in his career to be forecast."""
    a = d[d.tour > 0].drop_duplicates(['pid', 'tour'])[['pid', 'tour', 'at', 'date']].sort_values('date', kind='stable')
    a['been'], a['away'] = a.groupby(['pid', 'at']).cumcount(), a.groupby('pid').cumcount()
    a = a.set_index(['pid', 'tour'])
    k = list(zip(t.pid, t.tour))
    t['been'], t['away'] = a.been.loc[k].to_numpy(), a.away.loc[k].to_numpy()
    return t


def index(recs, mem, pull, flat):
    out = np.empty(len(recs))
    for i, (r, k, f, _, _) in enumerate(recs):
        w = .5 ** (np.arange(len(r))[::-1] / mem)
        out[i] = ((w * r / (f if flat else 1)).sum() + pull) / ((w * k).sum() + pull)
    return out


def ll(R, K, mu):
    return -R / mu - K * np.log(mu)


def years(t):
    return range(START[t.attrs['fmt']], t.y.max() + 1)


def scale(t, mu, how=0):
    """One flat multiplier each year, from every earlier tour. how > 0 also learns how far apart the best and the rest really are away from home."""
    out = np.array(mu, float)
    if how:
        x, R, K = np.log(mu / t.par.to_numpy())[:, None], t.R.to_numpy(float), t.K.to_numpy(float)
        for y in sorted(set(t.y)):
            old, now = t.end.to_numpy() < f'{y}-01-01', (t.y == y).to_numpy()
            if K[old].sum() < 500: continue
            b = solve(x[old], np.array([1 / how ** 2]), R[old], K[old], mu[old], 1.)
            out[now] *= np.exp(b[0] + b[1] * x[now, 0])
        return out
    for y in sorted(set(t.y)):
        old = t.end.to_numpy() < f'{y}-01-01'
        R, K = t.R.to_numpy()[old], t.K.to_numpy()[old]
        out[(t.y == y).to_numpy()] *= (R / mu[old]).sum() / K.sum() if K.sum() > 500 else 1
    return out


def design(t, part, opt):
    """0/1 columns and how hard each is pulled to 0, for one part."""
    n = len(t)
    if part == 'country': c = [(t['at'].to_numpy() == x, opt) for x in sorted(set(t['at']))]
    elif part == 'origin':
        c = [(t.team.to_numpy() == x, opt) for x in sorted(set(t.team))]
        j = (t.team + '>' + t['at']).to_numpy()
        c += [(j == x, opt) for x in sorted(set(j))]
    elif part == 'tours': c = [((t.been == 1).to_numpy(), opt), ((t.been >= 2).to_numpy(), opt), ((t.away == 0).to_numpy(), opt)]
    X = np.array([x for x, _ in c], float).T.reshape(n, -1)
    return X, np.array([1 / s ** 2 for _, s in c])


def solve(X, pen, R, K, mu, w, steps=8):
    """Ridge fit of log multipliers under the score above, times a flat one."""
    X1, pen = np.column_stack([np.ones(len(X)), X]), np.r_[1e-6, pen]
    b = np.zeros(X1.shape[1])
    for _ in range(steps):
        z = R / (mu * np.exp(X1 @ b)) * w
        H = X1.T @ (X1 * z[:, None]) + np.diag(pen)
        s = np.linalg.solve(H, X1.T @ (z - K * w) - pen * b)
        b += np.clip(s, -.5, .5)
        if abs(s).max() < 1e-5: break
    return b


def fitted(t, mu, parts, opt, upto=None, keep=False):
    """Forecast of every tour from START on, by the parts named, each year from tours over by 1 January."""
    Xs = [design(t, p, opt[p]) for p in parts if p != 'own']
    X = np.hstack([x for x, _ in Xs]) if Xs else np.zeros((len(t), 0))
    pen = np.concatenate([q for _, q in Xs]) if Xs else np.zeros(0)
    R, K, y, end = t.R.to_numpy(float), t.K.to_numpy(float), t.y.to_numpy(), t.end.to_numpy()
    day = pd.to_datetime(t.start).to_numpy().astype('datetime64[D]').astype(int) / 365.25
    out, b = np.array(mu, float), None
    for Y in ([upto] if upto else sorted(set(y))):
        old = end < f'{Y}-01-01'
        if K[old].sum() < 500: continue
        now = (np.datetime64(f'{Y}-01-01').astype(int)) / 365.25
        b = solve(X[old], pen, R[old], K[old], mu[old], .5 ** ((now - day[old]) / opt['years']))
        if not upto: out[y == Y] = mu[y == Y] * np.exp(np.c_[np.ones((y == Y).sum()), X[y == Y]] @ b)
    return b if upto else out


def own(t, mu, pull):
    """Multiplier from his earlier tours of that country: what he did against what was forecast, pulled toward 1."""
    out = np.ones(len(t))
    if not np.isfinite(pull): return out
    s = t[['pid', 'at', 'R', 'K', 'start']].assign(e=t.R / mu, i=np.arange(len(t))).sort_values(['pid', 'at', 'start'])
    g = s.groupby(['pid', 'at'])
    r, k = g.e.cumsum() - s.e, g.K.cumsum() - s.K
    out[s.i] = (r + pull) / (k + pull)
    return out


def forecast(t, b2, parts, opt):
    mu = fitted(t, b2, [p for p in parts if p != 'own'], opt)
    return mu * own(t, mu, opt['own']) if 'own' in parts else mu


def prepare(fmt, role):
    d = load(fmt, role)
    t, recs = table(d, fmt, role)
    t = first_tours(t, d)
    t.attrs.update(fmt=fmt, role=role)
    return d, t, recs


def bases(t, recs, o):
    par, gap = t.par.to_numpy(), t.gap.to_numpy()
    a = par * index(recs, *o['a'], False)
    return dict(a=a, b1=scale(t, a, o['how']), b2=scale(t, par * gap * index(recs, *o['b'], True), o['how']))


def tune(fmt, role):
    d, t, recs = prepare(fmt, role)
    even = ((t.y % 2 == 0) & (t.y >= START[fmt])).to_numpy()
    R, K = t.R.to_numpy(float)[even], t.K.to_numpy(float)[even]
    S = lambda mu: 1000 * ll(R, K, mu[even]).sum() / K.sum()
    print(fmt, role, 'even-year tours', even.sum(), 'wickets', int(K.sum()))
    grid = list(itertools.product((20, 40, 80, 160, 1000), (5, 10, 20, 40, 80) if role == 'bat' else (10, 20, 40, 80, 160)))
    par, gap = t.par.to_numpy(), t.gap.to_numpy()
    o = {'a': max(grid, key=lambda g: S(par * index(recs, *g, False))), 'b': max(grid, key=lambda g: S(scale(t, par * gap * index(recs, *g, True))))}
    for h in (0, .05, .1, .3):
        o['how'] = h
        print('how', h, {k: round(S(v), 2) for k, v in bases(t, recs, o).items()})
    o['how'] = max((0, .05, .1, .3), key=lambda h: S(bases(t, recs, {**o, 'how': h})['b2']))
    B = bases(t, recs, o)
    print({k: round(S(v), 2) for k, v in B.items()}, o)
    best = S(B['b2'])
    o.update(years=40, own=np.inf, left=[])
    got = []
    T = {}
    for h, s in itertools.product((3, 5, 7, 10, 20, 40, 1000), (.03, .06, .12, .25, .5)):
        T[h, s] = S(forecast(t, B['b2'], ['country'], {**o, 'years': h, 'country': s}))
    k = max(T, key=T.get)
    o.update(years=k[0], country=k[1])
    print('country', k, round(T[k] - best, 2), {q: round(v - best, 2) for q, v in T.items()})
    if T[k] > best: got, best = ['country'], T[k]
    else: o['left'].append('country')
    for part, tries in (('origin', (.015, .03, .06, .12)), ('own', (20, 40, 80, 160, 320)), ('tours', (.015, .03, .06, .12))):
        T = {s: S(forecast(t, B['b2'], got + [part], {**o, part: s})) for s in tries}
        k = max(T, key=T.get)
        o[part] = k
        print(part, k, {q: round(v - best, 2) for q, v in T.items()})
        if T[k] > best: got, best = got + [part], T[k]
        else: o['left'].append(part); o[part] = tries[0] if part != 'own' else tries[-1]
    return o


def draws(gain, K, who, n=2000, seed=1):
    """Gain per 1,000 wickets with whole groups drawn again."""
    codes = pd.factorize(who)[0]
    g, k = np.bincount(codes, gain), np.bincount(codes, K)
    rng, out = np.random.default_rng(seed), np.empty(n)
    for i in range(n):
        w = np.bincount(rng.integers(0, len(g), len(g)), minlength=len(g))
        out[i] = 1000 * (w @ g) / (w @ k)
    return out


def lead(t, new, old, m, level):
    R, K = t.R.to_numpy(float)[m], t.K.to_numpy(float)[m]
    g = ll(R, K, new[m]) - ll(R, K, old[m])
    q = [50 - level / 2, 50 + level / 2]
    late = t.y.to_numpy()[m] >= 2000
    r = {'gain': 1000 * g.sum() / K.sum(), 'tours': np.percentile(draws(g, K, t.tour[m]), q).tolist(), 'men': np.percentile(draws(g, K, t.pid[m]), q).tolist(), 'late': 1000 * g[late].sum() / K[late].sum()}
    r['pass'] = bool(min(r['tours'][0], r['men'][0]) > 0 and r['late'] > 0)
    return {k: v if k == 'pass' else np.round(v, 2).tolist() for k, v in r.items()}


SIZES = {'TEST_bat': [1, 3, 5, 7, 99], 'ODI_bat': [1, 3, 5, 7, 99], 'TEST_bowl': [240, 480, 780, 1200, 99999], 'ODI_bowl': [120, 180, 240, 300, 99999]}     # innings, or balls, on the tour: [from, next)


def spread(t, mu, role, upto):
    """Tenth and ninetieth in a hundred of real over forecast, by how much he played, from tours over by then. No wicket at all counts as the worst."""
    old = (t.end.to_numpy() < upto) & (t.y.to_numpy() >= START[t.attrs['fmt']] - 20)
    z = np.where(t.K > 0, t.R / np.maximum(t.K, 1), np.where(t.role_bat, t.R, np.inf)) / mu
    s, c = (t.n if role == 'bat' else t.balls).to_numpy(), SIZES[t.attrs['fmt'] + '_' + role]
    out = []
    for i in range(4):
        x = np.sort(z[old & (s >= c[i]) & (s < c[i + 1])])
        out.append([float(x[int(.1 * len(x))]), float(x[min(len(x) - 1, int(.9 * len(x)))]), len(x)] if len(x) > 50 else None)
    return out, z


def honest(t, mu, role, m):
    s, c = (t.n if role == 'bat' else t.balls).to_numpy(), SIZES[t.attrs['fmt'] + '_' + role]
    size = np.digitize(s, c[1:4])
    ok, by = [], []
    for y in sorted(set(t.y[m])):
        q, z = spread(t, mu, role, f'{y}-01-01')
        for i in np.flatnonzero(m & (t.y == y).to_numpy() & (s >= c[0])):
            if q[size[i]]: ok.append(q[size[i]][0] <= z[i] <= q[size[i]][1]); by.append(size[i])
    five = np.argsort(np.argsort(mu[m], kind='stable')) * 5 // m.sum()
    R, K, e = t.R.to_numpy(float)[m], t.K.to_numpy(float)[m], mu[m]
    fives = [[round(float((K[five == i] * e[five == i]).sum() / K[five == i].sum()), 2), round(float(R[five == i].sum() / K[five == i].sum()), 2)] for i in range(5)]
    inside = float(np.mean(ok))
    return dict(inside=round(inside, 3), by=[round(float(np.mean([a for a, b in zip(ok, by) if b == i] or [-1])), 3) for i in range(4)], fives=fives, **{'pass': bool(.75 <= inside <= .85 and all(abs(r / f - 1) <= .1 for f, r in fives))})


def judge(fmt, role, o, odd=1):
    d, t, recs = prepare(fmt, role)
    t['role_bat'] = role == 'bat'
    m = ((t.y % 2 == odd) & (t.y >= START[fmt])).to_numpy()
    B = bases(t, recs, o)
    got, now, res = [], B['b2'], {}
    for p in PARTS:
        new = forecast(t, B['b2'], got + [p], o)
        res[p] = lead(t, new, now, m, 90) | {'left': p in o['left']}
        res[p]['pass'] = res[p]['pass'] and p not in o['left']
        if res[p]['pass']: got, now = got + [p], new
    out = dict(fmt=fmt, role=role, tours=int(m.sum()), men=int(t.pid[m].nunique()), wickets=int(t.K[m].sum()), parts=res, kept=got, beats={k: lead(t, now, B[k], m, 95) for k in B}, honest=honest(t, now, role, m))
    R, K = t.R.to_numpy(float)[m], t.K.to_numpy(float)[m]
    out['miss'] = {k: round(float((K * abs(np.log(np.maximum(R, 1) / np.maximum(K, 1) / v[m]))).sum() / K.sum()), 4) for k, v in {**B, 'ours': now}.items()}
    out['pass'] = 'country' in got and out['honest']['pass'] and all(x['pass'] for x in out['beats'].values())
    return out


def show(r):
    print(r['fmt'], r['role'], r['tours'], 'tours', r['men'], 'men', r['wickets'], 'wickets | kept', r['kept'], '| FORECAST', 'PASSES' if r['pass'] else 'FAILS')
    for k, v in [*r['parts'].items(), *r['beats'].items(), ('honest', r['honest']), ('miss', r['miss'])]: print('  ', k, v)


if __name__ == '__main__':
    what = sys.argv[1]
    if what == 'tune':
        both = [sys.argv[2:4]] if len(sys.argv) > 3 else itertools.product(START, ('bat', 'bowl'))
        for f, r in both: OPT[f'{f}_{r}'] = tune(f, r)
        (ROOT / 'data' / 'away').mkdir(exist_ok=True)
        (ROOT / 'data' / 'away' / 'choices.json').write_text(json.dumps(OPT, indent=1).replace('Infinity', '1e9'))
    if what == 'practice':
        for k, o in OPT.items(): show(judge(*k.split('_'), o, odd=0))
    if what == 'judge':
        out = {k: judge(*k.split('_'), o) for k, o in OPT.items()}
        (IN / 'check.json').write_text(json.dumps(out, indent=1))
        for r in out.values(): show(r)
