"""The matches for scripts/sides.py: as wins_data.py, but with every national side in ODIs and T20Is, not only the full members.

    python scripts/heavy.py scripts/sides_data.py          # after wins_data.py; writes .refresh/sides/*.parquet (git-ignored)
"""
import json
from pathlib import Path
import shutil
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wins_data as w  # noqa: E402
import every_ball  # noqa: E402
from every_ball import FILES, GROUPS  # noqa: E402

OUT = w.ROOT / '.refresh' / 'sides'
NOT_A_COUNTRY = {'Asia XI', 'Africa XI', 'ICC World XI', 'World XI'}


def main(part):
    wins, OUT_ = w.OUT, OUT
    OUT_.mkdir(parents=True, exist_ok=True)
    link = w.linked()
    raw = w.root()
    w.OUT = OUT_
    here = OUT / 'raw'                                                       # Cricsheet's archives beside the Afghanistan matches it withholds, as the weekly refresh sets them out
    (here / 'supplemental').mkdir(parents=True, exist_ok=True)
    name = 'odis_json.zip' if part == 'odi' else 't20s_json.zip'
    shutil.copyfile(raw / name, here / name)
    shutil.copyfile(w.ROOT / 'data' / 'baselines' / 'supplemental' / name, here / 'supplemental' / name)
    if part == 'odi':
        km = w.hist_odi.load_kaggle(w.ROOT / 'data' / 'baselines' / 'kaggle_odis.zip')[0]
        cm = w.hist_odi.load_cricsheet(here / 'odis_json.zip')[0]
        w.FULL_MEMBERS = sorted((set(km.t1) | set(km.t2) | set(cm.t1) | set(cm.t2)) - NOT_A_COUNTRY)
        print(len(km), len(cm), w.FULL_MEMBERS)
        w.scorecards('ODI', here)
        f = OUT / 'ODI_match.parquet'
        m = pd.read_parquet(f)
        m['country'] = m.country.replace({'UAE': 'United Arab Emirates', 'USA': 'United States of America'})
        m.to_parquet(f)
    else:
        if not (OUT / 'T20I.parquet').exists():
            print(every_ball.build('T20I', everyone=True, more=[here / 'supplemental' / 't20s_json.zip'], out=OUT))
        load = lambda group, cols: pd.concat([pd.read_parquet((OUT if c == 'T20I' else raw / 'every_ball') / f'{c}.parquet', columns=cols) for c in GROUPS[group]], ignore_index=True)
        w.load = load
        bat, bowl, end, table = w.balls('T20', 120)
        ms, xs, names = [], [], {}
        for comp in GROUPS['T20']:
            a, b = w.from_json(here / name if comp == 'T20I' else raw / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip'), None if comp != 'T20I' else set(bat.mk.str[2:]), names)
            a['comp'] = comp
            if comp == 'T20I':
                a = a[~a.t0.isin(NOT_A_COUNTRY) & ~a.t1.isin(NOT_A_COUNTRY)]
                a['season'] = a.date.str[:4]
            ms.append(a)
            xs.append(b)
        m, x = pd.concat(ms, ignore_index=True).drop_duplicates('mk'), pd.concat(xs, ignore_index=True)
        for d in (x, bat, bowl):
            d['pid'] = d.pid.map(lambda p: link.get(p, p))
        m = m.replace({c: {'UAE': 'United Arab Emirates', 'USA': 'United States of America'} for c in ('country',)})
        w.save('T20', m, x, bat, bowl)
        (OUT / 'names_T20.json').write_text(json.dumps({link.get(p, p): n for p, n in names.items()}, ensure_ascii=False), encoding='utf-8')
    for k in ('match', 'xi', 'bat', 'bowl'):
        shutil.copyfile(wins / f'TEST_{k}.parquet', OUT_ / f'TEST_{k}.parquet')


if __name__ == '__main__':
    main(sys.argv[1])
