"""Ask Cricket's numbers checked apart from its own code: straight counts of raw/every_ball, a table made by another script from the same archives.

    python scripts/heavy.py --need 2 scripts/ask_check.py balls      # every ball the page unpacks against every ball in the table
    python scripts/heavy.py --need 2 scripts/ask_check.py answers    # whole lists of answers against pandas counts
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from every_ball import root  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = (root() if callable(root) else root) / 'every_ball'
COMPS = ['TEST', 'ODI', 'T20I', 'IPL', 'BBL', 'PSL', 'CPL', 'NTB', 'SMA', 'SAT', 'ILT', 'MLC', 'BPL', 'LPL']
HOW = {'': 0, 'bowled': 1, 'caught': 2, 'caught and bowled': 2, 'lbw': 3, 'stumped': 4, 'hit wicket': 5, 'run out': 6}


def balls(comp, ids):
    """Every ball of the matches both hold, side by side. ids: man in the table -> man on the page, filled in as they're met and never allowed to change."""
    R = pd.read_parquet(RAW / f'{comp}.parquet', columns=['mid', 'inn', 'over', 'striker_id', 'non_id', 'bowler_id', 'runs', 'extras', 'byes', 'wide', 'nb', 'kind'])
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['node', str(ROOT / 'scripts/ask_dump.js'), comp, f'{t}/x'], check=True)
        X = np.fromfile(f'{t}/x', np.int32).reshape(-1, 12)
    A = pd.DataFrame(X, columns=['g', 'inn', 's', 'n', 'w', 'over', 'r', 'wd', 'nb', 'by', 'how', 'who'])
    D = json.loads((ROOT / f'data/ask/balls-{comp}.json').read_text(encoding='utf-8'))
    A['mid'] = np.array([str(i) for i in D['games']['id']])[A.g]
    R['mid'] = R.mid.astype(str)
    both = set(A.mid) & set(R.mid)
    alone = len(set(R.mid) - both)
    A, R = (x[x.mid.isin(both)] for x in (A, R))
    a, b = (x.groupby(['mid', 'inn'], sort=False).size() for x in (A, R))
    odd = [k for k in a.index.union(b.index) if a.get(k, 0) != b.get(k, 0)]
    A, R = (x[~pd.MultiIndex.from_frame(x[['mid', 'inn']]).isin(odd)].sort_values(['mid', 'inn'], kind='stable').reset_index(drop=True) for x in (A, R))
    bad = {}
    how = R.kind.map(HOW).fillna(7)
    bad['runs'] = int((A.r != R.runs).sum())
    bad['wides'] = int(((A.wd > 0) != R.wide).sum())
    bad['no-balls'] = int(((A.nb > 0) != R.nb).sum())
    short = R.extras - A.wd - A.nb - A.by
    fines = int((short == 5).sum())                                   # five penalty runs: the page keeps them with the innings, not the ball
    bad['extras'] = int((~short.isin([0, 5])).sum())
    bad['how out'] = int((A.how.where(A.how != 8, 0) != how.where(~R.kind.isin(['retired hurt', 'retired not out']), 0)).sum())
    bad['over'] = int((A.over != R.over).sum())
    for x, y in (('s', 'striker_id'), ('n', 'non_id'), ('w', 'bowler_id')):
        m = pd.DataFrame(dict(p=R[y], q=A[x])).drop_duplicates()
        for p, q in m.itertuples(index=False):
            ids.setdefault(p, set()).add(q)
    print(f'{comp:5} {len(both):5} matches, {len(A):9,} balls compared; {alone} only in the table; innings of another length {len(odd)}; penalties {fines}; wrong: {bad}', flush=True)
    return sum(bad.values()), odd


def answer(qs):
    r = subprocess.run(['node', str(ROOT / 'scripts/ask_dump.js'), 'answer'], input='\n'.join(map(json.dumps, qs)), capture_output=True, text=True, encoding='utf-8', check=True)
    return [json.loads(x) for x in r.stdout.splitlines()]


def table(comp):
    d = pd.read_parquet(RAW / f'{comp}.parquet')
    d['year'] = d.date.astype(str).str[:4]
    d['ph'] = d.over + 1
    d['his'] = d.kind.isin(['bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket'])
    d['gone'] = ~d.kind.isin(['', 'retired hurt', 'retired not out'])
    return d.reset_index(drop=True)


def places(d):
    """Where each man came in, by the order they first appear at the crease."""
    long = pd.concat([pd.DataFrame(dict(mid=d.mid, inn=d.inn, t=2 * d.index, p=d.striker_id)), pd.DataFrame(dict(mid=d.mid, inn=d.inn, t=2 * d.index + 1, p=d.non_id))]).sort_values('t').drop_duplicates(['mid', 'inn', 'p'])
    long['pos'] = long.groupby(['mid', 'inn']).cumcount() + 1
    return long.set_index(['mid', 'inn', 'p']).pos


def bat(d, how=None):
    """man: (runs, balls, times out), the outs credited to the man who was out."""
    r = d.groupby('striker_id').runs.sum()
    b = (~d.wide).groupby(d.striker_id).sum()
    w = d[d.gone & (d.kind.eq(how) if how else True)]
    return pd.DataFrame(dict(r=r, b=b, o=w.groupby('out_id').size())).fillna(0).astype(int)


def bowl(d):
    return pd.DataFrame(dict(r=(d.runs + d.extras - d.byes).groupby(d.bowler_id).sum(), b=(d.legal_ball).groupby(d.bowler_id).sum(), o=d.his.groupby(d.bowler_id).sum())).astype(int)


