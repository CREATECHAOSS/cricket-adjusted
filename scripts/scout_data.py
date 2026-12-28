"""The Scout: every newcomer as he stood on 1 January of each year, from what was on file by then, and what he did in the next five years.

    python scripts/heavy.py scripts/selectors_data.py     # first: .refresh/selectors/ (git-ignored), about a minute
    from scout_data import stands
    d = stands()                                          # one row a man a year

Two groups, because of what is known about ages. Birth dates on file come from the archive of Test and ODI players, so for a man who has only
played leagues having one gives away that he was capped later (61% of those capped later have one, 5% of the rest). So:
  capped   men first capped in a Test or an ODI in the three years before. Ages are used: 97% or more are known whether or not he lasted.
  league   men first seen in a T20 league in the three years before, not yet capped. No ages, and none are guessed. A man seen in a league's
           first season on file is left out: he may have been playing for years.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from cricsheet_io import FULL_MEMBERS

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / '.refresh' / 'selectors'
LONG = ('TEST', 'ODI')
SD = dict(TEST=(52, 65), ODI=(19, 22), T20I=(10.6, 11.8), LEAGUE=(10.6, 11.8))      # one match's spread in runs, batting and bowling
WINDOW, NEW, EST, TOP = 5, 3, 30, 20       # years ahead, years since he was first seen, internationals to be established, places at the top
GOOD = 15                                  # internationals he must play in those years before anyone says how good he was
PRIOR = 15                                 # matches of nothing added to a record before it is read


def load(full=True):
    """full: international matches for the twelve full members only. False is the first scoring, which counted associates' ODIs by mistake."""
    a, p, who = (pd.read_parquet(SRC / f'{n}.parquet') for n in ('apps', 'perf', 'people'))
    a = a.drop_duplicates(['fmt', 'comp', 'date', 'pid'])
    if full:
        a, p = (d[(d.fmt == 'LEAGUE') | d.team.isin(FULL_MEMBERS)].reset_index(drop=True) for d in (a, p))
    for d in (a, p):
        d['t'] = pd.to_datetime(d.date)
        d['day'] = d.t.dt.year + (d.t.dt.dayofyear - 1) / 366
    who = who.set_index('pid')
    b = pd.to_datetime(who.born)
    who['b'] = b.dt.year + (b.dt.dayofyear - 1) / 366
    return a, p, who


def outcomes(a, p, y):
    """In the five years from 1 January y: internationals played, and whether he was one of the 20 best batters or bowlers in a format."""
    x = a[(a.fmt != 'LEAGUE') & (a.day >= y) & (a.day < y + WINDOW)].groupby('pid').size()
    v = p[(p.fmt != 'LEAGUE') & (p.day >= y) & (p.day < y + WINDOW)].groupby(['fmt', 'pid'])[['bat', 'bowl']].sum()
    top = set()
    for k in ('bat', 'bowl'):
        r = v[k].groupby('fmt').rank(ascending=False)
        top |= set(v.index[(r <= TOP) & (v[k] > 0)].get_level_values('pid'))
    z = p[(p.fmt != 'LEAGUE') & (p.day >= y) & (p.day < y + WINDOW)]
    rate = {}
    for i, k in enumerate(('bat', 'bowl')):                             # a match, in spreads of that format, pulled towards nothing
        g = (z[k] / z.fmt.map(lambda f: SD[f][i])).groupby(z.pid).agg(['sum', 'count'])
        rate[k] = g['sum'] / (g['count'] + PRIOR)
    rate = pd.DataFrame(rate).max(axis=1)
    rate = rate[rate.index.map(x).fillna(0) >= GOOD]
    return x, top, set(rate.index[rate >= rate.quantile(.75)])        # and among all who played 15, whether he was in the best quarter a match


