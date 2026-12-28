"""The Time Machine: how much better has Test cricket got, and what would the old masters average now?

The chain: a man's runs an out (or wickets for his runs) are measured against the rest of the match, so
    his figure in a year = his talent + how he stands at that age - the standard of the day.
Men whose careers overlap link 1877 to now. Two things stand in the way, both known from scripts/era_ladder.py:
  - a man ages one year a year. A steady rise in the standard and a tilt in the ageing curve fit equally well, always. One fact from
    outside is needed: the age at which men are at their absolute best. Nobody knows it to the year; 26 to 32 is allowed here, all equally likely.
  - men are dropped after a poor run, which makes everyone seem to get worse with time. So a man's talent is treated as drawn from his generation and
    short careers are kept in; made-up histories with no rise in them measure what lean is left, and it is taken off.

THE RULES, committed on 28 December 2026. Only the design and made-up histories came before them; the real curves, the real ranges and the bridges
between real years had not been looked at (the Era Ladder's batting results, with other peaks, had been published). Batting and bowling are judged apart.
A. Made-up histories (200, 150 years long) with a steady rise of 0 to 3 runs a decade and a best age of 26 to 32, neither told to the method:
   1. the change in the standard over 10, 20 and 30 years is forecast with a smaller typical miss than "the standard never changes";
   2. its 80% ranges hold the truth 70% to 90% of the time at each of those distances;
   3. in another 100 histories with no rise at all it finds, on average, less than 0.5 runs a decade either way.
B. Real bridges, looked at once: for men with long careers, hide everything from 10 or more years after the debut (one half of the men at a time) and
   forecast it from their early years and the chain through everybody else. The typical miss must be smaller than "he stays where he stood", and the
   95% range of the lead (men drawn again) above nothing. Again for 15 years or more. No man links 30 years, so that can't be checked on real men.
C. Worth reading: the 80% range of the real standard 20 years ago against today must be no wider than 10 runs an out in all: about the gap between
   an ordinary Test batter and a very good one.
A side of the game goes on a page if it passes A, B and C, and only back to the earliest year whose range is still within C. If neither does there is
no page. Said in advance: in rehearsal on 60 made-up histories the method failed A1 and passed A2 and A3.
Reported whatever happens: whether B can tell one assumed best age from another. If it can't, passing B is no proof of the trend.

    python scripts/heavy.py --need 1 scripts/time_machine.py worlds       # A
    python scripts/heavy.py --need 1 scripts/time_machine.py real         # B and C. Looked at ONCE
    python scripts/heavy.py --need 1 scripts/time_machine.py bridges      # B again with the mistake in CHANGES put right
"""
import json
import sys
from pathlib import Path

import numpy as np

from career_data import load

CHANGES = ['28 December 2026, after the look: the bridges had a mistake. A man with a short start was pulled towards the average man of all time and not of '
           'his own generation, which is unfair to the chain and made the answer depend on the assumed best age. Both answers are kept: `real` as first looked at, '
           '`bridges` put right. A and C had failed already, so the verdict is the same either way.']
ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / 'data' / 'time-machine'
AGES = np.array([17, 21, 24, 27, 30, 33, 36, 40, 50.])
BEST = (26, 32)
SMOOTH = 3.
BACK = (10, 20, 30, 50, 100)


def hats(x, knots):
    return np.stack([np.interp(x, knots, row) for row in np.eye(len(knots))], axis=1)


def knots(y0, y1):
    return np.linspace(y0, y1, int(round((y1 - y0) / 12)) + 1)


def rows(side):
    """One row a man a year: man, age, year, weight (times out, or wickets expected for the runs he gave) and runs an out against his matches."""
    d = json.loads((ROOT / 'data' / 'tests' / 'hist_tests_box.json').read_text(encoding='utf-8'))
    c = {k: i for i, k in enumerate(d[f'{side}_cols'])}
    born, year = load('test').born, [m[1] for m in d['matches']]
    par0, out = d['meta']['par'], {}
    for r in d[side]:
        w = r[c['outs']] if side == 'bat' else (r[c['conc']] / r[c['par']] if r[c['par']] else 0)
        if r[c['pni']] is None or not np.isfinite(born[r[0]]) or w <= 0:
            continue
        a = out.setdefault((r[0], year[r[1]]), [0., 0.])
        a[0] += w
        a[1] += r[c['pni']]
    k = np.array(list(out), float)
    v = np.array(list(out.values()))
    names, man = np.unique(k[:, 0].astype(int), return_inverse=True)
    return dict(man=man, who=names, names=d['players'], year=k[:, 1], age=k[:, 1] + .5 - born[k[:, 0].astype(int)], w=v[:, 0], y=v[:, 1] / v[:, 0], par=par0)


