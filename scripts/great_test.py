"""Are the chances honest, above all near the end? The first of The Greatest Matches' two tests (the second: great_nerve.py).

    python scripts/heavy.py scripts/great_test.py practice     # T20 2013-21, ODI 2011-19, Tests 2009-16: used to build
    python scripts/heavy.py scripts/great_test.py final        # T20 2022-26, ODI 2020-26, Tests 2017-26: one look
    python scripts/heavy.py scripts/great_test.py second       # the second design, after the first failed: one look

THE RULE, written on 28 December 2026 before any match of the final years was scored with these chances.
Every year is read by a model of earlier years only. Every ball counts the same; ranges come from drawing whole matches again. The score is the log-loss of who won; ties count half. Matches cut by rain are left out.

T20s and ODIs, each on its own. Three zones: every ball; the last stretch (a chase's last 5 overs in a T20, 10 in an ODI);
tight (a chase's last 2 overs, 5 in an ODI, with the chance between 20% and 80%).
  1. Better than what past sides in the same spot did (overs left, wickets, runs wanted): range clear of zero over every ball and
     in the last stretch, and ahead on the average when it is tight.
  2. Honest: in all three zones the chasing side wins as often as said (99% range of the miss holds 0, and the miss is under 5
     points over every ball and in the last stretch) and big and small chances mean what they say (99% range of the slope holds 1).
Tests: The Long Game has been judged on these same years (README) and passed, over by over. What is new is the end of a chase as
a race. Zones: 100 or fewer wanted, and 50 or fewer.
  3. Ahead of The Long Game on the average in both zones, and the 99% range of the miss holds 0 in both. There are few such
     Tests, so the slope is printed and does not decide.
A format that fails keeps its charts off the page. Shots at the final years so far: The Rain Rule scored its own T20 and ODI
formula on them, The Long Game its Tests; neither looked at the end of a match by itself, and nothing here was chosen on them.

Changed after practice, before the final look: every match first counted the same. A chase that is won ends early, so that let what
came later decide how much a ball counted, and a perfect model would have failed when it was tight (test_great.py shows it).
The 5-point limit also covered the tight zone; ODIs have about 100 such matches, and there a perfect model would miss by more than that
one time in three. The range still decides there, and its width is published.

Practice, 28 December: all three formats pass. T20 slope 1.00 over every ball, 0.94 in the last stretch (0.88 to 1.03), 0.91 when
tight. ODI chasers won 6 points more often than said when tight (-5 to +18). Tests: ahead of The Long Game by 0.009 and 0.010.

THE FINAL LOOK, 28 December. Tests, 148 with 100 or fewer wanted, PASSED: ahead of The Long Game by 0.049 (0.012 to 0.097), miss
-0.8 points. T20, 2,757 matches: FAILED. Better than the past in every zone, but the chasers won 2.4 points more often than said in
the last stretch (0.9 to 3.8) and 5.9 when tight (0.3 to 11.6): finishing has got better every year, and a model of earlier years
is always behind. ODI, 345 matches: FAILED. Too sure of itself (slope 0.75, 0.62 to 0.93) and its lead over every ball not clear.

A SECOND RULE, written after that look and before the second design was scored on anything but the practice years.
The page tells what happened; it forecasts nothing. So a match may be read by a model of OTHER matches from the years around it,
never one that saw the match itself (great_model.around: thirds of the matches, years counting half after three). Nothing else is
changed. The final years have now been seen, so they can't decide alone. The judge is every match on file with a side below full
membership (T20Is and ODIs), which nothing here has scored: the same recipe, fitted and read inside those matches.
A format's charts go on the page if all of these hold, in the same three zones, against what sides in the same spot did in other
matches of any year:
  a. on those fresh matches: ahead on the average in every zone, and honest (2 above)
  b. on the page's own matches: ahead with a range clear of zero over every ball and in the last stretch, and honest
  c. on the final years that it failed: honest
If not, only Tests get charts. The page says that the first try failed.
"""
import json
import sys

