"""Every innings and bowling spell on file with who, when, against whom and where in the order, for Against All Odds.

    python scripts/heavy.py --need 2 scripts/odds_data.py          # raw/ -> .refresh/odds/{TEST,ODI,T20}_{bat,bowl}.parquet, men.json; about three minutes

Tests from 1877 and ODIs from 1971: the scorecards that hist_tests.py and hist_odi.py join. T20: every ball of the T20 internationals between
full members (and World Cup matches between them) and of 11 leagues, from raw/every_ball.
Each table: mk match, date, comp, pid man, team, opp, inn (Tests 1 to 4, otherwise 1 or 2), place (his place in the batting or bowling order that innings),
and runs, outs (bat) or wkts, conc, balls (bowl). Scorecards list men in the order they came in, or came on to bowl.
"""
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent
OUT = ROOT / '.refresh' / 'odds'


def tidy(b, w, m, comp):
    """The two tables with opponent, innings and place filled in. Rows must still be in scorecard order."""
    m = m.drop_duplicates('key').set_index('key')
    out = []
    if 'inn' not in b:                                           # ODIs: the side whose batters are listed first batted first
        first = b.drop_duplicates('mk').set_index('mk').team
        b['inn'] = 1 + (b.team != b.mk.map(first)).astype(int)
        w['inn'] = 1 + (w.team == w.mk.map(first)).astype(int)
    for d in (b, w):
        d = d[d.mk.isin(m.index)].copy()
        t1, t2 = d.mk.map(m.t1), d.mk.map(m.t2)
        d['opp'] = t2.where(d.team == t1, t1)
        d['date'], d['comp'] = d.mk.map(m.date), comp
        d['place'] = d.groupby(['mk', 'inn', 'team'], sort=False).cumcount() + 1
        out.append(d[~d.pid.str.contains('Unknown')])
    return out


def scorecards(fmt, raw):
    import hist_odi
    import hist_tests
    from cricsheet_io import link_by_name
    h, z, k = (hist_tests, 'tests_json.zip', 'kaggle_tests.zip') if fmt == 'TEST' else (hist_odi, 'odis_json.zip', 'kaggle_odis.zip')
    a, c = h.load_kaggle(ROOT / 'data' / 'baselines' / k), h.load_cricsheet(raw / z)
    km, kb, kw, kn = a[0], a[1], a[2], a[-2]
    cm, cb, cw, cn = c[0], c[1], c[2], c[-1]
    pairs = h.pair_matches(km, cm)
    pairs = pairs[0] if isinstance(pairs, tuple) else pairs
    link, _ = h.link_ids(pairs, kb, kw, cb, cw)
    link.update(link_by_name(link, (kb, kw), (cb, cw), kn, cn, pairs, dict(zip([*km.key, *cm.key], [*km.date, *cm.date]))))
    late = cm.test_no > km.test_no.max() if fmt == 'TEST' else cm.date > km.date.max()
    new = cm[late & ~cm.key.isin(pairs)]
    m = pd.concat([km, new], ignore_index=True)
    b, w = (pd.concat([x, y[y.mk.isin(set(new.key))].assign(pid=lambda d: d.pid.map(lambda p: link.get(p, p)))], ignore_index=True) for x, y in ((kb, cb), (kw, cw)))
    names = {**cn, **kn}
    for x, y in link.items():
        names.setdefault(y, cn.get(x, x))
    return *tidy(b, w, m, fmt), link, names


def right(pid, side, date):
    """Each man under his own number, where one number held two men (who_is_who.py). raw/every_ball may be older than that list."""
    from who_is_who import moves
    M, out = moves(), []
    for p, t, d in zip(pid, side, date):
        m = next((m for m in M.get(p, ()) if m['side'] == t and m.get('from', '') <= d <= m.get('to', '9999')), None)
        out.append('c:' + (m['is'] if m else p))
    return out


