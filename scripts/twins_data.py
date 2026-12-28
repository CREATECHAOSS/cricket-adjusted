"""Every Test and ODI innings and spell since 1877, and what the ball-by-ball files add from 2001, for Cricket Twins (scripts/twins.py).

    python scripts/heavy.py scripts/twins_data.py        # writes raw/twins/*.parquet (not published), about two minutes

Scorecards come from the archives in raw/historical/ (to March 2024; not published) and from the balls themselves after that; men are joined across the two by
lines of a scorecard that only one man has (hist_tests.link_ids). Matches between the twelve full members only.
Rows are one man in one match: `bat[k]` and `bowl[k]` hold sums, so a trait at any date, or over any half of his matches, is a sum of rows.
"""
import csv
import zipfile

import numpy as np
import pandas as pd

import hist_odi
import hist_tests
from cricsheet_io import FULL_MEMBERS
from every_ball import BOWLERS, root

ROOT = hist_tests.Path(__file__).resolve().parent.parent
OUT = root() / 'twins'
HOW = {'bowled': 'bowled', 'lbw': 'lbw', 'caught': 'caught', 'caught and bowled': 'caught', 'stumping': 'stumped', 'stumped': 'stumped', 'run out': 'runout'}
NOT_OUT = ('not out', 'retired not out')
ALIAS = {'U.A.E.': 'United Arab Emirates', **getattr(hist_odi, 'TEAM_ALIAS', {})}
FILES = {'test': ('archive (2).zip', 'test', 'Match Start Date', 'TEST'), 'odi': ('archive (3).zip', 'odi', 'Match Date', 'ODI')}


def cards(fmt):
    """Matches, batting lines and bowling lines of the scorecard archive."""
    z, pre, day, _ = FILES[fmt]
    z = zipfile.ZipFile(root() / 'historical' / z)
    M, B, W = (pd.read_csv(z.open(f'{pre}_{f}.csv')) for f in ('Matches_Data', 'Batting_Card', 'Bowling_Card'))
    M = M.dropna(subset=[day])
    key = lambda s: 'k:' + s.astype(int).astype(str)
    m = pd.DataFrame(dict(key=key(M['Match ID']), date=M[day].str[:10], t1=M['Team1 Name'].replace(ALIAS), t2=M['Team2 Name'].replace(ALIAS)))
    B = B[B.batsman.notna() & B.runs.notna() & (B.wicketType != 'DNB')].drop_duplicates()
    W = W[W['bowler id'].notna() & W.balls.notna()].drop_duplicates()
    b = pd.DataFrame(dict(mk=key(B['Match ID']), pid=key(B.batsman), team=B.team.replace(ALIAS), inn=B.innings.astype(int), runs=B.runs.astype(int), balls=B.balls,
                          f4=B.fours, f6=B.sixes, how=np.where(B.wicketType.isin(NOT_OUT), 'no', B.wicketType.map(HOW).fillna('other'))))
    w = pd.DataFrame(dict(mk=key(W['Match ID']), pid=key(W['bowler id']), team=W.team.replace(ALIAS), inn=W.innings.astype(int), balls=W.balls.astype(float),
                          conc=W.conceded.astype(int), wkts=W.wickets.astype(int), maid=W.maidens))
    b, w = b.drop_duplicates(['mk', 'inn', 'pid']), w.drop_duplicates(['mk', 'inn', 'pid'])
    return m, b, w


def balls(fmt):
    d = pd.read_parquet(root() / 'every_ball' / f'{FILES[fmt][3]}.parquet',
                        columns=['mid', 'date', 'inn', 'bat', 'bowl', 'over', 'striker', 'non', 'bowler', 'striker_id', 'non_id', 'bowler_id', 'runs', 'extras', 'byes', 'wide', 'nb', 'kind', 'out'])
    d['mk'], d['inn'] = 'c:' + d.mid, d.inn + 1
    for k in ('striker_id', 'non_id', 'bowler_id'):
        d[k] = 'c:' + d[k]
    return d


