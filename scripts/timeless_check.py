"""Does The Timeless Test know a better side when it sees one?   python scripts/timeless_check.py [--plays 120] [--jobs 4] [--write]

Plays every real Test since 1877 that somebody won and whose elevens are known, with ratings fitted without that Test (ten folds of
matches), and asks how often the side it favours really won, and whether 70% means 70%. Also compares innings totals of Tests since
2001 with the real ones, which is where LEVEL in assets/timeless-core.js comes from. Real Tests had a time limit and a home side; the
game has neither. --write puts the numbers the page quotes in data/timeless/check.json.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timeless  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--plays', type=int, default=120)
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    box, people, ridge = timeless.read()
    roles, xi, M = timeless.roles_of(box, ridge), timeless.elevens(box, people), box['matches']
    runs, outs = np.zeros(2100), np.zeros(2100)
    for r in box['bat']:
        runs[M[r[1]][1]] += r[5]
        outs[M[r[1]][1]] += r[7]
    level = lambda y: runs[y - 5:y + 6].sum() / outs[y - 5:y + 6].sum()
    winner = [next((k for k in (0, 1) if m[8].startswith(box['teams'][m[2 + k]] + ' won')), None) for m in M]
    use = [i for i in range(len(M)) if winner[i] is not None and all(xi[i])]
    fold, folds = np.random.default_rng(1877).permutation(len(M)) % 10, []
    for k in range(10):
        f = timeless.fit(box, people, roles, leave=np.flatnonzero(fold == k))
        folds.append(dict(players=np.round(np.c_[f['bat'], f['rate'], f['bowl'], f['econ']], 3).tolist(), games=[dict(i=i, xi=xi[i], level=level(M[i][1])) for i in use if fold[i] == k]))
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'folds.json').write_text(json.dumps(folds))
        go = [subprocess.Popen(['node', str(Path(__file__).with_name('timeless_check.js')), str(j), str(a.jobs), str(a.plays), f'{d}/{j}.json', f'{d}/folds.json']) for j in range(a.jobs)]
        if any(p.wait() for p in go):
            raise SystemExit('A run failed')
        rows = [r for j in range(a.jobs) for r in json.loads(Path(f'{d}/{j}.json').read_text())]
    p = np.array([(r['won'][0] + .5) / (sum(r['won']) + 1) for r in rows])
    y, year = np.array([winner[r['g']] == 0 for r in rows], float), np.array([M[r['g']][1] for r in rows])
    fav, hit = np.maximum(p, 1 - p), np.where(p > .5, y, 1 - y)
    loss = lambda q: -np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))
    x, b = np.log(p / (1 - p)), 0.
    for _ in range(50):
        q = 1 / (1 + np.exp(-b * x))
        b += np.sum((y - q) * x) / np.sum(q * (1 - q) * x * x)
    print(f'{len(rows)} Tests with a winner, each played {a.plays} times: the favourite won {100 * hit.mean():.1f}%; log-loss {loss(p):.4f} (a coin toss is {np.log(2):.4f}); calibration slope {b:.2f}')
    for lo, hi in ((.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1.01)):
        s = (fav >= lo) & (fav < hi)
        print(f'  given {100 * lo:.0f}-{min(100 * hi, 100):.0f}%: {s.sum():5} Tests, said {100 * fav[s].mean():.0f}%, won {100 * hit[s].mean():.0f}%')
    for lo, hi in ((1877, 1914), (1920, 1939), (1946, 1969), (1970, 1989), (1990, 2009), (2010, 2030)):
        s = (year >= lo) & (year <= hi)
        print(f'  {lo}-{min(hi, 2026)}: {s.sum():5} Tests, favourite won {100 * hit[s].mean():.0f}%, said {100 * fav[s].mean():.0f}%')
    if a.write:
        s = (fav >= .7) & (fav < .8)
        out = dict(tests=len(rows), favourite=round(100 * hit.mean()), seventies=round(100 * hit[s].mean()), slope=round(float(b), 2), plays=a.plays)
        (timeless.OUT / 'check.json').write_text(json.dumps(out) + '\n', encoding='utf-8', newline='\n')
    new = [r for r in rows if M[r['g']][1] >= 2001]
    for q in range(4):
        n, r, w, o = np.sum([r['inns'][q] for r in new if len(r['inns']) > q], axis=0)
        print(f'  innings {q + 1} since 2001: {r / n:.0f} runs, {w / n:.1f} wickets, {o / n:.0f} overs')
    r, w, o = (sum(r['inns'][q][k] for r in new for q in range(len(r['inns']))) for k in (1, 2, 3))
    real = [x for x in box['bat'] if M[x[1]][1] >= 2001 and winner[x[1]] is not None]
    balls = [x for x in box['bowl'] if M[x[1]][1] >= 2001 and winner[x[1]] is not None]
    print(f'  since 2001: {r / w:.2f} runs a wicket and {r / o:.2f} an over; really {sum(x[5] for x in balls and real) / sum(x[7] for x in real) :.2f} off the bat a wicket, {6 * sum(x[6] for x in balls) / sum(x[5] for x in balls):.2f} an over')


if __name__ == '__main__':
    main()
