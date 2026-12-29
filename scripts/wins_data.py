"""One player-by-match table for every format, for scripts/wins.py: who played, what he scored, bowled and caught.

    python scripts/heavy.py scripts/wins_data.py                 # writes .refresh/wins/*.parquet (git-ignored)
    ... wins_data.py tests | odis | odiballs | t20               # one part; the first two can run side by side, then the last two
    python scripts/wins_data.py --freeze raw                     # once: data/baselines/wins_field.zip, from the full Kaggle scorecards

Tests (1877 on) and ODIs (1971 on) between full members come from the scorecards that hist_tests.py and hist_odi.py read, T20Is and the
11 leagues from the balls. Afghanistan's 23 T20Is on file (every_ball.afghans) are in, with no catches. Tables, one file each per format (TEST, ODI, T20):

    match   mk comp date season venue country t0 t1 res        res: 1 side 0 won, 0 side 1 won, .5 drawn or tied, NaN no result
    xi      mk side pid ct st ro                               the eleven (and any substitute who batted or bowled); catches, stumpings, run outs
    bat     mk side inn pid pos runs balls outs  [cost pr pc]  one row per innings
    bowl    mk side inn pid balls conc wkts      [cost pr pc]

Where every ball of a limited-overs match is on file: cost is what the wickets took off the runs a side could still expect; pr and pc are the
usual runs and the usual cost of wickets in the overs he batted or bowled in, so a man is held against the same part of an innings.
ODIs have it from 2002 in a separate pair of files, ODIB_bat and ODIB_bowl.
"""
import argparse
import ast
from collections import Counter
from functools import partial
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import FULL_MEMBERS, link_by_name, matches as read_matches  # noqa: E402
import every_ball  # noqa: E402
from every_ball import BOWLERS, FILES, GROUPS, OURS, root  # noqa: E402
import hist_odi  # noqa: E402
import hist_tests  # noqa: E402
from venues import CITY_COUNTRY  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT, FIELD = ROOT / '.refresh' / 'wins', ROOT / 'data' / 'baselines' / 'wins_field.zip'
KEEPERS = 'ct st ro'.split()
load = partial(every_ball.load, ours=True)             # with the Afghanistan T20Is we hold ourselves. sides_data.py puts its own in


