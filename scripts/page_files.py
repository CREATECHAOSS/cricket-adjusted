"""Lighter copies of the big tables for the pages to download:  data/page/*.json, written by build.py on every build.

The files in data/ keep one row per man per match, which is easy to read and what every script uses. A page needs the same rows, but sent
column by column they take a third less, because like sits beside like. assets/unpack.js puts them back exactly as they were: nothing is rounded
or dropped (scripts/test_page_files.py unpacks each one and compares).
Two pages also get only their own part: links() and mystery().

A column is a plain list, or
  {"by": 1000, "v": [...]}               decimals kept as whole numbers
  {"up": [...]}                          each the step from the one before
  {"cols": [...], "none": [...]}         lists of one length, packed the same way; none: the rows that have nothing here
  {"sum": [[7], [21, 3]], "by": 1000, "off": [...]}   the sum of other columns (21, 3: item 3 of column 21), and how far off it was
"""
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'page'
FILES = {'tests_matchlevel': 'tests/tests_matchlevel', 'wb_ml_IPL': 'white-ball/wb_ml_IPL', 'wb_ml_T20I': 'white-ball/wb_ml_T20I', 'wb_ml_ODI': 'white-ball/wb_ml_ODI',
         'great_index': 'greatest-matches/index', 'bowlers': 'one-cricket/bowlers'}
FORMATS = ['TEST', 'ODI', 'T20I']
LINKS = {'wins': 2, 'selectors': 3, 'tests': 4, 'white-ball': 5, 'one-cricket': 6, 'getting-in': 7, 'careers': 8, 'twins': 9, 'lost-years': 10, 'scout': 11}    # the column of links.json that says a man is there
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'))
weight = lambda o: len(gzip.compress(dump(o).encode('utf-8'), 6))
number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)


def column(v):
    """The lightest way to send one column."""
    if any(isinstance(x, list) for x in v):
        got = [x for x in v if x is not None]
        if all(isinstance(x, list) for x in got) and len({len(x) for x in got}) == 1 and got[0]:
            c = {'cols': [column(list(x)) for x in zip(*got)]}
            if len(got) < len(v):
                c['none'] = column([i for i, x in enumerate(v) if x is None])
            return min(v, c, key=weight)
        return v
    if not all(map(number, v)):
        return v
    ways = [v]
    if any(isinstance(x, float) for x in v):
        for by in (10, 100, 1000, 10000):
            whole = [round(x * by) for x in v]
            if all(w / by == x for w, x in zip(whole, v)):
                ways.append({'by': by, 'v': whole})
                break
    else:
        ways.append({'up': [b - a for a, b in zip([0, *v], v)]})
    return min(ways, key=weight)


def table(rows, names=None):
    wide = max(map(len, rows))
    full = [r + [None] * (wide - len(r)) for r in rows]                       # a row can stop early when its last items are nothing
    cols = [list(c) for c in zip(*full)]
    out = [column(c) for c in cols]
    at = {n: i for i, n in enumerate(names or [])}

    def add(target, parts):
        """Send a column as the sum of others, with the few thousandths they miss by."""
        by = 10000 if target in ('xo',) else 1000 if target in ('v', 'xr') else 1
        get = lambda r, p: 0 if r[p[0]] is None else r[p[0]] if len(p) == 1 else r[p[0]][p[1]]
        off = [round(r[at[target]] * by) - round(sum(get(r, p) for p in parts) * by) for r in full]
        c = {'sum': parts, 'by': by}
        if any(off):
            c['off'] = off
        if weight(c) < weight(out[at[target]]):
            out[at[target]] = c

    if 'v_pp' in at:
        add('v', [[at[k]] for k in ('v_pp', 'v_mid', 'v_death')])
    if 'pace' in at:
        for i, k in enumerate(('balls', 'runs', 'outs', 'xr', 'xo')):
            add(k, [[at[t], i] for t in ('pace', 'spin', 'unknown')])
    return min(rows, {'table': out, 'n': len(rows)}, key=weight)


def pack(d):
    return {k: table(v, d.get(k + '_cols')) if isinstance(v, list) and len(v) > 200 and all(isinstance(r, list) for r in v) else v for k, v in d.items()}


def flat_wins():
    """Match Winners' two files with a row for each man and format instead of lists inside lists. assets/wins-core.js puts them back."""
    p, y = (json.loads((ROOT / 'data' / 'wins' / f'{k}.json').read_text(encoding='utf-8')) for k in ('players', 'years'))
    p['flat'] = [[i, FORMATS.index(k), *r] for i, m in enumerate(p['players']) for k, r in m[3].items()]
    p['players'] = [m[:3] for m in p['players']]
    y['flat'] = [[i, FORMATS.index(k), *r] for i, m in enumerate(y['players']) for k, rows in m.items() for r in rows]
    y['players'] = len(y['players'])
    return {'wins_players': p, 'wins_years': y}


def links():
    """data/players/links.json cut up: for each page, only the men on it. 1 for a man's address in The Player File: the same as in Match Winners."""
    rows = json.loads((ROOT / 'data' / 'players' / 'links.json').read_text(encoding='utf-8'))
    return {page: [[*r[:12], 1 if r[12] == r[2] else r[12]] for r in rows if r[i]] for page, i in LINKS.items()}


def mystery():
    """The Timeless Tests' players for the Mystery Player, which needs neither the elevens of every Test nor these columns."""
    d = json.loads((ROOT / 'data' / 'timeless' / 'players.json').read_text(encoding='utf-8'))
    keep = [i for i, c in enumerate(d['cols']) if c not in ('rate', 'econ', 'opens', 'stumped')]
    return dict(teams=d['teams'], cols=[d['cols'][i] for i in keep], players=[[r[i] for i in keep] for r in d['players']])


def write():
    OUT.mkdir(exist_ok=True)
    for name, d in [*flat_wins().items(), ('mystery', mystery()), *((f'links-{k}', v) for k, v in links().items())]:
        (OUT / f'{name}.json').write_text(dump(pack(d) if isinstance(d, dict) else d) + '\n', encoding='utf-8', newline='\n')
    for name, source in FILES.items():
        d = json.loads((ROOT / 'data' / f'{source}.json').read_text(encoding='utf-8'))
        (OUT / f'{name}.json').write_text(dump(pack(d)) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    write()
    for name, source in FILES.items():
        a, b = (len(gzip.compress(p.read_bytes(), 6)) / 1024 for p in (ROOT / 'data' / f'{source}.json', OUT / f'{name}.json'))
        print(f'{name:18}{a:7.0f} KB  now {b:5.0f}')
