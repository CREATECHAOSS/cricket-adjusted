"""The second program for Within Reach. Shares no code with reach.py and starts from other tables: runs, hundreds and wickets from Ask Cricket's, missing matches from The Belt's list.

    python scripts/heavy.py --need 1.5 scripts/reach_check.py [file]       # stops with 1 if anything differs

It makes its own page from nothing and lays the two side by side, row by row. Elevens and catches have one source, so both programs read it, each in its own way; known career totals are in test_reach.py.
"""
import datetime
import json
import math
from pathlib import Path
import sys
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import belt  # noqa: E402
import race  # noqa: E402
from ask_data import joined  # noqa: E402
from cricsheet_io import FULL_MEMBERS  # noqa: E402
from every_ball import root  # noqa: E402
from put_right import put_right  # noqa: E402
from who_is_who import right_ids  # noqa: E402

load = lambda p: json.loads((ROOT / p).read_text(encoding='utf-8'))
ZIP = dict(TEST='tests_json.zip', ODI='odis_json.zip', T20I='t20s_json.zip')
STEP = dict(runs=1000, hundreds=5, wickets=50, catches=50, matches=50)
back = lambda day, n: str(datetime.date.fromisoformat(day) - datetime.timedelta(n))


def months(day, n):
    return str((pd.Timestamp(day) - pd.DateOffset(months=n)).date().replace(day=min(int(day[-2:]), 28)))


def played(fmt, tie):
    """A row a man a match: day, side, catches. And the matches kept without fielders."""
    rows, last, bare = [], '', []
    if fmt != 'T20I':
        f = pd.read_csv(ROOT / 'data/baselines/wins_field.zip')
        f = f[f.fmt == fmt[0].lower()]
        with zipfile.ZipFile(ROOT / f'data/baselines/kaggle_{fmt.lower()}s.zip') as z:
            m = pd.read_csv(z.open(f'{fmt.lower()}_Matches_Data.csv'), low_memory=False).set_index('Match ID')
        day = m['Match Start Date' if fmt == 'TEST' else 'Match Date']
        side = np.where(f.side == 1, f.match.map(m['Team1 Name']), f.match.map(m['Team2 Name']))
        rows = [pd.DataFrame(dict(who='k:' + f.player.astype(str), day=f.match.map(day), side=side, catches=f.ct.fillna(0).astype(int)))]
        last = day.max()
    more, had = [], set()
    for path in (root() / ZIP[fmt], ROOT / 'data/baselines/supplemental' / ZIP[fmt]):
        if not path.exists():
            continue
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if not name.endswith('.json'):
                    continue
                d = right_ids(put_right(name, json.loads(z.read(name))))
                i = d['info']
                k = (i['dates'][0], frozenset(i['teams']))
                if i.get('gender') != 'male':
                    continue
                if 'supplemental' in str(path):
                    if any((back(k[0], j), k[1]) in had for j in (-1, 0, 1)):
                        continue
                    if k[0] > last:
                        bare.append(k)
                had.add(k)
                if k[0] <= last:
                    continue
                took = [w['fielders'][0] if w['kind'] == 'caught' and w.get('fielders') else dict(name=b['bowler']) if w['kind'] == 'caught and bowled' else {}
                        for n in d['innings'] if not n.get('super_over') for o in n['overs'] for b in o['deliveries'] for w in b.get('wickets', [])]
                took = pd.Series([w['name'] for w in took if 'name' in w and not w.get('substitute')], dtype=object).value_counts()
                reg = i['registry']['people']
                more += [(tie.get(reg.get(p, p), 'c:' + reg.get(p, p)), k[0], t, int(took.get(p, 0))) for t, x in i['players'].items() for p in x]
    return pd.concat([*rows, pd.DataFrame(more, columns=['who', 'day', 'side', 'catches'])], ignore_index=True), bare


def did(fmt, ids):
    """Runs, hundreds and wickets, a row a man a day, from Ask Cricket's tables."""
    race.SHORT = 'nobody'
    days, bat, bowl = race.innings(fmt)
    iso = lambda n: str(datetime.date.fromordinal(n + race.ZERO))
    b = pd.DataFrame([(ids[m], iso(days[g]), x, int(x >= 100)) for g, m, x in bat], columns=['who', 'day', 'runs', 'hundreds']).groupby(['who', 'day']).sum()
    w = pd.DataFrame([(ids[m], iso(days[g]), x) for g, m, x in bowl], columns=['who', 'day', 'wickets']).groupby(['who', 'day']).sum()
    return b.join(w, how='outer').fillna(0).astype(int)


def ten_matches(need, got, n):
    return got and need * n <= 10 * got


