"""Burnout: does bowling too much ruin fast bowlers?

    python scripts/heavy.py --need 2 scripts/burnout_data.py      # the tables first
    python scripts/heavy.py --need 2 scripts/burnout.py try       # 2016-2021 forecast from 2015 and before. As often as you like
    python scripts/heavy.py --need 2 scripts/burnout.py final     # 2022-2026. Looked at ONCE

THE RULES, committed on 28 December 2026 before any result from 2022 on was looked at. Fast bowlers who had already played for a full member.
Fitted on matches before 2022, tested on 2022 to 21 December 2026.
  Four claims. Workload forecasts (1) how well he bowls in his next match, (2) a long absence starting after this match, (3) whether he is still bowling
  300 balls a year in the third year on, (4) how well he bowls over the next three years.
  A. FORECAST. Workload added to age, ability, form, past absences and fixtures makes the miss smaller, with a one-sided chance of luck below .025,
     shared over the four claims by Holm's method. Whole men are drawn again for the range.
  B. DIRECTION. More bowling must go with worse. For (1) and (2): the same man against himself, 100 more balls in the last 28 days is worse, its 95%
     range on 2022-2026 clear of nothing, and worse for fast bowlers than for spinners. For (3) and (4): the weights on load, days and career balls add up to worse.
  A page is built only if at least one claim passes A and B. Good men are bowled more, so a claim that passes A with the wrong direction says
  nothing about burnout and gets no page.
  Reported whatever happens: the popular rule (last week over 1.5 times the month's average week) as a rival, trees in place of the plain model, spinners
  and batters, his side's fixtures (a schedule he didn't choose), and how big a planted cost would have been seen.
  Said in advance: on 2016-2021 none of the four passed. A planted 3 runs per 100 balls for each 100 bowled in 28 days would have passed (1).
Not seen by any of this: domestic first-class and 50-over cricket, nets, and injuries. An absence is only an absence: hurt, rested, dropped or retired.
"""
import csv
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from every_ball import FULL_MEMBERS, GROUPS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT, DEST = ROOT / '.refresh' / 'burnout', ROOT / 'data' / 'burnout'
WICKET = {'TEST': 32., 'ODI': 30., 'T20': 7.}                    # runs a wicket is worth
LEAST = {'TEST': 60, 'ODI': 24, 'T20': 12}                       # balls bowled for a match to count as a measure of form
PRIOR = {'TEST': 1500, 'ODI': 900, 'T20': 400}                   # balls of ordinary bowling added to every record
AWAY, AHEAD = 120, 4                                             # a long absence: nowhere on file for 120 days, in which his side played 4 matches or more in his formats
FIRST = '2005-01-01'                                             # before this the files are too young to know a man's load
BASE_A = ['lvl', 'lvl_other', 'recent', 'n', 'age', 'age2', 'years', 'fmt_ODI', 'fmt_T20', 'league']
BASE_B = ['lvl', 'recent', 'now', 'age', 'age2', 'years', 'share', 'gone', 'gone_rate', 'ahead', 'soon', 'fmt_ODI', 'fmt_T20', 'league', 'days365', 'last_year']
LOAD = ['b7', 'b28', 'b90', 'b365', 'd7', 'd28', 'd90', 'career', 'gap', 'formats', 'leagues', 'jump']
JUMP = ['sharp']


def styles():
    with open(ROOT / 'data' / 'bowler_styles.csv', encoding='utf-8', newline='') as f:
        return {r['cricsheet_id']: r['style'] for r in csv.DictReader(f)}


def ages():
    from how_soon import born
    b, out = born(), {}
    for f in ('ODI', 'TEST'):
        out.update({k[2:]: b[v] for k, v in json.loads((ROOT / '.refresh' / 'wins' / f'link_{f}.json').read_text()).items() if v in b})
    return out


