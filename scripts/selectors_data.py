"""The Selectors: one row for every man in every match, in every kind of cricket on file, with what his batting and bowling were worth.

    python scripts/heavy.py scripts/selectors_data.py        # writes .refresh/selectors/ (git-ignored), about a minute
    python scripts/selectors_data.py --freeze                # once: data/baselines/selectors_people.zip, from the full Kaggle scorecards

  apps.parquet    who was in the eleven: Tests since 1877, ODIs since 1971, T20Is between full members since 2005, 11 T20 leagues
  perf.parquet    what he did there. bat and bowl are runs better than an average man in the same match conditions:
                  Tests and ODIs from the scorecards (`pni` in data/tests/hist_tests_box.json and data/white-ball/hist_odi_box.json, par from
                  the other men in the match); T20 from every ball, against the usual for the over, wickets down, league and year.
  people.parquet  name, country, birth date where known, stumpings, bowling
  events.parquet  the tournament and stage each international's file names, for the labels (tournaments.py)
Players are the site's `k:` ids (ESPNcricinfo scorecards) where a Cricsheet id could be tied to one, and `c:` ids where not.
"""
import json
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hist_odi  # noqa: E402
import hist_tests  # noqa: E402
from cricsheet_io import FULL_MEMBERS  # noqa: E402
from every_ball import FILES, GROUPS, load, root  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT, FROZEN = ROOT / '.refresh/selectors', ROOT / 'data/baselines/selectors_people.zip'
WICKET = 7                                                   # what a wicket costs in T20, in runs


