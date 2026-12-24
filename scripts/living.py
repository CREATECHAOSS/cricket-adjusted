"""Living Talent: does a Test rating that moves through a career predict better than one number for the whole of it?

    python scripts/living.py                 # tunes on Tests before 1990, judges on Tests since, prints both

For every batter and Test, `due` is the runs an average batter would have made for the same dismissals (match level x opposing attack,
from timeless.py's fit), and for bowlers the wickets an average bowler would have taken for the same runs. A player's rating on the
morning of a Test is

    (sum of w x made + k x usual) / (sum of w x due + k),     w = 2 ^ -(years ago / half-life)

over the Tests he had already played. An endless half-life is the fixed career rating. `usual` is what men who bat where he bats, or bowl
as much as he does, manage. Scored by likelihood: runs between dismissals fall off exponentially (not outs are censored), wickets are Poisson.
"""
import argparse
import datetime
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timeless  # noqa: E402

SPLIT = 1990


def careers():
    """Per role: arrays sorted by player then date: player, match, when (years), made, due, outs (batters), age."""
    box, people, ridge = timeless.read()
    f = timeless.fit(box, people, timeless.roles_of(box, ridge))
    M = box['matches']
    when = np.array([datetime.date.fromisoformat(m[0]).toordinal() / 365.25 for m in M])
    born = np.array([datetime.date.fromisoformat(people[i]['born']).toordinal() / 365.25 if i in people and people[i]['born'] else np.nan for i in box['player_ids']])
    first = np.array([m[2] for m in M])
    out = {}
    for role, rows, cols in (('bat', box['bat'], box['bat_cols']), ('bowl', box['bowl'], box['bowl_cols'])):
        c = {k: i for i, k in enumerate(cols)}
        get = lambda k: np.array([r[c[k]] or 0 for r in rows], float)
        p, m, t = (get(k).astype(int) for k in ('p', 'm', 't'))
        side = 2 * m + (t != first[m])
        if role == 'bat':
            per = f['level'][m] * f['attack'][side ^ 1]                                # an average man's runs a dismissal in this match
            made, n = get('runs'), get('outs')
            due = n * per
        else:
            per = 1 / (f['level'][m] * f['order'][side ^ 1])                           # an average bowler's wickets a run
            made, n = get('wkts'), get('conc')
            due = n * per
        keep = (n > 0) | (made > 0)
        order = np.lexsort((when[m][keep], p[keep]))
        out[role] = {k: v[keep][order] for k, v in dict(p=p, m=m, when=when[m], made=made, n=n, per=per, due=due, age=when[m] - born[p]).items()}
        groups = np.array([timeless.group(timeless.PLACES, x) for x in f['place']]) if role == 'bat' else np.array([timeless.group(timeless.LOADS, min(x, 98)) for x in f['overs']])
        d = out[role]
        use = d['when'] < SPLIT                                                        # what's usual comes from the tuning years only
        g = groups[d['p']]
        d['usual'] = np.array([d['made'][use & (g == k)].sum() / max(d['due'][use & (g == k)].sum(), 1e-9) for k in range(groups.max() + 1)])[g]
        d['raw'] = np.median(per)
    return out, box, f


def before(d, half, k, role):
    """Each row's rating from the same man's earlier rows. k is in dismissals (batters) or average wickets (bowlers)."""
    scale = d['raw'] if role == 'bat' else 1.
    top = bottom = 0.
    out, last, t = np.empty(len(d['p'])), -1, 0.
    P, W, A, D, U = d['p'].tolist(), d['when'].tolist(), d['made'].tolist(), d['due'].tolist(), d['usual'].tolist()
    k *= scale
    for i in range(len(P)):
        if P[i] != last:
            last, top, bottom = P[i], 0., 0.
        else:
            fade = .5 ** ((W[i] - t) / half)
            top, bottom = top * fade, bottom * fade
        out[i] = (top + k * U[i]) / (bottom + k)
        top, bottom, t = top + A[i], bottom + D[i], W[i]
    return out


