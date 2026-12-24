"""Holds the five-day engine to real Tests: python scripts/fiveday_backtest.py DIR 2012-2017 2024-2026 [--plays 1000] [--swing X]

DIR has fiveday_<season>.json (fiveday_profiles.py --backtest) and ratings.json (--ratings 2008 <last season>), each season
from earlier ones only. Plays every match with scripts/fiveday_play.js (needs Node), then compares with what happened:
innings, match length, draws, declarations and follow-ons, and win/draw/loss odds against two baselines, which like the engine
know nothing of the season they are judged on:
  shares    how often home sides won, away sides won and Tests were drawn since 2008
  ratings   the same, moved by the difference between the two teams' ratings (a multinomial logit on Tests since 2008).
            The ratings are Elo from results, as they stood when the season began.
Of the versions tried on 2018-2023 these did best: Elo beat the elevens' summed True Talent (0.919 to 0.946), which is still
printed, and shares since 2008 beat those of the last ten seasons (0.989 to 1.012).

The engine passes if all three hold on seasons that played no part in building it (written down before looking at them):
  1. the real share of draws lies in the 90% range of the engine's own seasons,
  2. for home wins, away wins and draws, the 90% range of the calibration slope contains 1,
  3. its log-loss beats `shares` with a 90% range above zero, and is no worse than `ratings` on average.
First look, 24 December 2026: 2024-2026, 120 Tests, failed. Too few to tell a weak engine from bad luck, so there is a second and
last look, set down before it was run: the same engine, unchanged, the same rules, on every Test that had no say in building it,
2012-2017 (never run before) and 2024-2026 together, 1,000 plays each. That result stands whatever 2012-2017 says on its own.
It failed rule 2 for draws and, by 0.004, rule 3 against `ratings`. The results are in the README.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parent))
HERE = Path(__file__).resolve().parent
SINCE = 2008                                      # Tests the baselines are fitted on
ELO = 15, 60                                      # points at stake, and what playing at home is worth


def play(folder, seasons, n, swing, again):
    def one(y):
        src, out = folder / f'fiveday_{y}.json', folder / f'plays_{y}_{n}_{swing}.json'
        if again or not out.exists() or out.stat().st_mtime < max(src.stat().st_mtime, (HERE.parent / 'assets' / 'test-engine.js').stat().st_mtime):
            subprocess.run([shutil.which('node'), str(HERE / 'fiveday_play.js'), str(src), str(n), str(out), str(swing)], check=True)
        return json.loads(src.read_text(encoding='utf-8'))['games'], json.loads(out.read_text())
    with ThreadPoolExecutor(2) as pool:
        done = list(pool.map(one, seasons))
    return [m for g, _ in done for m in g], [x for _, p in done for x in p]


def elo(past):
    """The first-named side's rating less the other's, in hundreds, as they stood when that season began."""
    now, then, year, out = {}, {}, None, {}
    for m in past:
        if m['year'] != year:
            then, year = dict(now), m['year']
        a, b = m['teams']
        d = then.get(a, 0.) - then.get(b, 0.)
        out[m['id']] = [d / 200, -d / 200]
        edge = now.get(a, 0.) - now.get(b, 0.) + (0 if m['home'] < 0 else ELO[1] * (1 - 2 * m['home']))
        gain = ELO[0] * ((.5 if m['result'] >= 2 else float(m['result'] == 0)) - 1 / (1 + 10 ** (-edge / 400)))
        now[a], now[b] = now.get(a, 0.) + gain, now.get(b, 0.) - gain
    return out


def odds(theta, home, d):
    """Home (or first-named) win, away win, draw. home: 1 at home, 0 neutral, when the two sides' constants are shared."""
    a, b, c = theta
    mid = (a + b) / 2
    z = np.column_stack([np.where(home, a, mid) + c * d, np.where(home, b, mid) - c * d, np.zeros(len(d))])
    z -= z.max(1, keepdims=True)
    p = np.exp(z)
    return p / p.sum(1, keepdims=True)


def fit_odds(home, d, y, slope):
    home, d, y = np.array(home, bool), np.array(d, float), np.array(y)
    f = lambda t: -np.log(odds([t[0], t[1], t[2] if slope else 0.], home, d)[np.arange(len(y)), y]).sum()
    return minimize(f, [.5, .2, .01 if slope else 0.], method='Nelder-Mead', options=dict(maxiter=4000, xatol=1e-6, fatol=1e-6)).x


def oriented(m):
    """(played at one side's home, first side = home side or first named, result as home/away/draw)."""
    h = m['home']
    s = h if h >= 0 else 0
    return h >= 0, s, 2 if m['result'] >= 2 else int(m['result'] != s)