def part(D, X, w, share):
    """X less a share of each man's weighted mean, times sqrt(weight): his talent is drawn from his generation, not left free. Leaving it free
    makes everybody seem to get worse, because men are dropped after a poor run; this is right so long as dropping goes by results on file."""
    n = np.bincount(D['man'], w) + 1e-12
    X = X.reshape(len(w), -1)
    m = np.stack([np.bincount(D['man'], w * x) / n for x in X.T], axis=1)
    return (X - (share[:, None] * m)[D['man']]) * np.sqrt(w)[:, None]


def fit(D, w=None, K=None, whole=False):
    """The ageing curve and the standard, up to the tilt no data can fix (the smallest answer is returned)."""
    w = D['w'] if w is None else w
    K = knots(D['year'].min(), D['year'].max()) if K is None else K
    men = D['man'].max() + 1
    first = np.full(men, np.inf)
    np.minimum.at(first, D['man'], D['year'])
    X = np.hstack([hats(D['age'], AGES), -hats(D['year'], K), hats(first[D['man']], K)])
    n = np.bincount(D['man'], w, men)
    noise, talent = 1300., 60.
    bend = np.zeros((X.shape[1], X.shape[1]))                                    # neither the standard nor a generation's level jumps about: no cost for a straight line
    for at in (len(AGES), len(AGES) + len(K)):
        d = np.zeros((len(K) - 2, X.shape[1]))
        d[:, at:at + len(K)] = np.diff(np.eye(len(K)), 2, axis=0)
        bend += SMOOTH * d.T @ d
    for _ in range(4):                                                           # runs an out: noise in one out, and spread between men of a generation
        share = 1 - np.sqrt(noise / (noise + n * talent))
        Z, y = part(D, X, w, share), part(D, D['y'], w, share)[:, 0]
        b = np.linalg.lstsq(Z.T @ Z + 1e-3 * np.eye(Z.shape[1]) + noise * bend, Z.T @ y, rcond=1e-9)[0]
        e = D['y'] - X @ b
        m = np.bincount(D['man'], w * e, men) / (n + 1e-12)
        noise = float((w * (e - m[D['man']]) ** 2).sum() / max((w > 1e-6).sum() - (n > 1e-6).sum(), 1))
        talent = float(max((n * m ** 2).sum() - noise * (n > 1e-6).sum(), 1e-3 * n.sum()) / n.sum())
    return b[:len(AGES)], b[len(AGES):len(AGES) + len(K)], (K if not whole else (K, b[len(AGES) + len(K):]))


def tilt(curve, best):
    """How much a year must come off the curve for `best` to be the best age."""
    return (np.interp(best + 2, AGES, curve) - np.interp(best - 2, AGES, curve)) / 4


def change(curve, S, K, best, back, end):
    """The standard `back` years ago less the standard at the end, if men are at their best at `best`."""
    k = tilt(curve, best)
    return np.interp(end - np.asarray(back), K, S) - np.interp(end, K, S) + k * np.asarray(back)