def score(d, r, role, rows):
    """Mean log-likelihood a dismissal (or an expected wicket), of what happened given rating r. Constants left out."""
    if role == 'bat':
        m = r * d['per']
        ll = -d['n'] * np.log(m) - d['made'] / m
        return ll[rows].sum() / d['n'][rows].sum()
    lam = r * d['due']
    return (d['made'] * np.log(np.maximum(lam, 1e-9)) - lam)[rows].sum() / d['due'][rows].sum()


def ageing(d, r, rows, role):
    """log(what happened / what was expected) by age, as a smooth curve fitted on `rows`: quadratic in age around 28."""
    ok = rows & ~np.isnan(d['age'])
    x = (d['age'][ok] - 28) / 10
    X = np.c_[np.ones(len(x)), x, x * x]
    made, due = d['made'][ok], (r * d['due'])[ok]
    b = np.zeros(3)
    for _ in range(30):                                                                # Poisson regression with an offset
        mu = due * np.exp(X @ b)
        b += np.linalg.solve((X * mu[:, None]).T @ X + 1e-6 * np.eye(3), X.T @ (made - mu))
    a = np.nan_to_num((d['age'] - 28) / 10)
    known = ~np.isnan(d['age'])
    return np.where(known, np.exp(np.c_[np.ones(len(a)), a, a * a] @ b), 1), b


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    C, box, _ = careers()
    for role, d in C.items():
        nth = np.arange(len(d['p'])) - np.searchsorted(d['p'], d['p'])
        tune, test = (d['when'] < SPLIT) & (nth >= 5), (d['when'] >= SPLIT) & (nth >= 5)       # men with five Tests behind them
        halves, ks = (1.5, 2.5, 4, 6, 9, 14, 25, 1e6), (5, 10, 20, 35, 60, 100)
        grid = {(h, k): score(d, before(d, h, k, role), role, tune) for h in halves for k in ks}
        fixed, move = max((v, k) for k, v in grid.items() if k[0] == 1e6)[1], max((v, k) for k, v in grid.items() if k[0] < 1e6)[1]
        print(f'{role}: {tune.sum()} rows to tune on, {test.sum()} to judge on; best fixed k={fixed[1]}, best moving half-life={move[0]} years, k={move[1]}')
        print('   by half-life, best k:', {h: round(1000 * (max(grid[h, k] for k in ks) - grid[fixed]), 2) for h in halves}, '(x1000, on the tuning years)')
        rf, rm = before(d, *fixed, role), before(d, *move, role)
        af, bf = ageing(d, rf, tune, role)
        am, bm = ageing(d, rm, tune, role)
        base = score(d, d['usual'], role, test)
        rng, tests = np.random.default_rng(1), np.unique(d['m'][test])
        at = np.searchsorted(tests, d['m'])
        at = np.minimum(at, len(tests) - 1)
        for name, r in (('fixed', rf), ('fixed + age', rf * af), ('moving', rm), ('moving + age', rm * am)):
            def gain(rows):
                return score(d, r, role, rows) - score(d, rf, role, rows)
            one = (lambda x: (-d['n'] * np.log(x * d['per']) - d['made'] / (x * d['per'])) if role == 'bat' else (d['made'] * np.log(x * d['due'] + 1e-12) - x * d['due']))
            diff, w = np.where(test, one(r) - one(rf), 0), np.where(test, d['n'] if role == 'bat' else d['due'], 0)
            a, b = np.bincount(at, diff, len(tests)), np.bincount(at, w, len(tests))
            boot = [a[i].sum() / b[i].sum() for i in rng.integers(0, len(tests), (1000, len(tests)))]
            print(f'   {name:13} {1000 * (score(d, r, role, test) - base):7.2f} better than "usual"; against fixed {1000 * gain(test):+6.2f} (90% {1000 * np.quantile(boot, .05):+.2f} to {1000 * np.quantile(boot, .95):+.2f})')
        age = np.array([20, 24, 28, 32, 36, 40])
        curve = lambda b: np.round(np.exp(np.c_[np.ones(6), (age - 28) / 10, ((age - 28) / 10) ** 2] @ b), 3).tolist()
        print('   next Test against rating, by age', age.tolist(), 'fixed', curve(bf), 'moving', curve(bm))


if __name__ == '__main__':
    main()