def per_man(g, sides, born):
    """Everything known about one man at each of his matches. Loads count only days before the match (A) or up to its end (B)."""
    m = g.drop_duplicates('mid').sort_values(['start', 'mid']).reset_index(drop=True)
    day = g.day.to_numpy('datetime64[D]').astype(int)
    order = np.argsort(day, kind='stable')
    day, balls, faced = day[order], g.bowled.to_numpy()[order], g.faced.to_numpy()[order]
    cb, cf = np.r_[0, balls.cumsum()], np.r_[0, faced.cumsum()]
    udays = np.unique(day)
    start = m.start.to_numpy('datetime64[D]').astype(int)
    end = g.groupby('mid').day.max().reindex(m.mid).to_numpy('datetime64[D]').astype(int)
    out = {}
    for tag, at in (('', start), ('e_', end + 1)):
        hi = np.searchsorted(day, at)
        for w in (7, 28, 90, 365):
            lo = np.searchsorted(day, at - w)
            out[f'{tag}b{w}'], out[f'{tag}f{w}'] = cb[hi] - cb[lo], cf[hi] - cf[lo]
            out[f'{tag}d{w}'] = np.searchsorted(udays, at) - np.searchsorted(udays, at - w)
        out[f'{tag}career'] = cb[hi]
        out[f'{tag}gap'] = np.minimum(np.where(hi > 0, at - day[np.maximum(hi - 1, 0)], 365), 365)
        code, lg = m.fmt.map({'TEST': 0, 'ODI': 1, 'T20': 2}).to_numpy(), m.comp.where(~m.comp.isin(['TEST', 'ODI', 'T20I']), '').to_numpy()
        lo, up = np.searchsorted(start, at - 365), np.searchsorted(start, at)
        out[f'{tag}formats'] = [len(set(code[a:b])) for a, b in zip(lo, up)]
        out[f'{tag}leagues'] = [len(set(lg[a:b]) - {''}) for a, b in zip(lo, up)]
    for k, v in out.items():
        m[k] = v
    # form: runs better than the others in the match a ball, wickets counted
    v = m.fmt.map(WICKET).to_numpy()
    val, n = ((m.par_c - m.c) + v * (m.w - m.par_w)).fillna(0).to_numpy(), m.groupby('mid').ngroup().to_numpy() * 0.
    n = g.groupby('mid').bowled.sum().reindex(m.mid).to_numpy().astype(float)
    m['balls'], m['y'] = n, np.where(n > 0, val / np.maximum(n, 1), np.nan)
    past = {}
    for i, f in enumerate(('TEST', 'ODI', 'T20')):
        here = (m.fmt == f).to_numpy()
        decay = .5 ** (1 / 30)
        s = k = r = q = 0.
        A, B = np.zeros(len(m)), np.zeros(len(m))
        Ae = np.zeros(len(m))
        for j in range(len(m)):
            A[j], B[j] = s / (k + PRIOR[f]), r / (q + PRIOR[f] / 4)
            if here[j]:
                s, k, r, q = s * decay + val[j], k * decay + n[j], r * .6 + val[j], q * .6 + n[j]
            Ae[j] = s / (k + PRIOR[f])
        past[f] = A, B, Ae
    scale = {'TEST': .10, 'ODI': .12, 'T20': .12}                                 # spread of men, roughly, so the formats can be added
    f = m.fmt.to_numpy()
    m['lvl'] = [past[x][0][j] / scale[x] for j, x in enumerate(f)]
    m['recent'] = [past[x][1][j] / scale[x] for j, x in enumerate(f)]
    m['lvl_other'] = [sum(past[o][0][j] / scale[o] for o in past if o != x) / 2 for j, x in enumerate(f)]
    m['y'] /= m.fmt.map(scale)
    m['now'] = (m.y * m.balls / (m.balls + 200)).fillna(0)
    m['n'] = np.log1p(np.arange(len(m)))
    intl = m.comp.isin(['TEST', 'ODI', 'T20I']).to_numpy()
    first = start[intl][0] if intl.any() else 10 ** 9
    m['capped'] = start > first
    t = start / 365.25 + 1970
    m['years'], m['age'] = t - t[0], t - born
    # long absences from everything on file
    m['next_gap'] = np.r_[start[1:], 10 ** 6] - end
    side = m.side.where(intl).ffill()
    m['nation'] = side
    S = sides.get(side.dropna().iloc[-1]) if intl.any() else None
    m['ahead'] = m['soon'] = m['share'] = np.nan
    if S is not None:
        st, sf = S
        mine = {f: start[(m.fmt == f).to_numpy() & intl] for f in WICKET}
        ah, so, sh = [], [], []
        for e in end:
            keep, tot, got = [], 0, 0
            for f in WICKET:
                x = st[sf == f]
                a, b = np.searchsorted(x, [e - 365, e + 1])
                p = np.searchsorted(mine[f], e + 1) - np.searchsorted(mine[f], e - 365)
                tot, got = tot + b - a, got + p
                if b > a and p >= .4 * (b - a):
                    keep.append(x[np.searchsorted(x, e + 1):np.searchsorted(x, e + AWAY)])
            keep = np.sort(np.concatenate(keep)) if keep else np.zeros(0)
            ah.append(len(keep)); so.append(keep[0] - e if len(keep) else AWAY); sh.append(got / tot if tot else 0)
        m['ahead'], m['soon'], m['share'] = ah, so, sh
    m['away'] = ((m.next_gap >= AWAY) & (m.ahead >= AHEAD)).astype(int)
    m['gone'] = np.r_[0, m.away.cumsum()[:-1]]
    m['gone_rate'] = m.gone / (m.years + 2)
    # his side's own fixtures in his formats: a schedule he did not choose
    if S is not None:
        for w in (28, 90, 365):
            m[f'side{w}'] = np.searchsorted(st, start) - np.searchsorted(st, start - w)
            m[f'e_side{w}'] = np.searchsorted(st, end + 1) - np.searchsorted(st, end + 1 - w)
    return m


