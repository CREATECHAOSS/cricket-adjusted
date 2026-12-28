"""Does the careers model (scripts/careers.py) know how much is left in a career? Stands at the end of a past year, sees nothing after it,
and forecasts what every man active then (a match in the last two years) would add by a later date.

    python scripts/careers_test.py test dev             # cut-offs before 2010, results known by the end of 2010: for choosing settings
    python scripts/careers_test.py test final save      # end of 2010, 2014 and 2018, results to the end of 2026; `save` writes data/careers/tests/

THE RULE, written on 28 December 2026 before any forecast from the end of 2010, 2014 or 2018 was scored. Settings were chosen on earlier
cut-offs only. Tests, ODIs and T20Is (2014 and 2018 only: T20Is began in 2005), runs and wickets, are six separate questions. One passes if,
over all its men and cut-offs together,

1. its ranges are better placed (lower CRPS) than `usual` (recent pace times the usual years left at that age) and than `share` (recent pace
   times what men of that age went on to add, as a multiple of theirs), each lead's 95% range, over resampled men, being above zero, and it
   is not behind `alike` (what the 60 most similar men went on to add); a forecast that can't be made for want of past careers is left out;
2. its typical miss (the middle forecast against the fact) is no larger than that of `usual` or of `share`;
3. its 80% range holds between 72% and 90% of the time among men whose recent pace is in the top half;
4. its odds of passing the next career milestones have a lower Brier score than those of `usual` and of `share`.

Hundreds, five-fors and matches are reported beside them and shown only where the runs or wickets of that format pass and their own 80% ranges
hold 72-95% of the time. A question that fails is not published.
"""
import json
import sys

import numpy as np

from career_data import ROOT, load
from careers import FIELDS, Model, simulate

DEV = dict(test=(1985, 1990, 1995, 2000), odi=(1992, 1996, 2000, 2003), t20i=(2010,))
END = dict(test=2010, odi=2010, t20i=2014)                          # the last year a trial run may look at
MARKS = dict(test=dict(runs=(1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000, 12000), w=(50, 100, 150, 200, 250, 300, 400, 500, 600)),
             odi=dict(runs=(1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000, 12000), w=(50, 100, 150, 200, 250, 300, 400)),
             t20i=dict(runs=(500, 1000, 1500, 2000, 2500, 3000, 4000), w=(25, 50, 75, 100, 125, 150)))
WHAT = ('runs', 'w')


def crps(x, y):
    """Mean distance of the forecasts from what happened, less half their distance from each other. In the units of y; lower is better."""
    x = np.sort(x, 1)
    n = x.shape[1]
    return np.abs(x - y[:, None]).mean(1) - (x * (2 * np.arange(1, n + 1) - n - 1)).sum(1) / n ** 2


def pace_of(c, i, k):
    """Runs (or wickets) a year over the last three years, or since the debut year."""
    y = c.y[k][:, :i + 1]
    seen = np.where(c.y['m'][:, :i + 1].any(1), i + 1 - np.argmax(c.y['m'][:, :i + 1] > 0, 1), 1)
    return y[:, max(0, i - 2):].sum(1) / np.clip(seen, 1, 3)


def active(c, i):
    return (c.y['m'][:, max(0, i - 1):i + 1].sum(1) > 0) & (c.team[:, i] >= 0)


def age_at(c, i, debuts=None):
    a = c.y0 + i + 1 - c.born
    if debuts is not None:
        a = np.where(np.isfinite(a), a, np.median(debuts) + i - np.argmax(c.y['m'] > 0, 1))
    return a


def years_left(c, e, back=30):
    """{age: chance of still having a match to come after 0, 1, 2... more years}, from men active in the last `back` years; still active = not known."""
    last = np.where(c.y['m'][:, :e + 1].any(1), e - np.argmax(c.y['m'][:, e::-1] > 0, 1), -1)
    out = {}
    stop, risk = np.zeros(60), np.zeros(60)
    for i in range(max(0, e - back), e - 1):
        a = age_at(c, i)
        on = active(c, i) & (last >= i) & np.isfinite(a)
        a = np.clip(a[on].astype(int), 15, 59)
        np.add.at(risk, a, 1), np.add.at(stop, a, last[on] == i)
    stop, risk = np.convolve(stop, np.ones(3), 'same'), np.convolve(risk, np.ones(3), 'same')
    return np.where(risk > 5, stop / np.maximum(risk, 1), .5)


