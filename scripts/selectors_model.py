"""The Selectors: what a man was likely to do next, from earlier matches only, and whether that beats the simple rule.

    python scripts/heavy.py scripts/selectors_model.py look       # years up to 2014, for choosing
    python scripts/heavy.py scripts/selectors_model.py judge      # 2015 on, once: writes data/selectors/check.json

For each format and craft (batting, bowling) the thing projected is runs a match better than an average man in the same conditions.
SIMPLE is the rule to beat: his career figure and his last ten matches in that format, each pulled towards the average for a man with that
little behind him, in the mix that worked best in earlier years. MODEL also sees his other formats, the T20 leagues, how his record
bends over time, his age, and how much he bowls. Both are fitted again before every year, on earlier years only.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
WORK, DATA = ROOT / '.refresh/selectors', ROOT / 'data/selectors'
FMTS, CRAFTS = ('TEST', 'ODI', 'T20I'), ('bat', 'bowl')
FAMILIES = ('TEST', 'ODI', 'T20I', 'LEAGUE')
HALVES = dict(ten=None, h15=15, h50=50, all=None)              # memory, in matches
PULL = dict(TEST=12, ODI=20, T20I=25, LEAGUE=25)               # matches' worth of the average man mixed into every figure
START = dict(TEST=1960, ODI=1985, T20I=2009)                   # first year judged; earlier ones only teach
HELD = 2015
RIDGE, MEMORY = 5000, 25                                       # chosen on years up to 2014: how hard the model is held back, and how fast old years fade
LEAST = dict(TEST=60, ODI=18, T20I=12, LEAGUE=12)             # balls that count as a proper spell


def days(x):
    return pd.to_datetime(x).astype('datetime64[s]')


def states(perf, craft):
    """After each of his matches in each kind of cricket: how many, and his mean over several memories. Sorted by date."""
    x = perf[perf[craft].notna()].sort_values(['fmt', 'pid', 'date'], kind='stable')
    out = []
    for fam, g in x.groupby('fmt', sort=False):
        y, new = g[craft].to_numpy(float), np.r_[True, g.pid.values[1:] != g.pid.values[:-1]]
        n = np.arange(len(g)) - np.maximum.accumulate(np.where(new, np.arange(len(g)), 0)) + 1
        c = np.cumsum(y)
        before = np.where(np.arange(len(g)) - n >= 0, np.r_[c, 0][np.arange(len(g)) - n], 0)
        s = dict(n=n, all=(c - before) / (n + PULL[fam]))
        m = np.minimum(n, 10)
        s['ten'] = (c - np.where(np.arange(len(g)) - m >= 0, np.r_[c, 0][np.arange(len(g)) - m], 0)) / (m + PULL[fam] / 3)
        for h in (15, 50):
            k, a, w, S, W = .5 ** (1 / h), np.empty(len(g)), np.empty(len(g)), 0., 0.
            for i in range(len(g)):
                if new[i]:
                    S = W = 0.
                S, W = S * k + y[i], W * k + 1
                a[i], w[i] = S, W
            s[f'h{h}'] = a / (w + PULL[fam])
        out.append(pd.DataFrame(dict(fmt=fam, pid=g.pid.values, date=g.date.values, **s)))
    return pd.concat(out, ignore_index=True)


def features(ask, st, people, usage):
    """ask: rows of (pid, date). What was known about him the day before."""
    f = ask[['pid', 'date']].reset_index(drop=True).copy()
    f['i'], f['day'] = np.arange(len(f)), days(f.date)
    f = f.sort_values('day', kind='stable')
    for fam in FAMILIES:
        s = st[st.fmt == fam].drop(columns='fmt').drop_duplicates(['pid', 'date'], keep='last')
        s = s.assign(day=days(s.date)).drop(columns='date').sort_values('day', kind='stable')
        s = s.assign(seen=s.day).rename(columns={c: f'{fam}_{c}' for c in ('n', 'all', 'ten', 'h15', 'h50', 'seen')})
        f = pd.merge_asof(f, s, on='day', by='pid', allow_exact_matches=False)
        f[f'{fam}_gap'] = ((f.day - f[f'{fam}_seen']).dt.days / 365.25).clip(0, 6).fillna(6)
    f = pd.merge_asof(f, usage, on='day', by='pid', allow_exact_matches=False)
    born = pd.to_datetime(f.pid.map(people.set_index('pid').born), errors='coerce')
    f['age'] = (f.day - born).dt.days / 365.25
    f.loc[~f.age.between(14, 55), 'age'] = np.nan
    f['age_known'], f['age'] = f.age.notna().astype(float), f.age.fillna(27)
    return f.sort_values('i').drop(columns=['i', 'day', *[f'{k}_seen' for k in FAMILIES]]).reset_index(drop=True).fillna(0)


def used(perf):
    """What he had been asked to do lately, over his last twenty matches of any sort: shares of an innings bowled and faced, how often he bowled a proper spell and how often he batted."""
    x = perf.sort_values(['pid', 'date'], kind='stable')
    size = x.fmt.map(dict(TEST=500, ODI=60, T20I=24, LEAGUE=24))
    a = pd.DataFrame(dict(pid=x.pid, day=days(x.date), share=(x.balls.fillna(0) / size).clip(0, 1), runs_share=(x.faced.fillna(x.runs * 2).fillna(0) / size).clip(0, 1),
                          bowls=(x.balls.fillna(0) >= x.fmt.map(LEAST)).astype(float), bats=x.bat.notna().astype(float)))
    k = ['share', 'runs_share', 'bowls', 'bats']
    a[k] = a.groupby('pid')[k].rolling(20, min_periods=1).mean().reset_index(level=0, drop=True)
    return a.drop_duplicates(['pid', 'day'], keep='last').sort_values('day', kind='stable')


def lessons(perf, fmt, craft, st, people, usage):
    """The matches a craft is learnt and judged on, with what was known before each. Bowling: men who had bowled a proper spell in two of every five
    of their last twenty matches, however much they bowled this time (and first-timers who bowled one)."""
    x = perf[(perf.fmt == fmt) & perf[craft].notna()].sort_values('date', kind='stable').reset_index(drop=True)
    f = features(x, st, people, usage)
    if craft == 'bowl':
        new = f[[f'{k}_n' for k in FAMILIES]].sum(axis=1).eq(0)
        ok = (f.bowls >= .4) | new & (x.balls >= LEAST[fmt])
        x, f = x[ok].reset_index(drop=True), f[ok].reset_index(drop=True)
    return x, f


def design(f, fmt):
    """The model's columns, and the simple rule's."""
    simple = np.column_stack([f[f'{fmt}_all'], f[f'{fmt}_ten'], np.exp(-f[f'{fmt}_n'] / 5)])
    cols = [f[f'{fam}_{k}'] for fam in FAMILIES for k in ('all', 'h15', 'h50', 'ten')]
    cols += [np.log1p(f[f'{fam}_n']) for fam in FAMILIES] + [np.exp(-f[f'{fam}_n'] / 5) for fam in FAMILIES]
    old = f.age - 28
    cols += [old, old ** 2 / 10, np.maximum(old - 6, 0), f.age_known, f.share, f.runs_share, f.share ** 2, f[f'{fmt}_gap'], old * f[f'{fmt}_h50'] / 5, f[f'{fmt}_h15'] * np.exp(-f[f'{fmt}_gap'])]
    return simple, np.column_stack(cols)


def fit(X, y, w, ridge):
    mu, sd = np.average(X, axis=0, weights=w), X.std(0) + 1e-9
    Z, m = (X - mu) / sd, np.average(y, weights=w)
    A = (Z * w[:, None]).T @ Z + ridge * np.eye(Z.shape[1])
    b = np.linalg.solve(A, (Z * w[:, None]).T @ (y - m))
    return lambda Q: m + (Q - mu) / sd @ b


def forecasts(fmt, craft, perf, st, people, usage, first, last, ridge=RIDGE, memory=MEMORY):
    """For every match played in the years asked for: what each rule expected, fitted on the years before it."""
    x, f = lessons(perf, fmt, craft, st, people, usage)
    S, M = design(f, fmt)
    y, year = x[craft].to_numpy(float), x.date.str[:4].astype(int).to_numpy()
    top = np.quantile(np.abs(y), .995)
    y = np.clip(y, -top, top)
    simple, model, flat = (np.full(len(x), np.nan) for _ in range(3))
    for Y in range(first, last + 1):
        old, now = year < Y, year == Y
        if now.any() and old.sum() > 300:
            w = .5 ** ((Y - year[old]) / memory)
            simple[now], model[now] = fit(S[old], y[old], w, 1)(S[now]), fit(M[old], y[old], w, ridge)(M[now])
            flat[now] = np.average(y[old], weights=w)
    return x.assign(y=y, year=year, simple=simple, model=model, flat=flat, n=f[f'{fmt}_n'].values, plain=(f[f'{fmt}_all'] + f[f'{fmt}_ten']).values / 2)[~np.isnan(model)]


def score(r, seed=1, times=400):
    """How much closer than the simple rule, as a share of what the simple rule itself explains; ranges from redrawing players."""
    e = lambda k: (r.y - r[k]) ** 2
    g = pd.DataFrame(dict(pid=r.pid, a=e('simple') - e('model'), b=e('flat') - e('simple'), c=e('plain') - e('model'), one=1.)).groupby('pid').sum().to_numpy()
    rng = np.random.default_rng(seed)
    draw = np.stack([g[rng.integers(0, len(g), len(g))].sum(0) for _ in range(times)])
    t = g.sum(0)
    lo, hi = np.quantile(draw[:, 0] / draw[:, 3], [.025, .975])
    slope = np.polyfit(r.model, r.y, 1)[0]
    d = dict(matches=len(r), men=len(g), simple=round(t[1] / t[3], 2), better=round(t[0] / t[3], 3), low=round(lo, 3), high=round(hi, 3), gain=round(100 * t[0] / t[1], 1), over_plain=round(t[2] / t[3], 2),
                slope=round(slope, 2), r_simple=round(np.corrcoef(r.simple, r.y)[0, 1], 3), r_model=round(np.corrcoef(r.model, r.y)[0, 1], 3))
    return {k: v if isinstance(v, int) else float(v) for k, v in d.items()}


def everything():
    perf, people = pd.read_parquet(WORK / 'perf.parquet'), pd.read_parquet(WORK / 'people.parquet')
    for c, n in (('bat', 'faced'), ('bowl', 'balls')):
        perf[c] = perf[c].where(perf[n].notna() | perf.runs.notna() if c == 'bat' else perf[n] > 0)
    return perf, people, used(perf), {c: states(perf, c) for c in CRAFTS}


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('do', choices=['look', 'judge'])
    o = a.parse_args()
    perf, people, usage, st = everything()
    if o.do == 'look':
        perf = perf[perf.date < str(HELD)]
        for fmt in FMTS:
            for craft in CRAFTS:
                for ridge, memory in ((1000, 25), (5000, 25)):
                    r = forecasts(fmt, craft, perf, st[craft], people, usage, START[fmt], HELD - 1, ridge, memory)
                    print(fmt, craft, ridge, memory, score(r, times=200), flush=True)