def build():
    w, s = pd.read_parquet(OUT / 'work.parquet'), pd.read_parquet(OUT / 'sides.parquet')
    s = s[s.comp.isin(['TEST', 'ODI', 'T20I'])].sort_values('start')
    sides = {k: (g.start.to_numpy('datetime64[D]').astype(int), g.fmt.to_numpy()) for k, g in s.groupby('side')}
    st, born = styles(), ages()
    w = w[w.pid.isin(born)]
    m = pd.concat([per_man(g, sides, born[p]) for p, g in w.groupby('pid')], ignore_index=True)
    m['style'] = m.pid.map(st).fillna('')
    bowler = m.groupby('pid').balls.transform('mean')
    m['kind'] = np.where(bowler < 9, 'Batter', m['style'])
    m['age2'] = (m.age - 28) ** 2
    m['fmt_ODI'], m['fmt_T20'] = (m.fmt == 'ODI').astype(int), (m.fmt == 'T20').astype(int)
    m['league'] = (~m.comp.isin(['TEST', 'ODI', 'T20I'])).astype(int)
    m['last_year'] = m.start.dt.year
    for t in ('', 'e_'):
        m[t + 'jump'] = np.where(m[t + 'b28'] >= 60, m[t + 'b7'] / (m[t + 'b28'] / 4 + 1e-9), 0)       # last week over the month's average week
        m[t + 'sharp'] = (m[t + 'jump'] > 1.5).astype(int)
    m.to_parquet(OUT / 'men.parquet')
    return m


def prepare(m, kind, tag=''):
    d = m[(m.start >= FIRST) & m.capped & (m.kind == kind)].copy()
    for c in LOAD + JUMP:
        x = d[tag + c].astype(float)
        d['L_' + c] = np.log1p(x / 60) if c[0] == 'b' or c == 'career' else np.log1p(x) if c == 'gap' else x
    return d


def grids(a, b, X):
    mu, sd = a[X].mean(), a[X].std() + 1e-9
    return ((a[X] - mu) / sd).to_numpy(), ((b[X] - mu) / sd).to_numpy()


