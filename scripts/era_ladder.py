"""Era Ladder experiment: can careers that overlap say how much the standard of Test batting has risen? Audit only.

    python scripts/era_ladder.py [--sims 40]

A batter's runs are measured against the rest of his match (PNI, data/tests/hist_tests_box.json), so a rise in the standard shows
as men slipping against their peers as the years pass. But so does ageing, and each year makes a man exactly one year older:

    PNI per dismissal = talent of the man + curve(years since his debut) - standard(year)

Add k x years to the curve and k x year to the standard, and shift each man's talent by k x his debut year: nothing changes. So
the bends of both can be measured and the straight-line trend cannot, however much data there is and with exact birth dates too.
It takes an assumption from outside, here the year of a career in which batters are at their best. This script
  1. shows the missing direction numerically, on the real careers;
  2. plants known rises on the real fixture list and recovers them, with the right peak and with a wrong one;
  3. does it again where men are dropped after a poor run, as they are in life;
  4. reports the real answer as a range over the peaks one could defend.
"""
import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MIN_OUTS, MIN_AVERAGE = 40, 25.                     # regular batters
EXPERIENCE = (0, 2, 4, 6, 9, 12, 16, 45)            # knots of the career curve, years since debut
YEARS = (1877, 1900, 1914, 1930, 1946, 1960, 1970, 1980, 1990, 2000, 2010, 2020, 2027)
PEAKS = (3, 5, 7, 9)


def hats(x, knots):
    """Piecewise-linear basis: one column per knot, summing to 1."""
    return np.stack([np.interp(x, knots, np.eye(len(knots))[j]) for j in range(len(knots))], axis=1)


def load():
    d = json.loads((ROOT / 'data' / 'tests' / 'hist_tests_box.json').read_text(encoding='utf-8'))
    c = {k: i for i, k in enumerate(d['bat_cols'])}
    rows = np.array([[r[c['p']], r[c['m']], r[c['outs']], r[c['runs']], r[c['pni']] if r[c['pni']] is not None else np.nan] for r in d['bat']], float)
    date = np.array([int(m[0][:4]) + (int(m[0][5:7]) - .5) / 12 for m in d['matches']])
    year = date[rows[:, 1].astype(int)]
    p = rows[:, 0].astype(int)
    debut = np.full(p.max() + 1, np.inf)
    np.minimum.at(debut, p, year)
    outs, runs = np.bincount(p, rows[:, 2]), np.bincount(p, rows[:, 3])
    regular = (outs >= MIN_OUTS) & (runs >= MIN_AVERAGE * np.maximum(outs, 1))
    keep = regular[p] & (rows[:, 2] > 0) & np.isfinite(rows[:, 4])
    _, man = np.unique(p[keep], return_inverse=True)
    return dict(man=man, year=year[keep], exp=year[keep] - debut[p[keep]], w=rows[keep, 2], y=rows[keep, 4] / rows[keep, 2])


def within(D, X):
    """X less each man's weighted mean, times sqrt(weight): his talent drops out."""
    n = np.bincount(D['man'], D['w'])
    X = X.reshape(len(D['man']), -1)
    means = np.stack([np.bincount(D['man'], D['w'] * x) / n for x in X.T], axis=1)
    return (X - means[D['man']]) * np.sqrt(D['w'])[:, None]


def solve(D, y, peak):
    """Rise in the standard in runs per dismissal per decade (weighted straight line through the fitted standard), and the fit.
    peak: the career year at which the curve is level (the mean slope over the two years either side is 0)."""
    C, T = hats(D['exp'], EXPERIENCE), hats(D['year'], YEARS)
    X, Y = within(D, np.hstack([C, -T])), within(D, y)[:, 0]
    a = hats(np.array([peak - 2., peak + 2.]), EXPERIENCE)
    hold = np.concatenate([a[1] - a[0], np.zeros(len(YEARS))])
    b = np.linalg.lstsq(np.vstack([X, 1e4 * hold]), np.append(Y, 0.), rcond=1e-10)[0]
    standard = b[len(EXPERIENCE):]
    line = np.polyfit(D['year'], T @ standard, 1, w=np.sqrt(D['w']))[0] * 10
    return line, b[:len(EXPERIENCE)], standard, ((Y - X @ b) ** 2).sum()


