"""The Gloves: who bowled to whom with whom behind the stumps, for men's Tests, ODIs, T20Is and the 11 T20 leagues since 2001.

    python scripts/heavy.py scripts/gloves_data.py        # writes .refresh/gloves/{TEST,ODI,T20}_{cell,out,xi}.parquet (git-ignored)

cell   mk comp date inn side opp venue bowl bat phase balls byes      one row for each bowler, batter and stage of an innings; byes: runs in byes, no leg byes
out    mk inn side bowl bat phase kind by sub                         every catch and stumping, with the man who made it (sub: he was a substitute)
xi     mk comp date side pid full                                     the men on each team sheet (full: both sides are full members, or it's a league)

Stages: Tests, the first 20 overs with each ball (every 80) or not; ODIs, overs 1-10, 11-40, 41-50; T20s, overs 1-6, 7-15, 16-20.
Cricsheet does not record a dropped catch or a missed stumping, and nor does anything here.
"""
import json
from pathlib import Path
import sys
import zipfile

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import FULL_MEMBERS  # noqa: E402
from who_is_who import right_ids  # noqa: E402
from every_ball import FILES, GROUPS, root  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / '.refresh' / 'gloves'


def phase(fmt, over):
    return int(over % 80 >= 20) if fmt == 'TEST' else (over >= 10) + (over >= 40) if fmt == 'ODI' else (over >= 6) + (over >= 15)


def read(fmt):
    cells, outs, xi = [], [], []
    for comp in GROUPS[fmt]:
        with zipfile.ZipFile(root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip')) as z:
            for n in sorted(x for x in z.namelist() if x.endswith('.json')):
                g = right_ids(json.loads(z.read(n)))
                i = g['info']
                t = i['teams']
                if i.get('gender') != 'male' or len(t) != 2 or fmt == 'TEST' and i.get('match_type') != 'Test':
                    continue
                full = comp not in ('TEST', 'ODI', 'T20I') or set(t) <= FULL_MEMBERS
                mk, date, who, at = n[:-5], i['dates'][0], i['registry']['people'], i.get('venue', '').split(',')[0]
                xi += [(mk, comp, date, s, who.get(p, p), full) for s, ps in i['players'].items() for p in ps]
                for k, inn in enumerate(x for x in g.get('innings', []) if not x.get('super_over')):
                    opp, c = inn['team'], {}
                    side = t[1] if opp == t[0] else t[0]
                    for ov in inn.get('overs', []):
                        f = phase(fmt, ov['over'])
                        for b in ov['deliveries']:
                            key = who.get(b['bowler'], b['bowler']), who.get(b['batter'], b['batter']), f
                            v = c.setdefault(key, [0, 0])
                            v[0] += 1
                            v[1] += b.get('extras', {}).get('byes', 0)
                            for w in b.get('wickets', []):
                                if w['kind'] in ('caught', 'stumped') and w.get('fielders'):
                                    h = w['fielders'][0]
                                    outs.append((mk, k, side, *key, w['kind'], who.get(h.get('name'), h.get('name') or ''), bool(h.get('substitute'))))
                    if full:
                        cells += [(mk, comp, date, k, side, opp, at, *key, *v) for key, v in c.items()]
    OUT.mkdir(parents=True, exist_ok=True)
    c = pd.DataFrame(cells, columns='mk comp date inn side opp venue bowl bat phase balls byes'.split())
    o = pd.DataFrame(outs, columns='mk inn side bowl bat phase kind by sub'.split())
    x = pd.DataFrame(xi, columns='mk comp date side pid full'.split())
    for tag, d in (('cell', c), ('out', o), ('xi', x)):
        d.to_parquet(OUT / f'{fmt}_{tag}.parquet')
    print(fmt, c.mk.nunique(), 'matches', len(c), 'rows', c.balls.sum(), 'balls', c.byes.sum(), 'byes', (o.kind == 'stumped').sum(), 'stumpings', flush=True)


if __name__ == '__main__':
    for f in sys.argv[1:] or GROUPS:
        read(f)
