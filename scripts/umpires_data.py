"""Every wicket in men's Tests and ODIs between full members beside who umpired, for scripts/umpires.py.

    python scripts/heavy.py scripts/umpires_data.py        # writes .refresh/umpires/{match,wicket}.parquet (git-ignored); under a minute

Scorecards (raw/historical, 1877 to March 2024) name both umpires and how every man was out. Cricsheet carries on after them, names the
bowlers from 2001 and marks every review, which is how a match is known to have had reviews.

match    fmt mid date year host home away end res n_home drs u1 u2      n_home: umpires standing in their own country, 0 to 2; res: 1 home won, 0 away won, .5
wicket   fmt mid inn bat away pos pid bowler how spin                   how: bowled lbw behind (caught by the keeper) caught stumped runout hit
"""
import ast
from collections import Counter
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import FULL_MEMBERS  # noqa: E402
from every_ball import FILES, root  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / '.refresh' / 'umpires'
LINKS = OUT.parent / 'wins'                                 # wins_data.py's Cricsheet id -> scorecard id
ALWAYS_HOME = 1986                                          # the first Tests with invited umpires from elsewhere were in Pakistan in November 1986
# An umpire's country is where he first stood; these first stood somewhere else
COUNTRY = {'ID Robinson': 'Zimbabwe', 'KE Liebenberg': 'South Africa', 'RC Sharma': 'India', 'G Sharp': 'England', 'P Willey': 'England', 'SR Modi': 'Kenya',
           'M Erasmus': 'South Africa', 'MD Martell': 'Australia', 'SJ Nogajski': 'Australia', 'CB Gaffaney': 'New Zealand', 'GO Brathwaite': 'West Indies',
           'RK Illingworth': 'England', 'Ahsan Raza': 'Pakistan', 'Shozab Raza': 'Pakistan', 'Asif Yaqoob': 'Pakistan', 'Rashid Riaz': 'Pakistan',
           'Sarika Prasad': 'Singapore', 'DM Koch': 'Australia', 'Ahmed Shah Pakteen': 'Afghanistan', 'Ahmed Shah Durrani': 'Afghanistan',
           'Bismillah Shinwari': 'Afghanistan', 'Izatullah Safi': 'Afghanistan', 'M Burns': 'England', 'SN Bandekar': 'United States of America',
           'C Phiri': 'Zimbabwe', 'IN Ramage': 'Scotland', 'R Dill': 'Bermuda', 'Shahul Hameed': 'Indonesia', 'BB Pradhan': 'Nepal', 'D Odhiambo': 'Kenya',
           'MJ Saggers': 'England', 'A Kapa': 'Papua New Guinea', 'Akbar Ali': 'United Arab Emirates', 'DP Buultjens': 'Sri Lanka', 'K Kanjee': 'Zimbabwe',
           'AJT Dowdalls': 'Scotland', 'PA Reynolds': 'Ireland'}
HOW = {'bowled': 'bowled', 'lbw': 'lbw', 'caught': 'caught', 'caught and bowled': 'caught', 'stumping': 'stumped', 'stumped': 'stumped', 'run out': 'runout',
       'hitwicket': 'hit', 'hit wicket': 'hit'}
SLOW = 'orthodox|offbreak|legbreak|googly|chinaman|wrist|slow'


def cards(fmt):
    archive, p = {'TEST': ('archive (2).zip', 'test_'), 'ODI': ('archive (3).zip', 'odi_')}[fmt]
    z = zipfile.ZipFile(root() / 'historical' / archive)
    m = pd.read_csv(z.open(p + 'Matches_Data.csv')).rename(columns={'Match Start Date': 'date', 'Match Date': 'date', 'Match End Date': 'end', 'Match ID': 'mid'})
    b = pd.read_csv(z.open(p + 'Batting_Card.csv'), usecols=['Match ID', 'innings', 'team', 'batsman', 'wicketType', 'fielders'])
    b.columns = ['mid', 'inn', 'bat', 'pid', 'how', 'by']
    w = pd.read_csv(z.open(p + 'Bowling_Card.csv'), usecols=['Match ID', 'innings', 'bowler id', 'wickets', 'balls'])
    w.columns = ['mid', 'inn', 'pid', 'wickets', 'balls']
    people = pd.read_csv(z.open('players_info.csv'), usecols=['player_id', 'bowling_style'])
    return m, b, w, people.set_index('player_id').bowling_style.fillna('').str.lower().str.contains(SLOW)


