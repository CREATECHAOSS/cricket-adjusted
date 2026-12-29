"""Against All Odds: data/odds/ for the page, from odds_model.py's days. By hand, after odds_data.py and `odds_model.py <TEST|ODI|T20> judge`.

    python scripts/heavy.py scripts/odds_page.py

page.json    the lists: the 25 least likely days of each kind and the 15 of each era, and what luck alone should give
check.json   the test on the odd years, as it came out, and what was left out
men.json     everyone: name, side, first and last year. men/00.json to 3f.json: each man's own least likely day of each kind; man i is in file i % 64
Odds are whole numbers N ("about 1 in N"), to two figures. 0: rarer than the list's cap, the furthest the test could check.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from odds_model import ERAS, OUT, PLACES, STEPS, halves, parts  # noqa: E402,F401

DATA = HERE.parent / 'data' / 'odds'
SHARDS = 64
KINDS = [(f, r) for f in ('TEST', 'ODI', 'T20I', 'LEAGUE') for r in ('bat', 'bowl', 'both')]
dump = lambda p, o: p.write_text(json.dumps(o, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')


def rounded(p, cap):
    n = 1 / p
    if n > cap:
        return 0
    k = 10 ** max(0, int(np.floor(np.log10(n))) - 1)
    return int(round(n / k) * k)


def passed(m):
    return m['cap'] > 0 and all(m['rules'].values())


def joined(D, men):
    """Afghans whose scorecards carry one number and whose league matches another: the only man of that name in the leagues, playing in the same years."""
    g = D.assign(name=D.pid.map(men), nat=D.comp.isin(['TEST', 'ODI', 'T20I'])).groupby('pid').agg(name=('name', 'first'), nat=('nat', 'max'), team=('team', 'first'), lo=('year', 'min'), hi=('year', 'max'), n=('p', 'size'))
    club, out = g[~g.nat], {}
    for x in g[g.nat & (g.team == 'Afghanistan') & g.index.str.startswith('k:')].itertuples():
        y = club[(club.name == x.name) & (club.lo <= x.hi + 3) & (club.hi >= x.lo)]
        if len(y) == 1:
            out[y.index[0]] = x.Index
    return out


def main():
    men = json.loads((OUT / 'men.json').read_text(encoding='utf-8'))
    check, lists, days = {}, {}, []
    for f in ('TEST', 'ODI', 'T20'):
        res = json.loads((OUT / f'{f}.json').read_text(encoding='utf-8'))
        check |= res['res']
        b = pd.read_parquet(OUT / f'{f}_bat.parquet')
        for role in ('bat', 'bowl', 'both'):
            r = pd.read_parquet(OUT / f'days_{f}_{role}.parquet')
            d = (b if role != 'bowl' else pd.read_parquet(OUT / f'{f}_bowl.parquet')).iloc[r.row].reset_index(drop=True)
            x = pd.DataFrame(dict(pid=d.pid, date=d.date, comp=d.comp, team=d.team, opp=d.opp, place=d.place, year=r.year, p=r.p, row=r.row,
                                  a=d.runs if role == 'bat' else d.wkts if role == 'bowl' else r.runs, b=d.outs if role == 'bat' else d.conc if role == 'bowl' else r.wkts,
                                  mu=0 if role == 'both' else r.mu.round(1)))
            for name, on in parts(f, d).items():
                m = check[f'{name} {role}']
                if not passed(m):
                    continue
                y, cap = x[on].assign(kind=KINDS.index((name, role)), cap=m['cap']), m['cap']
                y['era'] = np.searchsorted(ERAS[f], y.year) - 1
                y = y.sort_values(['p', 'date'], kind='stable')
                days.append(y)
                keep = set(y.index[:25]).union(*(z.index[:15] for _, z in y.groupby('era')))
                due = float(r.loc[on, f'E{cap}'].sum())
                lists[f'{name}_{role}'] = dict(cap=cap, days=len(y), first=int(y.year.min()), due=round(due, 1), came=int((y.p <= 1 / cap).sum()), top=y[y.index.isin(keep)])
    D = pd.concat(days, ignore_index=True)
    one = joined(D, men)
    D['pid'] = D.pid.replace(one)
    size = D.groupby(['pid', 'kind']).size()
    D = D[(D.p < .999) | (D.kind % 3 != 2)]                              # a match with no bat-and-ball day has none to show
    # everyone, busiest first
    g = D.groupby('pid')
    own = D[D.comp.isin(['TEST', 'ODI', 'T20I'])].groupby('pid').team.agg(lambda t: t.value_counts().index[0])
    club = g.team.agg(lambda t: t.value_counts().index[0])
    who = pd.DataFrame(dict(n=g.size(), lo=g.year.min(), hi=g.year.max(), team=own.reindex(club.index).fillna(club))).sort_values(['n', 'lo'], ascending=[False, True], kind='stable')
    teams = sorted(set(D.team) | set(D.opp))
    T, at = {t: i for i, t in enumerate(teams)}, {p: i for i, p in enumerate(who.index)}
    comps = sorted(set(D.comp))
    line = lambda x: [x.date, T[x.team], T[x.opp], comps.index(x.comp), int(x.place), int(x.a), int(x.b), float(x.mu), rounded(x.p, x.cap)]
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / 'men').mkdir(exist_ok=True)
    for k, v in lists.items():
        v['rows'] = [[men[x.pid], at[one.get(x.pid, x.pid)], int(x.era), *line(x)] for x in v.pop('top').itertuples()]
    # what a double hundred usually is, beside Agar's 98
    t = D[D.kind == 0]
    agar = t[(t.pid.map(men) == 'Ashton Agar') & (t.a == 98)].iloc[0]
    two = t[t.a >= 200]
    facts = dict(doubles=len(two), rarer=int((two.p < agar.p).sum()), usual=rounded(float(two.p.median()), 5000), place=int((t.p < agar.p).sum()) + 1,
                 hundreds=rounded(float(t[(t.a >= 100) & (t.a < 200)].p.median()), 5000))
    dump(DATA / 'page.json', dict(last=D.date.max(), teams=teams, comps=comps, kinds=[f'{a}_{b}' for a, b in KINDS], eras=ERAS, lists=lists, facts=facts, men=len(who)))
    dump(DATA / 'men.json', dict(teams=teams, men=[[men[p], T[x.team], int(x.lo), int(x.hi)] for p, x in who.iterrows()]))
    shard = [dict() for _ in range(SHARDS)]
    for x in D.sort_values(['p', 'date'], kind='stable').drop_duplicates(['pid', 'kind']).sort_values(['pid', 'kind']).itertuples():
        i = at[x.pid]
        shard[i % SHARDS].setdefault(i, []).append([x.kind, int(size[x.pid, x.kind]), *line(x)])
    for s, o in enumerate(shard):
        dump(DATA / 'men' / f'{s:02x}.json', o)
    dump(DATA / 'check.json', dict(judged='odd years, once', cap_steps=STEPS, out=[k for k, m in check.items() if not passed(m)], res=check))
    print(json.dumps({k: {a: b for a, b in v.items() if a != 'rows'} for k, v in lists.items()}, indent=0), facts, len(who), 'men')
    print('KB:', {p.name: round(p.stat().st_size / 1024) for p in DATA.glob('*.json')}, 'men/', sum(p.stat().st_size for p in (DATA / 'men').glob('*.json')) // 1024)


if __name__ == '__main__':
    main()