def cards_from(d):
    """The same three tables out of the balls."""
    m = d.groupby('mk', sort=False).agg(date=('date', 'first'), t1=('bat', 'first'), t2=('bowl', 'first')).reset_index().rename(columns=dict(mk='key'))
    d = d.assign(i=np.arange(len(d)), faced=~d.wide, four=d.runs == 4, six=d.runs == 6, legal=~(d.wide | d.nb), conc=d.runs + d.extras - d.byes, wk=d.kind.isin(BOWLERS))
    g = d.groupby(['mk', 'inn', 'striker_id'], sort=False).agg(team=('bat', 'first'), runs=('runs', 'sum'), balls=('faced', 'sum'), f4=('four', 'sum'), f6=('six', 'sum'))
    seen = pd.concat([d[['mk', 'inn', 'bat', 'i']].assign(pid=d.striker_id), d[['mk', 'inn', 'bat', 'i']].assign(pid=d.non_id, i=d.i + .5)]).groupby(['mk', 'inn', 'pid'], sort=False).agg(team=('bat', 'first'), i=('i', 'min'))
    b = seen.join(g[['runs', 'balls', 'f4', 'f6']].rename_axis(['mk', 'inn', 'pid'])).fillna(dict(runs=0, balls=0, f4=0, f6=0)).sort_values('i').drop(columns='i')
    o = d[d.kind != '']
    o = pd.DataFrame(dict(mk=o.mk, inn=o.inn, pid=np.where(o.out == o.striker, o.striker_id, o.non_id), how=o.kind.map(HOW).fillna('other'))).drop_duplicates(['mk', 'inn', 'pid'])
    b = b.join(o.set_index(['mk', 'inn', 'pid']).how).reset_index()
    b['how'] = b.how.fillna('no')
    over = d.groupby(['mk', 'inn', 'over', 'bowler_id'], sort=False).agg(n=('legal', 'sum'), c=('conc', 'sum')).reset_index()
    over = over.assign(maid=(over.n >= 6) & (over.c == 0)).groupby(['mk', 'inn', 'bowler_id']).maid.sum()
    w = d.groupby(['mk', 'inn', 'bowler_id'], sort=False).agg(team=('bowl', 'first'), balls=('legal', 'sum'), conc=('conc', 'sum'), wkts=('wk', 'sum')).join(over)
    w = w.rename_axis(['mk', 'inn', 'pid']).reset_index()
    return m, b, w


def pair(km, cm):
    idx = {}
    for r in km.itertuples():
        idx.setdefault((r.date, frozenset((r.t1, r.t2))), []).append(r.key)
    day = lambda s, j: str(np.datetime64(s) + j)
    out = {}
    for r in cm.itertuples():
        for j in (0, -1, 1):
            hit = idx.get((day(r.date, j), frozenset((r.t1, r.t2))), [])
            if len(hit) == 1 and hit[0] not in out.values():
                out[r.key] = hit[0]
                break
    return out


def kinds():
    """Cricsheet id -> pace or spin."""
    with open(ROOT / 'data' / 'bowler_styles.csv', encoding='utf-8', newline='') as f:
        return {'c:' + r['cricsheet_id']: r['style'] for r in csv.DictReader(f)}