def ridge(a, b, X, lam=300.):
    A, B = grids(a, b, X)
    w = a.balls.to_numpy() / a.balls.mean()
    A1, B1 = np.c_[np.ones(len(A)), A], np.c_[np.ones(len(B)), B]
    P = lam * np.eye(A1.shape[1]); P[0, 0] = 0
    beta = np.linalg.solve(A1.T @ (A1 * w[:, None]) + P, A1.T @ (w * a.y.to_numpy()))
    return B1 @ beta, beta[1:]


def logit(a, b, X, lam=30.):
    from sklearn.linear_model import LogisticRegression
    A, B = grids(a, b, X)
    f = LogisticRegression(alpha=lam, max_iter=500).fit(A, a.away)
    return f.predict_proba(B)[:, 1], f.coef_[0]


def trees(a, b, X, y, weight=None, chance=False):
    from sklearn.ensemble import HistGradientBoostingClassifier as C, HistGradientBoostingRegressor as R
    kw = dict(max_iter=60, learning_rate=.05, max_leaf_nodes=8, min_samples_leaf=300, l2_regularization=50, random_state=1, early_stopping=False)
    f = (C if chance else R)(**kw).fit(a[X], a[y], sample_weight=weight)
    return f.predict_proba(b[X])[:, 1] if chance else f.predict(b[X])


def logloss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def gain(men, base, new, w=None, n=4000):
    """How much smaller the new model's miss is, in % of the base's, with a 95% range from drawing whole men again."""
    w = np.ones(len(base)) if w is None else w
    _, k = np.unique(men, return_inverse=True)
    a, b = np.bincount(k, w * base), np.bincount(k, w * new)
    r = np.random.default_rng(5).multinomial(len(a), np.full(len(a), 1 / len(a)), n)
    x = 100 * (1 - (r @ b) / (r @ a))
    return [round(float(v), 3) for v in (100 * (1 - b.sum() / a.sum()), *np.percentile(x, [2.5, 97.5]), (x <= 0).mean())]


def form(m, cut, stop, kind='Pace', cost=0):
    d = prepare(m, kind)
    d = d[(d.balls >= d.fmt.map(LEAST)) & d.y.notna()]
    d['y'] = d.y - cost * d.b28 / 1e4 / d.fmt.map({'TEST': .10, 'ODI': .12, 'T20': .12})              # a planted cost: runs per 100 balls for every 100 bowled in 28 days
    a, b = d[d.start < cut], d[(d.start >= cut) & (d.start < stop)]
    L = ['L_' + c for c in LOAD]
    w, y = b.balls.to_numpy(), b.y.to_numpy()
    miss = lambda p: (y - p) ** 2
    base = ridge(a, b, BASE_A)[0]
    nil = np.average(a.y, weights=a.balls)
    out = dict(rows=len(b), men=b.pid.nunique(), base_v_nothing=gain(b.pid, miss(nil), miss(base), w))
    full, beta = ridge(a, b, BASE_A + L)
    out['load'], out['jump rule'] = gain(b.pid, miss(base), miss(full), w), gain(b.pid, miss(base), miss(ridge(a, b, BASE_A + ['L_sharp'])[0]), w)
    out['trees'] = gain(b.pid, miss(base), miss(base + trees(a.assign(r=a.y - ridge(a, a, BASE_A)[0]), b, BASE_A + L, 'r', a.balls)), w)
    out['weights'] = dict(zip(LOAD, beta[len(BASE_A):].round(3).tolist()))
    return out


