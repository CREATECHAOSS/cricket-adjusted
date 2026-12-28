"""The biggest tables, kept the way the pages download them: column by column, which takes a third less than row by row, because like sits beside like.

    import packed
    d = packed.load(path)       # the rows, as if the file held them. Any other JSON file comes back as it is
    packed.save(path, d)        # packs what is worth packing; leaves the file alone if it says the same already

assets/unpack.js does the same for the pages. Nothing is rounded or dropped. Four kinds of file are packed: data/tests/tests_matchlevel.json,
data/white-ball/wb_ml_<format>.json, data/wins/players.json and data/wins/years.json. Two pages also get only their own part of a file, from
data/page/, written by build.py: links() and mystery().

A column is a plain list, or
  {"by": 1000, "v": [...]}               decimals kept as whole numbers
  {"up": [...]}                          each the step from the one before
  {"cols": [...], "none": [...]}         lists of one length, packed the same way; none: the rows that have nothing here
  {"sum": [[7], [21, 3]], "by": 1000, "off": [...]}   the sum of other columns (21, 3: item 3 of column 21), and how far off it was
"""
import gzip
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'page'
FORMATS = ['TEST', 'ODI', 'T20I']
LINKS = {'one-cricket': 6, 'getting-in': 7, 'careers': 8, 'twins': 9, 'lost-years': 10}         # pages it saves 50 KB: the column of links.json that says a man is there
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


def expand(c, n):
    if isinstance(c, list):
        return c
    if 'up' in c:
        return list(itertools.accumulate(c['up']))
    if 'v' in c:
        return [x / c['by'] for x in c['v']]
    none = set(expand(c['none'], 0)) if 'none' in c else ()
    rows = zip(*(expand(x, n - len(none)) for x in c['cols']))
    return [None if i in none else list(next(rows)) for i in range(n)]


def rows_of(t):
    n = t['n']
    cols = [None if isinstance(c, dict) and 'sum' in c else expand(c, n) for c in t['table']]
    get = lambda p, i: 0 if cols[p[0]][i] is None else cols[p[0]][i] if len(p) == 1 else cols[p[0]][i][p[1]]
    for j, c in enumerate(t['table']):
        if cols[j] is None:
            off = c.get('off') or [0] * n
            whole = [round(sum(get(p, i) for p in c['sum']) * c['by']) + off[i] for i in range(n)]
            cols[j] = whole if c['by'] == 1 else [w / c['by'] for w in whole]
    out = [list(r) for r in zip(*cols)]
    for r in out:
        while r[-1] is None:
            r.pop()
    return out


def pack(d):
    """Rows to columns. Match Winners' lists inside lists become one row for each man and format first (assets/wins-core.js puts them back)."""
    d = dict(d)
    if 'players' in d and 'cols' in d and not d.get('flat'):
        men, years = d['players'], isinstance(d['players'][0], dict)
        d['players'] = len(men) if years else [m[:3] for m in men]
        d['flat'] = [[i, FORMATS.index(k), *r] for i, m in enumerate(men) for k, v in (m if years else m[3]).items() for r in (v if years else [v])]
    for k, v in d.items():
        if isinstance(v, list) and len(v) > 200 and all(isinstance(r, list) for r in v):
            small = table(v, d.get(k + '_cols'))
            if rows_of(small) == v:                                               # or it stays as it was
                d[k] = small
    return d


def unpack(d):
    if not isinstance(d, dict):
        return d
    d = {k: rows_of(v) if isinstance(v, dict) and 'table' in v and 'n' in v else v for k, v in d.items()}
    if 'flat' in d:
        years = isinstance(d['players'], int)
        by = [{} for _ in range(d['players'] if years else len(d['players']))]
        for i, k, *r in d.pop('flat'):
            if years:
                by[i].setdefault(FORMATS[k], []).append(r)
            else:
                by[i][FORMATS[k]] = r
        d['players'] = by if years else [[*m, f] for m, f in zip(d['players'], by)]
    return d


loads = lambda text: unpack(json.loads(text))
load = lambda path: loads(Path(path).read_text(encoding='utf-8'))


def put(path, text):
    """Write a file only when it would say something else."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding='utf-8') != text:
        path.write_text(text, encoding='utf-8', newline='\n')


def save(path, d):
    put(path, json.dumps(pack(d), ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n')


def links():
    """data/players/links.json cut up: for each of these pages, only the men on it."""
    rows = load(ROOT / 'data/players/links.json')
    return {page: [r for r in rows if r[i]] for page, i in LINKS.items()}


def mystery():
    """The Timeless Tests' players for Mystery Cricketer, which needs neither the elevens of every Test nor these columns."""
    d = load(ROOT / 'data/timeless/players.json')
    keep = [i for i, c in enumerate(d['cols']) if c not in ('rate', 'econ', 'opens', 'stumped')]
    return dict(teams=d['teams'], cols=[d['cols'][i] for i in keep], players=[[r[i] for i in keep] for r in d['players']])


def write_parts():
    put(OUT / 'mystery.json', dump(mystery()) + '\n')
    for page, rows in links().items():
        put(OUT / f'links-{page}.json', dump(rows) + '\n')
