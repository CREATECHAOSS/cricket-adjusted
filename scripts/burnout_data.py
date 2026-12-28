"""Burnout, the tables: every bowler's and batter's day's work in every match on file, across formats and leagues.

    python scripts/heavy.py --need 2 scripts/burnout_data.py       # writes .refresh/burnout/{work,sides}.parquet (git-ignored)

work: one row a man a match innings side. bowled, conc (runs off the bat, wides and no-balls), wk (his wickets), and what the OTHER bowlers in the
match gave away over the same stages of an innings (par_c, par_w a ball), so a dead pitch isn't held against him. No later match is used.
Only cricket on file counts: men's Tests, ODIs, T20Is between full members and 11 T20 leagues. Domestic first-class and 50-over cricket is unseen.
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from every_ball import BOWLERS, GROUPS, root  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.refresh' / 'burnout'
COLS = 'mid date inn bat bowl over striker_id non_id bowler_id runs extras byes wide nb kind'.split()
STAGE = {'TEST': [10, 30, 50, 80], 'ODI': [10, 25, 40], 'T20': [6, 11, 16]}


def one(comp, fmt):
    d = pd.read_parquet(root() / 'every_ball' / f'{comp}.parquet', columns=COLS)
    d['ball'] = (~d.wide).astype('int32')
    d['c'] = d.runs + d.extras - d.byes
    d['w'] = d.kind.isin(BOWLERS).astype('int32')
    d['stage'] = np.searchsorted(STAGE[fmt], d.over, side='right') + 5 * (d.inn if fmt != 'TEST' else 0)
    d['day'] = pd.to_datetime(d.date) + pd.to_timedelta(np.minimum(d.inn, 3) if fmt == 'TEST' else 0, unit='D')      # a Test innings a day, roughly
    g = d.groupby(['mid', 'stage'])[['ball', 'c', 'w']].sum()
    b = d.groupby(['mid', 'stage', 'bowler_id'], as_index=False).agg(ball=('ball', 'sum'), c=('c', 'sum'), w=('w', 'sum'))
    b = b.join(g, on=['mid', 'stage'], rsuffix='_all')
    year = d.groupby('mid').date.first().str[:4].astype(int)
    b['year'] = b.mid.map(year)
    norm = b.groupby(['year', 'stage'])[['ball', 'c', 'w']].transform('sum')     # that season's going rate steadies a stage few others bowled in
    other, k = b.ball_all - b.ball, 60
    b['par_c'] = b.ball * (b.c_all - b.c + k * norm.c / norm.ball) / (other + k)
    b['par_w'] = b.ball * (b.w_all - b.w + k * norm.w / norm.ball) / (other + k)
    form = b.groupby(['mid', 'bowler_id'])[['c', 'w', 'par_c', 'par_w']].sum()
    bowl = d.groupby(['mid', 'bowler_id', 'day'], as_index=False).agg(bowled=('ball', 'sum'), side=('bowl', 'first'))
    faced = pd.concat([d.groupby(['mid', 'striker_id', 'day'], as_index=False).agg(faced=('ball', 'sum'), made=('runs', 'sum'), side=('bat', 'first')).rename(columns={'striker_id': 'pid'}),
                       d.groupby(['mid', 'non_id', 'day'], as_index=False).agg(side=('bat', 'first')).rename(columns={'non_id': 'pid'})])
    faced = faced.groupby(['mid', 'pid', 'day'], as_index=False).agg(faced=('faced', 'sum'), made=('made', 'sum'), side=('side', 'first'))
    x = bowl.rename(columns={'bowler_id': 'pid'}).merge(faced, on=['mid', 'pid', 'day'], how='outer', suffixes=('', '_b'))
    x['side'] = x.side.fillna(x.side_b)
    x = x.drop(columns='side_b').join(form, on=['mid', 'pid'])
    x['comp'], x['fmt'], x['start'] = comp, fmt, x.mid.map(pd.to_datetime(d.groupby('mid').date.first()))
    s = d.groupby('mid').agg(start=('date', 'first'), a=('bat', 'first'), b=('bowl', 'first')).reset_index()
    s['comp'], s['fmt'], s['start'] = comp, fmt, pd.to_datetime(s.start)
    return x, s


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    got = [one(c, f) for f, cs in GROUPS.items() for c in cs]
    x, s = (pd.concat([g[i] for g in got], ignore_index=True) for i in (0, 1))
    x[['bowled', 'faced', 'made']] = x[['bowled', 'faced', 'made']].fillna(0).astype(int)
    x.sort_values(['pid', 'day', 'mid']).to_parquet(OUT / 'work.parquet')
    s = pd.concat([s.rename(columns={'a': 'side'}).drop(columns='b'), s.rename(columns={'b': 'side'}).drop(columns='a')])
    s.sort_values(['side', 'start']).to_parquet(OUT / 'sides.parquet')
    print(len(x), 'rows', x.pid.nunique(), 'men', x.start.min().date(), 'to', x.start.max().date())
    b = x.drop_duplicates(['mid', 'pid'])[lambda r: r.par_c.notna()]
    print((b.groupby(['fmt', b.start.dt.year // 5 * 5]).agg(men=('pid', 'nunique'), rows=('mid', 'size'), c=('c', 'sum'), par=('par_c', 'sum'), w=('w', 'sum'), pw=('par_w', 'sum'))).round(0))


if __name__ == '__main__':
    main()