def freeze():
    """Once, from the full Kaggle scorecards, which aren't in the repo: every player's name, birth date and style, and every stumping."""
    with zipfile.ZipFile(root() / 'historical/archive (2).zip') as z:
        P = pd.read_csv(z.open('players_info.csv'), usecols=['player_id', 'player_name', 'dob', 'batting_style', 'bowling_style'])
    rows = []
    for z, card, games, day in (('archive (2).zip', 'test_Batting_Card.csv', 'test_Matches_Data.csv', 'Match Start Date'), ('archive (3).zip', 'odi_Batting_Card.csv', 'odi_Matches_Data.csv', 'Match Date')):
        with zipfile.ZipFile(root() / 'historical' / z) as f:
            b, m = pd.read_csv(f.open(card), usecols=['Match ID', 'wicketType', 'fielders']), pd.read_csv(f.open(games), usecols=['Match ID', day])
        b = b[b.wicketType.astype(str).str.startswith('stump') & b.fielders.notna()].merge(m, on='Match ID')
        for who, date in zip(b.fielders.astype(str), b[day]):
            rows += [('k:' + n, date) for n in re.findall(r'\d+', who)[:1]]
    with zipfile.ZipFile(FROZEN, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, d in (('players', P), ('stumpings', pd.DataFrame(rows, columns=['pid', 'date']).drop_duplicates())):
            z.writestr(zipfile.ZipInfo(f'{name}.csv', (2026, 12, 28, 0, 0, 0)), d.to_csv(index=False, lineterminator='\n'), zipfile.ZIP_DEFLATED)
    print(len(P), 'players', FROZEN.stat().st_size // 1024, 'KB')


def frozen(name):
    with zipfile.ZipFile(FROZEN) as z:
        return pd.read_csv(z.open(f'{name}.csv'))


# one man the scorecards can't join: Kamran Ghulam's only ODI before they end was one in which he neither batted nor bowled
# Abdul Malik's Tests are the scorecards' and his one-day matches, from September 2024, the frozen Afghanistan file's (scripts/unnamed.py)
# Andrew Puttick's one match is on both files (out for 0, so his innings wasn't his alone); Gareth Breese's and Pankaj Dharmani's caps came before Cricsheet starts and their league matches after
SAME = {'35f4cf7e': 'k:70577', 'xd89ada6': 'k:95035', '637b6fbd': 'k:10404', 'fa92fc48': 'k:10464', 'eaa90ab4': 'k:4175'}


def links():
    """Cricsheet id -> scorecard id, from innings that match exactly in both sources."""
    kept = OUT / 'links.json'
    if kept.exists():
        return json.loads(kept.read_text())
    out = {}
    for m, kz, cz in ((hist_odi, 'kaggle_odis.zip', 'odis_json.zip'), (hist_tests, 'kaggle_tests.zip', 'tests_json.zip')):
        k, c = m.load_kaggle(ROOT / 'data/baselines' / kz), m.load_cricsheet(root() / cz)
        pairs = m.pair_matches(k[0], c[0])
        pairs = pairs[0] if isinstance(pairs, tuple) else pairs
        out.update(m.link_ids(pairs, k[1], k[2], c[1], c[2])[0])
    out = {c.removeprefix('c:'): k for c, k in out.items()}           # bare Cricsheet ids, as the ball files have them
    out.update(SAME)
    kept.write_text(json.dumps(out))
    return out


def afghans(link, apps, names):
    """Cricsheet withholds Afghanistan's matches, so its men's league records have to be tied to their scorecards by name: only where one league
    name fits one Afghan, the busiest of each if there are more."""
    caps = apps[(apps.team == 'Afghanistan') & apps.pid.str.startswith('k:')].pid.value_counts()
    P = frozen('players')
    full = dict(zip('k:' + P.player_id.astype(int).astype(str), P.player_name.astype(str).str.lower()))
    club = apps[apps.pid.str.startswith('c:') & (apps.fmt == 'LEAGUE')].pid.value_counts()
    by = {}
    for c in club.index[::-1]:
        by[names.get(c[2:], '').lower().replace('-', ' ')] = c
    return {c[2:]: k for k in caps.index[::-1] if (c := by.get(full.get(k, '').replace('-', ' ')))}


def box(path, fmt):
    d = json.loads((ROOT / path).read_text(encoding='utf-8'))
    ids, teams = np.array(d['player_ids']), np.array(d['teams'])
    m = pd.DataFrame(d['matches'], columns=d['match_cols'])[['date', 't1', 't2']]
    b, w = pd.DataFrame(d['bat'], columns=d['bat_cols']), pd.DataFrame(d['bowl'], columns=d['bowl_cols'])
    b['inns'] = b.get('inns', 1)
    x = b[['p', 'm', 't', 'o', 'inns', 'runs', 'balls', 'outs', 'pni']].rename(columns=dict(pni='bat', balls='faced')).merge(
        w[['p', 'm', 't', 'o', 'balls', 'conc', 'wkts', 'pni']].rename(columns=dict(pni='bowl')), how='outer', on=['p', 'm', 't', 'o'])
    x = x.join(m, on='m')
    names = dict(zip(d['player_ids'], [c or n for c, n in zip(d['cs'], d['players'])]))
    return pd.DataFrame(dict(fmt=fmt, comp=fmt, date=x.date, team=teams[x.t], opp=teams[x.o], pid=ids[x.p], **{k: x[k] for k in ('inns', 'runs', 'faced', 'outs', 'bat', 'balls', 'conc', 'wkts', 'bowl')})), names


def t20():
    d = load('T20', ['comp', 'mid', 'date', 'bat', 'bowl', 'over', 'inn', 'striker_id', 'bowler_id', 'striker', 'non', 'non_id', 'bowler', 'runs', 'extras', 'byes', 'wide', 'nb', 'kind', 'out', 'winner'])
    year = d.date.str[:4].astype(int)
    fell = (d.kind != '').astype(int)
    inn = d.groupby(['comp', 'mid', 'inn'], sort=False).ngroup()
    down = (fell.groupby(inn, sort=False).cumsum() - fell).clip(0, 9)
    faced, own = ~d.wide, (d.kind != '') & (d.out == d.striker)
    wkt = d.kind.isin(['bowled', 'caught', 'lbw', 'stumped', 'hit wicket', 'caught and bowled'])
    conceded = d.runs + d.extras - d.byes
    cell, season = d.over * 10 + down, d.comp + year.astype(str)

    def usual(y, on):
        """The mean for the over and wickets down, times how that league's season ran."""
        a = y.where(on).groupby(cell).transform('mean')
        return a * y.where(on).groupby(season).transform('sum') / a.where(on).groupby(season).transform('sum')
    legal = ~(d.wide | d.nb)
    d['bat_v'] = np.where(faced, d.runs - usual(d.runs, faced), 0) - WICKET * (own - np.where(faced, usual(own.astype(float), faced), 0))
    every = pd.Series(True, d.index)
    d['bowl_v'] = usual(conceded, every) - conceded + WICKET * (wkt - usual(wkt.astype(float), every))
    d['fc'], d['ow'], d['cc'], d['wk'], d['lg'] = faced.astype(int), own.astype(int), conceded, wkt.astype(int), legal.astype(int)
    k = ['comp', 'mid', 'date']
    b = d.groupby(k + ['bat', 'bowl', 'striker_id'], sort=False).agg(runs=('runs', 'sum'), faced=('fc', 'sum'), outs=('ow', 'sum'), bat_=('bat_v', 'sum'))
    w = d.groupby(k + ['bowl', 'bat', 'bowler_id'], sort=False).agg(balls=('lg', 'sum'), conc=('cc', 'sum'), wkts=('wk', 'sum'), bowl_=('bowl_v', 'sum'))
    b.index.names = w.index.names = k + ['team', 'opp', 'pid']
    b['inns'] = 1
    x = b.join(w, how='outer').rename(columns=dict(bat_='bat', bowl_='bowl')).reset_index()
    x['fmt'] = np.where(x.comp == 'T20I', 'T20I', 'LEAGUE')
    # where he batted: the order men first came to the crease
    order = pd.concat([d[['comp', 'mid', 'inn', 'striker_id']].rename(columns=dict(striker_id='pid')).assign(at=np.arange(len(d)) * 2.),
                       d[['comp', 'mid', 'inn', 'non_id']].rename(columns=dict(non_id='pid')).assign(at=np.arange(len(d)) * 2. + 1)])
    first = order.groupby(['comp', 'mid', 'inn', 'pid'], sort=False)['at'].min().reset_index()
    first['pos'] = first.groupby(['comp', 'mid', 'inn'], sort=False)['at'].rank().astype(int)
    x = x.merge(first[['comp', 'mid', 'pid', 'pos']].drop_duplicates(['comp', 'mid', 'pid']), how='left', on=['comp', 'mid', 'pid'])
    names = {**dict(zip(d.bowler_id, d.bowler)), **dict(zip(d.striker_id, d.striker))}
    return x.drop(columns='mid'), names


def elevens(link):
    """Everybody named in a side, whether or not he batted or bowled."""
    rows, names, other, events = [], {}, {}, []
    for m, kz, fmt in ((hist_tests, 'kaggle_tests.zip', 'TEST'), (hist_odi, 'kaggle_odis.zip', 'ODI')):
        with zipfile.ZipFile(ROOT / 'data/baselines' / kz) as z:
            M = pd.read_csv(z.open(next(n for n in z.namelist() if 'Matches' in n)))
            if fmt == 'ODI':                                 # no list of the eleven, but the batting card has those who did not bat
                card = pd.read_csv(z.open('odi_Batting_Card.csv'), usecols=['Match ID', 'team', 'batsman']).dropna()
                card = card.groupby(['Match ID', 'team']).batsman.agg(lambda x: str([str(int(p)) for p in dict.fromkeys(x)]))
                for t in ('Team1', 'Team2'):
                    M[f'{t} Playing 11'] = [card.get((a, b)) for a, b in zip(M['Match ID'], M[f'{t} Name'])]
        when = M['Match Start Date' if fmt == 'TEST' else 'Match Date']
        for t, o in (('Team1', 'Team2'), ('Team2', 'Team1')):
            for date, team, opp, xi in zip(when, M[f'{t} Name'], M[f'{o} Name'], M[f'{t} Playing 11']):
                if isinstance(xi, str):
                    rows += [(fmt, fmt, date, team, opp, 'k:' + x) for x in json.loads(xi.replace("'", '"'))]
    last = {f: max(r[2] for r in rows if r[0] == f) for f in ('TEST', 'ODI')}
    for comp in ['TEST', 'ODI', *GROUPS['T20']]:
        fmt = comp if comp in ('TEST', 'ODI', 'T20I') else 'LEAGUE'
        with zipfile.ZipFile(root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip')) as z:
            for n in z.namelist():
                if not n.endswith('.json'):
                    continue
                i = json.loads(z.read(n))['info']
                t, date = i['teams'], i['dates'][0]
                if i.get('gender') == 'male' and fmt != 'LEAGUE' and len(t) == 2:
                    e = i.get('event') or {}
                    events.append((fmt, date, *t, e.get('name'), e.get('stage')))
                if i.get('gender') == 'male' and fmt != 'LEAGUE':       # men of the associate countries
                    who = i.get('registry', {}).get('people', {})
                    other.update({link.get(who.get(p, p), 'c:' + who.get(p, p)): a for a in t if a not in FULL_MEMBERS for p in i.get('players', {}).get(a, [])})
                if i.get('gender') != 'male' or len(t) != 2 or (fmt != 'LEAGUE' and not set(t) <= FULL_MEMBERS) or (fmt in last and date <= last[fmt]) or (comp == 'TEST' and i.get('match_type') != 'Test'):
                    continue
                who = i.get('registry', {}).get('people', {})
                for a, b in ((t[0], t[1]), (t[1], t[0])):
                    for p in i.get('players', {}).get(a, []):
                        names[who.get(p, p)] = p
                        rows.append((fmt, comp, date, a, b, link.get(who.get(p, p), 'c:' + who.get(p, p))))
    pd.DataFrame(events, columns=['fmt', 'date', 'a', 'b', 'event', 'stage']).to_parquet(OUT / 'events.parquet')
    return pd.DataFrame(rows, columns=['fmt', 'comp', 'date', 'team', 'opp', 'pid']).drop_duplicates(), names, other


def stumpings(link):
    """Every stumping on file: who and when. It is how a wicketkeeper is known, from the day of his first one."""
    rows = []
    rows += frozen('stumpings').itertuples(index=False, name=None)
    for comp in ['TEST', 'ODI', *GROUPS['T20']]:
        with zipfile.ZipFile(root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip')) as z:
            for n in z.namelist():
                raw = z.read(n)
                if n.endswith('.json') and b'stumped' in raw:
                    d = json.loads(raw)
                    who = d['info'].get('registry', {}).get('people', {})
                    rows += [(link.get(who.get(f['name']), 'c:' + who.get(f['name'], '')), d['info']['dates'][0]) for i in d['innings'] for o in i.get('overs', []) for b in o['deliveries']
                             for w in b.get('wickets', []) if w['kind'] == 'stumped' for f in w.get('fielders', []) if 'name' in f]
    return pd.DataFrame(rows, columns=['pid', 'date']).drop_duplicates().sort_values(['pid', 'date'])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    link = links()
    apps, n4, other = elevens(link)
    tied = afghans(link, apps, n4)
    link.update(tied)
    apps['pid'] = apps.pid.map(lambda p: tied.get(p[2:], p) if p.startswith('c:') else p)
    print(len(tied), 'Afghans tied by name')
    tests, n1 = box('data/tests/hist_tests_box.json', 'TEST')
    odis, n2 = box('data/white-ball/hist_odi_box.json', 'ODI')
    short, n3 = t20()
    tie = lambda p: link.get(p, 'c:' + p)
    short['pid'] = short.pid.map(tie)
    whole = lambda p: tie(p[2:]) if p.startswith('c:') else p         # an ODI-only link can tie a Test player, and the other way round
    perf = pd.concat([tests, odis, short], ignore_index=True)
    perf['pid'], apps['pid'] = perf.pid.map(whole), apps.pid.map(whole)
    names = {**{tie(k): v for k, v in {**n3, **n4}.items()}, **{whole(k): v for k, v in n2.items()}, **{whole(k): v for k, v in n1.items()}}
    ids = sorted(set(perf.pid) | set(apps.pid))
    P = frozen('players')
    P.index = 'k:' + P.player_id.astype(int).astype(str)
    people = pd.DataFrame(dict(pid=ids))
    people['name'] = people.pid.map(names)
    people['name'] = people.name.fillna(people.pid.map(P.player_name))          # men who never batted or bowled
    people['born'], people['bats'], people['bowls'] = people.pid.map(P.dob), people.pid.map(P.batting_style), people.pid.map(P.bowling_style)
    back = {k: c for c, k in link.items()}
    people['cs'] = [back.get(p, p[2:] if p.startswith('c:') else None) for p in ids]
    style = pd.read_csv(ROOT / 'data/bowler_styles.csv').set_index('cricsheet_id')['style']
    people['style'] = people.cs.map(style)
    for c in ('outs', 'inns', 'faced', 'balls', 'wkts', 'runs', 'conc', 'bat', 'bowl', 'pos'):
        perf[c] = perf[c].astype('float32')
    perf.to_parquet(OUT / 'perf.parquet')
    apps.to_parquet(OUT / 'apps.parquet')
    keep = stumpings(link)
    keep['pid'] = keep.pid.map(whole)
    keep.to_parquet(OUT / 'stumpings.parquet')
    people['associate'] = people.pid.map({whole(k): v for k, v in other.items()})
    people['stumpings'] = people.pid.map(keep.groupby('pid').size()).fillna(0).astype(int)
    people.to_parquet(OUT / 'people.parquet')
    split = sorted(set(people.cs.dropna()) & {p[2:] for p in ids if p.startswith('c:')} & set(link))
    assert not split, f'one man under two ids: {split[:5]}'
    print(len(link), 'ids tied;', len(perf), 'performances;', len(apps), 'appearances;', len(people), 'players,', int(people.born.notna().sum()), 'with a birth date')
    print(perf.groupby('fmt')[['bat', 'bowl']].agg(['mean', 'std', 'count']).round(2).to_string())
    print(apps.groupby('fmt').date.agg(['min', 'max', 'size']).to_string())


if __name__ == '__main__':
    freeze() if sys.argv[1:] == ['--freeze'] else main()