def loss_line(name, p, y):
    l = -np.log(np.clip(p[np.arange(len(y)), y], 1e-3, 1))
    return l, f'  {name:34} {l.mean():.4f}'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('folder', type=Path)
    ap.add_argument('seasons', nargs='+', help='2024 or 2012-2017, one or more')
    ap.add_argument('--plays', type=int, default=1000)
    ap.add_argument('--swing', type=float, default=1.)
    ap.add_argument('--raw-dir', type=Path, default=HERE.parent / 'raw')
    ap.add_argument('--again', action='store_true')
    a = ap.parse_args(argv)
    seasons = [y for x in a.seasons for y in range(int(x.split('-')[0]), int(x.split('-')[-1]) + 1)]
    games, plays = play(a.folder, seasons, a.plays, a.swing, a.again)
    facts = json.loads((a.folder / 'ratings.json').read_text())
    n = len(games)
    print(f'{n} Tests of {", ".join(a.seasons)}, each played {a.plays} times')

    # ---- innings and matches
    real = [dict(o=sum(i['overs'] for i in m['innings']), i=m['innings'], r=m['result']) for m in games]
    sim = [dict(o=x[3], r=x[0], f=x[4], i=[dict(zip(('team', 'runs', 'wickets', 'overs', 'declared'), x[k:k + 5])) for k in range(5, len(x), 5)]) for g in plays for x in g]
    print('                          mean          SD       wickets       overs      declared    bowled out    (real, engine)')
    for k in range(4):
        x, z = ([m['i'][k] for m in l if len(m['i']) > k] for l in (real, sim))
        cell = lambda f, d: f'{f(x):6.{d}f}{f(z):6.{d}f} '
        of = lambda key: lambda l: np.mean([i[key] for i in l])
        print(f'  innings {k + 1} ({len(x)}, {len(z) / a.plays:.0f}){"":3}' + cell(of('runs'), 0) + cell(lambda l: np.std([i['runs'] for i in l]), 0) + cell(of('wickets'), 1)
              + cell(of('overs'), 1) + cell(lambda l: 100 * np.mean([i['declared'] for i in l]), 1) + cell(lambda l: 100 * np.mean([i['wickets'] >= 10 for i in l]), 1))
    # where each real first innings falls among its own simulated ones
    u = [[np.mean([x[6] < m['innings'][0]['runs'] for x in g]) for m, g in zip(games, plays)],
         [np.mean([x[3] < sum(i['overs'] for i in m['innings']) for x in g]) for m, g in zip(games, plays)]]
    print('  real among simulated, by fifth (20 each if right): first innings ' + ' '.join(f'{100 * np.mean((np.array(u[0]) * 5).astype(int).clip(0, 4) == q):.0f}' for q in range(5))
          + '; match overs ' + ' '.join(f'{100 * np.mean((np.array(u[1]) * 5).astype(int).clip(0, 4) == q):.0f}' for q in range(5)))
    o, q = np.array([m['o'] for m in real]), np.array([m['o'] for m in sim])
    print(f'  match overs: mean {o.mean():.0f} {q.mean():.0f}, SD {o.std():.0f} {q.std():.0f}; done within 270 overs {100 * np.mean(o < 270):.0f}% {100 * np.mean(q < 270):.0f}%')
    big = lambda l: [m for m in l if len(m['i']) > 1 and m['i'][0]['runs'] - m['i'][1]['runs'] >= 200 and (m['i'][1]['wickets'] >= 10 or m['i'][1]['declared'])]
    fr = [len(m['i']) > 2 and m['i'][1]['team'] == m['i'][2]['team'] for m in big(real)]
    fz = [m['f'] for m in big(sim)]
    se = lambda p: 164.5 * np.sqrt(p * (1 - p) / n)
    print(f'  follow-ons: {sum(fr)} in {len(fr)} chances, engine {sum(fz) / a.plays:.1f} in {len(fz) / a.plays:.1f}; '
          f'declarations a match {np.mean([sum(i["declared"] for i in m["i"]) for m in real]):.2f} {np.mean([sum(i["declared"] for i in m["i"]) for m in sim]):.2f}')
    dr, dz = np.mean([m['r'] == 2 for m in real]), np.mean([m['r'] == 2 for m in sim])
    print(f'  drawn: {100 * dr:.1f}% (+/-{se(dr):.1f}), engine {100 * dz:.1f}%; won by an innings {100 * np.mean([won_big(m) for m in real]):.1f}% {100 * np.mean([won_big(m) for m in sim]):.1f}%; '
          f'side batting last won {100 * np.mean([last_won(m) for m in real]):.1f}% {100 * np.mean([last_won(m) for m in sim]):.1f}%')

    # ---- odds
    H, S, Y = map(np.array, zip(*(oriented(m) for m in games)))
    res = np.array([[x[0] for x in g] for g in plays])
    P = np.column_stack([(res == S[:, None]).mean(1), (res == 1 - S[:, None]).mean(1), (res == 2).mean(1)])
    tie = 1 - P.sum(1)
    P += tie[:, None] / 3
    P = (P * a.plays + 3 * np.array([.42, .38, .2])) / (a.plays + 3)       # so that no result gets a flat zero
    past = history(a.raw_dir, a.folder)
    strength = elo(past)

    def baseline(facts, slope):
        out = np.empty((n, 3))
        for y in seasons:
            now = np.array([m['year'] == y for m in games])
            gap = lambda m, s: facts[m['id']][s] - facts[m['id']][1 - s]
            rows = [(oriented(m), m) for m in past if SINCE <= m['year'] < y]
            h, x, r_y = [r[0] for r, _ in rows], [gap(m, r[1]) for r, m in rows], [r[2] for r, _ in rows]
            out[now] = odds(fit_odds(h, x, r_y, slope), H[now], np.array([gap(m, s) for m, s in zip(games, S)])[now])
        return out
    base, rate, talent = baseline(strength, False), baseline(strength, True), baseline(facts, True)
    print('  log-loss of home / away / draw (lower is better; ln 3 = 1.0986)')
    le, t = loss_line('engine', P, Y); print(t)
    rng = np.random.default_rng(1)
    pick = rng.integers(0, n, (4000, n))
    verdict = {}
    for name, p in (('shares', base), ('shares + ratings', rate)):
        l, t = loss_line(name, p, Y)
        g = l - le
        lo, hi = np.percentile(g[pick].mean(1), [5, 95])
        verdict[name] = lo, g.mean(), hi
        print(t + f'   engine better by {g.mean():+.4f}, 90% range {lo:+.4f} to {hi:+.4f}')
    print(loss_line('(shares + the elevens\' True Talent)', talent, Y)[1])
    print(loss_line('(half engine, half ratings)', (P + rate) / 2, Y)[1])
    drawn = (rng.random((4000, n)) < P[:, 2]).mean(1)
    ok = [np.percentile(drawn, 5) <= dr <= np.percentile(drawn, 95)]
    print(f'  drawn: {100 * dr:.1f}%, 90% of the engine\'s own runs of these {n} Tests {100 * np.percentile(drawn, 5):.1f}% to {100 * np.percentile(drawn, 95):.1f}%')
    for j, name in enumerate(('home side (or first named) wins', 'away side wins', 'draw')):
        z, y = P[:, j], (Y == j).astype(float)
        order = np.argsort(z)
        c, lo, hi = slope_of(z, y, rng)
        ok.append(lo <= 1 <= hi)
        print(f'  {name}: said {100 * z.mean():.1f}%, was {100 * y.mean():.1f}%; by quarter ' + ', '.join(f'{100 * z[i].mean():.0f}->{100 * y[i].mean():.0f}' for i in np.array_split(order, 4))
              + f'; calibration slope {c:.2f} ({lo:.2f} to {hi:.2f}, 1 is right)')
    for y in seasons:
        now = np.array([m['year'] == y for m in games])
        print(f'    {y}: {now.sum()} Tests, drawn {100 * np.mean(Y[now] == 2):.0f}% engine {100 * P[now, 2].mean():.0f}%; first innings {np.mean([m["innings"][0]["runs"] for m, k in zip(games, now) if k]):.0f} '
              f'{np.mean([x[6] for g, k in zip(plays, now) if k for x in g]):.0f}; log-loss ' + ' '.join(f'{-np.log(p[now, Y[now]]).mean():.3f}' for p in (P, base, rate)))
    ok += [verdict['shares'][0] > 0, verdict['shares + ratings'][1] >= 0]
    for t, x in zip(('draw rate', 'calibration: home wins', 'calibration: away wins', 'calibration: draws', 'beats shares', 'no worse than ratings'), ok):
        print(f'  {"pass" if x else "FAIL"}  {t}')
    return all(ok)