def world(rng, rise, best, bend=.06, talent=8., noise=36., strict=None, y0=1877, y1=2026, places=90):
    """A made-up history. Newcomers arrive at a level that rises `rise` runs a year; men age, and are dropped when their record looks poor."""
    strict = rng.uniform(.15, .45) if strict is None else strict
    out, truth, n = [], [], 0
    man = np.zeros(0, int)
    T = age = R = W = np.zeros(0)
    for y in range(y0 - 40, y1 + 1):                                             # forty years to settle, not shown
        z = places - len(man)
        a = np.clip(rng.normal(24, 3, z), 18, 36)
        new = rng.normal(rise * (y - y0), talent, z)
        man, T = np.concatenate([man, n + np.arange(z)]), np.concatenate([T, new + bend * (a - best) ** 2])
        age, R, W = np.concatenate([age, a]), np.concatenate([R, np.zeros(z)]), np.concatenate([W, np.zeros(z)])
        n += z
        v = T - bend * (age - best) ** 2
        w = rng.integers(3, 21, len(man)).astype(float)
        S = np.average(v, weights=w)
        truth.append(S)
        f = v - S + noise * rng.standard_normal(len(v)) / np.sqrt(w)
        out.append(np.column_stack([man, age, np.full(len(v), y), w, f]))
        R, W = .6 * R + w * f, .6 * W + w                                        # recent form counts for more
        go = rng.random(len(v)) < 1 / (1 + np.exp(1.6 + strict * R / (W + 10) - .35 * (age - 36)))
        go |= rng.random(len(v)) < 1 / (1 + np.exp(1.2 + strict * R / (W + 10)))
        man, T, age, R, W = (x[~go] for x in (man, T, age + 1, R, W))
    o = np.vstack(out)
    o = o[o[:, 2] >= y0]
    _, m = np.unique(o[:, 0], return_inverse=True)
    return dict(man=m, age=o[:, 1], year=o[:, 2], w=o[:, 3], y=o[:, 4]), np.array(truth[40:])


def lean(sims=40, seed=9):
    """What being dropped does to the slope, in histories with no rise and the best age known: runs a year to take off. (mean, sd between histories)"""
    rng, out = np.random.default_rng(seed), []
    for _ in range(sims):
        best = rng.uniform(*BEST)
        D, S = world(rng, 0., best)
        c, s, K = fit(D)
        got = change(c, s, K, best, np.array([50]), 2020)[0]
        out.append((got - (S[-7 - 50] - S[-7])) / 50)
    return float(np.mean(out)), float(np.std(out))


def draws(D, back, end, off, n=60, seed=1, told=None):
    """Draws of the change in the standard: men drawn again, any best age in the range, and the correction for dropping with its own doubt."""
    rng, out = np.random.default_rng(seed), []
    men = D['man'].max() + 1
    K = knots(D['year'].min(), D['year'].max())
    for _ in range(n):
        c, s, _ = fit(D, D['w'] * np.bincount(rng.integers(0, men, men), minlength=men)[D['man']] + 1e-9, K)
        for best in rng.uniform(*BEST, 10) if told is None else [told] * 10:
            out.append(change(c, s, K, best, back, end) - rng.normal(*off) * np.asarray(back))
    return np.array(out)


def worlds(n=200, flat=100, seed=3):
    off, rng, rec = lean(), np.random.default_rng(seed), []
    print('dropping leans the slope by', off, 'runs a year', flush=True)
    near = np.array(BACK[:3])
    for i in range(n + flat):
        rise = rng.uniform(0, .3) if i < n else 0.
        best = rng.uniform(*BEST)
        D, S = world(rng, rise, best)
        d, t = draws(D, near, 2026, off, 12, i), draws(D, near, 2026, off, 6, i, best)
        true = np.array([S[-3 - b:-b].mean() for b in near]) - S[-3:].mean()
        rec.append([*true, *d.mean(0), *np.percentile(d, 10, 0), *np.percentile(d, 90, 0), *t.mean(0)])
    r = np.array(rec).reshape(n + flat, 5, 3)
    a, z = r[:n], r[n:]
    out = dict(off=off, back=near.tolist(), miss=np.sqrt(((a[:, 1] - a[:, 0]) ** 2).mean(0)).round(2).tolist(), never=np.sqrt((a[:, 0] ** 2).mean(0)).round(2).tolist(),
               told=np.sqrt(((a[:, 4] - a[:, 0]) ** 2).mean(0)).round(2).tolist(),                       # had it been given the best age. Not part of the rules
               inside=((a[:, 2] <= a[:, 0]) & (a[:, 0] <= a[:, 3])).mean(0).round(3).tolist(), width=(a[:, 3] - a[:, 2]).mean(0).round(2).tolist(),
               invented=((z[:, 1] - z[:, 0]) / near * 10).mean(0).round(2).tolist())
    out['rules'] = [bool(all(x < y for x, y in zip(out['miss'], out['never']))), all(.7 <= x <= .9 for x in out['inside']), all(abs(x) < .5 for x in out['invented'])]
    save('worlds', out)
    print(out)