def ball_layer(d, fmt):
    """For each man in each match: runs, dots, boundaries and wickets off chosen balls, less what is usual then (his own year and the four before
    it, by balls faced, over and kind of bowling)."""
    d = d[~d.wide].copy()
    year = d.date.str[:4].astype(int)
    d['spin'] = d.bowler_id.map(kinds()).map({'Pace': 0, 'Spin': 1}).fillna(2).astype(int)
    d['faced'] = d.groupby(['mk', 'inn', 'striker_id'], sort=False).cumcount()
    d['wk'], d['dot'], d['four'], d['run'] = d.kind.isin(BOWLERS) * 1., (d.runs == 0) * 1., (d.runs >= 4) * 1., ((d.runs == 2) | (d.runs == 3)) * 1.
    start = np.digitize(d.faced, (10, 20, 40, 80))
    phase = np.digitize(d.over, (20, 40, 80) if fmt == 'test' else (10, 25, 40))
    cell = pd.Series(start * 100 + phase * 10 + d.spin, index=d.index)
    what = ('runs', 'wk', 'dot', 'four', 'run')
    t = d.assign(c=cell, y=year, n=1.).groupby(['c', 'y'])[[*what, 'n']].sum()
    t = t.unstack('y', fill_value=0).stack('y', future_stack=True).fillna(0).sort_index()
    t = t.groupby(level='c').rolling(5, min_periods=1).sum().droplevel(0)
    look = pd.MultiIndex.from_arrays([cell, year])
    par = t[list(what)].div(t.n, axis=0).loc[look].to_numpy()
    e = d[list(what)].to_numpy(float) - par
    f, sp, ov = d.faced.to_numpy(), d.spin.to_numpy(), d.over.to_numpy()
    new, late = (ov < 20, ov >= 80) if fmt == 'test' else (ov < 10, ov >= 40)
    one = np.ones(len(d), bool)
    sets = dict(bat=dict(rate=(0, one), dots=(2, one), fours=(3, one), twos=(4, one), early=(0, f < 20), later=(0, f >= 40), edge=(1, f < 20), settled=(1, f >= 40), spin=(0, sp == 1), pace=(0, sp == 0),
                         spinout=(1, sp == 1), paceout=(1, sp == 0)),
                bowl=dict(dots=(2, one), fours=(3, one), new=(1, new), old=(1, ~new), newrun=(0, new), late=(0, late), tail=(1, f >= 40), fresh=(1, f < 20)))
    out = {}
    for job, who in (('bat', 'striker_id'), ('bowl', 'bowler_id')):
        x = {}
        for k, (j, on) in sets[job].items():
            x[f'b_{k}'], x[f'n_{k}'] = np.where(on, e[:, j], 0), on * 1.
        x = pd.DataFrame(x, index=d.index)
        out[job] = x.groupby([d.mk, d[who]], sort=False).sum().rename_axis(['mk', 'pid'])
    return out


def build(fmt):
    km, kb, kw = cards(fmt)
    d = balls(fmt)
    cm, cb, cw = cards_from(d)
    pairs = pair(km, cm)
    num = lambda x, outs: x.assign(outs=(x.how != 'no') * 1) if outs else x
    per = lambda x, cols: x.groupby(['mk', 'inn', 'pid'], as_index=False)[cols].sum()
    link, agree = hist_tests.link_ids(pairs, per(num(kb, 1), ['runs', 'balls', 'outs']), per(kw, ['balls', 'conc', 'wkts']), per(num(cb, 1), ['runs', 'balls', 'outs']), per(cw, ['balls', 'conc', 'wkts']))
    new = cm[(cm.date > km.date.max()) & ~cm.key.isin(pairs)]
    who = lambda s: s.map(lambda p: link.get(p, p))
    B = pd.concat([kb, cb[cb.mk.isin(set(new.key))].assign(pid=lambda x: who(x.pid))], ignore_index=True)
    W = pd.concat([kw, cw[cw.mk.isin(set(new.key))].assign(pid=lambda x: who(x.pid))], ignore_index=True)
    M = pd.concat([km, new], ignore_index=True)
    M = M[M.t1.isin(FULL_MEMBERS) & M.t2.isin(FULL_MEMBERS)].sort_values(['date', 'key']).reset_index(drop=True)
    B, W = B[B.mk.isin(set(M.key))].copy(), W[W.mk.isin(set(M.key))].copy()
    print(fmt, 'matches', len(M), 'paired', len(pairs), 'linked men', len(link), 'lines agreeing', agree, 'after the archive', len(new), M.date.max())
    layer = ball_layer(d, fmt)
    for x in layer.values():
        x.index = pd.MultiIndex.from_arrays([x.index.get_level_values(0).map(lambda k: pairs.get(k, k)), who(x.index.get_level_values(1).to_series()).to_numpy()], names=['mk', 'pid'])
    B['pos'] = B.groupby(['mk', 'inn', 'team'], sort=False).cumcount() + 1
    W['nth'] = W.groupby(['mk', 'inn', 'team'], sort=False).cumcount() + 1
    OUT.mkdir(exist_ok=True, parents=True)
    M.to_parquet(OUT / f'{fmt}_m.parquet'), B.to_parquet(OUT / f'{fmt}_b.parquet'), W.to_parquet(OUT / f'{fmt}_w.parquet')
    for k, x in layer.items():
        x[~x.index.duplicated()].astype('float32').reset_index().to_parquet(OUT / f'{fmt}_ball_{k}.parquet')
    pd.Series(link).rename_axis('c').rename('k').reset_index().to_parquet(OUT / f'{fmt}_link.parquet')


if __name__ == '__main__':
    for fmt in FILES:
        build(fmt)