def absence(m, cut, stop, kind='Pace', risk=1.):
    d = prepare(m, kind, 'e_')
    d['days365'] = d.e_d365
    d = d[(d.ahead >= AHEAD) & d.lvl.notna()]
    if risk != 1:                                                                  # a planted risk: this many times likelier for every 100 bowled in 28 days
        d['away'] = np.where(np.random.default_rng(9).random(len(d)) < .022 * (risk ** (d.e_b28 / 100) - 1), 1, d.away)
    a, b = d[d.start < pd.Timestamp(cut) - pd.Timedelta(days=AWAY + 6)], d[(d.start >= cut) & (d.start < pd.Timestamp(stop) - pd.Timedelta(days=AWAY + 6))]
    L, y = ['L_' + c for c in LEAN['balls']], b.away.to_numpy()
    base = logit(a, b, BASE_B)[0]
    full, beta = logit(a, b, BASE_B + L)
    out = dict(rows=len(b), men=b.pid.nunique(), away=int(y.sum()), expected=round(float(base.sum())), base_v_nothing=gain(b.pid, logloss(y, np.full(len(y), a.away.mean())), logloss(y, base)))
    out['load'], out['jump rule'] = gain(b.pid, logloss(y, base), logloss(y, full)), gain(b.pid, logloss(y, base), logloss(y, logit(a, b, BASE_B + ['L_sharp'])[0]))
    tb = trees(a, b, BASE_B, 'away', chance=True)
    out['trees'] = gain(b.pid, logloss(y, tb), logloss(y, trees(a, b, BASE_B + L, 'away', chance=True)))
    out['weights'] = dict(zip(LEAN['balls'], beta[len(BASE_B):].round(3).tolist()))
    return out


LEAN = {'short': ['b7', 'b28'], 'month': ['b28', 'd28'], 'season': ['b90', 'b365'], 'balls': ['b7', 'b28', 'b90', 'b365'], 'career': ['career'], 'spread': ['formats', 'leagues', 'd90']}


def lean(m, cut, stop, kind='Pace'):
    """Practice only: small sets of loads, added on top of the plain model."""
    d = prepare(m, kind)
    d = d[(d.balls >= d.fmt.map(LEAST)) & d.y.notna()]
    a, b = d[d.start < cut], d[(d.start >= cut) & (d.start < stop)]
    e = prepare(m, kind, 'e_')
    e['days365'] = e.e_d365
    e = e[(e.ahead >= AHEAD) & e.lvl.notna()]
    c, f = e[e.start < pd.Timestamp(cut) - pd.Timedelta(days=AWAY + 6)], e[(e.start >= cut) & (e.start < pd.Timestamp(stop) - pd.Timedelta(days=AWAY + 6))]
    pa, pb = ridge(a, b, BASE_A)[0], logit(c, f, BASE_B)[0]
    for n, cols in LEAN.items():
        L = ['L_' + x for x in cols]
        q, wa = ridge(a, b, BASE_A + L)
        r, wb = logit(c, f, BASE_B + L)
        print(kind, n, 'form', gain(b.pid, (b.y - pa) ** 2, (b.y - q) ** 2, b.balls.to_numpy()), wa[-len(L):].round(2), 'absence', gain(f.pid, logloss(f.away, pb), logloss(f.away, r)), wb[-len(L):].round(2))


# ------------------------------------------------------------------------------------------------------- the slow question: years of heavy bowling
def years(m, kind='Pace'):
    """One row a man a year end: his load over the two years to then, and what he did over the next three."""
    d = m[(m.kind == kind) & m.capped]
    rows = []
    for pid, g in d.groupby('pid'):
        yr, b, v = g.start.dt.year.to_numpy(), g.balls.to_numpy(), (g.y * g.balls).fillna(0).to_numpy()
        born = g.start.iloc[0].year + g.start.iloc[0].dayofyear / 366 - g.age.iloc[0]
        for y in range(max(2006, yr.min() + 1), yr.max() + 1):
            two, old, nxt = (yr > y - 2) & (yr <= y), yr <= y - 2, (yr > y) & (yr <= y + 3)
            if b[two].sum() < 900:
                continue
            f = lambda k, p: v[k].sum() / (b[k].sum() + p)
            last = yr == y
            rows.append(dict(pid=pid, year=y, age=y + 1 - born, lvl=f(two | old, 1500), recent=f(two, 1000), lately=np.log1p(b[last].sum() / 60), test=(g.fmt[two] == 'TEST').mean(), t20=(g.fmt[two] == 'T20').mean(),
                             load=np.log(b[two].sum()), days=np.log(two.sum()), career=np.log(b[two | old].sum()), formats=g.fmt[two].nunique(), leagues=g.comp[two & (g.league == 1).to_numpy()].nunique(),
                             after=b[nxt].sum(), last_year=b[yr == y + 3].sum(), then=v[nxt].sum() / max(b[nxt].sum(), 1), balls=b[nxt].sum()))
    d = pd.DataFrame(rows)
    d['age2'], d['away'] = (d.age - 28) ** 2, (d.last_year < 300).astype(int)         # hardly bowling for his country or a league in the third year on
    return d