def dropped(rng, D, talent, rise, noise, peak, bend, patience):
    """Made-up careers on the real debuts, up to 18 years and 110 matches long, that end when a man's last ten matches average
    `patience` runs below what he is worth."""
    man, exp, year, w, y = [], [], [], [], []
    first = np.full(len(talent), np.inf)
    np.minimum.at(first, D['man'], D['year'])
    for i, (t, d) in enumerate(zip(talent, first)):
        e = np.sort(rng.uniform(0, 18, 110))
        n = rng.choice([1., 2.], len(e))
        v = t - bend * (e - peak) ** 2 - rise * (d + e - 1950) / 10 + noise * rng.standard_normal(len(e)) / np.sqrt(n)
        last = len(e)
        for j in range(10, len(e)):
            if (v[j - 10:j] * n[j - 10:j]).sum() / n[j - 10:j].sum() < t - rise * (d + e[j] - 1950) / 10 - patience:
                last = j
                break
        man += [i] * last; exp += list(e[:last]); year += list(np.minimum(d + e[:last], 2026.9)); w += list(n[:last]); y += list(v[:last])
    return dict(man=np.array(man), exp=np.array(exp), year=np.array(year), w=np.array(w)), np.array(y)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sims', type=int, default=40)
    sims = ap.parse_args().sims
    D, rng = load(), np.random.default_rng(1)
    men = D['man'].max() + 1
    print(f'{men} regular batters, {len(D["man"]):,} matches batted in, {int(D["year"].min())}-{int(D["year"].max())}')

    # 1. the missing direction
    C, T = hats(D['exp'], EXPERIENCE), hats(D['year'], YEARS)
    tilt = within(D, C @ np.array(EXPERIENCE, float) - T @ np.array(YEARS, float))
    print(f'\n1. Ageing by a year against a calendar year, once each man has his own talent: largest difference {np.abs(tilt).max():.1e}. '
          'The data cannot see it.')
    fits = {p: solve(D, D['y'], p) for p in PEAKS}
    sse = [f[3] for f in fits.values()]
    print(f'   Four different peaks fit equally well: squared error differs by {(max(sse) - min(sse)) / min(sse):.1e} of itself.')

    # 2. planted rises on the real fixtures
    noise = np.sqrt(sse[0] / (len(D['y']) - men))
    x = D['exp']
    quad = solve(D, D['y'], 5)[1]
    curve = np.polyfit(np.array(EXPERIENCE[:-1], float), quad[:-1], 2)
    bend = max(-curve[0], 0.02)
    print(f'\n2. Planted on the real careers ({sims} runs each; noise {noise:.0f} runs a dismissal, curve bending by {bend:.3f} runs a year squared, best at year 5)')
    print('   planted rise   found, right peak (year 5)   found, peak taken as 3   as 7      [runs per dismissal per decade]')
    for rise in (0., 1., 3.):
        found = {p: [] for p in (3, 5, 7)}
        for _ in range(sims):
            y = -bend * (x - 5) ** 2 - rise * (D['year'] - 1950) / 10 + noise * rng.standard_normal(len(x)) / np.sqrt(D['w'])
            for p in found:
                found[p].append(solve(D, y, p)[0])
        m = {p: (np.mean(v), np.std(v)) for p, v in found.items()}
        print(f'   {rise:+.1f}           {m[5][0]:+.2f} (sd {m[5][1]:.2f})             {m[3][0]:+.2f}                    {m[7][0]:+.2f}')

    # 3. men dropped after a poor run
    n = np.bincount(D['man'], D['w'])
    raw = np.bincount(D['man'], D['w'] * D['y']) / n
    spread = np.sqrt(max(raw.var() - (noise ** 2 / n).mean(), 1.))
    real = len(D['man']) / men
    length = lambda k: len(dropped(np.random.default_rng(2), D, np.zeros(men), 0., noise, 5, bend, k)[1]) / men
    patience = min(range(9, 34, 3), key=lambda k: abs(length(k) - real))
    print(f'\n3. The same with men dropped after a poor run ({max(sims // 4, 5)} runs each, right peak). Dropped at {patience} runs below their worth, '
          f'they last {length(patience):.0f} matches; real careers last {real:.0f}')
    for rise in (0., 1., 3.):
        out = []
        for _ in range(max(sims // 4, 5)):
            F, y = dropped(rng, D, spread * rng.standard_normal(men), rise, noise, 5, bend, patience)
            out.append(solve(F, y, 5)[0])
        print(f'   planted {rise:+.1f}: found {np.mean(out):+.2f} (sd {np.std(out):.2f})')

    # 4. the real careers
    print('\n4. The real careers: rise in the standard, runs per dismissal per decade (90% range from resampling men)')
    order = np.argsort(D['man'], kind='stable')
    edges = np.searchsorted(D['man'][order], np.arange(men + 1))
    boot = {p: [] for p in PEAKS}
    for _ in range(sims):
        pick = rng.integers(0, men, men)
        idx = np.concatenate([order[edges[i]:edges[i + 1]] for i in pick])
        F = {k: v[idx] for k, v in D.items()}
        F['man'] = np.repeat(np.arange(men), edges[pick + 1] - edges[pick])
        for p in PEAKS:
            boot[p].append(solve(F, F['y'], p)[0])
    for p in PEAKS:
        lo, hi = np.percentile(boot[p], [5, 95])
        print(f'   if batters are at their best {p} years after their debut: {fits[p][0]:+.2f}  ({lo:+.2f} to {hi:+.2f})')
    print('   (positive: the standard rose)')


if __name__ == '__main__':
    main()
