"""The second program for The Race. Shares no code with race.py and reads other files: Tests and ODIs from the box scores behind the Tests and White-ball pages, T20Is from the raw archive.

    python scripts/heavy.py --need 1.5 scripts/race_check.py       # stops with 1 if anything differs

It rebuilds every man's total on every match day as a table, reads the lead off it, counts the changes in each ready-made race, and runs random races through the page's own sums (race_try.js).
"""
import datetime
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from cricsheet_io import FULL_MEMBERS  # noqa: E402
from every_ball import root  # noqa: E402
from put_right import put_right  # noqa: E402
from who_is_who import right_ids  # noqa: E402

load = lambda p: json.loads((ROOT / p).read_text(encoding='utf-8'))
epoch = datetime.date(1820, 1, 1)
num = lambda s: (datetime.date.fromisoformat(s) - epoch).days
bad = []


def differ(*what):
    bad.append(what)
    print('DIFFERS', *what)


def boxes(fmt):
    """Rows of (man, day, runs, hundreds) and (man, day, wickets), a row a match."""
    d = load('data/tests/hist_tests_box.json' if fmt == 'TEST' else 'data/white-ball/hist_odi_box.json')
    days = [num(m[0]) for m in d['matches']]
    b, w = pd.DataFrame(d['bat'], columns=d['bat_cols']), pd.DataFrame(d['bowl'], columns=d['bowl_cols'])
    b['h'] = [sum(int(q) >= 100 for q in re.findall(r'\d+', s)) for s in b.sc] if fmt == 'TEST' else (b.runs >= 100).astype(int)
    for x in (b, w):
        x['day'], x['who'] = [days[m] for m in x.m], [d['player_ids'][p] for p in x.p]
    return b, w


def balls():
    """T20Is ball by ball, without Afghanistan's."""
    B, W = [], []
    with zipfile.ZipFile(root() / 't20s_json.zip') as z:
        for name in z.namelist():
            if not name.endswith('.json'):
                continue
            d = right_ids(put_right(name, json.loads(z.read(name))))
            i = d['info']
            if i.get('gender') != 'male' or 'Afghanistan' in i['teams']:
                continue
            ids, day = i['registry']['people'], num(i['dates'][0])
            for inn in d.get('innings', []):
                if inn.get('super_over'):
                    continue
                r, k = {}, {}
                for o in inn.get('overs', []):
                    for x in o['deliveries']:
                        r.setdefault(x['non_striker'], 0)
                        r[x['batter']] = r.get(x['batter'], 0) + x['runs']['batter']
                        k[x['bowler']] = k.get(x['bowler'], 0) + any(w['kind'] in ('bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket') for w in x.get('wickets', []))
                B += [('c:' + ids[n], n, day, v, int(v >= 100)) for n, v in r.items()]
                W += [('c:' + ids[n], n, day, v) for n, v in k.items()]
    return pd.DataFrame(B, columns=['who', 'name_', 'day', 'runs', 'h']), pd.DataFrame(W, columns=['who', 'name_', 'day', 'wkts'])


def grid(rows, col):
    """A column a man, a row a match day: his total by the end of it."""
    return rows.pivot_table(index='day', columns='who', values=col, aggfunc='sum', fill_value=0).cumsum()


def spells(T):
    """The lead, read off the table a day at a time."""
    v, out, hold = T.to_numpy(), [], frozenset()
    top = v.max(axis=1)
    for r in range(len(v)):
        if top[r]:
            at = frozenset(np.flatnonzero(v[r] == top[r]).tolist())
            now = hold & at or at
            if now != hold:
                out.append((int(T.index[r]), frozenset(T.columns[j] for j in now), int(top[r])))
                hold = now
    return out


def changes(a, b):
    """How often the sign of the gap turns while both are past a third of the lesser final total."""
    gap, floor = np.sign(a - b), min(a[-1], b[-1]) / 3
    ix = np.flatnonzero(gap)
    return sum(1 for p, q in zip(ix, ix[1:]) if gap[p] != gap[q] and min(a[q], b[q]) >= floor)


