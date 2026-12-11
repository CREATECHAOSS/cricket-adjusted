"""Parse Cricsheet white-ball JSON (IPL, T20Is, ODIs) into one ball-level table.

Men's matches only. T20Is and ODIs are kept only when both sides are ICC full members,
so runs and wickets against associate sides don't inflate anyone. Super overs are dropped.
Innings length comes from the match's scheduled overs, or the revised target overs in a
rain-reduced chase. Each source is a Cricsheet ZIP (ipl_json.zip, t20s_json.zip, odis_json.zip) or its extracted folder.
`non_boundary` marks a 4 or 6 that was run, not hit to the rope.

    python scripts/parse_wb.py raw/ipl_json.zip raw/t20s_json.zip raw/odis_json.zip scratch
"""
import sys
import pandas as pd
from cricsheet_io import matches as read_matches

FULL = {'Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan',
        'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe'}
srcs = {'IPL': sys.argv[1], 'T20I': sys.argv[2], 'ODI': sys.argv[3]}
out = sys.argv[4]
rows, matches = [], []
for fmt, src in srcs.items():
    for stem, d in read_matches(src):
        i = d['info']
        if i.get('gender') != 'male':
            continue
        teams = i['teams']
        if fmt != 'IPL' and not (teams[0] in FULL and teams[1] in FULL):
            continue
        if fmt == 'T20I' and i.get('match_type') != 'T20':
            continue
        if fmt == 'ODI' and i.get('match_type') != 'ODI':
            continue
        mid = fmt + ':' + stem
        people = i.get('registry', {}).get('people', {})
        sched = i.get('overs') or (20 if fmt != 'ODI' else 50)
        bpo = i.get('balls_per_over', 6)
        oc = i.get('outcome', {})
        matches.append(dict(mid=mid, fmt=fmt, date=i['dates'][0], team1=teams[0], team2=teams[1], venue=i.get('venue'),
                            winner=oc.get('winner'), result=oc.get('result'), method=oc.get('method'), overs=sched,
                            season=str(i.get('season'))))
        n = 0
        for inn in d.get('innings', []):
            if inn.get('super_over'):
                continue
            n += 1
            if n > 2:
                break
            tgt = inn.get('target', {})
            length = int(round((tgt.get('overs') or sched) * bpo))
            bat, bowl = inn['team'], teams[1] if inn['team'] == teams[0] else teams[0]
            order, legal_n = [], 0
            for ov in inn.get('overs', []):
                for dl in ov['deliveries']:
                    for p in (dl['batter'], dl['non_striker']):
                        if p not in order:
                            order.append(p)
                    ex = dl.get('extras', {})
                    wide, nb = 'wides' in ex, 'noballs' in ex
                    legal = not (wide or nb)
                    wk = dl.get('wickets', [])
                    rows.append((mid, fmt, i['dates'][0], n, bat, bowl, ov['over'], legal_n, length,
                                 dl['batter'], dl['non_striker'], dl['bowler'], dl['runs']['batter'], dl['runs']['extras'],
                                 dl['runs']['total'], int(legal), int(wide), int(nb), int(ex.get('byes', 0) + ex.get('legbyes', 0)),
                                 wk[0]['player_out'] if wk else None, wk[0]['kind'] if wk else None,
                                 wk[1]['player_out'] if len(wk) > 1 else None, wk[1]['kind'] if len(wk) > 1 else None,
                                 order.index(dl['batter']) + 1, tgt.get('runs'), people.get(dl['bowler']),
                                 int(bool(dl['runs'].get('non_boundary')))))
                    legal_n += 1 if legal else 0
cols = ['mid', 'fmt', 'date', 'inn', 'bat_team', 'bowl_team', 'over', 'legal_before', 'length', 'batter', 'non_striker',
        'bowler', 'r_bat', 'r_extras', 'r_total', 'legal', 'wide', 'noball', 'byes_lb', 'out1', 'kind1', 'out2', 'kind2',
        'bpos', 'target', 'bowler_id', 'non_boundary']
b = pd.DataFrame(rows, columns=cols)
b.to_parquet(out + '/wb_balls.parquet')
pd.DataFrame(matches).to_csv(out + '/wb_matches.csv', index=False)
print(b.groupby('fmt').agg(matches=('mid', 'nunique'), balls=('legal', 'sum'), first=('date', 'min'), last=('date', 'max')))