def make(P):
    tie = {**joined(), **load('data/players/who_is_who.json')['scorecards']}
    pid = {s: r['id'] for f in (ROOT / 'data/player').glob('??.json') for s, r in json.loads(f.read_text(encoding='utf-8')).items()}
    ids = [tie.get(pid[w[2]].removeprefix('c:'), pid[w[2]]) if w[2] in pid else f'ask:{i}' for i, w in enumerate(load('data/ask/who.json'))]
    rows, done = {}, set()
    for fmt in ZIP:
        x, bare = played(fmt, tie)
        g = did(fmt, ids)
        x = x.sort_values('day', kind='stable').drop_duplicates(['who', 'day'])
        x = x.set_index(['who', 'day']).join(g, how='outer')
        strangers = x.side.isna()                                               # men Ask Cricket knows by another number, or who came in for a hurt man
        x['matches'] = 1
        x = x.fillna(dict(catches=0, runs=0, hundreds=0, wickets=0)).reset_index()
        x['side'] = x.groupby('who').side.transform(lambda s: s.ffill().bfill())
        last = x.day.max()
        lost = [(m['end'], frozenset(m['sides'])) for m in belt.matches(fmt)[0] if m.get('added')]
        here = {(d, s) for d, s in bare} | {(back(d, j), s) for d, s in bare for j in (-1, 1)}
        lost = [m for m in lost if m not in here]
        T = x.groupby('who')[list(STEP)].sum()
        own = x.groupby(['side', 'who'])[list(STEP)].sum()
        for p, v in x[x.who.isin(x[x.day >= months(last, P['months'])].who)].groupby('who'):
            t = v.side.iloc[-1]
            if t not in FULL_MEMBERS or t == 'Afghanistan' or len(v) < 5:
                continue
            first = v.groupby('side').day.min().map(lambda d: back(d, 365)).to_dict()
            may = lambda L: sum(any(s in first and d >= first[s] for s in sides) and d >= max(first[s] for s in sides if s in first) for d, sides in L)
            miss = may(lost)
            if fmt == 'T20I' and miss:
                continue
            for k in STEP:
                n, now, gain = miss + (may(bare) if k == 'catches' else 0), int(T.at[p, k]), int(v[k].tail(20).sum())
                size = min(20, len(v))
                if fmt == 'T20I' and n:
                    continue
                goals = {('round', math.floor(now / STEP[k] + 1) * STEP[k])}
                if fmt != 'T20I':
                    above = T[k][T[k] > now]
                    if now and 0 < len(above) <= 50:
                        goals.add(('place', int(above.min()) + 1, int((above > above.min()).sum()) + 1))
                    mine, top = int(own.at[(t, p), k]), int(own.loc[t][k].max())
                    if mine < top:
                        goals.add(('side', now - mine + top + 1, top))
                keep = {q for q in goals if ten_matches(q[1] - now, gain, size) and (q[1] - now) * size > n * gain}
                if keep:
                    rows[p, fmt, k] = (t, now, gain, size, n, v.day.iloc[-1], int(v.day.iloc[-1] < months(last, P['quiet'])), frozenset(keep))
                if n:
                    continue
                fresh, run = back(last, P['days']), v[k].cumsum()
                for d, a, b in zip(v.day, run - v[k], run):
                    if d > fresh and a // STEP[k] < b // STEP[k]:
                        done.add((d, p, fmt, k, 'round', int(b // STEP[k] * STEP[k])))
                if fmt == 'T20I':
                    continue
                if (T[k] > now).sum() < 10 or own.loc[t][k].idxmax() == p:
                    was = None
                    for d in [fresh, *v.day[v.day > fresh]]:
                        then = x[x.day <= d]
                        S, O = then.groupby('who')[k].sum(), then[then.side == t].groupby('who')[k].sum()
                        me = S.get(p, 0)
                        stand = (int((S > me).sum()) + 1, O.get(p, 0) > O.drop(p, errors='ignore').max())
                        if was and stand[0] < was[0] and stand[0] <= 10:
                            done.add((d, p, fmt, k, 'place', stand[0], int(me)))
                        if was and stand[1] and not was[1]:
                            done.add((d, p, fmt, k, 'side', int(O[p])))
                        was = stand
        print(fmt, len(x), 'man-matches;', int(strangers.sum()), 'not in an eleven;', len(lost), 'matches missing')
    return rows, done, {s: tie.get(p.removeprefix('c:'), p) for s, p in pid.items()}


def main(name='page'):
    P = load(f'data/reach/{name}.json')
    rows, done, at = make(P)
    theirs = {(at[m[1]], m[3], m[4]): (m[2], m[5], *m[6], m[7], m[8], m[9], frozenset(tuple(g[:3]) if g[0] != 'round' else tuple(g[:2]) for g in m[10])) for m in P['men']}
    news = {(r[0], at[r[2]], *r[4:]) for r in P['done']}
    bad = [('row', k, theirs.get(k), rows.get(k)) for k in sorted({*theirs, *rows}) if theirs.get(k) != rows.get(k)] + [('happened', r, r in news) for r in sorted(news ^ done, key=str)]
    for b in bad[:12]:
        print('DIFFERS', *b)
    order = [min(g[1] - m[5] for g in m[10]) * m[6][1] / m[6][0] for m in P['men']]
    if order != sorted(order) or len(theirs) != len(P['men']) or len(news) != len(P['done']):
        bad.append('order')
    print(len(rows), 'rows and', len(done), 'things that just happened made again;', len(bad), 'differ')
    return len(bad)


if __name__ == '__main__':
    sys.exit(bool(main(*sys.argv[1:2])))
