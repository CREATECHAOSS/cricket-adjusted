"""The second program for At Your Age. It shares no code with your_age.py: it counts every man again from the tables, then plays made-up readers through the page's own sums
(your_age_try.js) and answers each question itself. Stops if anything differs.

    python scripts/heavy.py --need 1 scripts/your_age_check.py
"""
from collections import defaultdict
import csv
from datetime import date, timedelta
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / '.refresh' / 'wins'
AGES = [(3, 0), (14, 0), (14, 227), (16, 205), (19, 11), (23, 109), (26, 364), (31, 200), (35, 0), (38, 77), (42, 5), (46, 82), (49, 119), (52, 156), (52, 157), (70, 0), (99, 300)]
wrong = []


def same(what, a, b):
    if a != b:
        wrong.append(f'{what}: page {str(a)[:150]}, here {str(b)[:150]}')


def years(born, then):
    """Years and days, by walking birthdays."""
    y, at = 0, born
    while True:
        try:
            nxt = born.replace(year=born.year + y + 1)
        except ValueError:
            nxt = date(born.year + y + 1, 3, 1)
        if nxt > then:
            return y, (then - at).days
        y, at = y + 1, nxt


def main():
    P, L = (json.loads((ROOT / 'data/your-age' / f'{k}.json').read_text(encoding='utf-8')) for k in ('men', 'greats'))
    tie = {}
    for k in ('ODI', 'TEST'):
        tie.update(json.loads((SCRATCH / f'link_{k}.json').read_text(encoding='utf-8')))
    born = {}
    with zipfile.ZipFile(ROOT / 'data/baselines/selectors_people.zip') as z:
        for r in csv.DictReader(io.StringIO(z.read('players.csv').decode('utf-8'))):
            if re.fullmatch(r'\d{4}-\d\d-\d\d', r['dob']):
                born[f"k:{r['player_id']}"] = date.fromisoformat(r['dob'])
    for r in csv.DictReader(io.StringIO((ROOT / 'data/scout/ages.csv').read_text(encoding='utf-8'))):
        born.setdefault(tie.get(r['pid'], r['pid']), date.fromisoformat(r['born']))
    old = pd.read_csv(ROOT / 'data/baselines/test_people.csv')
    for p, b in zip(old.id, old.born):                                                      # the other copy of the archive has the same dates
        if isinstance(b, str):
            same(f'{p} born', str(born[p]), b)
    men, bats, bowls, sides, undated = defaultdict(dict), defaultdict(list), defaultdict(list), defaultdict(lambda: defaultdict(int)), {}
    last = ''
    for f, (file, comp) in enumerate((('TEST', 'TEST'), ('ODI', 'ODI'), ('T20', 'T20I'))):
        M = {r.mk: r for r in pd.read_parquet(SCRATCH / f'{file}_match.parquet').itertuples() if r.comp == comp}
        last = max([last] + [r.date for r in M.values()])
        for r in pd.read_parquet(SCRATCH / f'{file}_xi.parquet').itertuples():
            if r.mk in M:
                w, g = tie.get(r.pid, r.pid), M[r.mk]
                if w not in born:
                    undated[w] = min(undated.get(w, '9'), g.date)
                    continue
                if r.mk not in men[w]:
                    sides[w][g.t1 if r.side else g.t0] += 1
                men[w][r.mk] = [(date.fromisoformat(g.date) - born[w]).days, 0, 0, f]
        for t, to in (('bat', bats), ('bowl', bowls)):
            for r in pd.read_parquet(SCRATCH / f'{file}_{t}.parquet').itertuples():
                w = tie.get(r.pid, r.pid)
                if r.mk in M and w in men:
                    g, foe = men[w][r.mk], M[r.mk].t0 if r.side else M[r.mk].t1
                    if t == 'bat':
                        g[1] += int(r.runs)
                        to[w].append((int(r.runs), g[0], int(r.outs == 0), f, foe, r.mk))
                    else:
                        g[2] += int(r.wkts)
                        to[w].append((int(r.wkts), int(r.conc), g[0], f, foe, r.mk))
    N, T = P['names'], P['teams']
    same('through', P['through'], last)
    same('left out', P['left'], [len(undated), sum(d >= '2020' for d in undated.values())])
    same('men', len(N), len(men))
    here = {}
    for w, m in men.items():
        a = [v[0] for v in m.values()]
        here[w] = (born[w], min(a), max(a), len(a))
    day0 = date(1820, 1, 1)
    page = sorted((day0 + timedelta(days=b), f, l, n) for b, f, l, n in zip(P['born'], P['first'], P['last'], P['n']))
    same('every man', page, sorted(here.values()))
    find = defaultdict(list)
    for w, v in here.items():
        find[v].append(w)
    who = []
    for i in range(len(N)):
        c = find[day0 + timedelta(days=P['born'][i]), P['first'][i], P['last'][i], P['n'][i]]
        who.append(c[0] if len(c) == 1 else None)                                          # two men can't be told apart by these alone: not looked up below
    for i, w in enumerate(who):
        if w and sides[w][T[P['team'][i]]] != max(sides[w].values()):
            wrong.append(f'{N[i]}: not mostly {T[P["team"][i]]}')
    same('Afghanistan’s men', P['thin'], [i for i in range(len(N)) if T[P['team'][i]] == 'Afghanistan'])
    same('and never said to have finished', set(P['thin']) - set(P['quiet']), set())
    same('things', len(P['things']), len(('Test', 'hundred', 'double', 'five', 'ten', 'ODI hundred', 'ODI five')))
    # career bests
    B = sorted((max(r[0] for r in v), here[w][:2]) for w, v in bats.items() if max(r[0] for r in v) >= 50)
    same('best scores', sorted((r[2], (day0 + timedelta(days=P['born'][r[0]]), P['first'][r[0]])) for r in P['bat']), B)
    for r in P['bat']:
        w = who[r[0]]
        if w:
            top = max(q[0] for q in bats[w])
            first = min(q[1] for q in bats[w] if q[0] == top)
            same(f'{N[r[0]]} best score', [r[1], True], [first, (top, first, r[3], r[4], T[r[5]]) in {q[:5] for q in bats[w]}])
    W = 0
    for w, v in bowls.items():
        W += max(q[0] for q in v) >= 4
    same('best figures', len(P['bowl']), W)
    for r in P['bowl']:
        w = who[r[0]]
        if w:
            top = min(bowls[w], key=lambda q: (-q[0], q[1], q[2]))
            same(f'{N[r[0]]} best figures', [r[2], r[3], r[1]], list(top[:3]))
    # great things
    ten = defaultdict(int)
    for w, v in bowls.items():
        for q in v:
            if q[3] == 0:
                ten[w, q[5], q[2]] += q[0]
    ages = [[v[0] for m in men.values() for v in m.values() if v[3] == 0], *[[q[1] for v in bats.values() for q in v if q[3] == 0 and q[0] >= k] for k in (100, 200)],
            [q[2] for v in bowls.values() for q in v if q[3] == 0 and q[0] >= 5], [k[2] for k, n in ten.items() if n >= 10], [q[1] for v in bats.values() for q in v if q[3] == 1 and q[0] >= 100],
            [q[2] for v in bowls.values() for q in v if q[3] == 1 and q[0] >= 5]]
    for (what, a, z, steps), mine in zip(P['things'], ages):
        same(what, [a[1], z[1]], [min(mine), max(mine)])
        if steps:
            run, t = [], 0
            for s in steps:
                t += s
                run.append(t)
            same(f'{what}, every age', run, sorted(mine))
    # the greatest days, against the scorecards
    for i, age, f, foe, runs, wkts, conc, _ in P['day']:
        if who[i]:
            r = sum(q[0] for q in bats[who[i]] if q[1] == age and q[3] == f), sum(q[0] for q in bowls[who[i]] if q[2] == age and q[3] == f), sum(q[1] for q in bowls[who[i]] if q[2] == age and q[3] == f)
            same(f'{N[i]} greatest day', (runs or 0, wkts or 0, conc or 0), r)
    # readers
    now = date(2026, 12, 29)
    ask = []
    for y, d in AGES:
        b = date(now.year - y, now.month, now.day) - timedelta(days=d)
        ask.append(str(b))
    ask += ['2012-02-29', '1990-09-03']
    r = subprocess.run(['node', str(ROOT / 'scripts/your_age_try.js'), str(now), *ask], capture_output=True, text=True, encoding='utf-8')
    if r.returncode:
        print(r.stderr[-900:])
        return True
    end, H = date.fromisoformat(last), list(here.values())
    for b, a in zip(ask, json.loads(r.stdout)):
        dob = date.fromisoformat(b)
        age = (now - dob).days
        same(f'{b} age', a['parts'], list(years(dob, now)))
        gone = lambda v: v[2] < age and (end - (v[0] + timedelta(days=v[2]))).days > 1095
        before = [v for v in H if v[1] > age]
        rest = [v for v in H if v[1] <= age]
        done = [v for v in rest if gone(v)]
        young = [v for v in rest if not gone(v) and v[0] + timedelta(days=age) > end]
        same(f'{b} groups', a['groups'], [len(before), len(rest) - len(done) - len(young), len(done), len(young)])
        same(f'{b} lifetime', a['since'], sum(v[0] + timedelta(days=v[1]) >= dob for v in H))
        same(f'{b} twins', a['twins'], [x for x in sorted(abs((v[0] - dob).days) for v in H)[:3] if x <= 31])
        same(f'{b} older', a['older'], [sum(x > age for x in mine) for mine in ages[1:]])
        off = sorted([abs(r[1] - age) for r in P['bat']] + [abs(r[1] - age) for r in P['bowl']])
        k = sum(x <= 3 for x in off)
        same(f'{b} week', a['week'], [k > 0, k, min(k, 6) if k else 3, off[0] if k else off[:3]][:3] + ([] if k else [off[:3]]))
        same(f'{b} nearest day', a['nearest'], sorted(abs(r[1] - age) for r in P['day'])[:3])
        same(f'{b} soon', a['soon'], sorted((v[3] for v in H if age < v[1] <= age + 365), reverse=True)[:4])
        for (i, s), words in zip(L, a['greats']):
            w = who[i]
            if w is None:
                wrong.append(f'{N[i]} can’t be found in the tables')
                continue
            m = [v for v in men[w].values() if v[0] < age]
            v = here[w]
            if v[1] > age:
                y, d = years(v[0], v[0] + timedelta(days=v[1]))
                ok = words.startswith('hadn’t started') and f'{y} year' in words and (f'{d} day' in words or not d)
            elif v[1] == age:
                ok = 'that very day' in words
            elif not gone(v) and v[0] + timedelta(days=age) > end:
                ok = words == 'isn’t your age yet'
            else:
                want = [x for x in (len(m), sum(q[1] for q in m), sum(q[2] for q in m)) if x]
                ok = [int(x.replace(',', '')) for x in re.findall(r'\d[\d,]*(?= )', words)] == want and words.startswith('had finished' if gone(v) else 'had played')
            if not ok:
                wrong.append(f'{b} {N[i]}: {words}')
        got = [int(x.replace(',', '')) for x in re.findall(r'\d[\d,]*', a['lead'])]
        if len(before) not in (0, len(H)):
            same(f'{b} lead', got, [len(H), len(before)] + ([len(done)] if done else []))
        if re.search(r'\d{3}|birth|\d+ (year|day)', a['share']):
            wrong.append(f'{b}: the text to share says too much: {a["share"]}')
    print(len(men), 'men counted again and', len(ask), 'made-up readers tried;', len(wrong), 'differ')
    for x in wrong[:20]:
        print('  ', x)
    return bool(wrong)


if __name__ == '__main__':
    sys.exit(main())
