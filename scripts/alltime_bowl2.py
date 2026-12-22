"""All-time era-adjusted Test bowling: every bowler with 50+ Test wickets.

Input
- data/baselines/test_bowling_50w.csv: Cricinfo Statsguru 'wickets >= 50' bowling list (436 bowlers), read by OCR from three
  saved pages, every row checked (runs / wickets had to match the printed average). 5w/10w are kept only where OCR read them
  cleanly. The figures run to the last Test before 9 December 2026 (freeze_baselines.py).
- balls.parquet (parse.py): every Cricsheet Test from 9 December 2026 on is added to those careers.
- hist_tests_careers.json and hist_tests_box.json (hist_tests.py): the full record of a bowler who passes 50 wickets later.
- era_par.json: Test runs per wicket by year (made by alltime.py).

Method
1. Each career is spread evenly over the years of its span (world-war years skipped).
2. Era par = era runs-per-wicket over those years. Era-adjusted average = average x (all-time par / era par).
3. Era index = 100 x era par / average. 100 = a wicket cost what it cost an average Test side then.
Note: bowling averages include wides and no-balls, the par doesn't, so bowlers after about 1980 look
about one run per wicket worse than they are; rankings within an era are unaffected.

    python scripts/alltime_bowl2.py data/baselines/test_bowling_50w.csv scratch/balls.parquet data/tests
"""
import csv
import json
import re
import sys

import pandas as pd

base_path, balls_path, out = sys.argv[1:4]
BASELINE_THROUGH = '2026-12-08'                   # freeze_baselines.BOWLING_THROUGH
ALL_RPW = 30.12205270457697
BOWLER_KINDS = {'bowled', 'caught', 'lbw', 'stumped', 'caught and bowled', 'hit wicket'}
NO_TEST = set(range(1915, 1920)) | set(range(1940, 1946))
era = {r['year']: r['runs_per_wicket'] for r in json.load(open(out + '/era_par.json', encoding='utf-8'))['rows']}

rows = []
with open(base_path, encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f):
        for k in ('first', 'last', 'mat', 'balls', 'runs', 'wkts', 'five_w', 'ten_w'):
            r[k] = int(r[k]) if r[k] else None
        rows.append(r)


def better(a, b):
    """The better of two innings figures, '6/41'; either may be missing."""
    key = lambda s: (int(s.split('/')[0]), -int(s.split('/')[1])) if s else (-1, 0)  # noqa: E731
    return max(a, b, key=key)


# ---- Tests since the baseline, from Cricsheet ----
b = pd.read_parquet(balls_path)
b = b[b.date > BASELINE_THROUGH]
new_tests, last_date = b.mid.nunique(), b.date.max() if len(b) else None
b = b.assign(conc=b.r_total - b.byes_lb, wk=sum(b[k].isin(BOWLER_KINDS).astype(int) for k in ('kind1', 'kind2')))
by_name = {(r['cs'], t): r for r in rows if r['cs'] for t in r['team'].split('/')}
inn = b.groupby(['bowler', 'bowl_team', 'mid', 'inn']).agg(date=('date', 'first'), balls=('legal', 'sum'), runs=('conc', 'sum'),
                                                           wkts=('wk', 'sum')).reset_index()
for (name, team, _), g in inn.groupby(['bowler', 'bowl_team', 'mid']):
    r = by_name.get((name, team))
    if r is None:
        continue
    r['mat'] += 1                                 # a Test in which he didn't bowl is not seen here
    r['last'] = max(r['last'], int(g.date.iloc[0][:4]))
    for k in ('balls', 'runs', 'wkts'):
        r[k] += int(g[k].sum())
    if r['five_w'] is not None:
        r['five_w'] += int((g.wkts >= 5).sum())
        r['ten_w'] += int(g.wkts.sum() >= 10)
    for x in g.itertuples():
        if x.wkts:
            r['best'] = better(r['best'], f'{x.wkts}/{x.runs}')

# ---- bowlers who have passed 50 wickets since, from the box-score layer ----
doc = json.load(open(out + '/hist_tests_careers.json', encoding='utf-8'))['rows']['all']
careers = [dict(zip(doc['cols'], r)) for r in doc['data']]
bowled_since = set(inn.bowler)
joined = [c for c in careers if c['cs'] in bowled_since and (c['wkts'] or 0) >= 50
          and not any((c['cs'], t) in by_name for t in c['teams'])]
if joined:
    box = json.load(open(out + '/hist_tests_box.json', encoding='utf-8'))
    ip, ig = box['bowl_cols'].index('p'), box['bowl_cols'].index('fig')
    figs = {}
    for r in box['bowl']:
        figs.setdefault(box['player_ids'][r[ip]], []).extend(re.findall(r'\d+/\d+', r[ig] or ''))
    for c in joined:
        best = ''
        for f in figs.get(c['id'], []):
            best = better(best, f)
        rows.append(dict(player=c['cs'], team='/'.join(c['teams']), first=c['first'], last=c['last'], mat=c['tests'],
                         balls=c['balls_bowled'], runs=c['conceded'], wkts=c['wkts'], five_w=c['w5'], ten_w=c['w10'], best=best))
        print('new to 50 wickets:', c['cs'], c['wkts'])

out_rows = []
for r in rows:
    yrs = [y for y in range(r['first'], r['last'] + 1) if y not in NO_TEST] or [r['first']]
    par = sum(era.get(y, era[min(era, key=lambda k: abs(k - y))]) for y in yrs) / len(yrs)
    ave = r['runs'] / r['wkts']
    out_rows.append(dict(player=r['player'], team=r['team'], span=f"{r['first']}–{r['last']}", first=r['first'], last=r['last'],
                         mat=r['mat'], wkts=r['wkts'], balls=r['balls'], runs=r['runs'], avg=round(ave, 2),
                         sr=round(r['balls'] / r['wkts'], 1), econ=round(6 * r['runs'] / r['balls'], 2),
                         era_par=round(par, 2), adj_avg=round(ave * ALL_RPW / par, 2), era_index=round(100 * par / ave, 1),
                         five_w=r['five_w'], ten_w=r['ten_w'], best=r['best'], decade=(r['first'] + r['last']) // 2 // 10 * 10))
rows = sorted(out_rows, key=lambda d: d['adj_avg'])
meta = [dict(label='alltime_bowl2.py', value=open(__file__, encoding='utf-8').read(), type='code', lang='python'),
        dict(label='Input', value='Cricinfo Statsguru Test bowling, 50+ wickets, 436 bowlers, to 8 Dec 2026 (3 saved pages, OCR-checked)'
             + (f', plus {new_tests} later Tests from Cricsheet, to {last_date}' if new_tests else '')),
        dict(label='Qualification', value='50+ Test wickets')]
json.dump(dict(rows=rows, meta=meta), open(out + '/alltime_bowling.json', 'w', encoding='utf-8'), allow_nan=False)
print(len(rows), 'bowlers;', new_tests, 'Tests added since the baseline')
for d in rows[:10]:
    print(d['player'], d['team'], d['span'], d['wkts'], d['avg'], d['era_par'], d['adj_avg'], d['era_index'], d['best'])