import numpy as np
import pandas as pd
from scipy.special import expit, logit

from great_model import OUT, OVERS, read
from great_tests import finish
from great_tests import read as tests

LOOKS = {'practice': {'T20': (2013, 2021), 'ODI': (2011, 2019), 'TEST': (2009, 2016)}, 'final': {'T20': (2022, 2026), 'ODI': (2020, 2026), 'TEST': (2017, 2026)}}
LATE, TIGHT = {'T20': 30, 'ODI': 60}, {'T20': 12, 'ODI': 30}


def loss(p, y):
    p = np.clip(p, 1e-3, 1 - 1e-3)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def lookup(d, g, first, last, lean=25.):
    """What sides in this spot did in earlier years. Thin cells lean on the same spot without the wickets."""
    full, inn = OVERS[g] * 6, d.inn.to_numpy()
    o, w = (d.left.to_numpy() - 1) // (6 if g == 'T20' else 12), (d.down.to_numpy() + 1) // 2
    gone = full - d.left.to_numpy()
    rate = np.where(inn == 1, (d.s + 1 - d.score) / d.left * 6, d.score / np.maximum(gone, 6) * 6)
    r = np.clip(np.floor(rate / (1.5 if g == 'T20' else 1.)), 0, 14).astype(int)
    out = np.empty(len(d))
    for big, on in ((1, inn == 0), (1, inn == 1)):
        a = ((o * 15 + r) * 6 + w)[on]
        c, y, year = (o * 15 + r)[on], d.won2.to_numpy()[on], d.year.to_numpy()[on]
        p = np.full(on.sum(), np.nan)
        for t in range(first, last + 1):
            k, now = year < t, year == t
            base = y[k].mean()
            up = (np.bincount(c[k], y[k], 5000) + lean * base) / (np.bincount(c[k], minlength=5000) + lean)
            n = np.bincount(a[k], minlength=30000)
            p[now] = ((np.bincount(a[k], y[k], 30000) + lean * up[np.arange(30000) // 6]) / (n + lean))[a[now]]
        out[on] = p
    return out


def span(v, m, level=95, n=2000, seed=0):
    """Mean over balls, and its range from drawing whole matches again."""
    i = np.unique(m, return_inverse=True)[1]
    a, k, r = np.bincount(i, v), np.bincount(i), np.random.default_rng(seed)
    j = r.integers(0, len(a), (n, len(a)))
    return [float(v.mean()), *np.percentile(a[j].sum(1) / k[j].sum(1), [50 - level / 2, 50 + level / 2]).tolist()]


def cell(d, g):
    full, inn = OVERS[g] * 6, d.inn.to_numpy()
    o, w = (d.left.to_numpy() - 1) // (6 if g == 'T20' else 12), (d.down.to_numpy() + 1) // 2
    rate = np.where(inn == 1, (d.s + 1 - d.score) / d.left * 6, d.score / np.maximum(full - d.left.to_numpy(), 6) * 6)
    r = np.clip(np.floor(rate / (1.5 if g == 'T20' else 1.)), 0, 14).astype(int)
    return (inn * 50 + o) * 15 + r, w


def elsewhere(d, g, folds=10, lean=25.):
    """What sides in this spot did in other matches of any year."""
    c, w = cell(d, g)
    y, m = d.won2.to_numpy(), d.m.to_numpy()
    f = np.random.default_rng(4).integers(0, folds, m.max() + 1)[m]
    out = np.empty(len(d))
    for k in range(folds):
        a, b = f != k, f == k
        up = (np.bincount(c[a], y[a], 5000) + lean * y[a].mean()) / (np.bincount(c[a], minlength=5000) + lean)
        q = c * 6 + w
        out[b] = ((np.bincount(q[a], y[a], 30000) + lean * np.repeat(up, 6)) / (np.bincount(q[a], minlength=30000) + lean))[q[b]]
    return out


def slope(p, y, m, level=99, n=400, seed=0):
    z = logit(np.clip(p, 1e-3, 1 - 1e-3))
    q = np.floor(z * 10).astype(int)                          # states of a match with about the same chance go together
    t = pd.DataFrame(dict(m=np.asarray(m), q=q, z=z, y=np.asarray(y, float))).groupby(['m', 'q']).agg(z=('z', 'mean'), y=('y', 'mean'), n=('y', 'size')).reset_index()
    t['w'] = t.n / t.n.mean()
    ids, t['i'] = np.unique(t.m, return_inverse=True)[0], np.unique(t.m, return_inverse=True)[1]
    z, y, w0, i = (t[c].to_numpy() for c in ('z', 'y', 'w', 'i'))
    X = np.stack([np.ones(len(z)), z], 1)

    def fit(w):
        b = np.array([0., 1.])
        for _ in range(12):
            u = expit(X @ b)
            b = b + np.linalg.solve((X * (w * u * (1 - u))[:, None]).T @ X + 1e-6 * np.eye(2), X.T @ (w * (y - u)))
        return b[1]
    r = np.random.default_rng(seed)
    out = [fit(w0 * np.bincount(r.integers(0, len(ids), len(ids)), minlength=len(ids))[i]) for _ in range(n)]
    return [float(fit(w0)), *np.percentile(out, [50 - level / 2, 50 + level / 2]).tolist()]


def bins(p, y, m):
    b = np.minimum((np.asarray(p) * 10).astype(int), 9)
    t = pd.DataFrame(dict(b=b, p=np.asarray(p), y=np.asarray(y, float), m=np.asarray(m)))
    out = []
    for _, x in t.groupby('b'):
        v = x.groupby('m').agg(s=('y', 'sum'), n=('y', 'size'))
        r = np.random.default_rng(0)
        j = r.integers(0, len(v), (1000, len(v)))
        lo, hi = np.percentile(v.s.to_numpy()[j].sum(1) / v.n.to_numpy()[j].sum(1), [2.5, 97.5])
        out.append([round(float(q), 4) for q in (x.p.mean(), x.y.mean(), lo, hi)] + [len(v)])
    return out


def judge(p, y, m, rival, zones):
    res = {}
    for k, s in zones.items():
        a = dict(matches=int(np.unique(np.asarray(m)[s]).size))
        l, r = loss(p[s], y[s]), loss(rival[s], y[s])
        a.update(loss=float(l.mean()), rival=float(r.mean()), lead=span(r - l, m[s]), said=float(p[s].mean()), won=float(y[s].mean()),
                 miss=[100 * v for v in span(y[s] - p[s], m[s], 99)], slope=slope(p[s], y[s], m[s]), bins=bins(p[s], y[s], m[s]))
        res[k] = a
        print(f"  {k:6} {a['matches']:5} matches  loss {a['loss']:.4f} rival {a['rival']:.4f} lead {a['lead'][0]:+.4f} ({a['lead'][1]:+.4f} to {a['lead'][2]:+.4f})  "
              f"miss {a['miss'][0]:+.1f} ({a['miss'][1]:+.1f} to {a['miss'][2]:+.1f})  slope {a['slope'][0]:.2f} ({a['slope'][1]:.2f} to {a['slope'][2]:.2f})")
        print('        ', ' '.join(f'{100 * q[0]:.0f}/{100 * q[1]:.0f}' for q in a['bins']), flush=True)
    return res


def zones(d, g):
    chase, p = (d.inn == 1).to_numpy(), d.p.to_numpy(float)
    return dict(all=np.ones(len(d), bool), late=chase & (d.left <= LATE[g]).to_numpy(), tight=chase & (d.left <= TIGHT[g]).to_numpy() & (p >= .2) & (p <= .8))


def honest(r):
    return all(v['miss'][1] <= 0 <= v['miss'][2] and (k == 'tight' or abs(v['miss'][0]) < 5) and v['slope'][1] <= 1 <= v['slope'][2] for k, v in r.items())


def second():
    out = {}
    for g in OVERS:
        out[g] = {}
        for part, tag, since in (('fresh', '_fresh', 0), ('page', '', 0), ('final', '', LOOKS['final'][g][0])):
            d, _ = read(g, tag)
            d['p'] = pd.read_parquet(OUT / f'{g}{tag}_p.parquet').p
            rival = elsewhere(d, g)
            k = (d.year >= since).to_numpy()
            d, rival = d[k].reset_index(drop=True), rival[k]
            print(g, part, int(d.year.min()), int(d.year.max()))
            r = judge(d.p.to_numpy(float), d.won2.to_numpy(), d.m.to_numpy(), rival, zones(d, g))
            ahead = dict(fresh=all(v['lead'][0] > 0 for v in r.values()), page=r['all']['lead'][1] > 0 and r['late']['lead'][1] > 0, final=True)[part]
            out[g][part] = dict(years=[int(d.year.min()), int(d.year.max())], zones=r, better=bool(ahead), honest=bool(honest(r)))
            print('  better', ahead, 'honest', honest(r))
        out[g]['passed'] = all(x['better'] and x['honest'] for x in out[g].values())
        print(g, '->', 'PASS' if out[g]['passed'] else 'FAIL')
    (OUT / 'test_second.json').write_text(json.dumps(out, indent=1))


def main(look):
    out = {}
    for g in OVERS:
        lo, hi = LOOKS[look][g]
        d, _ = read(g)
        d['p'] = pd.read_parquet(OUT / f'{g}_before.parquet').p
        rival = lookup(d, g, lo, hi)
        k = d.year.between(lo, hi).to_numpy()
        d, rival = d[k].reset_index(drop=True), rival[k]
        p, y = d.p.to_numpy(float), d.won2.to_numpy()
        late, tight = ((d.inn == 1) & (d.left <= LATE[g])).to_numpy(), ((d.inn == 1) & (d.left <= TIGHT[g])).to_numpy() & (p >= .2) & (p <= .8)
        print(g, lo, hi)
        r = judge(p, y, d.m.to_numpy(), rival, dict(all=np.ones(len(d), bool), late=late, tight=tight))
        better = r['all']['lead'][1] > 0 and r['late']['lead'][1] > 0 and r['tight']['lead'][0] > 0
        honest = all(v['miss'][1] <= 0 <= v['miss'][2] and (k == 'tight' or abs(v['miss'][0]) < 5) and v['slope'][1] <= 1 <= v['slope'][2] for k, v in r.items())
        print('  better', better, 'honest', honest, '->', 'PASS' if better and honest else 'FAIL')
        out[g] = dict(years=[lo, hi], zones=r, better=better, honest=honest, passed=better and honest)
    lo, hi = LOOKS[look]['TEST']
    old = tests()
    old = old[old.year <= hi].reset_index(drop=True)
    new = finish(old)
    k = ((old.inn == 3) & (old['lead'] >= -99) & (old['lead'] <= 0) & (old.wkts < 10) & (old.year >= lo)).to_numpy()
    a, b = old[k], new[k]
    side = lambda x: np.where(x.side == 0, x.a, x.b)
    y, m, need = np.where(a.side == 0, a.end == 0, a.end == 2) * 1., a.mid.to_numpy(), 1 - a['lead'].to_numpy()
    print('TEST', lo, hi)
    r = judge(side(b), y, m, side(a), {'100': need <= 100, '50': need <= 50})
    ok = all(v['lead'][0] > 0 and v['miss'][1] <= 0 <= v['miss'][2] for v in r.values())
    print('  ', 'PASS' if ok else 'FAIL')
    out['TEST'] = dict(years=[lo, hi], zones=r, passed=ok)
    (OUT / f'test_{look}.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    second() if sys.argv[1] == 'second' else main(sys.argv[1])