def main():
    page, address, tie = load('data/race/page.json'), {}, load('data/players/who_is_who.json')['scorecards']
    for f in (ROOT / 'data/player').glob('??.json'):
        for s, r in json.loads(f.read_text(encoding='utf-8')).items():
            address[s] = r['id']
    back = {}
    for c, k in tie.items():
        back.setdefault(k, []).append(f'c:{c}')
    names, known, link = {}, {}, {f'c:{c}': k for c, k in tie.items()}
    for p in ('data/tests/hist_tests_box.json', 'data/white-ball/hist_odi_box.json'):
        d = load(p)
        names.update(dict(zip(d['player_ids'], d['players'])))
        known.update({c: k for k, c in zip(d['player_ids'], d['cs']) if c})
    grids, files, who, checked = {}, {}, {}, 0
    for fmt in ('TEST', 'ODI', 'T20I'):
        b, w = boxes(fmt) if fmt != 'T20I' else balls()
        if fmt == 'T20I':                                                                     # two men of one name: the scorecards' man is the one with more innings
            busiest = {n: x.who.value_counts().index[0] for n, x in b.groupby('name_')}
            b['who'], w['who'] = (pd.Series([link.get(c) or (known.get(n) if busiest.get(n, c) == c else None) or c for c, n in zip(x.who, x.name_)], index=x.index) for x in (b, w))
        for kind, rows, cols in (('bat', b, {'runs': 'runs', 'hundreds': 'h'}), ('bowl', w, {'wickets': 'wkts'})):
            D = files[fmt, kind] = load(f'data/race/{fmt}-{kind}.json')
            days = np.cumsum(D['days'])
            G = {k: grid(rows, c) for k, c in cols.items()}
            by_name = {}
            for p in G[next(iter(G))].columns:
                by_name.setdefault(names.get(p), []).append(p)
            ids = who[fmt, kind] = []
            for name, slug, team, born, flat in D['men']:
                maybe = [address.get(slug), link.get(address.get(slug)), *(back.get(address.get(slug), []))] if slug else [*by_name.get(name, []), known.get(name)]
                p = next((q for q in maybe if q in G[next(iter(G))].columns), None)
                at, v = np.cumsum(flat[::2]), np.array(flat[1::2])
                if p is None:                                                                   # a newcomer under another id there: the one man of his surname who played those very days
                    his = sorted(set(days[at].tolist()))
                    same = [c for c, x in rows[rows.day.isin(his)].groupby('who') if len(x) >= len(his) and sorted(set(rows.day[rows.who == c].tolist())) == his and (names.get(c) or x.get('name_', x.who).iloc[0]).split()[-1] == name.split()[-1]]
                    p = same[0] if len(same) == 1 else None
                ids.append(p)
                mine = pd.DataFrame(dict(day=days[at], v=v, h=(v >= 100).astype(int)))
                for k in cols:
                    if p not in G[k].columns:
                        if slug or k == 'runs' or k == 'wickets':
                            unknown.append((fmt, name))
                        continue
                    t = mine.groupby('day')['h' if k == 'hundreds' else 'v'].sum().cumsum()
                    hers = G[k][p].reindex(t.index)
                    checked += len(t)
                    if not np.array_equal(t.to_numpy(), hers.to_numpy()) or t.iloc[-1] != G[k][p].iloc[-1]:
                        differ(fmt, k, name, int(t.iloc[-1]), int(G[k][p].iloc[-1]))
            for k in cols:
                grids[f'{fmt}-{k}'] = (G[k], ids)
                if fmt == 'T20I':
                    if D['leads']:
                        differ('T20I leads are shown')
                    continue
                L, M = spells(G[k]), [(d, frozenset(ids[m] for m in ms), x) for d, ms, x in D['leads'][k]]
                if L != M:
                    differ(fmt, k, 'leads', [(a, z) for a, z in zip(L, M) if a != z][:2], len(L), len(M))
                print(fmt, k, len(L), 'spells at the top')
    slug_at = {q: {m[1]: i for i, m in enumerate(D['men'])} for q, D in files.items()}
    kind_of = lambda l: (l.split('-')[0], 'bowl' if l.endswith('wickets') else 'bat')
    for l, (a, b), n, _ in page['races']:
        G, ids = grids[l]
        if not {ids[slug_at[kind_of(l)][s]] for s in (a, b)} <= set(G.columns):
            differ('race', l, a, b, 'not in the other files')
            continue
        A, B = (G[ids[slug_at[kind_of(l)][s]]].to_numpy() for s in (a, b))
        if changes(A, B) != n:
            differ('race', l, a, b, n, changes(A, B))
    # nobody in the first 25 of any list swapped more than the race the page opens on
    most = 0
    for l, (G, ids) in grids.items():
        best = sorted((i for i in ids if i in G.columns), key=lambda i: -G[i].iloc[-1])[:25]
        most = max(most, *(changes(G[a].to_numpy(), G[b].to_numpy()) for i, a in enumerate(best) for b in best[:i]))
    if most != page['races'][0][2]:
        differ('the closest race of all has', most, 'changes')
    for l, pair, n, _ in page['fights']:
        S, ids = spells(grids[l][0]), {grids[l][1][slug_at[kind_of(l)][s]] for s in pair}
        if sum(len(x[1]) == len(y[1]) == 1 and x[1] | y[1] == ids for x, y in zip(S, S[1:])) != n:
            differ('fight', l, pair, n)

    # the page's own sums, on random races
    rng, asks = random.Random(7), []
    for l in grids:
        D = files[kind_of(l)]
        for by in ('date', 'age', 'innings') * 6:
            men = rng.sample([i for i, m in enumerate(D['men']) if m[3] or by != 'age'][:80], rng.randint(2, 6))
            xs = [rng.randint(5100, 16000) if by == 'age' else rng.randint(1, 300) if by == 'innings' else rng.randint(30000, D['last']) for _ in range(4)]
            asks.append([l, by, men, xs])
    r = subprocess.run(['node', str(ROOT / 'scripts/race_try.js')], input=json.dumps(asks), capture_output=True, text=True, encoding='utf-8')
    if r.returncode:
        raise SystemExit(r.stderr[-800:])
    for (l, by, men, xs), got in zip(asks, json.loads(r.stdout)):
        D, k = files[kind_of(l)], l.split('-')[1]
        days, curves = np.cumsum(D['days']), []
        for m in men:
            flat, born = D['men'][m][4], D['men'][m][3]
            v = np.array(flat[1::2])
            v = (v >= 100).astype(int) if k == 'hundreds' else v
            x = days[np.cumsum(flat[::2])] - (born if by == 'age' else 0) if by != 'innings' else np.arange(1, len(v) + 1)
            curves.append(pd.Series(v, index=x).groupby(level=0).sum().cumsum())
        want = [[None if x < c.index[0] else int(c[c.index <= x].iloc[-1]) for c in curves] for x in xs]
        if want != got['totals']:
            differ('the page', l, by, men, xs)
        T = pd.concat(curves, axis=1).sort_index().ffill().fillna(0).astype(int).to_numpy()
        X, hold, out = sorted(set().union(*(c.index for c in curves))), set(), []
        for x, row in zip(X, T):
            tops = {j for j in range(len(men)) if row[j] == row.max()}
            if not row.max():
                continue
            if hold & tops:
                hold &= tops
                continue
            if hold:
                a, z = min(tops), min(hold)
                if min(row[a], row[z]) * 3 >= min(T[-1][a], T[-1][z]):
                    out.append([int(x), sorted(tops), sorted(hold), int(row.max())])
            hold = tops
        if out != got['passes']:
            differ('the page, who went past whom', l, by, men, out[:3], got['passes'][:3])
        if got['world']:
            G, ids = grids[l]
            for x, (ms, t) in zip(xs, got['world']):
                before = [s for s in spells_of(l, G) if s[0] <= x]
                right = (before[-1][1], int(G[G.index <= x].iloc[-1].max())) if before else (frozenset(), None)
                if (frozenset(ids[m] for m in ms or []), t) != right:
                    differ('the page, who led the world', l, x)
        for t in got['says']:
            if re.search(r'undefined|NaN|null|\b1 (runs|hundreds|wickets)\b', t):
                differ('words', t)
    print(checked, 'totals counted again,', len(asks), 'races run through the page;', len(set(unknown)), 'men not in the other files', sorted(set(unknown))[:8], ';', len(bad), 'differ')
    return len(bad) + len(set(unknown))


memo, unknown = {}, []
spells_of = lambda l, G: memo.setdefault(l, spells(G))

if __name__ == '__main__':
    sys.exit(bool(main()))