def baselines(c, cut, H, who, sims, rng):
    """Three forecasts to beat. `usual`: recent pace times the usual years left at that age. `share`: recent pace times what men of that age went on
    to add, as a multiple of their pace. `alike`: what the 60 most similar men went on to add."""
    e = cut - c.y0
    debut = np.argmax(c.y['m'] > 0, 1)
    d = c.y0 + debut + .5 - c.born
    d = d[np.isfinite(d) & c.y['m'][:, :e + 1].any(1)]
    age = age_at(c, e, d)[who]
    out = {n: {} for n in ('usual', 'share', 'alike')}
    stop = years_left(c, e)
    alive, years = np.ones((len(who), sims), bool), np.zeros((len(who), sims))
    for j in range(H):
        alive &= rng.random(alive.shape) >= stop[np.clip(age.astype(int) + j, 15, 59)][:, None]
        years += alive
    anchors = [i for i in range(max(3, e - H - 30), e - H + 1)]
    A = {k: [] for k in ('age', 'M', 'g', *(f'{x}{n}' for x in WHAT for n in ('p', 'y')))}
    career = c.y['m'].cumsum(1)
    for i in anchors:
        a = age_at(c, i)
        on = active(c, i) & np.isfinite(a)
        A['age'].append(a[on]), A['M'].append(career[on, i]), A['g'].append(c.y['m'][on, i])
        for k in WHAT:
            A[k + 'p'].append(pace_of(c, i, k)[on]), A[k + 'y'].append(c.y[k][on, i + 1:i + 1 + H].sum(1))
    A = {k: np.concatenate(v) if v else np.zeros(0) for k, v in A.items()}
    for k in WHAT:
        p = pace_of(c, e, k)[who]
        out['usual'][k] = p[:, None] * years
        if len(A['age']) < 300:
            continue
        s, al = np.zeros((len(who), sims)), np.zeros((len(who), sims))
        big = A[k + 'p'] >= np.median(A[k + 'p'][A[k + 'p'] > 0])
        ratio = A[k + 'y'] / np.maximum(A[k + 'p'], 1e-9)
        X = np.stack([A['age'] / 1.5, np.sqrt(A['runsp']) / 5, np.sqrt(A['wp']) * 1.2, np.log1p(A['M']), np.sqrt(A['g']) / 1.5], 1)
        Z = np.stack([age / 1.5, np.sqrt(pace_of(c, e, 'runs')[who]) / 5, np.sqrt(pace_of(c, e, 'w')[who]) * 1.2, np.log1p(career[who, e]), np.sqrt(c.y['m'][who, e]) / 1.5], 1)
        for j in range(len(who)):
            w = np.exp(-((A['age'] - age[j]) / 1.) ** 2 / 2) * big + 1e-12
            s[j] = p[j] * rng.choice(ratio, sims, p=w / w.sum())
            near = np.argpartition(((X - Z[j]) ** 2).sum(1), 60)[:60]
            al[j] = rng.choice(A[k + 'y'][near], sims)
        out['share'][k], out['alike'][k] = s, al
    return out


def one(c, cut, H, sims=600, seed=3, old=None, **kw):
    m = Model(c, cut, Model(old, cut) if old else None, **kw)
    o = simulate(m, H, sims, seed)
    who = o['who']
    real = {k: c.y[k][who, m.E:m.E + H].sum(1) for k in FIELDS}
    return m, o, real, baselines(c, cut, H, who, sims, np.random.default_rng(seed))


def odds(x, had, marks):
    """Chance of passing each mark not yet reached: (man, mark) arrays, nan where he is past it or more than a doubling (and 1,000) away."""
    out = np.stack([(had[:, None] + x >= k).mean(1) for k in marks], 1)
    near = np.stack([(had < k) & (had >= .25 * k) for k in marks], 1)
    return np.where(near, out, np.nan)


def lead(a, b, men, rng, n=2000):
    """Mean of b - a with its 95% range over resampled men (a man may be there at more than one cut-off)."""
    who, j = np.unique(men, return_inverse=True)
    d, k = np.bincount(j, b - a), np.bincount(j)
    w = rng.multinomial(len(who), np.full(len(who), 1 / len(who)), n)
    x = (w @ d) / (w @ k)
    return [round(float(v), 3) for v in (d.sum() / k.sum(), *np.quantile(x, [.025, .975]))]


