"""Every match of the eleven T20 leagues as one row, for How Much Is Luck? (scripts/even_model.py).

    python scripts/heavy.py --need 1 scripts/even_data.py          # .refresh/even/matches.parquet; needs .refresh/sides (sides_data.py)

margin: how clear the win was, for side a, as a share of a win (scripts/wins.py). home: how much more a's ground than b's. stage: '' in the
league part of a tournament. fresh: the share of each side's men who weren't in its last tournament.
"""
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
WORK = Path(__file__).resolve().parent.parent / '.refresh' / 'even'
LEAGUES = 'IPL BBL PSL CPL NTB SMA SAT ILT MLC BPL LPL'.split()


def facts():
    """Stage, group, toss and season of each match, from Cricsheet's own files."""
    from every_ball import FILES, root
    out = {}
    for c in LEAGUES:
        with zipfile.ZipFile(root() / FILES.get(c, f'leagues/{c.lower()}_male_json.zip')) as z:
            for n in z.namelist():
                if n.endswith('.json'):
                    i = json.loads(z.read(n))['info']
                    e, o = i.get('event') or {}, i.get('outcome') or {}
                    out['c:' + n[:-5]] = dict(season=str(i.get('season')), stage='' if str(e.get('stage', '')) in ('', 'None', 'Super League') else str(e['stage']), group=str(e.get('group', '')),
                                              toss=(i.get('toss') or {}).get('winner'), chose=(i.get('toss') or {}).get('decision'), neutral=bool(i.get('neutral_venue')) or 'neutral_venue' in i,
                                              won=o.get('winner') or o.get('eliminator') or o.get('bowl_out'))
    return out


def main():
    import sides
    G = sides.Games('LEAGUES')
    men = [G.men[i] for i in np.flatnonzero(G.on)]
    H, f = G.only(), facts()
    d = pd.DataFrame(dict(mk=H.m.mk, comp=np.array(H.comps)[H.comp], date=H.m.date.astype(str).str[:10], a=[H.teams[t].split('|')[1] for t in H.a], b=[H.teams[t].split('|')[1] for t in H.b],
                          res=H.res, margin=H.z, home=H.home, venue=H.m.venue))
    x = pd.DataFrame([f.get(k, {}) for k in d.mk])
    d = pd.concat([d, x], axis=1)
    same = lambda s: s.map(lambda t: sides.SAME.get(t, t))
    d['won'], d['toss'] = same(d.won), same(d.toss)
    d['year'] = d.season.str[:4].astype(int)
    d.loc[(d.comp == 'SMA') & (d.date.str[5:7] < '04') & (d.season.str.len() == 4), 'year'] -= 1
    # how many of a side's men weren't with it in its last tournament
    was, now, fresh = {}, {}, np.full((len(d), 2), np.nan)
    for i, (c, y) in enumerate(zip(d.comp, d.year)):
        for s, t in enumerate((d.a[i], d.b[i])):
            k = c, t
            if now.get(k, (None,))[0] != y:
                was[k] = now.get(k, (None, None))[1]
                now[k] = y, set()
            if was[k]:
                fresh[i, s] = np.mean([p not in was[k] for p in men[i][s]])
            now[k][1].update(men[i][s])
    d['fresh_a'], d['fresh_b'] = fresh.T
    WORK.mkdir(parents=True, exist_ok=True)
    d.to_parquet(WORK / 'matches.parquet')
    print(len(d), 'matches;', d.groupby('comp').year.agg(['min', 'max', 'nunique', 'size']).to_string())
    print(d.groupby(['comp', 'year']).size().unstack(0).fillna(0).astype(int).to_string())
    print(d[d.comp == 'IPL'].groupby('year')[['fresh_a', 'neutral']].mean().round(2).T.to_string())


if __name__ == '__main__':
    main()
