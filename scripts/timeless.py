"""Players and elevens for The Timeless Test (timeless/): every man who has played a Test since 1877, against his own time.

    python scripts/timeless.py                            # after hist_tests.py; refresh_all.py runs it too
    python scripts/timeless.py --people raw               # once: data/baselines/test_{people,idle}.csv, from the Kaggle scorecards
    python scripts/timeless.py --tables all.json          # once: data/timeless/tables.json, from fiveday_profiles.py --out all.json

Reads data/tests/hist_tests_box.json (runs, outs, balls and wickets of every player in every Test). In each Test

    a batter's runs       = his outs x the match's runs a wicket x his batting x the other side's bowling
    a bowler's runs given = his wickets x the match's runs a wicket x his bowling x the other side's batting

and the same for runs a ball and balls a wicket. The factors are fitted in turns until they settle. Each player's is pulled toward
the usual one for his place in the order (batters) or for how much he bowled (bowlers), by as much as that group really varies.
Then every year is centred: the typical batter (tail-enders included) and the typical bowler of each time are 1. So a rating says how far a man stood above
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
IDLE = ROOT / 'data' / 'baselines' / 'test_idle.csv'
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
    balls = pd.read_csv(z.open('test_Bowling_Card.csv'))
    balls['first'] = balls.groupby(['Match ID', 'innings', 'team']).cumcount() < 2      # cards list bowlers in the order they came on
    opens = balls.groupby('bowler id')['first'].mean()
    for l in bat[bat.wicketType == 'stumping'].fielders.dropna():
        for i in ast.literal_eval(l)[:1]:
            stumped[i] = stumped.get(i, 0) + 1
    match = pd.read_csv(z.open('test_Matches_Data.csv'), low_memory=False).set_index('Match ID')['TEST Match No']
    used = set(zip(bat[bat.wicketType != 'DNB']['Match ID'], bat[bat.wicketType != 'DNB'].batsman)) | set(zip(balls['Match ID'], balls['bowler id']))
    idle = sorted({(int(match[m]), t, f'k:{p}') for m, t, p in zip(bat['Match ID'], bat.team, bat.batsman) if (m, p) not in used})
    with open(IDLE, 'w', encoding='utf-8', newline='') as f:              # in the eleven, but neither batted nor bowled
        csv.writer(f, lineterminator='\n').writerows([('test', 'team', 'id'), *idle])
    with open(PEOPLE, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['id', 'born', 'bats', 'bowls', 'place', 'opens', 'stumpings'])
        for i in sorted(place.index):
            q = info.loc[str(i)] if str(i) in info.index else {}
            text = lambda k: v if isinstance(v := q.get(k), str) else ''
            w.writerow([f'k:{i}', text('dob'), text('batting_style')[:1].upper(), text('bowling_style'), round(place[i], 2), round(opens[i], 2) if i in opens.index else '', stumped.get(str(i), 0)])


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
    team, turns = add(cs, np.nan_to_num(sent), 2 * M), {*zip(bp.tolist(), bs.tolist()), *zip(cp.tolist(), cs.tolist())}
    whole = np.zeros(P)                                                                # balls his side bowled in the Tests he played
    for p, s in turns:
        whole[p] += team[s]
    share = add(cp, np.nan_to_num(sent), P) / np.maximum(whole, 1)
    return dict(bat=bat, rate=rate, bowl=bowl, econ=econ, place=place, tests=tests, share=share, usual=dict(bat=ub, rate=ur, bowl=uc, econ=ue),
                overs=add(cp, np.nan_to_num(sent), P) / 6 / tests, level=level, attack=attack, order=order)


def read():
    box = json.loads((ROOT / 'data' / 'tests' / 'hist_tests_box.json').read_text(encoding='utf-8'))
    people = {r['id']: r for r in csv.DictReader(PEOPLE.read_text(encoding='utf-8').splitlines())}
    ridge = json.loads((ROOT / 'data' / 'tests' / 'tests_ridge.json').read_text(encoding='utf-8'))
    return box, people, ridge


def elevens(box, people):
    """Per match, its two sides as lists of player numbers in batting order; None where the scorecards don't give eleven."""
    where, team = {p: i for i, p in enumerate(box['player_ids'])}, {t: i for i, t in enumerate(box['teams'])}
    xi = [(set(), set()) for _ in box['matches']]
    for r in box['bat'] + box['bowl']:
        xi[r[1]][r[2] != box['matches'][r[1]][2]].add(r[0])
    number = {(m[7], m[9]): i for i, m in enumerate(box['matches'])}
    for r in csv.DictReader(IDLE.read_text(encoding='utf-8').splitlines()):
        m = number.get((int(r['test']), 'K'))
        if m is not None and r['id'] in where and team.get(r['team']) in box['matches'][m][2:4]:
            xi[m][team[r['team']] != box['matches'][m][2]].add(where[r['id']])
    return [[sorted(s, key=lambda p: (float(people[box['player_ids'][p]]['place']) if box['player_ids'][p] in people else 7, p)) if len(s) == 11 else None for s in m] for m in xi]


