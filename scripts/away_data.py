"""Where every innings and spell was played, and the tours they make, for Away From Home.

    python scripts/heavy.py --need 2 scripts/odds_data.py       # .refresh/odds: every innings and spell (Against All Odds has the same)
    python scripts/heavy.py scripts/away_data.py                # -> .refresh/away/{TEST,ODI}_{bat,bowl}.parquet; a few seconds

Men's Tests, and men's ODIs, between full members. Each row is one innings (R runs, K times out) or one spell (R runs given away, K wickets).
where   home, away or neutral. Pakistan's home was the Emirates from March 2009 to the end of 2019, as in Which Great Is Yours.
        away means against the side whose home it is. A match in a third country is neutral: it counts in a man's record but is no tour.
tour    a side's matches away in one country with no gap over 60 days
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent
OUT = ROOT / '.refresh' / 'away'
SAME = {'UAE': 'United Arab Emirates', 'Wales': 'England', 'Northern Ireland': 'Ireland'}
GAP = 60


def countries(fmt):
    """{(date, the two sides): country}, blanks filled from the town, then from other matches on the same ground."""
    import packed
    from venues import CITY_COUNTRY
    d = packed.load(ROOT / 'data' / ('tests/hist_tests_box.json' if fmt == 'TEST' else 'white-ball/hist_odi_box.json'))
    m = pd.DataFrame(d['matches'], columns=d['match_cols'])
    town = lambda g, c: next((CITY_COUNTRY[t] for t in (str(c), *[x.strip() for x in str(g).split(',')[::-1]]) if t in CITY_COUNTRY), None) or next((l for v, l in CITY_COUNTRY.items() if v in str(g)), '')
    m['t1'], m['t2'] = [m[c].map(lambda i: d['teams'][i]) for c in ('t1', 't2')]
    m['at'] = [c or town(g, t) for c, g, t in zip(m.country, m.ground, m['city'] if 'city' in m else m.ground)]
    seen = m[m['at'] != ''].drop_duplicates('ground', keep='last').set_index('ground')['at']
    m['at'] = [SAME.get(c, c) for c in (c or seen.get(g, '') for c, g in zip(m['at'], m.ground))]
    return m


def main():
    from cricsheet_io import FULL_MEMBERS
    OUT.mkdir(parents=True, exist_ok=True)
    for fmt in ('TEST', 'ODI'):
        m = countries(fmt)
        at = {}
        for d, x, y, c in zip(m.date, m.t1, m.t2, m['at']):
            at.setdefault((d, frozenset((x, y))), c)
        for role in ('bat', 'bowl'):
            d = pd.read_parquet(ROOT / '.refresh' / 'odds' / f'{fmt}_{role}.parquet')
            d = d[d.team.isin(FULL_MEMBERS) & d.opp.isin(FULL_MEMBERS)].copy()
            d['at'] = [at.get((x, frozenset((t, o)))) for x, t, o in zip(d.date, d.team, d.opp)]
            lost = d[d['at'].isna() | (d['at'] == '')]
            if len(lost): print(fmt, role, 'no country:', lost.mk.nunique(), lost.drop_duplicates('mk')[['date', 'team', 'opp']].values.tolist()[:8])
            d = d.drop(lost.index)
            host = ['Pakistan' if c == 'United Arab Emirates' and '2009-03' <= x < '2020' else c for c, x in zip(d['at'], d.date)]
            d['where'] = ['home' if t == h else 'away' if o == h else 'neutral' for t, o, h in zip(d.team, d.opp, host)]
            t = d[d['where'] == 'away'].drop_duplicates(['team', 'at', 'date'])[['team', 'at', 'date']].sort_values(['team', 'at', 'date'])
            day = pd.to_datetime(t.date)
            t['tour'] = ((t.team != t.team.shift()) | (t['at'] != t['at'].shift()) | (day.diff().dt.days > GAP)).cumsum()
            d = d.merge(t, on=['team', 'at', 'date'], how='left')
            d['tour'] = d.tour.where(d['where'] == 'away').fillna(0).astype(int)
            d['R'], d['K'] = (d.runs, d.outs) if role == 'bat' else (d.conc, d.wkts)
            d['balls'] = d.balls if role == 'bowl' else 0
            d = d['mk date pid team opp at where tour inn place R K balls'.split()].sort_values(['date', 'mk', 'inn', 'place'], kind='stable').reset_index(drop=True)
            d.to_parquet(OUT / f'{fmt}_{role}.parquet')
            print(fmt, role, len(d), 'matches', d.mk.nunique(), 'tours', d.tour.nunique() - 1, d['where'].value_counts().to_dict())
            if role == 'bat': print(d[d['where'] == 'away'].drop_duplicates('tour')['at'].value_counts().to_dict(), '| neutral at', d[d['where'] == 'neutral'].drop_duplicates('mk')['at'].value_counts().to_dict())


if __name__ == '__main__':
    main()
