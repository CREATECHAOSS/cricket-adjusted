"""The Next Ten Years: how strong will each men's side be 1, 3, 5 and 10 years on, and does knowing the ages of its men help?

    python scripts/heavy.py --need 1 scripts/dynasty_model.py practice      # forecasts of the years before FINAL. As often as you like
    python scripts/heavy.py --need 1 scripts/dynasty_model.py final         # FINAL on. Looked at ONCE -> data/dynasties/check.json

It stands at the end of a year, knows only what was known then (dynasty_data.py), and says how each full member will do 1, 3, 5 and 10 years on.
How a side did in a year is its results that year, allowing for each opponent's strength and the ground, against the average of the eight strongest.
Every forecast is learnt from pairs of years already over, the three formats together. Each side-year counts n / (n + 6) for its n matches.

    same      as strong as today
    country   pulled towards the side's own average over all its years so far, by as much as past sides were
    pack      pulled towards the middle of all sides, by as much as past sides were: "great sides come back to the pack"
    men       pack, and what the men it has now are still expected to add then: each man's record times the share of matches Career Forecasts'
              model gives him that many years on, which turns on his age, against the other sides that year
    ages      pack, and the average age of the eleven

Practice, on Tests and ODIs to 2009 and T20Is to 2018, picked these from about 15 ways of using past strength and the men. Trend, the other formats,
newcomers and the young added nothing steady there, nor did any use of the men. League players and uncapped newcomers are left out because The Scout
and One Cricket could not forecast them.

THE RULE, committed before any forecast of a year from FINAL on was scored. Each format and each distance by itself:
(1) pack has a smaller squared error than same and than country, on the practice years (if it has 15 forecasts there) and again from FINAL on;
(2) over all those years together the 90% range of its lead over each is above 0, sides and three-year blocks of years being dealt again together
    (the same form as Greatest Sides' rule: a dozen sides in 17 years can't settle it alone);
(3) from FINAL on its 80% ranges hold between 70% and 90% of the time.
Passed: that distance is published for that format. Nothing passed: write-up only. Only short distances: only those, and a new name.
THE KEY QUESTION, by itself: do the men's ages add anything to past strength? For each distance, all formats together, men must beat pack from FINAL on,
with a 90% range above 0 over all years, dealt again the same way. If it does anywhere, that forecast is published there instead (it must then pass 1 to 3 too) and the page lets
readers take a man away. If not, it says so and there is no such choice. ages is reported beside it and decides nothing.
ODDS of being the strongest side are shown for a format and distance only if it passed and, over the forecasts from FINAL on, they score better (log loss) than
an equal chance for every side, and better than giving today's strongest side the share of times the strongest has stayed so, the rest splitting what's left.
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from career_data import FULL  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK, DEST = ROOT / '.refresh' / 'dynasties', ROOT / 'data' / 'dynasties'
FORMATS, AHEAD = ('TEST', 'ODI', 'T20I'), (1, 3, 5, 10)
FINAL = {'TEST': 2010, 'ODI': 2010, 'T20I': 2019}
MODELS = {'same': [], 'country': ['one', 'gap'], 'pack': ['one', 'v'], 'men': ['one', 'v', 'left'], 'ages': ['one', 'v', 'age']}
RIDGE, LEAST, HALF = 5., 40, 6


def table():
    """One row per format, side and year-end: strength, the side's average so far, and what its men are still expected to add."""
    R, D, M = (pd.concat([pd.read_parquet(WORK / f'{f}_{k}.parquet') for f in FORMATS], ignore_index=True) for k in ('sides', 'did', 'men'))
    R, D, M = (x[x.side.isin(FULL)].copy() for x in (R, D, M))
    key = ['fmt', 'year', 'side']
    M['age'] = M.age.fillna(28)
    g = {}
    for h in AHEAD:
        M['x'] = M[f'k{h}'].fillna(0) * np.maximum(M.value, 0)
        g[f'left{h}'] = M.groupby(key).x.sum()
    M['x'] = M.age * M.share
    g['age'] = M.groupby(key).x.sum() / M.groupby(key).share.sum()
    R = R.drop(columns='n').merge(pd.DataFrame(g).reset_index(), on=key).sort_values(key).reset_index(drop=True)
    for c in g:
        R[c] -= R.groupby(['fmt', 'year'])[c].transform('mean')
    R['gap'] = R.sort_values('year').groupby(['fmt', 'side']).v.transform(lambda x: x.expanding().mean()) - R.v
    return R, D


