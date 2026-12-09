"""All-time era-adjusted Test bowling: every bowler with 50+ Test wickets.

Input
- Cricinfo Statsguru 'wickets >= 50' bowling list (436 bowlers, Tests to 9 Dec 2026), from the three pages
  the user saved as PDF. The PDFs are images, so they were read by OCR (tesseract) and every row was checked:
  runs / wickets had to match the printed average. Three rows were fixed by hand (MA Noble runs 3025; AL Valentine balls 12953; Wahab Riaz's
  average was misread but his runs, balls and wickets checked out). 5w/10w are kept only where OCR read them cleanly.
- era_par.json: Test runs per wicket by year (made by alltime.py).

Method
1. Each career is spread evenly over the years of its span (world-war years skipped).
2. Era par = era runs-per-wicket over those years. Era-adjusted average = average x (all-time par / era par).
3. Era index = 100 x era par / average. 100 = a wicket cost what it cost an average Test side then.
Note: bowling averages include wides and no-balls, the par doesn't, so bowlers after about 1980 look
about one run per wicket worse than they are; rankings within an era are unaffected.
"""
import json, re, sys
ocr_path, era_path, out = sys.argv[1:4]
ALL_RPW = 30.12205270457697
R = json.load(open(ocr_path))
era = {r['year']: r['runs_per_wicket'] for r in json.load(open(era_path))['rows']}
era.setdefault(2026, era[max(era)])
NO_TEST = set(range(1915, 1920)) | set(range(1940, 1946))
FIX = {'MA Noble (AUS)': {'runs': 3025}, 'AL Valentine (WI)': {'balls': 12953}}
TEAMS = {'IND': 'India', 'AUS': 'Australia', 'ENG': 'England', 'SA': 'South Africa', 'NZ': 'New Zealand', 'PAK': 'Pakistan',
         'SL': 'Sri Lanka', 'WI': 'West Indies', 'BAN': 'Bangladesh', 'ZIM': 'Zimbabwe', 'AFG': 'Afghanistan', 'IRE': 'Ireland'}


def five_ten(r, ave):
    """5w and 10w are the last two columns; OCR often glues them to the strike rate, so keep only clean reads."""
    t = [x.replace('O', '0').replace('o', '0') for x in r['tail']]
    sr = r['balls'] / r['wkts']
    forms = {f'{sr:.1f}', f'{int(sr * 10) / 10:.1f}', f'{sr:.0f}', str(int(sr))}
    forms |= {f.replace('.', '') for f in forms} | {f.rstrip('0').rstrip('.') for f in forms}
    for i, x in enumerate(t):
        if x in forms and i >= 4:
            rest = t[i + 1:]
            if len(rest) == 2 and all(re.fullmatch(r'\d{1,2}', y) for y in rest):
                f, tn = int(rest[0]), int(rest[1])
                if tn <= f <= r['inns'] and tn <= r['mat']:
                    return f, tn
    return None, None


rows = []
for r in R:
    r.update(FIX.get(r['name'], {}))
    name = re.sub(r'\s*\(.*\)$', '', r['name']).strip()
    name = re.sub(r'^PA\)', 'PAJ', name)
    yrs = [y for y in range(r['first'], r['last'] + 1) if y not in NO_TEST] or [r['first']]
    par = sum(era.get(y, era[min(era, key=lambda k: abs(k - y))]) for y in yrs) / len(yrs)
    ave = r['runs'] / r['wkts']
    f5, f10 = five_ten(r, ave)
    teams = '/'.join(TEAMS.get(t, t) for t in r['team'].split('/') if t != 'ICC')
    rows.append(dict(player=name, team=teams, span=f"{r['first']}–{r['last']}", first=r['first'], last=r['last'],
                     mat=r['mat'], wkts=r['wkts'], balls=r['balls'], runs=r['runs'], avg=round(ave, 2),
                     sr=round(r['balls'] / r['wkts'], 1), econ=round(6 * r['runs'] / r['balls'], 2),
                     era_par=round(par, 2), adj_avg=round(ave * ALL_RPW / par, 2), era_index=round(100 * par / ave, 1),
                     five_w=f5, ten_w=f10, best=r['bbi'], decade=(r['first'] + r['last']) // 2 // 10 * 10))
rows.sort(key=lambda d: d['adj_avg'])
meta = [dict(label='alltime_bowl2.py', value=open(__file__).read(), type='code', lang='python'),
        dict(label='Input', value='Cricinfo Statsguru Test bowling, 50+ wickets, 436 bowlers, to 9 Dec 2026 (3 saved pages, OCR-checked)'),
        dict(label='Qualification', value='50+ Test wickets')]
json.dump(dict(rows=rows, meta=meta), open(out + '/alltime_bowling.json', 'w'))
print(len(rows), sum(1 for d in rows if d['five_w'] is None), 'without clean 5w')
for d in rows[:25]:
    print(d['player'], d['team'], d['span'], d['wkts'], d['avg'], d['era_par'], d['adj_avg'], d['era_index'], d['five_w'], d['ten_w'], d['best'])