def player_rows(box, people, ridge, f, xis):
    """name, sides, first and last year, Tests, then what the game needs: see COLS."""
    styles = {r['id']: r for r in ridge['rows']}
    listed = {}
    for r in csv.DictReader((ROOT / 'data' / 'bowler_styles.csv').read_text(encoding='utf-8').splitlines()):
        listed[r['cricsheet_id']] = r
    first, last, sides = {}, {}, {}
    for r in box['bat'] + box['bowl']:
        y = box['matches'][r[1]][1]
        first[r[0]], last[r[0]] = min(first.get(r[0], 9999), y), max(last.get(r[0], 0), y)
        sides.setdefault(r[0], {}).setdefault(r[2], set()).add(r[1])
    for m, sheets in enumerate(xis):                                                  # and the Tests where he neither batted nor bowled
        for t, xi in zip(box['matches'][m][2:4], sheets):
            for p in xi or []:
                sides.setdefault(p, {}).setdefault(t, set()).add(m)
    rows, r3 = [], lambda x: round(float(x), 3)
    for i, (name, pid) in enumerate(zip(box['players'], box['player_ids'])):
        q, new = people.get(pid, {}), styles.get(pid[2:], {})
        kind = q.get('bowls') or {'Spin': 'spin', 'Pace': 'pace'}.get(new.get('bowl_style'), '')
        spin = int(bool(SPIN.search(kind)) or kind == 'spin' or listed.get(pid[2:], {}).get('style') == 'Spin')
        opens = float(q['opens']) if q.get('opens') else 0. if spin else .5
        rows.append([name, sorted(sides.get(i, {}), key=lambda t: -len(sides[i][t])), first.get(i), last.get(i), sum(len(x) for x in sides.get(i, {}).values()), r3(f['bat'][i]), r3(f['rate'][i]), r3(f['bowl'][i]), r3(f['econ'][i]),
                     round(float(f['share'][i]), 3), round(float(f['place'][i]), 1), spin, round(opens, 2), int(q.get('stumpings') or 0), int(q.get('bats') == 'L'), pid])
    return rows


COLS = ['name', 'teams', 'first', 'last', 'tests', 'bat', 'rate', 'bowl', 'econ', 'share', 'place', 'spin', 'opens', 'stumped', 'left', 'pid']


def roles_of(box, ridge):
    return {'c:' + r['id']: r['bat_role'] for r in ridge['rows'] if r.get('bat_role')}


def build():
    box, people, ridge = read()
    f = fit(box, people, roles_of(box, ridge))
    runs, outs = {}, {}
    for r in box['bat']:
        y = box['matches'][r[1]][1]
        runs[y], outs[y] = runs.get(y, 0) + r[5], outs.get(y, 0) + r[7]
    level = lambda a, b: round(sum(runs.get(y, 0) for y in range(a, b)) / max(sum(outs.get(y, 0) for y in range(a, b)), 1), 2)
    decades = [[d, level(d, d + 10)] for d in range(1870, max(runs) + 1, 10) if any(y in runs for y in range(d, d + 10))]
    xis = elevens(box, people)
    games = [[m[0], m[2], m[3], m[4], m[8], *x] for m, x in zip(box['matches'], xis) if any(x)]
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dict(meta=dict(script='scripts/timeless.py', through=max(g[0] for g in games), players=len(box['players'])), teams=box['teams'], cols=COLS,
                           players=player_rows(box, people, ridge, f, xis), decades=decades, games=games), ensure_ascii=False, separators=(',', ':'))
    (OUT / 'players.json').write_text(text, encoding='utf-8', newline='\n')
    print(f'players.json: {len(box["players"])} players, {sum(x is not None for g in games for x in g[5:])} elevens, {len(text) // 1024} KB; runs a wicket by decade {decades}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--people', type=Path)
    ap.add_argument('--tables', type=Path)
    a = ap.parse_args()
    if a.people:
        freeze_people(a.people)
    elif a.tables:
        d = json.loads(a.tables.read_text())
        OUT.mkdir(parents=True, exist_ok=True)
        d['tables']['env'] = d['grounds'][0]['env']                      # an ordinary ground today
        (OUT / 'tables.json').write_text(json.dumps(dict(meta=dict(script='scripts/fiveday_profiles.py', matches=d['meta']['matches'], last=d['meta']['last']), **d['tables']), separators=(',', ':')), encoding='utf-8', newline='\n')
    else:
        build()