BASE_C, LOAD_C = ['age', 'age2', 'lvl', 'recent', 'test', 't20', 'lately'], ['load', 'days', 'career', 'formats', 'leagues']


def decline(m, cut, stop, kind='Pace'):
    d = years(m, kind)
    a, b = d[d.year + 3 < cut], d[(d.year + 1 >= cut) & (d.year + 3 < stop)]
    out = dict(rows=len(b), men=b.pid.nunique(), gone=int(b.away.sum()))
    p, (q, w) = logit(a, b, BASE_C)[0], logit(a, b, BASE_C + LOAD_C)
    y = b.away.to_numpy()
    out['still there'] = dict(base_v_nothing=gain(b.pid, logloss(y, np.full(len(y), a.away.mean())), logloss(y, p)), load=gain(b.pid, logloss(y, p), logloss(y, q)), weights=dict(zip(LOAD_C, w[-5:].round(3).tolist())))
    a, b = a[a.balls >= 600].assign(y=lambda x: x.then), b[b.balls >= 600].assign(y=lambda x: x.then)
    p, (q, w) = ridge(a, b, BASE_C, 30.)[0], ridge(a, b, BASE_C + LOAD_C, 30.)
    k, t = b.balls.to_numpy(), b.y.to_numpy()
    out['level'] = dict(rows=len(b), base_v_nothing=gain(b.pid, (t - np.average(a.y, weights=a.balls)) ** 2, (t - p) ** 2, k), load=gain(b.pid, (t - p) ** 2, (t - q) ** 2, k), weights=dict(zip(LOAD_C, w[-5:].round(3).tolist())))
    return out


