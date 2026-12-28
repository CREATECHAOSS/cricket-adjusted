"""The Scout's page data: every newcomer's chance at each January since 1995 and today, and today's list frozen to be marked later.

    python scripts/heavy.py scripts/scout_page.py            # writes data/scout/scout.json
    python scripts/heavy.py scripts/scout_page.py --freeze   # also data/scout/frozen_<date>.json, once

Each year's chances come from a model that had only seen careers whose five years were over by then. The range is the middle 80% of 200 refits on
men drawn again at random: how unsure the model is of the chance, not of the man. The star chance is given only for men of 24 or over, where it passed.
"""
import json
import sys

import numpy as np
import pandas as pd

from career_data import FULL
from scout import C, FIRST, YOUNG, fit, shape
from scout_data import ROOT, WINDOW, load, stand

OUT = ROOT / 'data' / 'scout'
AGES = list(range(18, 35))
REFITS = 200


def fits(old, target, rng):
    """The model, and REFITS more of it on men drawn at random."""
    x, y = shape(old, 'capped'), old[target].to_numpy(float)
    who, i = np.unique(old.pid, return_inverse=True)
    w = 1 / np.bincount(i)[i]
    return [fit(x, y, w, C)] + [fit(x[k], y[k], v[k], C) for v in (w * np.bincount(rng.integers(0, len(who), len(who)), minlength=len(who))[i] for _ in range(REFITS)) for k in [v > 0]]


def chances(models, d):
    x = shape(d, 'capped')
    p = np.array([m(x) for m in models])
    return np.column_stack([p[0], *np.percentile(p[1:], [10, 90], axis=0)])


def main():
    a, p, who = load()
    now = float(a.day.max())
    day = str(max(a.date.max(), p.date.max()))[:10]
    more = pd.read_csv(OUT / 'ages.csv').set_index('pid').born
    b = pd.to_datetime(more)
    late = who.copy()
    late['b'] = late.b.fillna(b.dt.year + (b.dt.dayofyear - 1) / 366)
    done = pd.concat([stand(a, p, who, y, 'capped', now) for y in range(FIRST['capped'], int(round(now)) - WINDOW + 1)], ignore_index=True)
    rng = np.random.default_rng(1)
    men, today = {}, []
    caps = a[a.fmt != 'LEAGUE']
    for y in [*range(1995, 2027), now]:
        old = done[done.y <= y - WINDOW]
        # men capped since the archive ends: where a birth date is not on file, no chance is given for the past, and today's is given for each age
        d = stand(a, p, late if y > 2024 else who, y, 'capped', 0)
        E, S = fits(old, 'est', rng), fits(old, 'star', rng)
        known = d[d.age.notna()].reset_index(drop=True)
        e, s = chances(E, known), chances(S, known)
        end = done[done.y == y].set_index('pid')
        n = caps[(caps.day >= y) & (caps.day < y + WINDOW)].groupby('pid').size()
        for i, r in enumerate(known.itertuples()):
            m = men.setdefault(r.pid, [r.name, r.team, []])
            m[1] = r.team
            row = [round(y, 2), np.floor(10 * r.age) / 10, int(r.ints), *(int(round(100 * v)) for v in e[i])]
            row.append([int(round(100 * v)) for v in s[i]] if r.age >= YOUNG else 0)
            if y != now:
                row += [int(n.get(r.pid, 0)), int(end.star.get(r.pid, 0)) if len(end) else -1]
            m[2].append(row)
        if y == now:
            for r in known.pid:
                today.append(r)
            blank = d[d.age.isna()].reset_index(drop=True)
            by_age = [chances(E, blank.assign(age=x + .5)) for x in AGES]
            unknown = [[r.pid, r.name, r.team, int(r.ints), [[int(round(100 * v)) for v in t[i]] for t in by_age]] for i, r in enumerate(blank.itertuples())]
            weights = dict(est=E[0].weights, star=S[0].weights)
    test = json.loads((OUT / 'test_final.json').read_text())
    out = dict(through=day, now=round(now, 2), window=WINDOW, marked=int(done.y.max()), ages=AGES, today=today, unknown=unknown, men=men, test=test, weights={k: {n: float(v) for n, v in w.items()} for k, w in weights.items()})
    (OUT / 'scout.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':'), allow_nan=False), encoding='utf-8', newline='\n')
    print(len(men), 'men;', len(today), 'today with an age,', len(unknown), 'without;', (OUT / 'scout.json').stat().st_size // 1024, 'KB')
    if '--freeze' in sys.argv:
        f = dict(made=day, says='The chance of 30 or more internationals for a full member in the five years after this date, all formats together. To be marked in December 2031.',
                 columns=['id', 'name', 'team', 'age', 'chance', 'low', 'high'], men=[[k, *men[k][:2], *men[k][2][-1][1:2], *men[k][2][-1][3:6]] for k in today],
                 without_age=dict(ages=AGES, columns=['id', 'name', 'team', 'internationals', '[chance, low, high] at each age'], men=unknown))
        path = OUT / f'frozen_{day}.json'
        assert not path.exists(), f'{path.name} is already frozen'
        path.write_text(json.dumps(f, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')
    show = lambda rows: '; '.join(rows)
    t = sorted(((men[k][2][-1], men[k][0]) for k in today), key=lambda r: -r[0][3])
    print('young', show([f'{n} {r[1]} {r[3]} [{r[4]},{r[5]}]' for r, n in t if r[1] < YOUNG]))
    print('late', show([f'{n} {r[1]} {r[3]} star {r[6]}' for r, n in t if r[1] >= YOUNG][:25]))
    print('no age', show([f'{r[1]} {r[4][2][0]}/{r[4][7][0]}/{r[4][12][0]}' for r in sorted(unknown, key=lambda r: -r[4][7][0])[:25]]))
    H = [(r, m[0]) for m in men.values() for r in m[2] if 2013 <= r[0] <= 2022 and r[1] < YOUNG]
    print('said high, gone', show([f'{n} {r[0]:.0f}: {r[3]}% -> {r[7]}' for r, n in sorted(H, key=lambda t: -t[0][3]) if r[7] < 30][:16]))
    print('said low, made it', show([f'{n} {r[0]:.0f}: {r[3]}% -> {r[7]}{"*" * r[8]}' for r, n in sorted(H, key=lambda t: t[0][3]) if r[7] >= 30][:16]))
    print(out['weights'])


if __name__ == '__main__':
    main()
