"""Every men's ODI, all sides, one row a match and one row a man in it, for scripts/worldcup.py.

    python scripts/heavy.py --need 2 scripts/worldcup_data.py     # writes .refresh/worldcup/*.parquet (git-ignored); about a minute

match.parquet   mk date venue country t0 t1 res (1 side 0 won, 0 side 1 won, .5 tied, NaN no result) margin, home (1 side 0, -1 side 1)
man.parquet     mk side pid bat bowl: what he did with the bat and the ball, as a share of the match's usual total. A side's men add up to
                its margin. The sum is the one in scripts/wins.py: 30% on wickets and 70% on balls, against the match's own level.

Scorecards to March 2024 are the frozen Kaggle ones, and Cricsheet's after that, read as in hist_odi.py and wins_data.py.
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from every_ball import root  # noqa: E402
import hist_odi  # noqa: E402
from wins_data import FIELD, from_json, result  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.refresh' / 'worldcup'
HALF = .3                                    # as SET['ODI'] in wins.py
NOT_SIDES = {'Asia XI', 'Africa XI', 'ICC World XI', 'World XI'}
HOME = {'Wales': 'England', 'Northern Ireland': 'Ireland', 'USA': 'United States of America', 'U.S.A.': 'United States of America', 'UAE': 'United Arab Emirates',
        **dict.fromkeys(['Barbados', 'Jamaica', 'Guyana', 'Trinidad and Tobago', 'Trinidad & Tobago', 'Trinidad', 'Antigua and Barbuda', 'Antigua', 'Grenada', 'Dominica', 'St Lucia',
                         'Saint Lucia', 'St Kitts and Nevis', 'Saint Kitts and Nevis', 'St Vincent', 'Saint Vincent and the Grenadines', 'St Vincent and the Grenadines', 'St Kitts',
                         'St. Lucia', 'St. Vincent'], 'West Indies')}


def cards():
    raw = root()
    km, kb, kw, names, _ = hist_odi.load_kaggle(ROOT / 'data' / 'baselines' / 'kaggle_odis.zip')
    cm, cb, cw, cnames = hist_odi.load_cricsheet(raw / 'odis_json.zip')
    pairs = hist_odi.pair_matches(km, cm)
    link, _ = hist_odi.link_ids(pairs, kb, kw, cb, cw)
    new = cm[(cm.date > km.date.max()) & ~cm.key.isin(pairs)]
    m = pd.DataFrame(dict(mk=km.key, date=km.date, venue=km.ground, country=km.country, t0=km.t1, t1=km.t2, res=[result(r.result, r.t1, r.t2) for r in km.itertuples()]))
    m2, x2 = from_json(raw / 'odis_json.zip', {k[2:] for k in new.key})
    m = pd.concat([m, m2.drop(columns='season')], ignore_index=True)
    f = pd.read_csv(FIELD)
    f = f[f.fmt == 'o']
    x = pd.concat([pd.DataFrame(dict(mk='k:' + f.match.astype(str), side=f.side - 1, pid='k:' + f.player.astype(str))), x2[['mk', 'side', 'pid']]], ignore_index=True)
    keep = set(new.key)
    b, w = pd.concat([kb, cb[cb.mk.isin(keep)]], ignore_index=True), pd.concat([kw, cw[cw.mk.isin(keep)]], ignore_index=True)
    for d in (x, b, w):
        d['pid'] = d.pid.map(lambda p: link.get(p, p))
    return m, x, b, w, {**{link.get(k, k): v for k, v in cnames.items()}, **names}, {link.get(k, k): v for k, v in cnames.items()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m, x, b, w, names, short = cards()
    m = m[~m.t0.isin(NOT_SIDES) & ~m.t1.isin(NOT_SIDES)].sort_values(['date', 'mk']).drop_duplicates('mk').reset_index(drop=True)
    at = m.set_index('mk')
    for d in (b, w):
        d['side'] = np.where(d.team == d.mk.map(at.t0), 0, np.where(d.team == d.mk.map(at.t1), 1, -1))
    b, w = (d[d.mk.isin(at.index) & (d.side >= 0)].copy() for d in (b, w))
    tot = lambda d, c: d.groupby('mk')[c].sum().reindex(m.mk).fillna(0).to_numpy()
    m.loc[(m.country == '') & m.venue.str.contains('Windhoek'), 'country'] = 'Namibia'
    year = m.date.str[:4].astype(int)
    conc, n, out = tot(w, 'conc'), tot(w, 'balls'), tot(b, 'outs')
    Y = pd.DataFrame(dict(y=year, c=conc, n=n)).groupby('y')[['c', 'n']].sum().rolling(3, min_periods=1).sum()
    usual = (Y.c / Y.n.clip(lower=1)).reindex(year).to_numpy()                                # this year and the two before
    rate = (conc + 150 * usual) / (n + 150)
    A = (conc + 150) / (out + 5)
    lv = pd.DataFrame(dict(rate=rate, A=A, par=rate * 300), index=m.mk)
    for d in (b, w):
        d[['rate', 'A', 'par']] = lv.loc[d.mk].to_numpy()
    b['bat'] = (b.runs - HALF * b.outs * b.A - (1 - HALF) * b.balls * b.rate) / b.par / 2
    w['bowl'] = (HALF * w.wkts * w.A + (1 - HALF) * w.balls * w.rate - w.conc) / w.par / 2
    x = pd.concat([x[x.mk.isin(at.index)], b[['mk', 'side', 'pid']], w[['mk', 'side', 'pid']]], ignore_index=True).drop_duplicates(['mk', 'pid'])
    x = x.merge(b.groupby(['mk', 'pid']).agg(bat=('bat', 'sum'), faced=('balls', 'sum')).reset_index(), 'left', ['mk', 'pid'])
    x = x.merge(w.groupby(['mk', 'pid']).agg(bowl=('bowl', 'sum'), balls=('balls', 'sum')).reset_index(), 'left', ['mk', 'pid']).fillna(0)
    s = x.assign(v=(x.bat + x.bowl) * np.where(x.side == 0, 1, -1)).groupby('mk').v.sum()
    m['margin'], m['par'], m['balls'] = s.reindex(m.mk).fillna(0).to_numpy(), lv.par.to_numpy(), n
    where = m.country.map(lambda c: HOME.get(c, c))
    m['home'] = np.where(where == m.t0, 1, np.where(where == m.t1, -1, 0))
    m['where'] = where
    m.to_parquet(OUT / 'match.parquet')
    x.to_parquet(OUT / 'man.parquet')
    (OUT / 'names.json').write_text(json.dumps(names, ensure_ascii=False), encoding='utf-8')
    (OUT / 'short.json').write_text(json.dumps(short, ensure_ascii=False), encoding='utf-8')
    played = m[m.res.notna()]
    print(len(m), 'ODIs', m.date.min(), m.date.max(), '; no result', int(m.res.isna().sum()), '; no country', int((m.country == '').sum()), sorted(set(m.venue[m.country == '']))[:20])
    print('margin agrees with result', round(float(((played.margin > 0) == (played.res > .5))[played.res != .5].mean()), 4), 'sd', round(float(m.margin.std()), 4))
    print('elevens not 11', int((x.groupby(['mk', 'side']).size() != 11).sum()), 'of', 2 * len(m))
    print(pd.concat([m.t0, m.t1]).value_counts().to_string())


if __name__ == '__main__':
    main()
