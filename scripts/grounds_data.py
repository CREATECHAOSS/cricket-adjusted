"""Every ball in raw/every_ball gathered by ground, for scripts/grounds.py.

    python scripts/heavy.py --need 2 scripts/grounds_data.py        # writes .refresh/grounds/*.parquet (git-ignored); about a minute

match.parquet   one row per men's match: competition, group (TEST, ODI, T20), date, ground, country, sides, toss, result
ball.parquet    balls added up by match, innings, stretch of the innings, batter and bowler: runs, wickets, boundaries
line.parquet    each man's own batting and bowling figures in each match; names.json has what the files call him

A ground keeps one id under all its names. data/globe/grounds.csv has the Test grounds; MORE below has the others that need a hand. Anything
else is its own name and town.
"""
import csv
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import FULL_MEMBERS  # noqa: E402
from every_ball import FILES, GROUPS, root  # noqa: E402
from globe import SIDE, load_grounds  # noqa: E402
from venues import CITY_COUNTRY  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.refresh' / 'grounds'
# id | name | town | country | names in the files, each with its town where the name alone could be another ground's
MORE = """
wellington-stadium|Wellington Regional Stadium|Wellington|New Zealand|Westpac Stadium;Sky Stadium;Hnry Stadium
docklands|Docklands Stadium|Melbourne|Australia|Etihad Stadium;Marvel Stadium;Telstra Dome
sydney-olympic|Stadium Australia|Sydney|Australia|ANZ Stadium
sydney-showground|Sydney Showground|Sydney|Australia|Sydney Showground Stadium;ENGIE Stadium
carrara|Carrara Stadium|Gold Coast|Australia|Metricon Stadium;Heritage Bank Stadium;People First Stadium
geelong|Kardinia Park|Geelong|Australia|GMHBA Stadium;Geelong Cricket Ground;Simonds Stadium
bready|Bready Cricket Club|Bready|Ireland|Bready Cricket Club
malahide|Malahide|Dublin|Ireland|Malahide Cricket Ground
clontarf|Clontarf|Dublin|Ireland|Clontarf Cricket Club Ground
dambulla|Rangiri Dambulla Stadium|Dambulla|Sri Lanka|Rangiri Dambulla International Stadium
hambantota|Mahinda Rajapaksa Stadium|Hambantota|Sri Lanka|Mahinda Rajapaksa International Cricket Stadium
mullanpur|Maharaja Yadavindra Singh Stadium|New Chandigarh|India|Maharaja Yadavindra Singh International Cricket Stadium
dy-patil|DY Patil Stadium|Navi Mumbai|India|Dr DY Patil Sports Academy
gahunje|MCA Stadium|Pune|India|Subrata Roy Sahara Stadium
greenfield|Greenfield Stadium|Thiruvananthapuram|India|Greenfield International Stadium
raipur|Shaheed Veer Narayan Singh Stadium|Raipur|India|Shaheed Veer Narayan Singh International Stadium
kimberley|Diamond Oval|Kimberley|South Africa|Diamond Oval
paarl|Boland Park|Paarl|South Africa|Boland Park
benoni|Willowmoore Park|Benoni|South Africa|Willowmoore Park
queenstown|Queenstown Events Centre|Queenstown|New Zealand|Queenstown Events Centre
nelson|Saxton Oval|Nelson|New Zealand|Saxton Oval
lauderhill|Central Broward Park|Lauderhill|USA|Central Broward Regional Park Stadium Turf Ground
dallas|Grand Prairie Stadium|Dallas|USA|Grand Prairie Stadium
warner-park|Warner Park|Basseterre|West Indies|Warner Park;Warner Park;Warner Park Sporting Complex
hove|County Ground, Hove|Hove|England|The County Ground@Hove;The County Ground@Brighton
taunton|County Ground, Taunton|Taunton|England|The County Ground@Taunton
chelmsford|County Ground, Chelmsford|Chelmsford|England|The County Ground@Chelmsford
derby|County Ground, Derby|Derby|England|The County Ground@Derby
bristol|County Ground, Bristol|Bristol|England|County Ground@Bristol
northampton|County Ground, Northampton|Northampton|England|County Ground@Northampton
beckenham|County Ground, Beckenham|Beckenham|England|The County Ground@Beckenham
canterbury|St Lawrence Ground|Canterbury|England|St Lawrence Ground
leicester|Grace Road|Leicester|England|Grace Road
worcester|New Road|Worcester|England|New Road
uxbridge|Uxbridge|Uxbridge|England|Uxbridge Cricket Club Ground
waca|WACA|Perth|Australia|WACA
"""
LEAGUE_COUNTRY = {'NTB': 'England', 'BBL': 'Australia', 'SMA': 'India', 'MLC': 'USA', 'SAT': 'South Africa', 'BPL': 'Bangladesh', 'LPL': 'Sri Lanka', 'CPL': 'West Indies'}
TOWN_COUNTRY = {'Windhoek': 'Namibia', 'Nisshin': 'Japan'}
TO_COUNTRY = {'United Arab Emirates': 'UAE', 'Wales': 'England', 'Northern Ireland': 'Ireland'}          # pitches are pooled by the country that runs the cricket
CUTS = {'TEST': [10, 20, 40, 60, 80], 'ODI': [10, 25, 40], 'T20': [6, 11, 16]}                            # overs of an innings where a new stretch begins