def answers():
    ids, kinds = {}, [r[4] for r in json.loads((ROOT / 'data/ask/who.json').read_text(encoding='utf-8'))]
    for c in ('IPL', 'TEST', 'BBL', 'ODI'):
        balls(c, ids)
    man = {p: next(iter(q)) for p, q in ids.items()}
    T = {}
    for c in ('IPL', 'TEST', 'BBL', 'ODI'):
        d = T[c] = table(c)
        d['legal_ball'] = ~d.wide & ~d.nb
        d['kd'] = d.bowler_id.map(man).map(lambda i: kinds[i])
        d['out_id'] = np.where(d.out == d.striker, d.striker_id, np.where(d.out == d.non, d.non_id, ''))
    P = places(T['BBL'])
    b = T['BBL']
    b['pos'] = P.reindex(pd.MultiIndex.from_frame(b[['mid', 'inn', 'striker_id']])).values
    i, t, o = T['IPL'], T['TEST'], T['ODI']
    CASES = [
        ('IPL economy, overs 16 to 20, since 2020', dict(what='econ', fmt='IPL', overs='16-20', **{'from': '2020'}, min='0b'), lambda: bowl(i[(i.ph >= 16) & (i.ph <= 20) & (i.inn < 2) & (i.year >= '2020')])),
        ('IPL strike rate, powerplay, second innings', dict(what='sr', fmt='IPL', overs='1-6', inn='2', min='0b'), lambda: bat(i[(i.ph <= 6) & (i.inn == 1)])),
        ('IPL strike rate against spin', dict(what='sr', fmt='IPL', kind='spin', min='0b'), lambda: against(i[i.kd.isin([3, 4, 5, 6])])),
        ('Test average against left-arm pace since 2015', dict(what='avg', fmt='TEST', kind='left-arm_pace', **{'from': '2015'}, min='0b'), lambda: against(t[(t.kd == 2) & (t.year >= '2015')])),
        ('Test bowling, new ball, fourth innings', dict(what='bavg', fmt='TEST', overs='1-20', inn='4', min='0b'), lambda: bowl(t[(t.ph <= 20) & (t.inn == 3)])),
        ('BBL openers strike rate', dict(what='sr', fmt='BBL', pos='1-2', min='0b'), lambda: bat(b[(b.pos <= 2) & (b.inn < 2)])),
        ('ODI economy, overs 41 to 50, full members', dict(what='econ', fmt='ODI', overs='41-50', sides='full', min='0b'), lambda: bowl(o[(o.ph >= 41) & (o.ph <= 50)])),
    ]
    for _, q, _ in CASES:                                                 # the World XI Test and the Afghan matches from the supplement aren't in the table
        page = json.loads((ROOT / f'data/ask/balls-{q["fmt"]}.json').read_text(encoding='utf-8'))['games']['id']
        q['skip'] = sorted(set(map(str, page)) - set(T[q['fmt']].mid.astype(str)))
    wrong = 0
    for (name, q, f), got in zip(CASES, answer([q for _, q, _ in CASES])):
        want = f()
        want = {man[p]: (r, bb, oo) for p, r, bb, oo in want.itertuples() if p in man}
        have = {r[0]: (r[4], r[5], r[6]) for r in got[0]['rows']}
        # men the page leaves out had nothing to divide by; the outs of men run out at the other end are compared only where he also batted
        bad = [(k, have[k], want.get(k)) for k in have if have[k][:2] != want.get(k, (0, 0, 0))[:2] or q['what'] not in ('sr',) and have[k][2] != want.get(k, (0, 0, 0))[2]]
        fines = [x for x in bad if x[2] and x[2][0] - x[1][0] == 5 and x[1][1:] == x[2][1:]]        # five penalty runs, which the table charges to the bowler and the page doesn't
        bad = [x for x in bad if x not in fines]
        lost = [k for k, v in want.items() if k not in have and v[1] and (v[2] or q['what'] in ('sr', 'econ'))]
        wrong += len(bad) + len(lost)
        print(f'{name}: {len(have)} men, {len(bad)} differ, {len(lost)} missing' + (f', {len(fines)} apart by a five-run penalty' if fines else ''), bad[:4])
    # sides
    s = i.assign(run=i.runs + i.extras)[i.inn < 2].groupby(['mid', 'inn', 'bat']).run.sum().sort_values(ascending=False)
    top = [r[2] for r in answer([dict(what='total', fmt='IPL')])[0][0]['rows'][:200]]
    print('200 highest IPL totals the same:', top == s.head(200).tolist())
    wrong += top != s.head(200).tolist()
    return wrong


def against(d):
    x = bat(d)
    x['o'] = d[d.his].groupby('striker_id').size()
    return x.fillna(0).astype(int)


if __name__ == '__main__':
    if sys.argv[1] == 'balls':
        ids, bad, odd = {}, 0, []
        for c in sys.argv[2:] or COMPS:
            n, o = balls(c, ids)
            bad += n; odd += o
        two = {p: q for p, q in ids.items() if len(q) > 1}
        back = pd.Series([q for v in ids.values() for q in v]).value_counts()
        print(len(ids), 'men; read as more than one man:', len(two), list(two.items())[:5], '; two men read as one:', int((back > 1).sum()))
        print('odd innings', odd[:10])
        sys.exit(bool(bad or two))
    else:
        sys.exit(bool(answers()))