def pairs(R, D, h):
    """Every forecast that can be scored: the table at the end of `year`, and how the side did in `then`, h years on."""
    P = R.merge(D.assign(then=D.year, year=D.year - h), on=['fmt', 'year', 'side'])
    return P.assign(w=P.n / (P.n + HALF), one=1., left=P[f'left{h}']).reset_index(drop=True)


def learn(P, cols):
    """Weights for how much a side's strength changes, each pulled towards none."""
    if not cols or not len(P):
        return np.zeros(len(cols))
    s = P[cols].std().replace(0, 1).fillna(1).to_numpy()
    X, w = P[cols].to_numpy(float) / s, P.w.to_numpy()
    return np.linalg.solve((X * w[:, None]).T @ X + RIDGE * np.eye(len(cols)), (X * w[:, None]).T @ (P.o - P.v).to_numpy()) / s


def forecast(P, cols):
    """Each year-end's forecasts, learnt only from years already played by then."""
    out = np.full(len(P), np.nan)
    for t in np.unique(P.year):
        on, past = (P.year == t).to_numpy(), P[P.then <= t]
        if len(past) >= LEAST:
            out[on] = P.v[on] + (P.loc[on, cols].to_numpy(float) @ learn(past, cols) if cols else 0)
    return out


def luck(D):
    """A single match's spread about the side's strength that year, squared, by format."""
    d = D[D.n > 3]
    return ((d.s ** 2 * (d.n - 1)).groupby(d.fmt).sum() / (d.n - 1).groupby(d.fmt).sum()).to_dict()


def drift(P, p, t, noise, least=30):
    """How far sides have strayed from such forecasts by the end of year t beyond the luck of the matches, squared."""
    on = (P.then <= t).to_numpy() & np.isfinite(p)
    if on.sum() < least:
        return np.nan
    e = (P.o - p)[on] ** 2 - P.fmt[on].map(noise) / P.n[on]
    return max(float(np.average(e, weights=P.w[on])), .002)


