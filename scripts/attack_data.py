"""One row per ball of men's T20s with what a captain could know before it, for The Bowling Plan.

    python scripts/heavy.py --need 2 scripts/attack_data.py WORK        # WORK/attack.npz and attack_people.json

Runs are everything the side gave away on the ball, byes included. `wkt` is a wicket to the bowler, `fell` any wicket.
Cut-short innings are kept: every over is judged against its own state, not against a full innings.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from every_ball import BOWLERS, load

ROOT = Path(__file__).resolve().parent.parent


def main(work):
    d = load('T20', 'comp mid date venue inn bat bowl over ball legal striker_id bowler_id bowler runs extras wide nb kind winner target_runs target_overs overs'.split())
    d = d[d.inn < 2].sort_values(['date', 'comp', 'mid', 'inn', 'over', 'ball'], kind='stable').reset_index(drop=True)
    d['m'] = d.groupby(['comp', 'mid'], sort=False).ngroup().astype('int32')
    d['i'] = d.m * 2 + d.inn
    fell = (d.kind != '') & (d.kind != 'retired out')
    d['down'] = (fell.astype('int16').groupby(d.i).cumsum() - fell).clip(upper=9).astype('int8')
    d['tot'] = (d.runs + d.extras).astype('int16')
    d['score'] = d.tot.groupby(d.i).cumsum() - d.tot
    d['faced'] = (~d.wide).astype('int16')
    g = d.groupby(['i', 'striker_id'], sort=False)
    d['bf'] = (g.faced.cumsum() - d.faced).astype('int16')
    slot = d.groupby(['i', 'striker_id'], sort=False).down.transform('first') + 2
    first = d[d.inn == 0].groupby('m').tot.sum()
    target = d.target_runs.fillna(d.m.map(first) + 1)
    left = np.maximum(6 * d.target_overs.fillna(20).clip(upper=20).astype(float) - d.legal, 1)
    need = np.where(d.inn == 1, (target - d.score) * 6 / left, 0)
    style = pd.read_csv(ROOT / 'data/bowler_styles.csv').set_index('cricsheet_id')['style']
    s = d.bowler_id.map(style)
    d['venue'] = d.venue.fillna('?').str.split(',').str[0].str.strip()
    B, S, V, C, T = (pd.Categorical(x) for x in (d.bowler_id, d.striker_id, d.venue, d.comp, d.bowl))
    np.savez(f'{work}/attack.npz', m=d.m.to_numpy(), i=d.i.to_numpy(), inn=d.inn.to_numpy('int8'), year=d.date.str[:4].astype('int16').to_numpy(),
             day=(pd.to_datetime(d.date) - pd.Timestamp('2000-01-01')).dt.days.to_numpy('int32'), over=d.over.to_numpy('int8'), legal=d.legal.clip(upper=119).to_numpy('int16'),
             down=d.down.to_numpy(), tot=d.tot.to_numpy('int8'), wkt=d.kind.isin(BOWLERS).to_numpy('int8'), fell=fell.to_numpy('int8'), ok=(~(d.wide | d.nb)).to_numpy('int8'),
             bf=d.bf.to_numpy(), slot=slot.to_numpy('int8'), need=np.clip(need, 0, 36).astype('float32'), score=d.score.to_numpy('int16'),
             bowler=B.codes.astype('int32'), bat=S.codes.astype('int32'), venue=V.codes.astype('int16'), comp=C.codes.astype('int8'), side=T.codes.astype('int16'),
             kind=s.map({'Pace': 0, 'Spin': 1}).fillna(2).to_numpy('int8'), won=(d.winner == d.bowl).to_numpy('int8'))
    name = d.groupby('bowler_id').bowler.last()
    json.dump(dict(bowlers=list(B.categories), names=[name[b] for b in B.categories], batters=list(S.categories), venues=list(V.categories), comps=list(C.categories), sides=list(T.categories)),
              open(f'{work}/attack_people.json', 'w'))
    print(len(d), 'balls', d.i.nunique(), 'innings', d.m.nunique(), 'matches', len(B.categories), 'bowlers; style known on', round(float((s.isin(['Pace', 'Spin'])).mean()), 3))
    print(d.groupby('over').agg(rpb=('tot', 'mean'), w=('kind', lambda x: (x != '').mean())).round(3).T.to_string())
    print(d.drop_duplicates('m').date.str[:4].value_counts().sort_index().to_dict())


if __name__ == '__main__':
    main(sys.argv[1])