# --------------------------------------------------------------------------------------------- the same man against himself, and schedules he didn't choose
def own(m, since, stop, kind='Pace', n=1000):
    """What a heavy load costs: his figures after a heavy spell of days less his own figures in that format in the two years around it. Runs per 100 balls and % of absences.
    dose: balls in the 28 days before, per 100. side: the same, moved only by how many matches his side had, whoever was picked."""
    d = prepare(m, kind)
    d = d[(d.start >= since) & (d.start < stop) & (d.balls >= d.fmt.map(LEAST)) & d.y.notna()].copy()
    d['Y'] = d.y * d.fmt.map({'TEST': .10, 'ODI': .12, 'T20': .12}) * 100
    d['grp'] = d.pid + d.fmt + (d.start.dt.year // 2).astype(str)
    d['m28'], d['m7'], d['m90'] = d.b28 / 100, d.b7 / 100, d.b90 / 300
    return within(d, d.Y, d.balls.astype(float), ['m7', 'm28', 'm90', 'sharp', 'side28'], n)


def own_away(m, since, stop, kind='Pace', n=1000):
    d = prepare(m, kind, 'e_')
    d = d[(d.start >= since) & (d.start < pd.Timestamp(stop) - pd.Timedelta(days=AWAY + 6)) & (d.ahead >= AHEAD)].copy()
    d['grp'] = d.pid
    d['m28'], d['m7'], d['m90'], d['sharp'], d['side28'] = d.e_b28 / 100, d.e_b7 / 100, d.e_b90 / 300, d.e_sharp, d.e_side28
    return within(d, d.away * 100., np.ones(len(d)), ['m7', 'm28', 'm90', 'sharp', 'side28'], n, ['age', 'ahead', 'soon', 'now', 'share', 'fmt_ODI', 'fmt_T20', 'league'])


def within(d, y, w, loads, n, others=('fmt_ODI',)):
    """Each load by itself, every column less the man's own average, with a 95% range from drawing whole men again."""
    _, g = np.unique(d.grp, return_inverse=True)
    _, k = np.unique(d.pid, return_inverse=True)
    s = np.bincount(g, w)
    less = lambda x: x - (np.bincount(g, w * x) / s)[g]
    Y, O, out = less(y.to_numpy(float)), np.stack([less(d[c].to_numpy(float)) for c in others], 1), {}
    r = np.random.default_rng(3).multinomial(k.max() + 1, np.full(k.max() + 1, 1 / (k.max() + 1)), n)
    for c in loads:
        X = np.c_[less(d[c].fillna(0).to_numpy(float)), O]
        q = X.shape[1]
        XX = np.stack([np.bincount(k, w * X[:, i] * X[:, j]) for i in range(q) for j in range(q)], 1)
        XY = np.stack([np.bincount(k, w * X[:, i] * Y) for i in range(q)], 1)
        f = lambda u: np.linalg.solve((u @ XX).reshape(q, q) + 1e-9 * np.eye(q), u @ XY)[0]
        out[c] = [round(float(f(np.ones(k.max() + 1))), 3), *np.percentile([f(u) for u in r], [2.5, 97.5]).round(3).tolist()]
    return out


def seen(m, cut, stop):
    """How big a cost would have shown? Known costs are planted and the same test run."""
    return dict(form={c: form(m, cut, stop, cost=c)['load'] for c in (1, 2, 3, 5)}, absence={k: absence(m, cut, stop, risk=k)['load'] for k in (1.1, 1.2, 1.35, 1.5)})


def attempt(cut, stop):
    m = pd.read_parquet(OUT / 'men.parquet')
    y, z = int(cut), int(stop[:4]) + (stop > stop[:4] + '-12')
    out = dict(cut=cut, stop=stop, men={k: dict(form=form(m, cut, stop, k), decline=decline(m, y, z, k), own_form=own(m, FIRST, stop, k), own_form_new=own(m, cut, stop, k)) for k in ('Pace', 'Spin')})
    for k in ('Pace', 'Spin', 'Batter'):
        out['men'].setdefault(k, {}).update(absence=absence(m, cut, stop, k), own_away=own_away(m, FIRST, stop, k), own_away_new=own_away(m, cut, stop, k))
    out['seen'] = seen(m, cut, stop)
    P = out['men']['Pace']
    claims = {'form': P['form']['load'], 'absence': P['absence']['load'], 'still there': P['decline']['still there']['load'], 'level': P['decline']['level']['load']}
    order, held = sorted(claims, key=lambda c: claims[c][3]), True
    out['verdict'] = {}
    for i, c in enumerate(order):
        held = held and claims[c][3] <= .025 / (len(order) - i)
        out['verdict'][c] = bool(held)
    S, w = out['men']['Spin'], P['decline']
    f, g = P['own_form_new']['m28'], P['own_away_new']['m28']
    bad = lambda x: sum(x['weights'][c] for c in ('load', 'days', 'career'))
    right = {'form': f[2] < 0 and f[0] < S['own_form_new']['m28'][0], 'absence': g[1] > 0 and g[0] > S['own_away_new']['m28'][0], 'still there': bad(w['still there']) > 0, 'level': bad(w['level']) < 0}
    out['direction'] = {c: bool(v) for c, v in right.items()}
    out['page'] = any(out['verdict'][c] and right[c] for c in claims)
    for k, v in out['men'].items():
        for n, x in v.items():
            print(k, n, json.dumps(x))
    print(json.dumps(out['seen']), out['verdict'], out['direction'], out['page'])
    return out


if __name__ == '__main__':
    if sys.argv[1:] == ['build']:
        build()
    elif sys.argv[1:] == ['try']:
        lean(pd.read_parquet(OUT / 'men.parquet'), '2016', '2022')
        attempt('2016', '2022')
    elif sys.argv[1:] == ['final']:
        DEST.mkdir(exist_ok=True)
        if (DEST / 'check.json').exists():
            sys.exit('Already looked at.')
        (DEST / 'check.json').write_text(json.dumps(attempt('2022', '2026-12-22'), indent=1) + '\n', encoding='utf-8', newline='\n')