def lead(P, a, b, on, seed=1, deals=2000):
    """Mean lead of forecast a over b in squared error (x 1,000), with its 90% range: sides and three-year blocks dealt again together."""
    d, w = (((P.o - b) ** 2 - (P.o - a) ** 2) * 1000).to_numpy()[on], P.w.to_numpy()[on]
    s, S = pd.factorize(P.side[on])
    y, Y = pd.factorize(P.then[on] // 3)
    A, W = np.zeros((len(S), len(Y))), np.zeros((len(S), len(Y)))
    np.add.at(A, (s, y), d * w), np.add.at(W, (s, y), w)
    r, out = np.random.default_rng(seed), []
    for _ in range(deals):
        i, j = np.bincount(r.integers(0, len(S), len(S)), minlength=len(S)), np.bincount(r.integers(0, len(Y), len(Y)), minlength=len(Y))
        out.append(i @ A @ j / max(i @ W @ j, 1e-9))
    return [round(float(v), 2) for v in (A.sum() / W.sum(), *np.quantile(out, (.05, .95)))]


def firsts(p, sd, sims=4000, seed=1):
    """Each side's chance of being the strongest."""
    x = p + sd * np.random.default_rng(seed).normal(size=(sims, len(p)))
    return (np.bincount(x.argmax(1), minlength=len(p)) + .5) / (sims + .5 * len(p))


def odds(R, P, p, h, fmt, which, noise):
    """Log loss of three ways to say who will be strongest h years on, over the year-ends whose answer falls in the years wanted."""
    v = {k: g.set_index('side').v for k, g in R[R.fmt == fmt].groupby('year')}
    kept, got = [], []
    for t in sorted(v):
        if t + h not in v:
            continue
        top, best = v[t].idxmax(), v[t + h].idxmax()
        on = ((P.fmt == fmt) & (P.year == t)).to_numpy()
        tau = drift(P, p, t, noise)
        known = [k for y, k in kept if y <= t]
        if which(t + h) and np.isfinite(tau) and np.isfinite(p[on]).all() and best in set(P.side[on]) and on.sum() > 3:
            n, stay = on.sum(), (sum(known) + 1) / (len(known) + 2)
            q = dict(zip(P.side[on], firsts(p[on], np.sqrt(tau))))
            got.append((-np.log(q[best]), np.log(n), -np.log(stay if best == top else (1 - stay) / (n - 1))))
        kept.append((t + h, best == top))
    return [len(got), *(round(float(x), 3) for x in np.mean(got, 0))] if got else [0]


def judge(final):
    R, D = table()
    noise = luck(D[[FINAL[f] > y for f, y in zip(D.fmt, D.year)]])
    out, key = {}, {}
    for h in AHEAD:
        P = pairs(R, D, h)
        if not final:
            P = P[P.then < P.fmt.map(FINAL)].reset_index(drop=True)
        q = {k: forecast(P, c) for k, c in MODELS.items()}
        late, known = (P.then >= P.fmt.map(FINAL)).to_numpy(), np.isfinite(q['pack'])
        when = known & (late if final else ~late)
        key[h] = dict(n=int(known.sum()), n_look=int(when.sum()), **{k: dict(look=lead(P, q[k], q['pack'], when), all=lead(P, q[k], q['pack'], known)) for k in ('men', 'ages')})
        use = 'men' if key[h]['men']['look'][0] > 0 and key[h]['men']['all'][1] > 0 else 'pack'
        for f in FORMATS:
            mine = (P.fmt == f).to_numpy()
            on = when & mine
            if on.sum() < 15:
                continue
            miss = lambda i: {k: round(float(1000 * np.average(((P.o - v) ** 2)[i], weights=P.w[i])), 2) for k, v in q.items()}
            before = known & ~late & mine
            sd = {t: np.sqrt(drift(P, q[use], t, noise)) for t in np.unique(P.year)}
            wide = 1.2816 * np.sqrt(P.year.map(sd) ** 2 + P.fmt.map(noise) / P.n)
            ok = on & np.isfinite(wide)
            r = dict(use=use, n=int(on.sum()), error=miss(on), n_before=int(before.sum()), error_before=miss(before) if before.sum() >= 15 else None,
                     **{k: lead(P, q[use], q[k], known & mine) for k in ('same', 'country')}, held=round(float((np.abs(P.o - q[use]) <= wide)[ok].mean()), 3))
            better = all(e is None or e[use] < min(e['same'], e['country']) for e in (r['error'], r['error_before']))
            r['passed'] = bool(better and min(r['same'][1], r['country'][1]) > 0 and .7 <= r['held'] <= .9)
            r['odds'] = odds(R, P, q[use], h, f, (lambda y: y >= FINAL[f]) if final else (lambda y: y < FINAL[f]), noise)
            r['show_odds'] = bool(r['passed'] and r['odds'][0] and r['odds'][1] < min(r['odds'][2:]))
            out[f'{f} {h}'] = r
            print(f, h, r, flush=True)
        print('KEY', h, key[h], flush=True)
    return dict(trials=out, key=key)


if __name__ == '__main__':
    final = sys.argv[1] == 'final'
    r = judge(final)
    if final:
        DEST.mkdir(parents=True, exist_ok=True)
        assert not (DEST / 'check.json').exists(), 'looked at once already'
        (DEST / 'check.json').write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8', newline='\n')
