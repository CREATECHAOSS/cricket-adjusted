"""Players and elevens for The Timeless Test (timeless/): every man who has played a Test since 1877, against his own time.

    python scripts/timeless.py                            # after hist_tests.py; refresh_all.py runs it too
    python scripts/timeless.py --people raw               # once: data/baselines/test_people.csv, from the Kaggle scorecards
    python scripts/timeless.py --tables all.json          # once: data/timeless/tables.json, from fiveday_profiles.py --out all.json

Reads data/tests/hist_tests_box.json (runs, outs, balls and wickets of every player in every Test). In each Test

    a batter's runs       = his outs x the match's runs a wicket x his batting x the other side's bowling
    a bowler's runs given = his wickets x the match's runs a wicket x his bowling x the other side's batting

and the same for runs a ball and balls a wicket. The factors are fitted in turns until they settle. Each player's is pulled toward
the usual one for his place in the order (batters) or for how much he bowled (bowlers), by as much as that group really varies.
Then every year is centred: the average batter and the average bowler of each time are 1. So a rating says how far a man stood above
the cricket of his own day, and nothing about whether cricket got better. era_ladder.py shows that scorecards can't tell; on the page
the reader says how much it did.

Writes data/timeless/players.json: one row per player, and the eleven of every Test.
"""
import argparse
import ast
import csv
import json
from pathlib import Path
import re
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PEOPLE, OUT = ROOT / 'data' / 'baselines' / 'test_people.csv', ROOT / 'data' / 'timeless'
PLACES = [(0, 2.5), (2.5, 4.5), (4.5, 5.75), (5.75, 7), (7, 8.25), (8.25, 9.5), (9.5, 12)]      # average place in the order, in groups of men alike
LOADS = [(0, 3), (3, 10), (10, 20), (20, 28), (28, 99)]                                        # overs bowled a Test
ROLES = {'Opener (1–2)': 1.5, 'Top order (3–4)': 3.5, 'Middle (5–7)': 6.0, 'Lower order (8–11)': 9.0}
SPIN = re.compile(r'offbreak|legbreak|orthodox|wrist|arm slow$|\) slow$')


def freeze_people(raw):
    import pandas as pd
    z = zipfile.ZipFile(raw / 'historical' / 'archive (2).zip')
    info = pd.read_csv(z.open('players_info.csv'), dtype=str).drop_duplicates('player_id').set_index('player_id')
    bat = pd.read_csv(z.open('test_Batting_Card.csv'))
    bat['place'] = bat.groupby(['Match ID', 'innings', 'team']).cumcount() + 1
    place, stumped = bat.groupby('batsman').place.mean(), {}
    for l in bat[bat.wicketType == 'stumping'].fielders.dropna():
        for i in ast.literal_eval(l)[:1]:
            stumped[i] = stumped.get(i, 0) + 1
    with open(PEOPLE, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['id', 'born', 'bats', 'bowls', 'place', 'stumpings'])
        for i in sorted(place.index):
            q = info.loc[str(i)] if str(i) in info.index else {}
            text = lambda k: v if isinstance(v := q.get(k), str) else ''
            w.writerow([f'k:{i}', text('dob'), text('batting_style')[:1].upper(), text('bowling_style'), round(place[i], 2), stumped.get(str(i), 0)])


def group(cuts, x):
    return next(i for i, (a, b) in enumerate(cuts) if a <= x < b)


def pull(made, due, n, groups):
    """Ratios made / due, each pulled toward the usual ratio of its group. n: what the noise depends on (outs, wickets)."""
    out, usual = np.ones(len(made)), {}
    for g in np.unique(groups):
        i = (groups == g) & (due > 0)
        mean = made[i].sum() / due[i].sum()
        many = i & (n >= 25)
        x = np.log(np.maximum(made[many], .5) / due[many] / mean)
        real = max(np.average((x - np.average(x, weights=n[many])) ** 2, weights=n[many]) - 1.05 / np.average(n[many], weights=n[many]), .004) if many.sum() > 5 else .05
        k = 1.05 / real                                                  # dismissals the group's average counts for
        per = np.where(n > 0, due / np.maximum(n, 1e-9), due[i].sum() / max(n[i].sum(), 1))
        out[groups == g] = ((made + k * per * mean) / (due + k * per))[groups == g]
        usual[int(g)] = (round(float(mean), 3), round(float(k), 1))
    return out, usual


