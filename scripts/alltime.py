"""All-time era-adjusted Test batting.

Inputs
- data/baselines/test_batting_2019.csv: career batting for every Test player, in the layout of the Cricinfo Statsguru
  export, covering Tests up to the 2019 Boxing Day Test (verified: S Smith 130 inns / 7164 runs; see freeze_baselines.py).
- inns.parquet: innings built from Cricsheet ball-by-ball Tests; every innings dated
  2020 or later is added on top of the 2019 careers.

Method
1. Each career's runs and dismissals before 2020 are spread evenly over the years of its span;
   innings from 2020 on are placed in their real year.
2. Era runs-per-wicket for year Y = all runs / all dismissals placed in Y, smoothed over a
   5-year window centred on Y. Years with no Tests (wars) take no weight.
3. A batter's era par = the era runs-per-wicket of their years, weighted by their own innings.
4. Era-adjusted average = average x (all-time runs-per-wicket / their era par).

    python scripts/alltime.py data/baselines/test_batting_2019.csv scratch/inns.parquet data/tests
"""
import pandas as pd, numpy as np, json, sys, re
csv, inns_path, out = sys.argv[1], sys.argv[2], sys.argv[3]

c = pd.read_csv(csv, encoding='utf-8')
c['name'] = c.Player.str.replace('\xa0', ' ').str.replace(r'\s*\(.*\)\s*$', '', regex=True).str.strip()
c['teams'] = c.Player.str.extract(r'\((.*)\)')[0].str.replace('ICC/', '', regex=False)
c['start'] = c.Span.str[:4].astype(int)
c['end'] = c.Span.str[-4:].astype(int)
for col in ['Mat', 'Inn', 'NO', 'Runs', '100', '50', '0']:
    c[col] = pd.to_numeric(c[col], errors='coerce').fillna(0).astype(int)
c['HSn'] = pd.to_numeric(c.HS.astype(str).str.replace('*', '', regex=False), errors='coerce').fillna(0).astype(int)
c['outs'] = c.Inn - c.NO
c = c.rename(columns={'100': 'c100', '50': 'c50', '0': 'c0'})
c['pid'] = c['Player Profile'].str.extract(r'player/(\d+)')[0]

# --- modern innings (2020+) ------------------------------------------------------------
i = pd.read_parquet(inns_path)
i['year'] = i.date.str[:4].astype(int)
post = i[i.year >= 2020].copy()
TEAM_ABBR = {'India': 'INDIA', 'Australia': 'AUS', 'England': 'ENG', 'South Africa': 'SA', 'New Zealand': 'NZ',
             'Pakistan': 'PAK', 'Sri Lanka': 'SL', 'West Indies': 'WI', 'Bangladesh': 'BDESH', 'Zimbabwe': 'ZIM',
             'Afghanistan': 'AFG', 'Ireland': 'IRE'}
post['team'] = post.bat_team.map(TEAM_ABBR).fillna(post.bat_team)
# match post-2019 players to careers: same name and a team in common, careers live into 2017+
c_recent = c[c.end >= 2016]
key = {}
for r in c_recent.itertuples():
    for t in str(r.teams).split('/'):
        key[(r.name, t)] = r.Index
post['cidx'] = [key.get((n, t)) for n, t in zip(post.batter, post.team)]

# per-year placement: pre-2020 spread evenly
year_runs, year_outs, year_inns = {}, {}, {}
player_year_inns = []  # (cidx/newkey, year, inns)
def add(y, r, o, n):
    year_runs[y] = year_runs.get(y, 0) + r
    year_outs[y] = year_outs.get(y, 0) + o
    year_inns[y] = year_inns.get(y, 0) + n

# years in which Tests were actually played (from career spans would include wars): use a list
no_test_years = set(range(1915, 1920)) | set(range(1940, 1946))  # world wars: no Tests
for r in c.itertuples():
    yrs = [y for y in range(r.start, min(r.end, 2019) + 1) if y not in no_test_years] or [r.start]
    n = len(yrs)
    for y in yrs:
        add(y, r.Runs / n, r.outs / n, r.Inn / n)
        player_year_inns.append((('c', r.Index), y, r.Inn / n))
pg = post.groupby(['cidx', 'batter', 'team', 'year'], dropna=False).agg(runs=('runs', 'sum'), outs=('out', 'sum'), inns=('runs', 'size')).reset_index()
for r in pg.itertuples():
    add(r.year, r.runs, r.outs, r.inns)
    k = ('c', int(r.cidx)) if pd.notna(r.cidx) else ('n', r.batter, r.team)
    player_year_inns.append((k, r.year, r.inns))

years = sorted(year_runs)
era = pd.DataFrame({'year': years, 'runs': [year_runs[y] for y in years], 'outs': [year_outs[y] for y in years],
                    'inns': [year_inns[y] for y in years]})
era['rpw_raw'] = era.runs / era.outs
# 5-year centred smoothing (sums, so busy years count more)
era['rpw'] = era.runs.rolling(5, center=True, min_periods=1).sum() / era.outs.rolling(5, center=True, min_periods=1).sum()
ALL_RPW = era.runs.sum() / era.outs.sum()
era_map = dict(zip(era.year, era.rpw))

piy = pd.DataFrame(player_year_inns, columns=['k', 'year', 'inns'])
piy['rpw'] = piy.year.map(era_map)
par = piy.groupby('k').apply(lambda g: np.average(g.rpw, weights=g.inns) if g.inns.sum() > 0 else np.nan, include_groups=False)