def names():
    """(name, town) or (name, '') -> id, and id -> (name, town, country)."""
    look, about, plain = {}, {}, {}
    for g in load_grounds():
        c = g['country']
        about[g['id']] = (g['name'], g['place'], TO_COUNTRY.get(c, 'West Indies' if SIDE.get(c) == 'West Indies' else c))
        for n in g['names']:
            plain.setdefault(n, set()).add(g['id'])
            for town in g['cities']:
                look[n, town] = g['id']
    for row in MORE.strip().split('\n'):
        i, name, town, country, files = row.split('|')
        about.setdefault(i, (name, town, country))
        for n in files.split(';'):
            n, _, at = n.partition('@')
            if at:
                look[n, at] = i
            else:
                plain.setdefault(n, set()).add(i)
    for n, ids in plain.items():
        if len(ids) == 1:                                                # the only ground of that name, wherever the file says it is
            look[n, ''] = next(iter(ids))
    return look, about


def place(venue, city, comp, look, about):
    v = venue.split(',')[0].strip()
    i = look.get((v, city)) or look.get((v, '')) if v not in ('County Ground', 'The County Ground', 'Nehru Stadium') else look.get((v, city))
    if i:
        return i
    i = f'{v} ({city})' if city else v
    if i not in about:
        c = TOWN_COUNTRY.get(city) or CITY_COUNTRY.get(city) or CITY_COUNTRY.get(v) or LEAGUE_COUNTRY.get(comp, '')
        about[i] = (v, city, TO_COUNTRY.get(c, c))
    return i