def freeze(raw):
    """The elevens and the named fielders. The trimmed scorecards in data/baselines leave them out."""
    rows = []
    for name, fmt in (('archive (2).zip', 'test'), ('archive (3).zip', 'odi')):
        z = zipfile.ZipFile(Path(raw) / 'historical' / name)
        M = pd.read_csv(z.open(f'{fmt}_Matches_Data.csv'), low_memory=False)
        B = pd.read_csv(z.open(f'{fmt}_Batting_Card.csv'), usecols=['Match ID', 'team', 'wicketType', 'fielders'])
        did = Counter()
        for m, t, kind, who in B[B.fielders.notna() & B.wicketType.isin(['caught', 'stumping', 'run out'])].itertuples(index=False):
            who = [x for x in ast.literal_eval(who) if x.isdigit()]
            for x in who[:1] if kind != 'run out' else who[:2]:
                did[m, x, kind] += 1 / (len(who[:2]) if kind == 'run out' else 1)
        for r in M.to_dict('records'):
            for t in ('Team1', 'Team2'):
                xi = r[f'{t} Playing 11']
                for x in ast.literal_eval(xi) if isinstance(xi, str) else []:
                    rows.append((fmt[0], r['Match ID'], t[-1], x, *(f'{did[r["Match ID"], x, k]:g}' if did[r['Match ID'], x, k] else '' for k in ('caught', 'stumping', 'run out'))))
    text = '\n'.join(','.join(map(str, r)) for r in [('fmt', 'match', 'side', 'player', 'ct', 'st', 'ro'), *rows]) + '\n'
    with zipfile.ZipFile(FIELD, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(zipfile.ZipInfo('wins_field.csv', (2026, 12, 27, 0, 0, 0)), text, zipfile.ZIP_DEFLATED)
    print(len(rows), 'rows', FIELD.stat().st_size // 1024, 'KB')


def result(text, t0, t1):
    s = str(text)
    if s.startswith('{'):
        o = json.loads(s)
        s = o['winner'] + ' won' if 'winner' in o else {'draw': 'drawn', 'tie': 'tied'}.get(o.get('result'), '')
    for t, v in ((t0, 1.), (t1, 0.)):
        if s.startswith(t + ' won'):
            return v
    return .5 if 'drawn' in s or 'tied' in s.lower() or 'match tied' in s.lower() else np.nan


def season(info):
    return str(info.get('season', info['dates'][0][:4]))


def from_json(path, keep, names=None):
    """Elevens, fielding, result and place of the matches in `keep` (None: all men's matches)."""
    match, xi = [], []
    for stem, d in read_matches(path):
        i = d['info']
        if (keep is not None and stem not in keep) or i.get('gender') != 'male' or len(i.get('teams', [])) != 2:
            continue
        who, t = i.get('registry', {}).get('people', {}), i['teams']
        if names is not None:
            names.update({f'c:{p}': n for n, p in who.items()})
        did = {}
        for inn in d.get('innings', []):
            if inn.get('super_over'):
                continue
            for ov in inn.get('overs', []):
                for b in ov['deliveries']:
                    for w in b.get('wickets', []):
                        f = [who.get(x['name'], x['name']) for x in w.get('fielders', []) if 'name' in x and not x.get('substitute')]
                        k = {'caught': 'ct', 'stumped': 'st', 'run out': 'ro'}.get(w['kind'])
                        if w['kind'] == 'caught and bowled':
                            k, f = 'ct', [who.get(b['bowler'], b['bowler'])]
                        for x in (f[:2] if k == 'ro' else f[:1]) if k else []:
                            did.setdefault(x, Counter())[k] += 1 / len(f[:2]) if k == 'ro' else 1
        o = i.get('outcome', {})
        res = 1. if o.get('winner') == t[0] else 0. if o.get('winner') == t[1] else .5 if o.get('result') in ('draw', 'tie') else np.nan
        match.append((f'c:{stem}', i['dates'][0], season(i), i.get('venue') or '', CITY_COUNTRY.get(i.get('city')) or CITY_COUNTRY.get((i.get('venue') or '').split(',')[0]) or '', t[0], t[1], res))
        for s, n in enumerate(t):
            for x in i.get('players', {}).get(n, []):
                p = who.get(x, x)
                xi.append((f'c:{stem}', s, f'c:{p}', *(did.get(p, {}).get(k, 0) for k in KEEPERS)))
    return pd.DataFrame(match, columns='mk date season venue country t0 t1 res'.split()), pd.DataFrame(xi, columns=['mk', 'side', 'pid', *KEEPERS])


def scorecards(fmt, raw):
    """Tests or ODIs between full members, from the Kaggle scorecards and Cricsheet's matches since."""
    mod, name = (hist_tests, 'tests') if fmt == 'TEST' else (hist_odi, 'odis')
    km, kb, kw, *_, knames, _ = mod.load_kaggle(ROOT / 'data' / 'baselines' / f'kaggle_{name}.zip')
    got = mod.load_cricsheet(raw / f'{name}_json.zip')
    cm, cb, cw, cnames = got[0], got[1], got[2], got[-1]
    pairs = mod.pair_matches(km, cm)
    pairs = pairs[0] if isinstance(pairs, tuple) else pairs
    link, _ = mod.link_ids(pairs, kb, kw, cb, cw)
    link.update(link_by_name(link, (kb, kw), (cb, cw), knames, cnames, pairs, dict(zip([*km.key, *cm.key], [*km.date, *cm.date]))))
    last = km.date.max()
    new = cm[(cm.date > last) & ~cm.key.isin(pairs)]
    full = lambda m: m[m.t1.isin(FULL_MEMBERS) & m.t2.isin(FULL_MEMBERS)]
    km, new = full(km), full(new)
    m = pd.DataFrame(dict(mk=km.key, date=km.date, season=km.date.str[:4], venue=km.ground, country=km.country, t0=km.t1, t1=km.t2,
                          res=[result(r.result, r.t1, r.t2) for r in km.itertuples()]))
    m2, x2 = from_json(raw / f'{name}_json.zip', {k[2:] for k in new.key})
    x2['pid'] = x2.pid.map(lambda p: link.get(p, p))
    m2['season'] = m2.date.str[:4]
    m = pd.concat([m, m2], ignore_index=True)
    f = pd.read_csv(FIELD)
    f = f[f.fmt == fmt[0].lower()].fillna(0)
    x = pd.DataFrame(dict(mk='k:' + f.match.astype(str), side=f.side - 1, pid='k:' + f.player.astype(str), ct=f.ct, st=f.st, ro=f.ro))
    x = pd.concat([x, x2], ignore_index=True)
    bat, bowl = pd.concat([kb, cb[cb.mk.isin(set(new.key))]], ignore_index=True), pd.concat([kw, cw[cw.mk.isin(set(new.key))]], ignore_index=True)
    for d in (bat, bowl):
        d['pid'] = d.pid.map(lambda p: link.get(p, p))
        if 'inn' not in d:
            d['inn'] = 0
    m['comp'] = fmt
    save(fmt, m, x, bat, bowl)
    return pairs, link, {**{link.get(k, k): v for k, v in cnames.items()}, **knames}, cnames


def save(fmt, m, x, bat, bowl, tag=''):
    t0 = m.set_index('mk').t0
    out = []
    for d in (bat, bowl):
        d = d[d.mk.isin(t0.index)].copy()
        d['side'] = (d.team.to_numpy() != d.mk.map(t0).to_numpy()).astype(int)
        out.append(d)
    bat, bowl = out
    if fmt == 'ODI' and not tag:                 # side batting first = innings 1; the scorecards list sides in batting order
        bat['inn'], bowl['inn'] = bat.side + 1, 2 - bowl.side
    bat['pos'] = bat.groupby(['mk', 'side', 'inn'], sort=False).cumcount() + 1
    keep = lambda d, c: d[[k for k in c.split() if k in d]].reset_index(drop=True)
    bat, bowl = keep(bat, 'mk side inn pid pos runs balls outs cost pr pc'), keep(bowl, 'mk side inn pid balls conc wkts cost pr pc')
    if not tag:
        x = x[x.mk.isin(t0.index)]
        more = pd.concat([bat[['mk', 'side', 'pid']], bowl[['mk', 'side', 'pid']]]).drop_duplicates()
        x = pd.concat([x, more], ignore_index=True).fillna(0).drop_duplicates(['mk', 'pid'])
        x.reset_index(drop=True).to_parquet(OUT / f'{fmt}_xi.parquet')
        m = m.sort_values(['date', 'mk']).reset_index(drop=True)
        m.to_parquet(OUT / f'{fmt}_match.parquet')
        print(fmt, len(m), 'matches', len(x), 'player-matches; no result', int(m.res.isna().sum()), '; elevens not 11:', int((x.groupby(['mk', 'side']).size() != 11).sum()), flush=True)
    bat.to_parquet(OUT / f'{fmt}{tag}_bat.parquet')
    bowl.to_parquet(OUT / f'{fmt}{tag}_bowl.parquet')


def resources(d, full):
    """Runs still to come from b legal balls left and w wickets down in a first innings: Z(1 - exp(-c b / Z)), as in Duckworth and
    Lewis, with a Z and a c for each number of wickets, both falling as wickets fall."""
    from scipy.optimize import least_squares
    f = d[(d.inn == 0) & (d.length == full)]
    g = pd.DataFrame(dict(b=f.left_, w=f.down.clip(upper=9), y=f.total - f.before)).groupby(['w', 'b']).y.agg(['mean', 'size']).reset_index()
    w, b, y, n = g.w.to_numpy(), g.b.to_numpy(float), g['mean'].to_numpy(), np.sqrt(g['size'].to_numpy(float))

    def table(p):
        z, c = np.exp(p[0] - np.r_[0, np.cumsum(np.exp(p[1:10]))]), np.exp(p[10] - np.r_[0, np.cumsum(np.exp(p[11:20]))])
        return z, c
    def miss(p):
        z, c = table(p)
        return n * (z[w] * (1 - np.exp(-c[w] * b / z[w])) - y)
    p = least_squares(miss, np.r_[np.log(1.6 * y[w == 0].max()), np.full(9, -2.), np.log(1.6 if full < 200 else 1.2), np.full(9, -3.)]).x
    z, c = table(p)
    k = np.arange(full + 1)[:, None]
    return np.c_[z * (1 - np.exp(-c * k / z)), np.zeros(full + 1)]


def balls(group, full):
    """Batting and bowling lines with dre, from every ball of a limited-overs format."""
    d = load(group, 'comp mid date inn bat bowl over ball legal striker non striker_id non_id bowler_id runs extras byes wide nb kind out target_overs overs'.split())
    if group != 'ODI':
        d = d[d.inn < 2]
    d = d[d.inn < 2].reset_index(drop=True)
    d['mk'] = 'c:' + d.mid
    d['ing'] = d.groupby(['mk', 'inn'], sort=False).ngroup()
    fell = (d.kind != '').astype(int)
    d['down'] = (fell.groupby(d.ing).cumsum() - fell).clip(upper=10)
    d['tot'] = d.runs + d.extras
    d['before'] = d.groupby('ing').tot.cumsum() - d.tot
    d['total'] = d.groupby('ing').tot.transform('sum')
    d['full'] = full
    length = np.where((d.inn == 1) & d.target_overs.notna(), d.target_overs.astype(float), d.overs.fillna(full // 6).astype(float))
    d['length'] = np.minimum(np.round(np.nan_to_num(length, nan=full / 6) * 6), full)
    d['left_'] = (d.length - d.legal).clip(0, full).astype(int)
    t = resources(d, full)
    legal = (~(d.wide | d.nb)).astype(int)
    # a run-out non-striker pays for the wicket; everything else is the striker's
    ro_non = (d.kind != '') & (d.out == d.non)
    wicket = np.where(d.kind != '', t[(d.left_ - legal).clip(lower=0), (d.down + fell).clip(upper=10)] - t[(d.left_ - legal).clip(lower=0), d.down], 0)
    d['outs'] = fell
    faced = ~d.wide
    d['cost'] = -wicket
    # the usual ball of that over of an innings: runs and wickets' worth
    pr, pc = (d.groupby('over')[c].transform('mean') for c in ('tot', 'cost'))
    a = pd.DataFrame(dict(mk=d.mk, inn=d.inn + 1, team=d.bat, pid=d.striker_id, runs=d.runs, balls=faced.astype(int), outs=np.where(ro_non, 0, fell),
                          cost=np.where(ro_non, 0, d.cost), pr=np.where(faced, pr, 0), pc=np.where(faced, pc, 0)))
    n = pd.DataFrame(dict(mk=d.mk, inn=d.inn + 1, team=d.bat, pid=d.non_id, runs=0, balls=0, outs=np.where(ro_non, 1, 0), cost=np.where(ro_non, d.cost, 0.), pr=0., pc=0.))
    a['k'], n['k'] = np.arange(len(d)) * 2, np.arange(len(d)) * 2 + 1
    bat = pd.concat([a, n]).sort_values('k').groupby(['mk', 'inn', 'team', 'pid'], sort=False)[['runs', 'balls', 'outs', 'cost', 'pr', 'pc']].sum().reset_index()
    own = d.kind.isin(BOWLERS)
    w = pd.DataFrame(dict(mk=d.mk, inn=d.inn + 1, team=d.bowl, pid=d.bowler_id, balls=legal, conc=d.tot - d.byes, wkts=own.astype(int),
                          cost=np.where(own, d.cost, 0), pr=pr, pc=pc))
    bowl = w.groupby(['mk', 'inn', 'team', 'pid'], sort=False)[['balls', 'conc', 'wkts', 'cost', 'pr', 'pc']].sum().reset_index()
    ends = d.groupby('ing', sort=False).tail(1)
    end = pd.DataFrame(dict(mk=ends.mk, inn=ends.inn + 1, team=ends.bat, total=ends.total,
                            start=t[ends.length.astype(int), 0], stop=t[(ends.left_ - legal[ends.index]).clip(lower=0), (ends.down + fell[ends.index]).clip(upper=10)]))
    for x in (bat, bowl):
        x['pid'] = 'c:' + x.pid
    return bat, bowl, end, t


def cards(fmt):
    """Tests or ODIs from scorecards, with the names, and the links between Cricsheet's and Cricinfo's numbers."""
    pairs, link, names, cs = scorecards(fmt, root())
    for name, x in (('names', {**{link.get(k, k): v for k, v in cs.items()}, **names}), ('link', link), ('pairs', pairs)):
        (OUT / f'{name}_{fmt}.json').write_text(json.dumps(x, ensure_ascii=False), encoding='utf-8')


def read(name):
    return json.loads((OUT / f'{name}.json').read_text(encoding='utf-8'))


def linked():
    return {**read('link_ODI'), **read('link_TEST')}


def names():
    return {**read('names_T20'), **read('names_ODI'), **read('names_TEST')}


def odi_balls():
    """After both scorecard parts: the ODIs with every ball on file."""
    link, pairs = linked(), read('pairs_ODI')
    m = pd.read_parquet(OUT / 'ODI_match.parquet')
    bat, bowl, end, table = balls('ODI', 300)
    for x in (bat, bowl, end):
        x['mk'] = x.mk.map(lambda k: pairs.get(k, k))
    for x in (bat, bowl):
        x['pid'] = x.pid.map(lambda p: link.get(p, p))
    save('ODI', m, None, bat, bowl, 'B')
    end.to_parquet(OUT / 'ODI_end.parquet')
    np.save(OUT / 'ODI_table.npy', table)


def t20():
    """After both scorecard parts: T20Is and the leagues."""
    raw, link = root(), linked()
    bat, bowl, end, table = balls('T20', 120)
    ms, xs, names = [], [], {}
    for comp in GROUPS['T20']:
        a, b = from_json(raw / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip'), None if comp != 'T20I' else set(bat.mk.str[2:]), names)
        a['comp'] = comp
        if comp == 'T20I':
            more = from_json(OURS, set(bat.mk.str[2:]), names)                           # raw/ may lack its twin of Afghanistan matches
            a, b = pd.concat([a, more[0]]).drop_duplicates('mk'), pd.concat([b, more[1]]).drop_duplicates(['mk', 'pid'])
            a = a[a.t0.isin(FULL_MEMBERS) & a.t1.isin(FULL_MEMBERS)]
            a['season'] = a.date.str[:4]
        ms.append(a)
        xs.append(b)
    m, x = pd.concat(ms, ignore_index=True).drop_duplicates('mk'), pd.concat(xs, ignore_index=True)
    for d in (x, bat, bowl):
        d['pid'] = d.pid.map(lambda p: link.get(p, p))
    save('T20', m, x, bat, bowl)
    end.to_parquet(OUT / 'T20_end.parquet')
    np.save(OUT / 'T20_table.npy', table)
    (OUT / 'names_T20.json').write_text(json.dumps({link.get(p, p): n for p, n in names.items()}, ensure_ascii=False), encoding='utf-8')


PARTS = dict(tests=lambda: cards('TEST'), odis=lambda: cards('ODI'), odiballs=odi_balls, t20=t20)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--freeze')
    ap.add_argument('parts', nargs='*', help='tests and odis, then odiballs and t20; all four if left out')
    a = ap.parse_args()
    if a.freeze:
        freeze(a.freeze)
    else:
        OUT.mkdir(parents=True, exist_ok=True)
        for p in a.parts or PARTS:
            PARTS[p]()
