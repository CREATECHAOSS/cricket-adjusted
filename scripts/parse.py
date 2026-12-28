"""Parse Cricsheet-format Test JSONs into a ball-level table (men's Tests only). The source is the Cricsheet ZIP or its
extracted folder.

    python scripts/parse.py raw/tests_json.zip scratch
"""
import sys
import pandas as pd
from cricsheet_io import matches as read_matches, namesakes

src, out = sys.argv[1], sys.argv[2]
rows, matches, played = [], [], []
for mid, d in read_matches(src):
    info = d['info']
    if info.get('gender') != 'male':
        continue
    people = info.get('registry', {}).get('people', {})
    date = info['dates'][0]
    teams = info['teams']
    played.append((mid, date[:4], {n: people[n] for t in info.get('players', {}).values() for n in t if n in people}))
    venue = info.get('venue', '')
    city = info.get('city', '')
    outcome = info.get('outcome', {})
    matches.append(dict(mid=mid, date=date, team1=teams[0], team2=teams[1], venue=venue, city=city,
                        winner=outcome.get('winner'), result=outcome.get('result')))
    for inn_no, inn in enumerate(d.get('innings', []), start=1):
        if inn.get('super_over'):
            continue
        bat_team = inn['team']
        bowl_team = teams[1] if bat_team == teams[0] else teams[0]
        order = []  # batting order by appearance
        ball_in_inn = 0
        for ov in inn.get('overs', []):
            over_no = ov['over']
            for dl in ov['deliveries']:
                for p in (dl['batter'], dl['non_striker']):
                    if p not in order:
                        order.append(p)
                ex = dl.get('extras', {})
                legal = not ('wides' in ex or 'noballs' in ex)
                wide = 'wides' in ex
                ball_in_inn += 1 if legal else 0
                wk = dl.get('wickets', [])
                outs = []
                for w in wk:
                    outs.append((w['player_out'], w['kind']))
                rows.append((mid, date, inn_no, bat_team, bowl_team, over_no, ball_in_inn,
                             dl['batter'], dl['non_striker'], dl['bowler'],
                             dl['runs']['batter'], dl['runs']['extras'], dl['runs']['total'],
                             int(legal), int(wide), int('noballs' in ex),
                             int(ex.get('byes', 0) + ex.get('legbyes', 0)),
                             outs[0][0] if outs else None, outs[0][1] if outs else None,
                             outs[1][0] if len(outs) > 1 else None, outs[1][1] if len(outs) > 1 else None,
                             '|'.join(order), people.get(dl['bowler'])))
cols = ['mid', 'date', 'inn', 'bat_team', 'bowl_team', 'over', 'ball_in_inn', 'batter', 'non_striker', 'bowler',
        'r_bat', 'r_extras', 'r_total', 'legal', 'wide', 'noball', 'byes_lb',
        'out1', 'kind1', 'out2', 'kind2', 'order', 'bowler_id']
df = pd.DataFrame(rows, columns=cols)
other = namesakes(played)
for mid in {m for m, _ in other}:
    new, at = {n: v for (m, n), v in other.items() if m == mid}, df.mid == mid
    for c in ('batter', 'non_striker', 'bowler', 'out1', 'out2'):
        df.loc[at, c] = df.loc[at, c].replace(new)
    df.loc[at, 'order'] = df.loc[at, 'order'].map(lambda o: '|'.join(new.get(n, n) for n in o.split('|')))
df.to_parquet(out + '/balls.parquet')
pd.DataFrame(matches).to_csv(out + '/matches.csv', index=False)
print(len(df), len(matches), sorted(set(other.values())))