def matches():
    look, about = names()
    rows = []
    for group, comps in GROUPS.items():
        for comp in comps:
            with zipfile.ZipFile(root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip')) as z:
                for n in sorted(z.namelist()):
                    if not n.endswith('.json'):
                        continue
                    i = json.loads(z.read(n))['info']
                    if i.get('gender') != 'male' or len(i['teams']) != 2 or (group == 'TEST' or comp in ('ODI', 'T20I')) and not set(i['teams']) <= FULL_MEMBERS:
                        continue
                    o = i.get('outcome', {})
                    rows.append((group, comp, n[:-5], i['dates'][0], place(i.get('venue') or '', i.get('city') or '', comp, look, about), *i['teams'],
                                 i['toss'].get('winner'), i['toss'].get('decision'), o.get('winner') or '', o.get('result') or '', bool(o.get('method'))))
    m = pd.DataFrame(rows, columns='group comp mid date ground t0 t1 toss chose winner result rain'.split()).drop_duplicates(['group', 'mid'])
    for k, j in (('name', 0), ('town', 1), ('country', 2)):
        m[k] = m.ground.map(lambda g: about[g][j])
    return m.sort_values(['date', 'mid']).reset_index(drop=True)


def balls(group):
    """Balls added up. Runs off the bat and wides and no-balls count; byes and leg-byes don't. A run-out is nobody's wicket but it is a wicket."""
    out = []
    for comp in GROUPS[group]:
        d = pd.read_parquet(root() / 'every_ball' / f'{comp}.parquet', columns='comp mid inn over legal ball striker_id bowler_id runs extras byes wide nb kind out'.split())
        d = d[d.inn < (4 if group == 'TEST' else 2)]
        d['part'] = np.searchsorted(CUTS[group], d.over.to_numpy(), side='right').astype('int8')
        if group == 'TEST':                                              # how old the match is, in overs, when each ball is bowled
            d['balls_before'] = d.groupby('mid', sort=False).cumcount()
            d['age'] = (d.balls_before // 6 // 90).clip(upper=4).astype('int8')
        else:
            d['age'] = d.inn.astype('int8')
        d['n'] = (~d.wide).astype('int16')
        d['r'] = (d.runs + d.extras - d.byes).astype('int16')
        d['w'] = (d.kind != '').astype('int16')
        d['four'] = (d.runs >= 4).astype('int16')
        out.append(d.groupby(['comp', 'mid', 'inn', 'part', 'age', 'striker_id', 'bowler_id'], sort=False)[['n', 'r', 'w', 'four']].sum().reset_index())
        del d
    d = pd.concat(out, ignore_index=True)
    d['group'] = group
    return d


NOT_HIS = ['run out', 'retired hurt', 'retired out', 'retired not out', 'obstructing the field', 'timed out', 'handled the ball']      # not the bowler's wicket


def lines():
    """Each man's own figures in each match, for his average and his strike or economy rate, with the name the files give him."""
    out, names = [], {}
    for group, comps in GROUPS.items():
        for comp in comps:
            d = pd.read_parquet(root() / 'every_ball' / f'{comp}.parquet', columns='mid inn runs extras byes wide striker non bowler striker_id non_id bowler_id kind out'.split())
            d = d[d.inn < (4 if group == 'TEST' else 2)]
            names.update(zip(d.striker_id, d.striker))
            names.update(zip(d.bowler_id, d.bowler))
            fell = d[(d.kind != '') & ~d.kind.isin(['retired hurt', 'retired not out'])]
            got = [d[~d.wide].assign(id=d.striker_id, n=1, r=d.runs, w=0, job=0), fell.assign(id=np.where(fell.out == fell.non, fell.non_id, fell.striker_id), n=0, r=0, w=1, job=0),
                   d.assign(id=d.bowler_id, n=(~d.wide).astype(int), r=d.runs + d.extras - d.byes, w=((d.kind != '') & ~d.kind.isin(NOT_HIS)).astype(int), job=1)]
            x = pd.concat([g[['mid', 'id', 'job', 'n', 'r', 'w']] for g in got]).groupby(['mid', 'id', 'job'], sort=False)[['n', 'r', 'w']].sum().reset_index()
            out.append(x.assign(group=group))
    x = pd.concat(out, ignore_index=True)
    for k in ('mid', 'id', 'group'):
        x[k] = x[k].astype('category')
    x.to_parquet(OUT / 'line.parquet')
    (OUT / 'names.json').write_text(json.dumps(names, ensure_ascii=False), encoding='utf-8')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m = matches()
    m.to_parquet(OUT / 'match.parquet')
    d = pd.concat([balls(g) for g in GROUPS], ignore_index=True)
    s = pd.read_csv(ROOT / 'data' / 'bowler_styles.csv').set_index('cricsheet_id')['style']
    d['spin'] = d.bowler_id.map(s).map({'Spin': 1, 'Pace': 0}).fillna(-1).astype('int8')
    for k in ('comp', 'mid', 'striker_id', 'bowler_id', 'group'):
        d[k] = d[k].astype('category')
    d.to_parquet(OUT / 'ball.parquet')
    lines()
    print(len(m), 'matches', m.ground.nunique(), 'grounds;', len(d), 'rows; no country:', sorted(set(m.name[m.country == ''])), '; bowling of unknown kind', round(float(d.n[d.spin < 0].sum() / d.n.sum()), 4))


if __name__ == '__main__':
    main()