def t20():
    from every_ball import BOWLERS, GROUPS, root
    B, W, names = [], [], {}
    for comp in GROUPS['T20']:
        d = pd.read_parquet(root() / 'every_ball' / f'{comp}.parquet', columns='mid date inn bat bowl striker non bowler striker_id non_id bowler_id runs extras byes wide nb kind out'.split())
        d = d[d.inn < 2]
        d['i'] = range(len(d))
        k = ['mid', 'inn']
        for a, b in (('striker_id', 'striker'), ('non_id', 'non'), ('bowler_id', 'bowler')):
            names |= dict(zip('c:' + d[a], d[b]))
        came = pd.concat([d[k + ['i', 'striker_id']].rename(columns={'striker_id': 'p'}).assign(o=0), d[k + ['i', 'non_id']].rename(columns={'non_id': 'p'}).assign(o=1)])
        came = came.sort_values(['i', 'o']).drop_duplicates(k + ['p'])
        runs = d.groupby(k + ['striker_id'], sort=False).runs.sum().rename_axis(k + ['p']).rename('runs')
        out = d[d.kind != '']
        gone = set(zip(out.mid, out.inn, out.out))
        side = d.drop_duplicates(k).set_index(k)[['date', 'bat', 'bowl']]
        b = came.join(runs, on=k + ['p']).join(side, on=k)
        b['runs'] = b.runs.fillna(0).astype(int)
        b['outs'] = [int((m, n, names['c:' + p]) in gone) for m, n, p in zip(b.mid, b.inn, b.p)]
        b['place'] = b.groupby(k, sort=False).cumcount() + 1
        b['pid'] = right(b.p, b.bat, b.date)
        names |= {q: names['c:' + p] for q, p in zip(b.pid, b.p) if q not in names}
        B.append(pd.DataFrame(dict(mk=comp + b.mid.astype(str), date=b.date, comp=comp, pid=b.pid, team=b.bat, opp=b.bowl, inn=b.inn + 1, place=b.place, runs=b.runs, outs=b.outs)))
        d['wk'], d['c'], d['ok'] = d.kind.isin(BOWLERS).astype(int), d.runs + d.extras - d.byes, (~(d.wide | d.nb)).astype(int)
        w = d.groupby(k + ['bowler_id'], sort=False).agg(wkts=('wk', 'sum'), conc=('c', 'sum'), balls=('ok', 'sum')).reset_index().join(side, on=k)
        w['place'] = w.groupby(k, sort=False).cumcount() + 1
        w['pid'] = right(w.bowler_id, w.bowl, w.date)
        names |= {q: names['c:' + p] for q, p in zip(w.pid, w.bowler_id) if q not in names}
        W.append(pd.DataFrame(dict(mk=comp + w.mid.astype(str), date=w.date, comp=comp, pid=w.pid, team=w.bowl, opp=w.bat, inn=w.inn + 1, place=w.place, wkts=w.wkts, conc=w.conc, balls=w.balls)))
    return pd.concat(B, ignore_index=True), pd.concat(W, ignore_index=True), names


def main():
    from every_ball import root
    OUT.mkdir(parents=True, exist_ok=True)
    got, link, names = {}, {}, {}
    for fmt in ('TEST', 'ODI'):
        b, w, l, n = scorecards(fmt, root())
        got[fmt], names = (b, w), {**names, **n}
        link.update(l)
    from who_is_who import load
    for c, k in load()['scorecards'].items():                             # men joined by hand
        link.setdefault(f'c:{c}', f'k:{k}' if not k.startswith('k:') else k)
    b, w, n = t20()
    names, got['T20'] = {**n, **names}, (b, w)
    for fmt, two in got.items():
        for role, d in zip(('bat', 'bowl'), two):
            d['pid'] = d.pid.map(lambda p: link.get(p, p))
            cols = 'mk date comp pid team opp inn place'.split() + (['runs', 'outs'] if role == 'bat' else ['wkts', 'conc', 'balls'])
            d = d[cols].sort_values(['date', 'mk', 'inn', 'place'], kind='stable').reset_index(drop=True)
            d.to_parquet(OUT / f'{fmt}_{role}.parquet')
            print(fmt, role, len(d), d.mk.nunique(), d.date.min(), d.date.max(), 'most in an innings', d.place.max())
    men = {p for two in got.values() for d in two for p in d.pid}
    (OUT / 'men.json').write_text(json.dumps({p: names.get(p, p) for p in sorted(men)}, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