def bridge(D, gap, best, own=False):
    """Early years to late ones, for one assumed best age: (man, weight, squared miss of the chain, of standing still)."""
    first = np.full(D['man'].max() + 1, np.inf)
    np.minimum.at(first, D['man'], D['year'])
    late = D['year'] - first[D['man']] >= gap
    rng, K, got = np.random.default_rng(4), knots(D['year'].min(), D['year'].max()), []
    half = rng.integers(0, 2, len(first))
    for h in (0, 1):
        hide = late & (half[D['man']] == h)
        c, s, (_, level) = fit(D, np.where(hide, 1e-9, D['w']), K, True)
        k = tilt(c, best)
        shape = np.interp(D['age'], AGES, c) - k * D['age'] - (np.interp(D['year'], K, s) - k * D['year'])
        early = (~late) & (half[D['man']] == h)
        n = np.bincount(D['man'][early], D['w'][early], len(first))
        mean = lambda v: np.bincount(D['man'][early], (D['w'] * v)[early], len(first)) / (n + 1e-9)
        for v, tag in ((shape, 0), (np.zeros(len(shape)), 1)):
            t = mean(D['y'] - v)
            all_ = np.average(t[n > 0], weights=n[n > 0])
            if own and tag == 0:                                                 # his generation's level, tilted along with everything else
                all_ = np.interp(first, K, level) - k * np.bincount(D['man'], D['year'] - D['age']) / np.bincount(D['man'])
            got.append((hide, tag, (all_ + (t - all_) * n / (n + 20))[D['man']] + v))              # a short start is pulled to the middle
    p = np.zeros((2, len(late)))
    for hide, tag, v in got:
        p[tag][hide] = v[hide]
    return D['man'][late], D['w'][late], p[:, late], D['y'][late]


def lead(man, w, p, y):
    e = w * ((p[1] - y) ** 2 - (p[0] - y) ** 2)
    a, b = np.bincount(man, e), np.bincount(man, w)
    on = b > 0
    a, b = a[on], b[on]
    pick = np.random.default_rng(5).integers(0, len(a), (4000, len(a)))
    v = a[pick].sum(1) / b[pick].sum(1)
    return int(on.sum()), [round(float(x), 2) for x in (a.sum() / b.sum(), *np.percentile(v, (2.5, 97.5)))], [round(float(np.sqrt(np.average((q - y) ** 2, weights=w))), 3) for q in p]


def bridges():
    out = {}
    for side in ('bat', 'bowl'):
        D, out[side] = rows(side), {}
        for gap in (10, 15):
            n, l, miss = lead(*bridge(D, gap, 29, True))
            other = [bridge(D, gap, b, True)[2][0] for b in BEST]
            out[side][gap] = dict(men=n, lead=l, miss=miss, best_age_matters=round(float(np.abs(other[0] - other[1]).max()), 6))
    print(out)
    save('bridges', out)


def real():
    off, out = lean(), {}
    for side in ('bat', 'bowl'):
        D = rows(side)
        end = 2026
        c, s, K = fit(D)
        o = dict(men=int(D['man'].max() + 1), rows=len(D['y']))
        o['bridges'] = {}
        for gap in (10, 15):
            n, l, miss = lead(*bridge(D, gap, 29))
            other = [bridge(D, gap, b)[2][0] for b in BEST]
            o['bridges'][gap] = dict(men=n, lead=l, miss=miss, best_age_matters=float(np.abs(other[0] - other[1]).max()))
        d = draws(D, np.array(BACK), end, off)
        o['range'] = {b: np.percentile(d[:, i], (10, 50, 90)).round(1).tolist() for i, b in enumerate(BACK)}
        o['by_best_age'] = {b: (change(c, s, K, b, np.array(BACK), end) - off[0] * np.array(BACK)).round(1).tolist() for b in range(BEST[0], BEST[1] + 1, 2)}
        o['rules'] = [all(v['lead'][1] > 0 for v in o['bridges'].values()), bool(o['range'][20][2] - o['range'][20][0] <= 10)]
        out[side] = o
        print(side, json.dumps(o), flush=True)
    save('real', out)


def save(k, v):
    DEST.mkdir(parents=True, exist_ok=True)
    f = DEST / 'check.json'
    d = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    d[k] = v
    f.write_text(json.dumps(d, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    dict(worlds=worlds, real=real, bridges=bridges)[sys.argv[1]]()