def history(raw, folder):
    """Every Test up to each season comes from the same cache as the profiles."""
    import fiveday_read
    from ridge_model import TEAM_COUNTRY
    B = fiveday_read.read(raw, folder)
    for m in B.matches:
        m['home'] = next((s for s in (0, 1) if TEAM_COUNTRY.get(m['teams'][s]) == m['host']), -1)
    return B.matches


def slope_of(z, y, rng):
    """Logistic slope of what happened on the log odds given, with a 90% bootstrap range."""
    x = np.log(z / (1 - z))

    def fit(i):
        a, b, c = 0., 1., x[i]
        for _ in range(12):
            p = 1 / (1 + np.exp(-(a + b * c)))
            w = p * (1 - p) + 1e-9
            g = np.array([np.sum(y[i] - p), np.sum((y[i] - p) * c)])
            h = np.array([[w.sum(), (w * c).sum()], [(w * c).sum(), (w * c * c).sum()]]) + 1e-6 * np.eye(2)
            s = np.clip(np.linalg.solve(h, g), -2, 2)
            a, b = a + s[0], b + s[1]
        return b
    s = [fit(rng.integers(0, len(y), len(y))) for _ in range(500)]
    return fit(np.arange(len(y))), *np.percentile(s, [5, 95])


def won_big(m):
    return m['r'] < 2 and sum(i['team'] == m['r'] for i in m['i']) == 1 and len(m['i']) == 3


def last_won(m):
    return len(m['i']) == 4 and m['r'] == m['i'][3]['team']


if __name__ == '__main__':
    main()
