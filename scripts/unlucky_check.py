"""The second program for The Unluckiest Cricketers. It shares nothing with unlucky.py but Match Winners' tables, and stops if any figure on the page differs.

    python scripts/heavy.py --need 1 scripts/unlucky_check.py

Plain loops in place of tables; results and elevens read straight from .refresh/wins; career totals from Match Winners' published years; the line from the normal equations; the
ranges from the spread of one match, not by dealing matches again; chance's share summed exactly, not simulated; champions followed match by match.
"""
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import packed  # noqa: E402
import wins  # noqa: E402

SCRATCH, NEED = ROOT / '.refresh' / 'wins', {'TEST': 40, 'ODI': 80, 'T20I': 40}
FINALS = {      # the day each title was won, and by whom; and how long the tournament had been going
    'ODI': [('1975-06-21', 14, 'West Indies'), ('1979-06-23', 14, 'West Indies'), ('1983-06-25', 16, 'India'), ('1987-11-08', 31, 'Australia'), ('1992-03-25', 32, 'Pakistan'), ('1996-03-17', 32, 'Sri Lanka'),
            ('1999-06-20', 37, 'Australia'), ('2003-03-23', 42, 'Australia'), ('2007-04-28', 46, 'Australia'), ('2011-04-02', 42, 'India'), ('2015-03-29', 43, 'Australia'), ('2019-07-14', 45, 'England'), ('2023-11-19', 45, 'Australia')],
    'T20I': [('2007-09-24', 13, 'India'), ('2009-06-21', 16, 'Pakistan'), ('2010-05-16', 16, 'England'), ('2012-10-07', 19, 'West Indies'), ('2014-04-06', 21, 'Sri Lanka'), ('2016-04-03', 26, 'West Indies'),
             ('2021-11-14', 28, 'Australia'), ('2022-11-13', 28, 'England'), ('2024-06-29', 28, 'India'), ('2026-03-08', 29, 'India')],
    'TEST': [('2021-06-23', 5, 'New Zealand'), ('2023-06-11', 4, 'Australia'), ('2025-06-14', 3, 'South Africa')]}
wrong = []


def same(what, a, b, by=0):
    if (abs(a - b) > by) if by else a != b:
        wrong.append(f'{what}: page {a}, here {b}')


