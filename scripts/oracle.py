"""The Oracle's test: could an IPL season have been forecast before its first ball?

  python scripts/oracle.py ratings [--raw-dir raw] --out DIR [--seasons 2010-2026]     # slow: one fit a season
  python scripts/oracle.py test    [--raw-dir raw] --out DIR

ratings  fits Model B (t20_global_ridge.py) on every T20 before 1 January of each season and saves each player's batting and
         bowling rating as it stood, in runs a ball, with how much he had batted and bowled in the two years before.
test     turns a squad into a strength from those numbers alone and holds the forecasts to the results:
         match odds, and each side's chance of the top four and the title, against giving every side the same chance.
         Everything fitted is fitted on the seasons before the one it forecasts.

The rule, written before the first run: it passes if the top-four Brier score over 2014-2026 is lower than equal chances', with
the 90% interval of the difference (seasons resampled) below 0, and if the match odds are also better than a coin's on average.

A squad here is everyone who played for the side that season, which nobody knew beforehand (injuries, late signings), so the
test flatters the method slightly. How much each man would play comes only from the two years before.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t20_forecast_freeze as ff  # noqa: E402
import t20_global_ridge as tg  # noqa: E402
import wb_ridge_model as wb  # noqa: E402
from wb_ipl_stints import franchise  # noqa: E402


def ratings(args):
    t0 = time.perf_counter()
    first, last = map(int, args.seasons.split('-'))
    B = tg.load_all(args.raw_dir, None, 2)
    C = ff.context(B)
    V = wb.ball_values(B)
    G = wb.contest_groups(B, V)
    year = C['year'][G.match]
    ipl = C['league'][G.match] == 0
    print(f'read in {time.perf_counter() - t0:.0f}s', flush=True)
    args.out.mkdir(parents=True, exist_ok=True)
    for season in range(first, last + 1):
        path = args.out / f'{season}.json'
        if path.exists():
            continue
        train = year < season
        share = G.n * train
        for who in (G.bat, G.bowl):
            new = np.bincount(who, weights=G.n * train, minlength=C['P']) == 0
            share = share + 1e-9 * G.n * (~train & new[who])
        d, lam, phi = tg.model_setup('Model B', G, C, share, train)
        w = train.astype(float)
        fit = tg.fit_pcg(d, G.n * w, G.s1 * w, G.s2 * w, 'gaussian', wb.penalty_vector(d, lam), phi)
        M = ff.extract('Model B', d, fit, C, G, train, season, B.ids)
        out = {'bat': M['bat'], 'bowl': M['bowl'], 'bat_new': M['bat_new'], 'bowl_new': M['bowl_new']}
        for role, who in (('bat', G.bat), ('bowl', G.bowl)):
            for name, rows in (('ipl', ipl & (year >= season - 2)), ('all', year >= season - 2)):
                n = np.bincount(who, weights=G.n * (rows & train), minlength=C['P'])
                out[f'{role}_{name}'] = {B.ids[p]: int(n[p]) for p in np.flatnonzero(n)}
        path.write_text(json.dumps(out), encoding='utf-8')
        print(f'{season}: {len(out["bat"]):,} batters; {time.perf_counter() - t0:.0f}s', flush=True)


# ----------------------------------------------------------------------------- the test

FIRST = 2014                                       # forecasts start here: the seasons from 2010 are only learnt from
OTHER, FLOOR = .5, 20                              # a ball in another league counts half an IPL one; nobody counts for nothing
SPREAD = np.arange(0, .85, .1)                     # what squads can't show, as a side's unknown edge in log odds
SLOPE = np.arange(0, .1201, .005)                  # log odds for each run a match one side is better by
PLAYS = 20000


def seasons(raw):
    """Per season: league matches as (side, side, winner or None), the four who went through, the champion, who played for whom."""
    out = defaultdict(lambda: dict(games=[], knockout=[], squad=defaultdict(set)))
    for _, d in wb.read_matches(raw / 'ipl_json.zip'):
        i, S = d['info'], out[int(d['info']['dates'][0][:4])]
        t, o = [franchise(x) for x in i['teams']], i['outcome']
        won = o.get('winner') or o.get('eliminator')
        won = franchise(won) if won else None
        for name, men in i['players'].items():
            S['squad'][franchise(name)].update(i['registry']['people'][q] for q in men)
        stage = (i.get('event') or {}).get('stage')
        S['knockout' if stage else 'games'].append((t[0], t[1], won, stage))
    for S in out.values():
        S['through'] = {t for g in S['knockout'] for t in g[:2]}
        S['champion'] = next((g[2] for g in S['knockout'] if g[3] == 'Final'), None)
        S['sides'] = sorted(S['squad'])
    return dict(out)


def strength(R, squad, used=None):
    """Runs a match better than an average side of the ratings' scale: the squad's batting less its bowling, each man weighted by how
    much he had done in the two years before (or by `used`, what he went on to do: the most a perfect guess of the elevens could give)."""
    total = 0.
    for role, sign in (('bat', 1), ('bowl', -1)):
        ipl, every = R[f'{role}_ipl'], R[f'{role}_all']
        new = R[f'{role}_new']['base'] + R[f'{role}_new']['league'][0]
        w = np.array([used[role].get(q, 0) if used else ipl.get(q, 0) + OTHER * (every.get(q, 0) - ipl.get(q, 0)) + (FLOOR if role == 'bat' or q in every else 0) for q in squad], float)
        total += sign * 120 * (w @ np.array([R[role].get(q, new) for q in squad])) / w.sum()
    return total


def match_loss(slope, X, y):
    return np.logaddexp(0, -slope * X * (2 * y - 1))


def best_slope(X, y, top=None):
    grid = np.linspace(0, top or 4 / max(np.abs(X).max(), 1e-9), 400)
    return grid[np.argmin([match_loss(b, X, y).sum() for b in grid])]


def fit_spread(past):
    """Slope and spread together, from how many league matches each side won in the seasons before."""
    z, wz = np.polynomial.hermite_e.hermegauss(21)
    wz = wz / wz.sum()
    best = (-np.inf, 0, 0)
    for b in SLOPE:
        for sd in SPREAD:
            total = 0.
            for S, x in past:
                for t in S['sides']:
                    g = [(x[t] - x[o[1] if o[0] == t else o[0]], o[2] == t) for o in S['games'] if o[2] and t in o[:2]]
                    n, k = len(g), sum(w for _, w in g)
                    p = 1 / (1 + np.exp(-(b * np.mean([d for d, _ in g]) + sd * z)))
                    total += np.log(wz @ (p ** k * (1 - p) ** (n - k)))
            best = max(best, (total, b, sd))
    return best[1:]


def play(S, x, slope, spread, rng, n=PLAYS):
    """Each side's chance of the top four and of the title, from n plays of the season's own fixtures."""
    sides, at = S['sides'], {t: i for i, t in enumerate(S['sides'])}
    e = slope * np.array([x[t] for t in sides]) + spread * rng.standard_normal((n, len(sides)))
    beats = lambda a, b: rng.random(n) < 1 / (1 + np.exp(e[np.arange(n), b] - e[np.arange(n), a]))
    points = rng.random((n, len(sides))) * .5        # level sides are split at random: run rate can't be forecast
    rows = np.arange(n)
    for a, b, _, _ in S['games']:
        a, b = np.full(n, at[a]), np.full(n, at[b])
        w = beats(a, b)
        points[rows, np.where(w, a, b)] += 1
    top = np.argsort(-points, axis=1)[:, :4]
    four = np.bincount(top.ravel(), minlength=len(sides)) / n
    q = beats(top[:, 0], top[:, 1])
    through, other = np.where(q, top[:, 0], top[:, 1]), np.where(q, top[:, 1], top[:, 0])
    third = np.where(beats(top[:, 2], top[:, 3]), top[:, 2], top[:, 3])
    second = np.where(beats(other, third), other, third)
    title = np.bincount(np.where(beats(through, second), through, second), minlength=len(sides)) / n
    return dict(zip(sides, four)), dict(zip(sides, title))


def usage(raw, year):
    """Balls each man batted and bowled that season for each side (only for the 'perfect elevens' line)."""
    out = defaultdict(lambda: dict(bat=defaultdict(int), bowl=defaultdict(int)))
    for _, d in wb.read_matches(raw / 'ipl_json.zip'):
        i = d['info']
        if int(i['dates'][0][:4]) != year:
            continue
        ids = i['registry']['people']
        for inn in d['innings'][:2]:
            bat = franchise(inn['team'])
            bowl = next(franchise(t) for t in i['teams'] if franchise(t) != bat)
            for o in inn.get('overs', []):
                for b in o['deliveries']:
                    out[bat]['bat'][ids[b['batter']]] += 1
                    out[bowl]['bowl'][ids[b['bowler']]] += 1
    return out


def test(args):
    rng = np.random.default_rng(2027)
    data = seasons(args.raw_dir)
    years = [y for y in sorted(data) if (args.out / f'{y}.json').exists()]
    X = {'squads': {}, 'last season': {}, 'perfect elevens': {}}
    for y in years:
        R, S = json.loads((args.out / f'{y}.json').read_text(encoding='utf-8')), data[y]
        used, last = usage(args.raw_dir, y), data.get(y - 1)
        rate = {t: np.mean([g[2] == t for g in last['games'] if g[2] and t in g[:2]]) for t in last['sides']} if last else {}
        X['squads'][y] = {t: strength(R, sorted(S['squad'][t])) for t in S['sides']}
        X['perfect elevens'][y] = {t: strength(R, sorted(S['squad'][t]), used[t]) for t in S['sides']}
        X['last season'][y] = {t: 20 * (rate.get(t, .5) - .5) for t in S['sides']}      # on a scale of runs, near enough
    print(f'{len(years)} seasons, {years[0]}-{years[-1]}; forecasts from {FIRST}')
    test_years = [y for y in years if y >= FIRST]
    for name, x in X.items():
        pairs = {y: [(x[y][a] - x[y][b], float(w == a)) for a, b, w, _ in data[y]['games'] + data[y]['knockout'] if w] for y in years}
        gain, brier, title, bins, rows = [], [], [], [], []
        for y in test_years:
            past = [y0 for y0 in years if y0 < y]
            D = np.array([q for y0 in past for q in pairs[y0]])
            b = best_slope(D[:, 0], D[:, 1])
            now = np.array(pairs[y])
            gain.append(match_loss(b, now[:, 0], now[:, 1]) - np.log(2))
            slope, spread = fit_spread([(data[y0], x[y0]) for y0 in past])
            S = data[y]
            four, champ = play(S, x[y], slope, spread, rng)
            hit = np.array([t in S['through'] for t in S['sides']], float)
            p, even = np.array([four[t] for t in S['sides']]), 4 / len(S['sides'])
            brier.append((p - hit) ** 2 - (even - hit) ** 2)
            title.append(-np.log(champ[S['champion']]) - np.log(len(S['sides'])))
            bins += list(zip(p, hit))
            rows.append((y, b, slope, spread, gain[-1].mean(), brier[-1].mean(), four[S['champion']], champ[S['champion']]))
        cluster = lambda parts: np.quantile([np.concatenate([parts[i] for i in rng.integers(0, len(parts), len(parts))]).mean() for _ in range(5000)], [.05, .95])
        g, r = np.concatenate(gain), np.concatenate(brier)
        print(f'\n{name.upper()}  (below 0 beats equal chances)')
        print(f'  match odds, log loss    {g.mean():+.4f}  90% {cluster(gain)[0]:+.4f} to {cluster(gain)[1]:+.4f}   {len(g)} matches')
        print(f'  top four, Brier score   {r.mean():+.4f}  90% {cluster(brier)[0]:+.4f} to {cluster(brier)[1]:+.4f}   {len(r)} sides')
        print(f'  the title, log loss     {np.mean(title):+.4f}   {len(title)} titles')
        P = np.array(bins)
        order = np.argsort(P[:, 0])
        print('  top-four chance given, and how often it came true: ' + ', '.join(f'{P[q, 0].mean():.0%} {P[q, 1].mean():.0%}' for q in np.array_split(order, 4)))
        if name == 'squads':
            for row in rows:
                print('    {}  match slope {:.3f}  season slope {:.3f} spread {:.1f}  match {:+.4f}  top four {:+.4f}  champion given {:.0%} for the top four, {:.0%} for the title'.format(*row))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('ratings', 'test'))
    ap.add_argument('--raw-dir', type=Path, default=wb.ROOT / 'raw')
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--seasons', default='2010-2026')
    args = ap.parse_args(argv)
    {'ratings': ratings, 'test': test}[args.command](args)


if __name__ == '__main__':
    main()
