"""Build batting-innings table from ball table."""
import pandas as pd, sys
w = sys.argv[1]
b = pd.read_parquet(w + '/balls.parquet')
NOT_OUT_KINDS = {'retired hurt', 'retired not out'}
b['faced'] = ((b.legal == 1) | (b.noball == 1)).astype(int) * (b.wide == 0)

g = b.groupby(['mid', 'date', 'inn', 'bat_team', 'bowl_team', 'batter'])
inns = g.agg(runs=('r_bat', 'sum'), balls=('faced', 'sum'),
             fours=('r_bat', lambda s: (s == 4).sum()), sixes=('r_bat', lambda s: (s == 6).sum())).reset_index()

# dismissals
outs = []
for k in ('1', '2'):
    o = b[b['out' + k].notna()][['mid', 'inn', 'out' + k, 'kind' + k]]
    o.columns = ['mid', 'inn', 'batter', 'kind']
    outs.append(o)
outs = pd.concat(outs)
outs = outs[~outs.kind.isin(NOT_OUT_KINDS)].drop_duplicates(['mid', 'inn', 'batter'])

# positions from final order string of each innings
last = b.groupby(['mid', 'inn']).agg(order=('order', 'last'), date=('date', 'first'),
                                       bat_team=('bat_team', 'first'), bowl_team=('bowl_team', 'first')).reset_index()
pos_rows = []
for r in last.itertuples():
    for i, p in enumerate(r.order.split('|'), start=1):
        pos_rows.append((r.mid, r.date, r.inn, r.bat_team, r.bowl_team, p, i))
pos = pd.DataFrame(pos_rows, columns=['mid', 'date', 'inn', 'bat_team', 'bowl_team', 'batter', 'pos'])
# dismissed batters who never appeared in order (rare) are ignored
inns = pos.merge(inns, on=['mid', 'date', 'inn', 'bat_team', 'bowl_team', 'batter'], how='left')
for c in ('runs', 'balls', 'fours', 'sixes'):
    inns[c] = inns[c].fillna(0).astype(int)
inns = inns.merge(outs, on=['mid', 'inn', 'batter'], how='left')
inns['out'] = inns.kind.notna().astype(int)
inns.to_parquet(w + '/inns.parquet')
print(inns.shape, inns.out.mean())
print(inns[inns.batter == 'SPD Smith'].sort_values('date').tail(3))
