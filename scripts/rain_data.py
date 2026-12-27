"""What the rain rule is fitted and judged on: the state of play after every over, and every match a rain rule touched.

    python scripts/heavy.py scripts/rain_data.py WORK        # writes WORK/rain_T20.npz, rain_ODI.npz, rain_hits.json

Clean matches: men's ODIs and T20Is between full members and the 11 T20 leagues, 20 or 50 overs a side, no rain rule on
file, both innings played to a finish (overs used up, all out, or the target reached). Each row is one over's end.
Rain hits: matches Cricsheet marks as settled by Duckworth-Lewis (it writes D/L for every edition of that method).
"""
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from every_ball import FILES, FULL_MEMBERS, GROUPS, load, root

FULL = {'T20': 120, 'ODI': 300}


def methods(g):
    """{(comp, mid): match facts} from the scorecards themselves; the every-ball table does not keep the method."""
    out = {}
    for c in GROUPS[g]:
        with zipfile.ZipFile(root() / FILES.get(c, f'leagues/{c.lower()}_male_json.zip')) as z:
            for n in z.namelist():
                if n.endswith('.json'):
                    i = json.loads(z.read(n))['info']
                    if i.get('gender') == 'male' and (c not in ('ODI', 'T20I') or set(i['teams']) <= FULL_MEMBERS):
                        o = i.get('outcome', {})
                        out[c, n[:-5]] = dict(method=o.get('method', ''), by=o.get('by', {}), result=o.get('result', ''),
                                              event=i.get('event', {}).get('name', ''), city=i.get('city', ''))
    return out


def main(work):
    work, hits = Path(work), []
    for g, full in FULL.items():
        d = load(g, 'comp mid date venue inn bat bowl over ball legal runs extras wide nb kind winner target_runs target_overs overs'.split())
        d = d[d.inn < 2]
        facts = methods(g)
        # state exactly at the end of each over = first row at that count of legal balls, so a wide opening the next over is left out
        k = ['comp', 'mid', 'inn']
        d['tot'], d['wkt'] = d.runs + d.extras, (d.kind != '').astype('int16')
        d['score'], d['down'] = d.groupby(k, sort=False).tot.cumsum(), d.groupby(k, sort=False).wkt.cumsum()
        fair = ~(d.wide | d.nb)
        d['done'] = d.legal + fair.astype('int16')
        end = d.drop_duplicates(k, keep='last').set_index(k)
        a, b = end.xs(0, level='inn'), end.xs(1, level='inn')
        m = a.join(b, rsuffix='2', how='inner')
        m['method'] = [facts.get(x, {}).get('method', '') for x in m.index]
        full_side = lambda done, down: (done >= full) | (down >= 10)
        ok = (m.method == '') & (m.overs == full // 6) & full_side(m.done, m.down) & (m.winner != '') & ((m.target_runs2.isna()) | (m.target_runs2 == m.score + 1))
        ok &= full_side(m.done2, m.down2) | (m.score2 > m.score)
        ok &= (m.done <= full) & (m.done2 <= full) & ((m.score2 > m.score) == (m.winner == m.bat2))
        clean = m[ok].copy()
        clean['match'] = np.arange(len(clean))
        r = d[fair & (d.done % 6 == 0) & (d.done < full) & (d.down < 10)].merge(clean[['match', 'score', 'score2']].rename(columns={'score': 's1', 'score2': 's2'}), left_on=['comp', 'mid'], right_index=True)
        r = r[(r.inn == 0) | (r.score <= r.s1)].sort_values(['match', 'inn', 'done'])
        out = dict(match=r.match, year=r.date.str[:4].astype(int), inn=r.inn, left=full - r.done, down=r.down, score=r.score,
                   total=np.where(r.inn == 0, r.s1, r.s2), target=r.s1 + 1, won=r.s2 > r.s1)
        np.savez(work / f'rain_{g}.npz', **{q: np.asarray(v, 'int32') for q, v in out.items()})
        clean.reset_index()[['match', 'comp', 'mid', 'date', 'venue', 'bat', 'bat2', 'score', 'score2', 'winner']].to_csv(work / f'rain_{g}_ids.csv', index=False)
        print(g, len(m), 'matches with two innings,', len(clean), 'clean,', len(r), 'states;', m.method.value_counts().to_dict(), flush=True)
        for (c, mid), x in m[m.method.isin(['D/L', 'DLS', 'VJD'])].iterrows():
            f = facts[c, mid]
            hits.append(dict(g=g, comp=c, mid=mid, date=x.date, venue=x.venue, first=x.bat, second=x.bat2, overs=int(x.overs), s1=int(x.score), b1=int(x.done),
                             w1=int(x.down), s2=int(x.score2), b2=int(x.done2), w2=int(x.down2), target=None if pd.isna(x.target_runs2) else int(x.target_runs2),
                             target_overs=None if pd.isna(x.target_overs2) else float(x.target_overs2), winner=x.winner, by=f['by'], event=f['event'], method=x.method))
        del d
    json.dump(hits, open(work / 'rain_hits.json', 'w'), indent=0)


if __name__ == '__main__':
    main(sys.argv[1])