def judge(fmt, cuts, end, kw, sims=2000):
    c, rng, old = load(fmt), np.random.default_rng(9), load('odi') if fmt == 't20i' else None
    D = {k: {} for k in WHAT}
    other = {k: [] for k in ('m', 'h', 'f')}
    by_cut = []
    for cut in cuts:
        m, o, real, base = one(c, cut, end - cut, sims, old=old, **kw)
        who = o['who']
        for k in WHAT:
            had = c.y[k][who, :m.E].sum(1)
            p = pace_of(c, m.E - 1, k)[who]
            lo, hi = np.quantile(o[k], [.1, .9], 1)
            top = p >= np.median(p[p > 0])
            put = lambda n, v: D[k].setdefault(n, []).append(v)
            put('men', who), put('real', real[k]), put('in', np.where(top, (real[k] >= lo) & (real[k] <= hi), np.nan)), put('over', np.where(top, real[k] > hi, np.nan))
            hit = np.where(np.isfinite(odds(o[k], had, MARKS[fmt][k])), np.stack([had + real[k] >= x for x in MARKS[fmt][k]], 1), np.nan)
            put('hit', hit)
            for n, f in (('model', o), *base.items()):
                if k in f:
                    put('crps ' + n, crps(f[k], real[k])), put('miss ' + n, np.abs(np.median(f[k], 1) - real[k]))
                    put('odds ' + n, odds(f[k], had, MARKS[fmt][k]))
            by_cut.append(dict(cut=cut, what=k, men=len(who), real=int(real[k].sum()), forecast=round(float(o[k].mean(1).sum())),
                               miss={n: round(float(np.abs(np.median(f[k], 1) - real[k]).mean()), 1) for n, f in (('model', o), *base.items()) if k in f},
                               crps={n: round(float(crps(f[k], real[k]).mean()), 2) for n, f in (('model', o), *base.items()) if k in f}))
        for k in other:
            lo, hi = np.quantile(o[k], [.1, .9], 1)
            some = o[k].mean(1) > (1 if k == 'm' else .5)
            other[k].append(((real[k] >= lo) & (real[k] <= hi))[some])
            by_cut.append(dict(cut=cut, what=k, real=int(real[k].sum()), forecast=round(float(o[k].mean(1).sum()))))
    res = dict(format=fmt, cuts=list(cuts), end=end, by_cut=by_cut, also={k: round(float(np.concatenate(v).mean()), 3) if len(np.concatenate(v)) else None for k, v in other.items()}, questions={})
    for k in WHAT:
        d = {n: np.concatenate(v) for n, v in D[k].items() if len(v) == len(cuts)}
        names = [n for n in ('model', 'usual', 'share', 'alike') if 'crps ' + n in d]
        r = dict(men=len(d['men']), crps={n: round(float(d['crps ' + n].mean()), 2) for n in names}, miss={n: round(float(d['miss ' + n].mean()), 1) for n in names},
                 lead={n: lead(d['crps model'], d['crps ' + n], d['men'], rng) for n in names[1:]},
                 inside=round(float(np.nanmean(d['in'])), 3), above=round(float(np.nanmean(d['over'])), 3),
                 brier={n: round(float(np.nanmean((d['odds ' + n] - d['hit']) ** 2)), 4) for n in names}, marks=int(np.isfinite(d['hit']).sum()))
        ok = np.isfinite(d['hit'])
        band = np.clip((d['odds model'][ok] * 5).astype(int), 0, 4)
        r['odds'] = [[round(float(d['odds model'][ok][band == b].mean()), 3), round(float(d['hit'][ok][band == b].mean()), 3), int((band == b).sum())] for b in range(5) if (band == b).any()]
        simple = [n for n in ('usual', 'share') if n in names]
        r['rule'] = [all(r['lead'][n][1] > 0 for n in simple) and ('alike' not in names or r['lead']['alike'][0] >= 0),
                     all(r['miss']['model'] <= r['miss'][n] for n in simple), .72 <= r['inside'] <= .90, all(r['brier']['model'] < r['brier'][n] for n in simple)]
        r['passed'] = all(r['rule'])
        res['questions'][k] = r
    return res


def main():
    fmt, mode = sys.argv[1:3]
    kw = {k: float(v) for k, v in (a.split('=') for a in sys.argv[3:] if '=' in a)}
    if mode == 'dev':
        res = judge(fmt, DEV[fmt], END[fmt], kw)
    else:
        res = judge(fmt, (2010, 2014, 2018) if fmt != 't20i' else (2014, 2018), 2026, kw)
    for r in res['by_cut']:
        print(r)
    print('80% ranges hold, others:', res['also'])
    for k, r in res['questions'].items():
        print(fmt, k)
        for a, b in r.items():
            print('   ', a, b)
    if 'save' in sys.argv:
        out = ROOT / 'data' / 'careers' / 'tests'
        out.mkdir(parents=True, exist_ok=True)
        (out / f'{fmt}_{mode}.json').write_text(json.dumps(res, indent=1, allow_nan=False), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