def stand(a, p, who, y, group, last=None):
    """The rows of one group on 1 January y (or any decimal date)."""
    a0, p0 = a[a.day < y], p[p.day < y]
    ints = a0[a0.fmt != 'LEAGUE']
    cap = ints.groupby('pid').day.min()
    long = ints[ints.fmt.isin(LONG)].groupby('pid').day.min()
    if group == 'capped':
        ids = long.index[long >= y - NEW]
    else:
        lg = a0[a0.fmt == 'LEAGUE']
        opened = a[a.fmt == 'LEAGUE'].groupby('comp').day.min()
        f = lg.sort_values('day').drop_duplicates('pid').set_index('pid')
        ok = (f.day >= y - NEW) & (f.day - f.comp.map(opened) > .6) & ~f.index.isin(cap.index)
        ids = f.index[ok]
    a1, p1 = a0[a0.pid.isin(ids)], p0[p0.pid.isin(ids)]
    d = pd.DataFrame(index=pd.Index(ids, name='pid'))
    n = a1.groupby(['pid', 'fmt']).size().unstack(fill_value=0).reindex(columns=list(SD), fill_value=0).reindex(ids, fill_value=0)
    d['ints'], d['long'], d['t20i'], d['lg'] = n.TEST + n.ODI + n.T20I, n.TEST + n.ODI, n.T20I, n.LEAGUE
    d['year1'] = a1[(a1.day >= y - 1) & ((a1.fmt != 'LEAGUE') | (group == 'league'))].groupby('pid').size().reindex(ids, fill_value=0)
    d['formats'] = (n[['TEST', 'ODI', 'T20I']] > 0).sum(axis=1)
    d['since'] = y - (long if group == 'capped' else a1.groupby('pid').day.min()).reindex(ids)
    d['comps'] = a1[a1.fmt == 'LEAGUE'].groupby('pid').comp.nunique().reindex(ids, fill_value=0)
    d['ipl'] = d.index.isin(a1[a1.comp == 'IPL'].pid).astype(float)
    s = p1.assign(zb=p1.bat / p1.fmt.map(lambda f: SD[f][0]), zw=p1.bowl / p1.fmt.map(lambda f: SD[f][1]))
    s['kind'] = np.where(s.fmt.isin(LONG), 'long', 't20')
    for k in ('long', 't20'):
        g = s[s.kind == k].groupby('pid')[['zb', 'zw']].agg(['sum', 'count']).reindex(ids).fillna(0)
        for z in ('zb', 'zw'):
            d[f'{z}_{k}'] = g[z, 'sum'] / (g[z, 'count'] + PRIOR)
    tot = p1.groupby('pid')[['runs', 'wkts', 'faced', 'balls']].sum().reindex(ids).fillna(0)
    d['faced'], d['balls'], d['runs'], d['wkts'] = tot.faced, tot.balls, tot.runs, tot.wkts
    team = (ints if group == 'capped' else a0[a0.fmt == 'LEAGUE'])
    d['team'] = team[team.pid.isin(ids)].sort_values('day').drop_duplicates('pid', keep='last').set_index('pid').team.reindex(ids)
    if group == 'capped':                                            # chances to play: internationals his country had in the last year, and his share
        m = ints[ints.day >= y - 1].drop_duplicates(['fmt', 'date', 'team']).groupby('team').size()
        d['fixtures'] = d.team.map(m).fillna(0)
        d['share'] = d.year1 / d.fixtures.clip(lower=1)
    d['age'] = y - who.b.reindex(ids)
    if last is None or y + WINDOW <= last + .05:                       # the files stop ten days short of the end of 2026
        x, top, good = outcomes(a, p, y)
        d['next'] = x.reindex(ids, fill_value=0)
        d['est'] = (d.next >= EST).astype(int)
        d['star'] = ((d.next >= EST) & d.index.isin(top)).astype(int)
        d['good'] = np.where(d.next >= GOOD, d.index.isin(good), np.nan)
        d['picked'] = (d.next >= 5).astype(int)
    d['name'], d['y'], d['group'] = who.name.reindex(ids), y, group
    return d.reset_index()


def stands(group, years, src=None):
    a, p, who = src or load()
    last = a.day.max()
    return pd.concat([stand(a, p, who, y, group, last) for y in years], ignore_index=True)