def read(fmt):
    m, b, w, slow = cards(fmt)
    link = {k: int(v[2:]) for k, v in json.loads((LINKS / f'link_{fmt}.json').read_text(encoding='utf-8')).items() if str(v).startswith('k:')}
    m['mid'] = m.mid.astype(str)
    b['mid'], w['mid'] = b.mid.astype(str), w.mid.astype(str)
    b['pos'] = b.groupby(['mid', 'inn']).cumcount() + 1
    one = lambda s: (lambda x: int(x[0]) if x and str(x[0]).isdigit() else -1)(ast.literal_eval(s)) if isinstance(s, str) else -1
    b['by'] = b.by.map(one)
    gloves = Counter(b.by[b.how == 'stumping'])
    rows, wk, drs, names = [], [], {}, {}
    for r in m.to_dict('records'):
        t = [r['Team1 Name'], r['Team2 Name']]
        rows.append(dict(mid=r['mid'], date=r['date'], end=r.get('end', r['date']), host=r['Match Venue (Country)'], t0=t[0], t1=t[1], won=r['Match Winner'], u1=r['Umpire 1'], u2=r['Umpire 2']))
        names[r['mid']] = {t[0]: ast.literal_eval(r['Team1 Playing 11']), t[1]: ast.literal_eval(r['Team2 Playing 11'])}
    have, bowlers = set(m.mid), {}
    z = zipfile.ZipFile(root() / FILES[fmt])
    from venues import CITY_COUNTRY
    extra = []
    for n in z.namelist():
        if not n.endswith('.json'):
            continue
        g = json.loads(z.read(n))
        i, mid = g['info'], n[:-5]
        if i.get('gender') != 'male' or not set(i['teams']) <= FULL_MEMBERS:
            continue
        ids = {k: link.get(v, v) for k, v in i['registry']['people'].items()}
        new, seen = mid not in have, False
        if new:
            u = (i.get('officials', {}).get('umpires', []) + ['', ''])[:2]
            o = i['outcome']
            rows.append(dict(mid=mid, date=i['dates'][0], end=i['dates'][-1], host=CITY_COUNTRY.get(i.get('city'), i.get('city')), t0=i['teams'][0], t1=i['teams'][1],
                             won=o.get('winner', np.nan), u1=u[0], u2=u[1]))
            names[mid] = {t: [ids.get(p, p) for p in ps] for t, ps in i['players'].items()}
        k = 0
        for inn in g['innings']:
            if inn.get('super_over'):
                continue
            k, order = k + 1, {}
            for over in inn.get('overs', []):
                for d in over['deliveries']:
                    seen |= 'review' in d
                    if new:
                        for p in (d['batter'], d['non_striker']):
                            order.setdefault(p, len(order) + 1)
                    for x in d.get('wickets', []):
                        who = ids.get(x['player_out'])
                        bowlers[mid, k, who] = ids.get(d['bowler'])
                        if new:
                            f = (x.get('fielders') or [{}])[0].get('name')
                            extra.append((mid, k, inn['team'], who, x['kind'], ids.get(f, -1), order.get(x['player_out'], 0)))
        drs[mid] = seen
    e = pd.DataFrame(extra, columns='mid inn bat pid how by pos'.split())
    gloves.update(e.by[e.how == 'stumped'])
    b = pd.concat([b, e], ignore_index=True)
    b['how'] = b.how.map(HOW)
    b = b.dropna(subset=['how', 'pid'])
    keeper = {}
    for mid, side in names.items():
        for t, ps in side.items():
            ps = [int(p) if str(p).isdigit() else p for p in ps]
            keeper[mid, t] = max(ps, key=lambda p: gloves[p]) if ps else None
    stumped = b[b.how == 'stumped'].groupby(['mid', 'inn']).by.first().to_dict()                   # whoever made a stumping kept in that innings
    M = pd.DataFrame(rows)
    M['host'] = M.host.replace({'United Arab Emirates': 'UAE'})
    M = M[M.t0.isin(FULL_MEMBERS) & M.t1.isin(FULL_MEMBERS)].drop_duplicates('mid')
    other = {(r.mid, a): z for r in M.itertuples() for a, z in ((r.t0, r.t1), (r.t1, r.t0))}
    side = [other.get(k) for k in zip(b.mid, b.bat)]
    kept = [stumped.get((mid, inn), keeper.get((mid, s))) for mid, inn, s in zip(b.mid, b.inn, side)]
    b.loc[(b.how == 'caught') & np.array([x == y and x != -1 for x, y in zip(b.by, kept)]), 'how'] = 'behind'
    b['bowler'] = [str(bowlers.get((m_, i_, int(p) if str(p).replace('.0', '').isdigit() else p), '')) for m_, i_, p in zip(b.mid, b.inn, b.pid)]
    slowly = w.assign(s=w.pid.map(slow).fillna(False).astype(float))
    slowly = slowly.assign(x=slowly.s * slowly.wickets).groupby(['mid', 'inn'])[['x', 'wickets']].sum()
    share = (slowly.x / slowly.wickets.clip(lower=1)).to_dict()
    tail = {k: v for k, v in slow.items()}
    late = b[b.mid.isin(set(M.mid) - have)]
    share.update(late[late.bowler != ''].assign(s=[float(tail.get(int(x), False)) if x.isdigit() else np.nan for x in late.bowler[late.bowler != '']]).groupby(['mid', 'inn']).s.mean().to_dict())
    b['spin'] = [share.get(k, np.nan) for k in zip(b.mid, b.inn)]
    b['pid'] = b.pid.map(lambda p: str(int(p)) if str(p).replace('.0', '').isdigit() else str(p))
    M['drs'] = M.mid.map(drs)
    M['drs'] = M.drs.where(M.drs.notna(), False).astype(bool)
    return M.assign(fmt=fmt), b.drop(columns='by').assign(fmt=fmt)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    got = [read(f) for f in ('TEST', 'ODI')]
    M, W = (pd.concat(x, ignore_index=True) for x in zip(*got))
    M['year'] = M.date.str[:4].astype(int)
    M['home'] = np.where(M.host == M.t0, M.t0, np.where(M.host == M.t1, M.t1, ''))
    M['away'] = np.where(M.home == M.t0, M.t1, np.where(M.home == M.t1, M.t0, ''))
    first = pd.concat([M[['date', 'host', u]].set_axis(['date', 'host', 'u'], axis=1) for u in ('u1', 'u2')]).sort_values('date', kind='stable').drop_duplicates('u').set_index('u').host.to_dict()
    M['c1'], M['c2'] = (M[u].map(lambda x: COUNTRY.get(x, first.get(x, ''))) for u in ('u1', 'u2'))
    old = M.date < f'{ALWAYS_HOME}-11-01'
    M['n_home'] = np.where(old, 2, (M.c1 == M.host).astype(int) + (M.c2 == M.host))
    M['res'] = np.where(M.won == M.home, 1., np.where(M.won == M.away, 0., .5))
    W = W[W.mid.isin(M.mid)]
    W['away'] = W.bat.to_numpy() == W.mid.map(M.set_index('mid').away).to_numpy()
    M.drop(columns=['won']).to_parquet(OUT / 'match.parquet')
    W.to_parquet(OUT / 'wicket.parquet')
    print(len(M), 'matches', len(W), 'wickets')


if __name__ == '__main__':
    main()