def main():
    P, M = (json.loads((ROOT / 'data/unlucky' / f'{k}.json').read_text(encoding='utf-8')) for k in ('page', 'men'))
    link = {}
    for k in ('ODI', 'TEST'):
        link.update(json.loads((SCRATCH / f'link_{k}.json').read_text(encoding='utf-8')))
    men, teams = {p: (n, v) for p, n, v in M['men']}, M['teams']
    W, Y = (packed.load(ROOT / f'data/wins/{k}.json')['players'] for k in ('players', 'years'))
    published = {p[0]: {f: sum(y[4] + y[5] for y in rows) for f, rows in years.items()} for p, years in zip(W, Y)}
    counts = {p[0]: {f: [v[0], v[3], v[4]] for f, v in p[3].items()} for p in W}
    played, total, cups, looked = defaultdict(list), Counter(), defaultdict(set), 0
    ago = lambda d, n: str((pd.Timestamp(d) - pd.Timedelta(days=n)).date())
    for file, f in (('TEST', 'TEST'), ('ODI', 'ODI'), ('T20', 'T20I')):
        F, need = P['formats'][f], NEED[f]
        m = pd.read_parquet(SCRATCH / f'{file}_match.parquet')
        m = m[(m.comp == f) & m.res.notna()]
        match = {r.mk: r for r in m.itertuples()}
        same(f'{f} matches', F['matches'], len(match))
        same(f'{f} last', F['last'], max(m.date))
        T = wins.Table(file)
        x = wins.per_match(T, wins.value(T))
        mks = T.m.mk.to_numpy()
        log = defaultdict(list)
        for i, side, pid, w, keeper in zip(x.m, x.side, x.pid, x.wins, x.keeper):
            r = match.get(mks[i])
            if r is None:
                continue
            who = link.get(pid, pid)
            end = r.res if side == 0 else 1 - r.res
            log[who].append((r.date, end, w, r.t1 if side else r.t0, r.mk, r.t0 if side else r.t1, bool(keeper), pid))
            total[who] += w
        for who, l in log.items():
            for d, *_, in l:
                for end, long, _ in FINALS[f]:
                    if f != 'TEST' and ago(end, long) <= d <= end:
                        cups[who].add(end)
            played[who] += [(f, a[0], a[3], a[1]) for a in l]
        # careers
        c = {}
        for who, l in log.items():
            if len(l) < 20:
                continue
            n, won, drew, gave = len(l), sum(a[1] == 1 for a in l), sum(a[1] == .5 for a in l), sum(a[2] for a in l)
            c[who] = (n, won, drew, gave)
            v = men[who][1][f]
            same(f'{f} {men[who][0]} counts', v[:3], [n, won, drew])
            same(f'{f} {men[who][0]} gave', v[3], gave, .0011)
            same(f'{f} {men[who][0]} years', v[6:8], [int(min(l)[0][:4]), int(max(l)[0][:4])])
            if counts.get(who, {}).get(f) == [n, won, drew]:
                same(f'{f} {men[who][0]} on Match Winners', v[3], published[who][f], .05)
                looked += 1
            looked += 3
        same(f'{f} men listed', sum(f in v for _, v in men.values()), len(c))
        big = {p: v for p, v in c.items() if v[0] >= need}
        same(f'{f} men', F['men'], len(big))
        worth = {p: v[3] / v[0] for p, v in big.items()}
        share = {p: (v[1] + v[2] / 2) / v[0] for p, v in big.items()}
        N = sum(v[0] for v in big.values())
        mw, ms = (sum(big[p][0] * q[p] for p in big) / N for q in (worth, share))
        b = sum(big[p][0] * (worth[p] - mw) * (share[p] - ms) for p in big) / sum(big[p][0] * (worth[p] - mw) ** 2 for p in big)
        a = ms - b * mw
        same(f'{f} line', F['a'], a, 2e-5)
        same(f'{f} slope', F['b'], b, 2e-5)
        same(f'{f} dots', sorted(map(tuple, F['dots'])), sorted((round(1000 * worth[p]), round(1000 * share[p])) for p in big))
        edge = {}
        for p in c:
            left = [q[1] - a - b * q[2] for q in log[p]]
            mean = sum(left) / len(left)
            half = 1.645 * math.sqrt(sum((q - mean) ** 2 for q in left)) / len(left)
            edge[p] = (100 * (mean - half), 100 * (mean + half))
            for k in (0, 1):
                same(f'{f} {men[p][0]} range', men[p][1][f][4 + k], edge[p][k], 3 if p in big else 6)
        order = sorted(big, key=worth.get)
        for p in big:
            v = men[p][1][f]
            same(f'{f} {men[p][0]} of 100', v[9], int(100 * sum(worth[q] < worth[p] for q in big) / len(big) + 1e-9))
            same(f'{f} {men[p][0]} keeper', v[10], int(2 * sum(q[6] for q in log[p]) >= len(log[p])))
        cut = lambda q: (lambda i: worth[order[int(i)]] + (i % 1) * (worth[order[min(int(i) + 1, len(order) - 1)]] - worth[order[int(i)]]))(q * (len(order) - 1))
        for key, group, sign in (('unlucky', [p for p in big if worth[p] >= cut(.75) - 1e-12], -1), ('lucky', [p for p in big if worth[p] <= cut(.25) + 1e-12], 1)):
            near = lambda p: -edge[p][1] if sign < 0 else edge[p][0]
            got = F[key]
            if key == 'unlucky':
                same(f'{f} quarter', F['quarter'], len(group))
            for p in got:
                if p not in group:
                    wrong.append(f'{f} {key}: {men[p][0]} is not in the quarter')
            shown = [men[p][1][f][5] if sign < 0 else -men[p][1][f][4] for p in got]
            same(f'{f} {key} order', shown, sorted(shown))
            last = min([near(p) for p in got] or [0]) if len(got) == 10 else .5
            for p in group:
                if p not in got and near(p) > last + 2:
                    wrong.append(f'{f} {key}: {men[p][0]} is missing')
            for t, (n, mean, most) in zip((.10, .15), F['chance'][key]):
                gap = {p: sign * (share[p] - a - b * worth[p]) for p in group}
                same(f'{f} {key} {t}', n, sum(g >= t for g in gap.values()))
                odds = []
                for p in group:
                    n_, _, d_, _ = big[p]
                    play, u = n_ - d_, a + b * worth[p]
                    q = min(max((u * n_ - d_ / 2) / play, .001), .999)
                    odds.append(sum(math.exp(math.lgamma(play + 1) - math.lgamma(k + 1) - math.lgamma(play - k + 1) + k * math.log(q) + (play - k) * math.log(1 - q))
                                    for k in range(play + 1) if sign * ((k + d_ / 2) / n_ - u) >= t - 1e-9))
                same(f'{f} {key} {t} by chance', mean, sum(odds), .1)
                pile = [1.]
                for q in odds:
                    pile = [(pile[k] if k < len(pile) else 0) * (1 - q) + (pile[k - 1] * q if k else 0) for k in range(len(pile) + 1)]
                up, k = pile[0], 0
                while up < .95:
                    k += 1
                    up += pile[k]
                same(f'{f} {key} {t} at most', most, k, 1)
        same(f'{f} weak', F['weak'], sorted((p for p in big if share[p] < .4), key=lambda p: -big[p][3])[:10])
        # the best in defeat, with the figures straight from the scorecard tables
        bat, bowl = (pd.read_parquet(SCRATCH / f'{file}_{k}.parquet') for k in ('bat', 'bowl'))
        lost = sorted(((q[2], who, q) for who, l in log.items() for q in l if q[1] == 0), key=lambda q: (-q[0], q[1]))[:10]
        for (w, who, q), got in zip(lost, F['defeat']):
            i, o = bat[(bat.mk == q[4]) & (bat.pid == q[7])], bowl[(bowl.mk == q[4]) & (bowl.pid == q[7])]
            here = [who, men[who][0] if who in men else got[1], teams.index(q[3]), teams.index(q[5]), q[0], round(100 * w), int(i.runs.sum()) if len(i) else None, *((int(o.wkts.sum()), int(o.conc.sum())) if len(o) else (None, None))]
            same(f'{f} in defeat', got, here)
    # never a champion
    champ = set()
    for who, l in played.items():
        for f, d, side, _ in l:
            held = None
            for end, long, w in FINALS[f]:
                if ago(end, long) <= d <= end and side == w:
                    champ.add(who)
                if end < d:
                    held = w
            if held == side:
                champ.add(who)
    best = sorted((p for p in cups if p not in champ), key=lambda p: -total[p])[:15]
    same('never a champion', [q[0] for q in P['never']], best)
    for q in P['never']:
        l = played[q[0]]
        same(f'{q[1]} never', q[3:9], [round(total[q[0]], 3), len(l), sum(e[3] == 1 for e in l), len(cups[q[0]]), int(min(e[1] for e in l)[:4]), int(max(e[1] for e in l)[:4])])
    same('cups', P['cups'], max(e[0] for f in ('ODI', 'T20I') for e in FINALS[f]))
    for p, (n, v) in P['people'].items():
        same(n, [n, v], [men[p][0], {f: men[p][1][f] for f in men[p][1]}])
    print(looked, 'career figures and every list worked out again;', len(wrong), 'differ')
    for w in wrong[:25]:
        print('  ', w)
    return bool(wrong)


if __name__ == '__main__':
    sys.exit(main())