def fit(box, people, roles, leave=None):
    """leave: a match to leave out (for the check in timeless_check.py)."""
    P, B, C = len(box['players']), box['bat'], box['bowl']
    b, c = {k: i for i, k in enumerate(box['bat_cols'])}, {k: i for i, k in enumerate(box['bowl_cols'])}
    col = lambda rows, i, t=float: np.array([np.nan if r[i] is None else r[i] for r in rows], dtype=t)
    M, year = len(box['matches']), np.array([m[1] for m in box['matches']])
    bp, bm, bt, runs, outs, balls = (col(B, b[k], t) for k, t in (('p', int), ('m', int), ('t', int), ('runs', float), ('outs', float), ('balls', float)))
    cp, cm, ct, sent, conc, wkts = (col(C, c[k], t) for k, t in (('p', int), ('m', int), ('t', int), ('balls', float), ('conc', float), ('wkts', float)))
    first = np.array([m[2] for m in box['matches']])
    bs, cs = 2 * bm + (bt != first[bm]), 2 * cm + (ct != first[cm])                     # side: match and which of its two teams
    if leave is not None:
        keep = np.isin(bm, leave, invert=True), np.isin(cm, leave, invert=True)
        bp, bm, bs, runs, outs, balls = (x[keep[0]] for x in (bp, bm, bs, runs, outs, balls))
        cp, cm, cs, sent, conc, wkts = (x[keep[1]] for x in (cp, cm, cs, sent, conc, wkts))
    add = lambda i, w, n: np.bincount(i, w, n)
    tests = np.maximum(np.bincount(np.concatenate([bp, cp[~np.isin(cp * 10000 + cm, bp * 10000 + bm)]]), minlength=P), 1)
    place = np.array([float(people[i]['place']) if i in people else ROLES.get(roles.get(i), 7.0) for i in box['player_ids']])
    gb = np.array([group(PLACES, x) for x in place])
    gc = np.array([group(LOADS, min(x, 98)) for x in add(cp, np.nan_to_num(sent), P) / 6 / tests])
    known = ~np.isnan(balls) & (balls > 0)
    kruns, kballs = np.where(known, runs, 0), np.where(known, balls, 0)
    bat, rate, bowl, econ = (np.ones(P) for _ in range(4))                             # runs an out, runs a ball; runs a wicket, runs a ball
    other = lambda s: s ^ 1
    for _ in range(12):
        share = np.maximum(add(cs, sent, 2 * M), 1)
        attack, thrift = add(cs, sent * bowl[cp], 2 * M) / share, add(cs, sent * econ[cp], 2 * M) / share
        attack, thrift = np.where(attack > 0, attack, 1), np.where(thrift > 0, thrift, 1)
        o = np.maximum(add(bs, outs, 2 * M), 1e-9)
        order, pace = add(bs, outs * bat[bp], 2 * M) / o, add(bs, outs * rate[bp], 2 * M) / o
        order, pace = np.where(order > 0, order, 1), np.where(pace > 0, pace, 1)
        level = (add(bm, runs, M) + 8 * 30) / (add(bm, outs * bat[bp] * attack[other(bs)], M) + 8)
        speed = add(cm, conc, M) / np.maximum(add(cm, sent * econ[cp] * pace[other(cs)], M), 1)
        due = outs * level[bm] * attack[other(bs)]
        bat, ub = pull(add(bp, runs, P), add(bp, due, P), add(bp, outs, P), gb)
        rate, ur = pull(add(bp, kruns, P), add(bp, kballs * speed[bm] * thrift[other(bs)], P), add(bp, kruns, P) / 12, gb)
        due = wkts * level[cm] * order[other(cs)]
        exp_wkts = conc / (level[cm] * order[other(cs)])                               # wickets those runs should have bought
        inv, uc = pull(add(cp, wkts, P), add(cp, exp_wkts, P), add(cp, exp_wkts, P), gc)
        bowl = 1 / inv
        econ, ue = pull(add(cp, conc, P), add(cp, sent * speed[cm] * pace[other(cs)], P), add(cp, conc, P) / 12, gc)
        for f, i, w, m in ((bat, bp, outs, bm), (rate, bp, outs, bm), (bowl, cp, sent, cm), (econ, cp, sent, cm)):    # each time's average man is 1
            years = np.arange(year.min(), year.max() + 1)
            at = year[m] - years[0]
            top, low = np.bincount(at, w * np.log(f[i]), len(years)), np.bincount(at, w, len(years))
            wide = np.array([[abs(x - y) <= 5 for y in years] for x in years], float)
            mean = (wide @ top) / np.maximum(wide @ low, 1)
            f /= np.exp(np.bincount(i, w * mean[at], P) / np.maximum(np.bincount(i, w, P), 1e-9))
    return dict(bat=bat, rate=rate, bowl=bowl, econ=econ, place=place, tests=tests, usual=dict(bat=ub, rate=ur, bowl=uc, econ=ue),
                overs=add(cp, np.nan_to_num(sent), P) / 6 / tests)


def read():
    box = json.loads((ROOT / 'data' / 'tests' / 'hist_tests_box.json').read_text(encoding='utf-8'))
    people = {r['id']: r for r in csv.DictReader(PEOPLE.open(encoding='utf-8'))}
    ridge = json.loads((ROOT / 'data' / 'tests' / 'tests_ridge.json').read_text(encoding='utf-8'))
    return box, people, ridge


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--people', type=Path)
    ap.add_argument('--tables', type=Path)
    a = ap.parse_args()
    if a.people:
        freeze_people(a.people)