# --- assemble careers ---------------------------------------------------------------------
rows = []
post_by = post.groupby('cidx', dropna=True)
post_new = post[post.cidx.isna()].groupby(['batter', 'team'])
def stats_from_post(g):
    mats = g.mid.nunique(); inn = len(g); outs = int(g.out.sum()); runs = int(g.runs.sum())
    hs_row = g.sort_values(['runs', 'out'], ascending=[False, True]).iloc[0]
    return dict(Mat=mats, Inn=inn, outs=outs, Runs=runs, h100=int((g.runs >= 100).sum()),
                h50=int(((g.runs >= 50) & (g.runs < 100)).sum()), d0=int(((g.runs == 0) & (g.out == 1)).sum()),
                hs=int(hs_row.runs), hs_no=int(hs_row.out == 0), last=int(g.year.max()), first=int(g.year.min()))
for r in c.itertuples():
    d = dict(name=r.name, teams=r.teams, first=r.start, last=r.end, Mat=r.Mat, Inn=r.Inn, outs=r.outs, Runs=r.Runs,
             h100=r.c100, h50=r.c50, d0=r.c0, hs=r.HSn, hs_no=int('*' in str(r.HS)), extended=0)
    if r.Index in post_by.groups:
        p = stats_from_post(post_by.get_group(r.Index))
        for f in ['Mat', 'Inn', 'outs', 'Runs', 'h100', 'h50', 'd0']:
            d[f] += p[f]
        if p['hs'] > d['hs']:
            d['hs'], d['hs_no'] = p['hs'], p['hs_no']
        d['last'] = p['last']; d['extended'] = 1
    d['par'] = par.get(('c', r.Index), np.nan)
    rows.append(d)
for (b, t), g in post_new:
    p = stats_from_post(g)
    d = dict(name=b, teams=t, extended=1, **{k: p[k] for k in ['first', 'last', 'Mat', 'Inn', 'outs', 'Runs', 'h100', 'h50', 'd0', 'hs', 'hs_no']})
    d['par'] = par.get(('n', b, t), np.nan)
    rows.append(d)
df = pd.DataFrame(rows)
df = df[df.Inn > 0]
df['avg'] = np.where(df.outs > 0, df.Runs / df.outs.replace(0, np.nan), np.nan)
df['adj_avg'] = df.avg * ALL_RPW / df.par
df['era_index'] = 100 * df.avg / df.par           # 100 = an average Test player of their era
df['adj_runs'] = df.Runs * ALL_RPW / df.par
df['hs_txt'] = df.hs.astype(str) + np.where(df.hs_no == 1, '*', '')
df['span'] = df['first'].astype(str) + '–' + df['last'].astype(str)
df['decade'] = ((df['first'] + df['last']) // 2 // 10 * 10).astype(int)
df = df.sort_values('adj_avg', ascending=False)

TEAM_NAMES = {'INDIA': 'India', 'AUS': 'Australia', 'ENG': 'England', 'SA': 'South Africa', 'NZ': 'New Zealand',
              'PAK': 'Pakistan', 'SL': 'Sri Lanka', 'WI': 'West Indies', 'BDESH': 'Bangladesh', 'ZIM': 'Zimbabwe',
              'AFG': 'Afghanistan', 'IRE': 'Ireland'}
df['team'] = df.teams.map(lambda s: '/'.join(TEAM_NAMES.get(t, t) for t in str(s).split('/') if t != 'ICC'))

keep = df[df.Inn >= 20].copy()
code = open(__file__, encoding='utf-8').read()
out_rows = []
for r in keep.itertuples():
    out_rows.append(dict(player=r.name, team=r.team, span=r.span, first=int(r.first), last=int(r.last), decade=int(r.decade),
                         mat=int(r.Mat), inns=int(r.Inn), not_outs=int(r.Inn - r.outs), runs=int(r.Runs), hs=r.hs_txt,
                         hundreds=int(r.h100), fifties=int(r.h50), ducks=int(r.d0),
                         avg=round(r.avg, 2) if pd.notna(r.avg) else None,
                         era_par=round(r.par, 2), adj_avg=round(r.adj_avg, 2) if pd.notna(r.adj_avg) else None,
                         era_index=round(r.era_index, 1) if pd.notna(r.era_index) else None,
                         adj_runs=int(round(r.adj_runs)), through_2025=int(r.extended)))
meta = [dict(label='alltime.py', value=code, type='code', lang='python'),
        dict(label='Input', value='Cricinfo Statsguru career Test batting (all players, Tests to Dec 2019) + Cricsheet ball-by-ball Tests from 2020 to ' + str(i.date.max())),
        dict(label='All-time runs per wicket', value=round(ALL_RPW, 2)),
        dict(label='Qualification', value='20+ innings')]
json.dump(dict(rows=out_rows, meta=meta), open(out + '/alltime_batting.json', 'w'))
era_rows = [dict(year=int(r.year), runs_per_wicket=round(r.rpw, 2), raw=round(r.rpw_raw, 2)) for r in era.itertuples()]
json.dump(dict(rows=era_rows, meta=meta[:2] + [meta[2]]), open(out + '/era_par.json', 'w'))
print('ALL_RPW', ALL_RPW, len(out_rows))
print(keep[keep.Inn >= 50][['name', 'team', 'span', 'Inn', 'Runs', 'avg', 'par', 'adj_avg', 'era_index']].head(30).to_string())
print(era[(era.year % 10 == 0)][['year', 'rpw_raw', 'rpw']].to_string())
