"""Myth Lab's working tables, kept out of git in .refresh/myths/: one row per match, and every ball with what was expected of it.

    python scripts/heavy.py --need 3 scripts/myth_data.py            # matches, reviews and associate games, then all balls (about 5 minutes)
    python scripts/heavy.py --need 3 scripts/myth_data.py ODI look   # one group, one part

Reads raw/every_ball (scripts/every_ball.py), the Cricsheet ZIPs, and the full scorecards in raw/historical for everything before ball-by-ball.
"""
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from cricsheet_io import FULL_MEMBERS
from who_is_who import right_ids
from every_ball import COLS, FILES, GROUPS, LEAGUES, expected, load, root
from venues import CITY_COUNTRY

OUT = Path(os.environ.get('MYTHS_OUT') or Path(__file__).resolve().parent.parent / '.refresh' / 'myths')
KO = re.compile(r'(?<!3rd place )(?:\bfinal|semi|quarter|eliminator|qualifier|knock|challenger|play-?off)', re.I)
ASIA = {'India', 'Pakistan', 'Sri Lanka', 'Bangladesh', 'UAE', 'United Arab Emirates'}
FMT = {c: g for g, cs in GROUPS.items() for c in cs}


def half(mid):
    return 'look' if hashlib.md5(f'myth lab {mid}'.encode()).digest()[0] % 2 == 0 else 'confirm'


def zips():
    for c in ('TEST', 'ODI', 'T20I', 'IPL', *LEAGUES):
        yield c, root() / FILES.get(c, f'leagues/{c.lower()}_male_json.zip')


# -------------------------------------------------------------------------------------------------------------------- matches
def ball_rows(d, mid, comp):
    """The associate internationals, in every_ball's shape."""
    i, t = d['info'], d['info']['teams']
    who = i.get('registry', {}).get('people', {})
    for n, inn in enumerate(x for x in d['innings'] if not x.get('super_over')):
        bat, legal, tgt = inn['team'], 0, inn.get('target', {})
        for ov in inn.get('overs', []):
            for q, b in enumerate(ov['deliveries']):
                e = b.get('extras', {})
                w = [x for x in b.get('wickets', []) if x['kind'] not in ('retired hurt', 'retired not out')]
                a, o, c = b['batter'], b['non_striker'], b['bowler']
                yield (comp, mid, i['dates'][0], i.get('venue'), n, bat, t[1] if bat == t[0] else t[0], ov['over'], q, legal, a, o, c, who.get(a, a),
                       who.get(o, o), who.get(c, c), b['runs']['batter'], b['runs']['extras'], e.get('byes', 0) + e.get('legbyes', 0), 'wides' in e,
                       'noballs' in e, w[0]['kind'] if w else '', w[0]['player_out'] if w else '', i.get('outcome', {}).get('winner') or '',
                       i.get('toss', {}).get('winner') == bat, tgt.get('runs'), tgt.get('overs'), i.get('overs'))
                legal += not ('wides' in e or 'noballs' in e)


def cricsheet():
    out, reviews, extra, lines = [], [], [], []
    for comp, path in zips():
        fmt = FMT[comp]
        with zipfile.ZipFile(path) as z:
            for name in sorted(n for n in z.namelist() if n.endswith('.json')):
                d = right_ids(json.loads(z.read(name)))
                i, mid = d['info'], name[:-5]
                t = i['teams']
                if i.get('gender') != 'male' or len(t) != 2 or (comp == 'TEST' and i.get('match_type') != 'Test'):
                    continue
                assoc = comp in ('TEST', 'ODI', 'T20I') and not set(t) <= FULL_MEMBERS
                if comp == 'TEST' and assoc:
                    continue
                o, e, who = i.get('outcome', {}), i.get('event', {}), i.get('registry', {}).get('people', {})
                inns = []
                for inn in (x for x in d.get('innings', []) if not x.get('super_over')):
                    runs = wkts = balls = 0
                    for ov in inn.get('overs', []):
                        for b in ov['deliveries']:
                            x = b.get('extras', {})
                            runs += b['runs']['total']
                            balls += not ('wides' in x or 'noballs' in x)
                            wkts += sum(w['kind'] not in ('retired hurt', 'retired not out') for w in b.get('wickets', []))
                            if 'review' in b and b['review'].get('type') == 'wicket':
                                r = b['review']
                                reviews.append((fmt, comp, mid, r.get('by') == inn['team'], r['decision'] == 'upheld', bool(r.get('umpires_call')), assoc))
                    runs += sum((inn.get('penalty_runs') or {}).values())
                    inns.append((inn['team'], runs, wkts, balls, bool(inn.get('declared'))))
                if not inns:
                    continue
                first = inns[0][0]
                second = t[1] if first == t[0] else t[0]
                xi = [[who.get(p, p) for p in i.get('players', {}).get(k, [])] for k in (first, second)]
                stage = str(e.get('stage', ''))
                out.append(dict(fmt=fmt, comp=comp, mid=mid, date=i['dates'][0], end=i['dates'][-1], first=first, second=second, toss=i.get('toss', {}).get('winner', ''),
                                choice=i.get('toss', {}).get('decision', ''), winner=o.get('winner', ''), result=o.get('result', 'win'),
                                dls='method' in o, by=json.dumps(o.get('by', {})), ko=bool(KO.search(stage)) and 'place' not in stage.lower(), event=e.get('name', '') or '', season=str(i.get('season', '')),
                                venue=(i.get('venue') or '').split(',')[0], country=CITY_COUNTRY.get(i.get('city') or i.get('venue', ''), ''), xi1=xi[0], xi2=xi[1],
                                inns=json.dumps(inns), assoc=assoc, overs=i.get('overs'), source='cricsheet'))
                if assoc:
                    extra.extend(ball_rows(d, mid, comp))
        print(comp, len(out), flush=True)
    return pd.DataFrame(out), pd.DataFrame(reviews, columns='fmt comp mid batter upheld umpires_call assoc'.split()), pd.DataFrame(extra, columns=COLS)


def kaggle(fmt):
    z = zipfile.ZipFile(root() / 'historical' / ('archive (2).zip' if fmt == 'TEST' else 'archive (3).zip'))
    p = 'test_' if fmt == 'TEST' else 'odi_'
    m = pd.read_csv(z.open(p + 'Matches_Data.csv'))
    m = m.rename(columns={'Match Start Date': 'date', 'Match Date': 'date', 'Match End Date': 'end', 'Match ID': 'mid'})
    rows = []
    bat = pd.read_csv(z.open(p + 'Batting_Card.csv'), usecols=['Match ID', 'innings', 'team', 'batsman', 'runs', 'balls', 'isOut', 'wicketType'])
    bat.columns = ['mid', 'inn', 'team', 'pid', 'runs', 'balls', 'out', 'how']
    stand = pd.read_csv(z.open(p + 'Partnership_Card.csv'), usecols=['Match ID', 'innings', 'for wicket', 'team', 'partnership runs'])
    stand.columns = ['mid', 'inn', 'wkt', 'team', 'runs']
    bowl = pd.read_csv(z.open(p + 'Bowling_Card.csv'), usecols=['Match ID', 'innings', 'team', 'bowler id', 'balls', 'conceded', 'wickets'])
    bowl.columns = ['mid', 'inn', 'team', 'pid', 'balls', 'conceded', 'wickets']
    balls = bowl.groupby(['mid', 'inn']).balls.sum()
    order = bat.drop_duplicates(['mid', 'inn']).set_index(['mid', 'inn']).team
    for r in m.to_dict('records'):
        mid, text = r['mid'], str(r['Match Result Text'])
        t1, t2 = r['Team1 Name'], r['Team2 Name']
        if fmt == 'TEST':
            tot = {t: [(r[f'Innings{k} Team{n} Runs Scored'], r[f'Innings{k} Team{n} Wickets Fell']) for k in (1, 2)] for n, t in ((1, t1), (2, t2))}
        else:
            tot = {t: [(r[f'Team{n} Runs Scored'], r[f'Team{n} Wickets Fell'])] for n, t in ((1, t1), (2, t2))}
        used, inns = {t1: 0, t2: 0}, []
        for k in range(1, 5 if fmt == 'TEST' else 3):
            t = order.get((mid, k))
            if t is None or used.get(t, 9) >= len(tot.get(t, [])):
                continue
            runs, wk = tot[t][used[t]]
            used[t] += 1
            if runs == runs:
                inns.append((t, int(runs), int(wk), int(balls.get((mid, k), 0)), fmt == 'TEST' and wk < 10))
        if not inns:
            continue
        first = inns[0][0]
        second = t2 if first == t1 else t1
        n = {t1: 1, t2: 2}
        win = r['Match Winner'] if isinstance(r['Match Winner'], str) else ''
        low = text.lower()
        rows.append(dict(fmt=fmt, comp=fmt, mid=str(mid), date=r['date'], end=r.get('end', r['date']), first=first, second=second, toss=r['Toss Winner'],
                         choice={'bowl': 'field'}.get(r['Toss Winner Choice'], r['Toss Winner Choice']), winner=win,
                         result='win' if win else 'tie' if 'tie' in low else 'draw' if 'draw' in low else 'no result', dls='d/l' in low or 'dls' in low, by=text,
                         ko=bool(KO.search(r['Match Name'])) and 'place' not in r['Match Name'].lower(), event=r['Series Name'], season=str(r['date'])[:4],
                         venue=str(r['Match Venue (Stadium)']).split(',')[0], country={'United Arab Emirates': 'UAE'}.get(r['Match Venue (Country)'], r['Match Venue (Country)']),
                         xi1=[f'k{x}' for x in eval(r[f'Team{n[first]} Playing 11'])], xi2=[f'k{x}' for x in eval(r[f'Team{n[second]} Playing 11'])],
                         cap1=f"k{r[f'Team{n[first]} Captain']:.0f}", cap2=f"k{r[f'Team{n[second]} Captain']:.0f}", ump1=r['Umpire 1'], ump2=r['Umpire 2'],
                         inns=json.dumps(inns), assoc=not {first, second} <= FULL_MEMBERS, overs=None, source='scorecard'))
    for t in (bat, bowl):
        t['pid'] = 'k' + t.pid.astype('Int64').astype(str)
    for t in (bat, bowl, stand):
        t['mid'] = t.mid.astype(str)
        t['fmt'] = fmt
    return pd.DataFrame(rows), bat, bowl, stand


def link(cards):
    """Cricsheet id -> scorecard id: a batting line (match, team innings, runs, balls) that only one player has in both sources."""
    votes = {}
    for fmt, card in cards.items():
        d = load(fmt, ['mid', 'inn', 'striker_id', 'runs', 'wide'])
        a = d.assign(f=~d.wide).groupby(['mid', 'inn', 'striker_id'], as_index=False).agg(runs=('runs', 'sum'), balls=('f', 'sum'))
        a = a.drop_duplicates(['mid', 'inn', 'runs', 'balls'], keep=False)
        b = card.assign(inn=card.inn - 1).dropna(subset=['balls']).drop_duplicates(['mid', 'inn', 'runs', 'balls'], keep=False)
        for (c, k), n in a.merge(b, on=['mid', 'inn', 'runs', 'balls']).groupby(['striker_id', 'pid']).size().items():
            votes.setdefault(c, {})[k] = votes.get(c, {}).get(k, 0) + n
    return {c: max(v, key=v.get) for c, v in votes.items() if max(v.values()) >= 1 and max(v.values()) > .6 * sum(v.values())}


def people(ids):
    """Hand and birthday by Cricsheet id, through the scorecard link and the profile numbers in data/bowler_styles.csv."""
    p = pd.read_csv(zipfile.ZipFile(root() / 'historical' / 'archive (3).zip').open('players_info.csv'), usecols=['player_id', 'player_object_id', 'dob', 'batting_style'])
    p['pid'] = 'k' + p.player_id.astype(str)
    s = pd.read_csv(Path(__file__).resolve().parent.parent / 'data' / 'bowler_styles.csv')
    s['player_object_id'] = pd.to_numeric(s.source_url.str.extract(r'/(\d+)$')[0])
    known = dict(s.merge(p, on='player_object_id')[['cricsheet_id', 'pid']].itertuples(index=False))
    known.update(ids)
    who = pd.DataFrame({'id': list(known), 'pid': list(known.values())}).merge(p[['pid', 'dob', 'batting_style']], on='pid', how='left')
    who = who.merge(s[['cricsheet_id', 'style', 'source_style']].rename(columns={'cricsheet_id': 'id'}), on='id', how='outer')
    k = p[['pid', 'dob', 'batting_style']].assign(id=p.pid)
    return pd.concat([who, k], ignore_index=True)


def strength(m):
    """Elo before each match, each competition its own pool. K 24, 60 points for the home side."""
    e1, e2 = np.zeros(len(m)), np.zeros(len(m))
    pool = {}
    for n, r in enumerate(m[['comp', 'first', 'second', 'winner', 'result', 'home']].itertuples(index=False)):
        a, b = (pool.get((r.comp, t), 1500 if t in FULL_MEMBERS or r.comp not in ('TEST', 'ODI', 'T20I') else 1250) for t in (r.first, r.second))
        e1[n], e2[n] = a, b
        if r.result == 'no result':
            continue
        h = 60 * ((r.home == r.first) - 1. * (r.home == r.second))
        got = .5 if not r.winner else float(r.winner == r.first)
        d = 24 * (got - 1 / (1 + 10 ** (-(a - b + h) / 400)))
        pool[r.comp, r.first], pool[r.comp, r.second] = a + d, b - d
    return e1, e2


def series(m):
    """Runs of matches between the same two sides in one country, five weeks apart at most, with nobody else played in between."""
    m = m.copy()
    m['series'], m['no'], m['of'] = '', 0, 0
    day = pd.to_datetime(m.date)
    for comp in ('TEST', 'ODI', 'T20I'):
        last, runs = {}, []
        for i in m.index[(m.comp == comp)]:
            a, b, c, dt = *sorted((m.at[i, 'first'], m.at[i, 'second'])), m.at[i, 'country'], day[i]
            pa, pb = last.get(a), last.get(b)
            if pa is not None and pa is pb and pa['c'] == c and (dt - pa['d']).days <= 35 and not m.at[i, 'ko']:
                pa['i'].append(i)
                pa['d'] = dt
            else:
                pa = dict(i=[i], c=c, d=dt)
                runs.append(pa)
                last[a] = last[b] = pa
        for r in runs:
            for n, i in enumerate(r['i']):
                m.loc[i, ['series', 'no', 'of']] = [f'{comp}{r["i"][0]}', n + 1, len(r['i'])]
    return m


def matches():
    c, reviews, extra = cricsheet()
    ks, cards, bowls, stands = zip(*(kaggle(f) for f in ('TEST', 'ODI')))
    k = pd.concat(ks)
    ids = link(dict(zip(('TEST', 'ODI'), cards)))
    c['xi1'], c['xi2'] = ([[ids.get(p, p) for p in x] for x in c[f]] for f in ('xi1', 'xi2'))
    # one row per match: the scorecard's facts, with Cricsheet's toss, stage, method and innings where it has the match
    both = c[c.comp.isin(['TEST', 'ODI'])].set_index('mid')
    k = k.set_index('mid')
    same = k.index.intersection(both.index)
    for f in ('winner', 'result', 'dls', 'inns', 'by', 'first', 'second', 'xi1', 'xi2'):
        flip = f in ('xi1', 'xi2')
        k.loc[same, f] = both.loc[same, f] if not flip else k.loc[same, f]
    k.loc[same, 'ko'] = k.loc[same, 'ko'].astype(bool) | both.loc[same, 'ko'].astype(bool)
    k['balls'] = k.index.isin(same)
    only = both.drop(index=same).assign(balls=True)
    rest = c[~c.comp.isin(['TEST', 'ODI'])].set_index('mid').assign(balls=True)
    m = pd.concat([k, only, rest]).reset_index(names='mid')
    m['date'], m['end'] = m.date.astype(str).str[:10], m.end.astype(str).str[:10]
    m = m.sort_values(['date', 'mid'], kind='stable').reset_index(drop=True)
    country = m.country.replace({'United Arab Emirates': 'UAE'})
    m['country'] = country
    m['home'] = np.where(country == m['first'], m['first'], np.where(country == m.second, m.second, ''))
    lg = m[~m.comp.isin(['TEST', 'ODI', 'T20I', 'SMA'])]
    use = pd.concat([lg[['comp', 'season', 'venue', t]].set_axis(['comp', 'season', 'venue', 'team'], axis=1) for t in ('first', 'second')])
    share = use.groupby(['comp', 'season', 'team']).venue.value_counts(normalize=True).to_dict()
    for i, r in lg.iterrows():
        a, b = (share.get((r.comp, r.season, t, r.venue), 0) for t in (r['first'], r.second))
        m.at[i, 'home'] = r['first'] if a >= .25 and b < a / 2 else r.second if b >= .25 and a < b / 2 else ''
    m['e1'], m['e2'] = strength(m)
    m = series(m)
    m['half'] = m.mid.map(half)
    m['year'] = m.date.str[:4].astype(int)
    OUT.mkdir(parents=True, exist_ok=True)
    m.to_parquet(OUT / 'matches.parquet')
    reviews.to_parquet(OUT / 'reviews.parquet')
    extra.to_parquet(OUT / 'associates.parquet')
    for n, t in (('bat', cards), ('bowl', bowls), ('stand', stands)):
        pd.concat(t, ignore_index=True).to_parquet(OUT / f'card_{n}.parquet')
    people(ids).to_parquet(OUT / 'people.parquet')
    json.dump(ids, open(OUT / 'link.json', 'w'))
    print(m.groupby(['comp', 'source']).size().to_string(), len(reviews), len(extra), len(ids))


# ---------------------------------------------------------------------------------------------------------------------- balls
def before(x, key):
    """Running total inside `key`, not counting this row."""
    return x.groupby(key, sort=False).cumsum() - x


def enrich(d):
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    d = expected(d.reset_index(drop=True))
    rec = [f'{k}_{v}' for k in ('striker_id', 'bowler_id') for v in ('wkt', 'runs')]
    fold, live = np.random.default_rng(1).integers(0, 2, d.match.max() + 1)[d.match], ~d.wide.to_numpy()
    kw = dict(max_iter=50, learning_rate=.12, min_samples_leaf=400, early_stopping=False)
    for name, X in (('who', rec + ['year', 'ci']), ('any', rec[:2] + ['inn', 'over', 'down', 'bf', 'year', 'ci'])):
        p, x = np.zeros(len(d), 'float32'), np.zeros(len(d), 'float32')
        for a in (0, 1):
            tr, te = live & (fold != a), live & (fold == a)
            p[te] = HistGradientBoostingClassifier(**kw).fit(d.loc[tr, X], d.wkt[tr]).predict_proba(d.loc[te, X])[:, 1]
            x[te] = HistGradientBoostingRegressor(**kw).fit(d.loc[tr, X], d.runs[tr]).predict(d.loc[te, X])
        d[f'p_{name}'], d[f'x_{name}'] = p, x
    d = d.rename(columns={'p': 'p_full', 'xr': 'x_full'})
    n = np.arange(len(d))
    inn = d.innings.to_numpy()
    start = np.r_[True, inn[1:] != inn[:-1]]
    base = n[start][np.cumsum(start) - 1]
    d['n'] = (n - base).astype('int16')
    d['tot'] = before(d.runs + d.extras, d.innings).astype('int16')
    fell = (d.kind != '').to_numpy()
    # when each man came in, and in what order
    a = pd.DataFrame({'i': np.r_[inn, inn], 'id': np.r_[d.striker_id, d.non_id], 'n': np.r_[d.n, d.n], 'over': np.r_[d.over, d.over], 'k': np.r_[np.zeros(len(d)), np.ones(len(d))]})
    a = a.sort_values(['i', 'n', 'k'], kind='stable').drop_duplicates(['i', 'id'])
    a['pos'] = a.groupby('i').cumcount() + 1
    a = a.set_index(['i', 'id'])
    key = pd.MultiIndex.from_arrays([inn, d.striker_id])
    d['came_in'], d['pos'], d['in_n'] = (a[c].reindex(key).to_numpy().astype('int16') for c in ('over', 'pos', 'n'))
    d['pos_non'] = a.pos.reindex(pd.MultiIndex.from_arrays([inn, d.non_id])).to_numpy().astype('int16')
    # balls since the striker last faced; balls since the last wicket, and whether it was a run-out
    prev = d.groupby(['innings', 'striker_id'], sort=False).n.shift()
    d['wait'] = (d.n - prev - 1).fillna(-1).astype('int16')
    last = pd.Series(np.where(fell, d.n, np.nan)).groupby(inn).ffill().groupby(inn).shift()
    d['since'] = (d.n - last).fillna(9999).astype('int16')
    d['there'] = (d.in_n <= last.fillna(-1)).to_numpy()                 # this striker was already in when it fell
    d['ro'] = pd.Series(np.where(fell, (d.kind == 'run out') * 1., np.nan)).groupby(inn).ffill().groupby(inn).shift().fillna(0).astype(bool)
    dot = ((d.runs + d.extras) == 0).to_numpy() & ~fell
    stop = pd.Series(np.where(~dot, d.n, np.nan)).groupby(inn).ffill().groupby(inn).shift().fillna(-1)
    d['dots'] = (d.n - stop - 1).astype('int16')                         # dot balls in a row before this one
    s = pd.read_parquet(OUT / 'people.parquet').drop_duplicates('id').set_index('id')
    src = d.bowler_id.map(s.source_style).fillna('').str.lower().str.replace('-', ' ')
    one = src.str.split(',').str[0]
    mixed = src.str.contains(',') & (d.bowler_id.map(s['style']) == 'Unknown')
    left = one.str.contains('left')
    spin = one.str.contains('spin|break|orthodox|googly|slow') & ~mixed
    pace = one.str.contains('medium|fast') & ~spin & ~mixed
    wrist = spin & one.str.contains('wrist|legbreak|googly|chinaman')
    d['bowls'] = np.select([pace & left, pace, spin & left & wrist, spin & left, spin & wrist, spin], [1, 2, 3, 4, 5, 6], 0).astype('int8')      # LF RF LW SLA RL RO
    h = s.batting_style.map({'left-hand bat': 1, 'right-hand bat': 2})
    d['hand'], d['hand_non'] = (d[c].map(h).fillna(0).astype('int8') for c in ('striker_id', 'non_id'))
    d['out_striker'] = (d.out == d.striker)
    keep = ('comp mid date venue inn bat bowl over n legal striker_id non_id bowler_id runs extras byes wide nb kind out_striker wkt match innings down bf score year tot '
            'p_full x_full p_who x_who p_any x_any came_in pos pos_non wait since there ro dots bowls hand hand_non target_runs overs').split()
    d = d[keep]
    for c in d.columns:
        if d[c].dtype == object or str(d[c].dtype) in ('str', 'string'):
            d[c] = d[c].astype('category')
        elif d[c].dtype == 'float64':
            d[c] = d[c].astype('float32')
        elif d[c].dtype == 'int64':
            d[c] = d[c].astype('int32')
    return d


def situation(group, part):
    """Adds p_sit and x_sit: what to expect from who is batting and bowling, the over, innings and wickets down, but not how long the batter has been in."""
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    f = OUT / f'{group}_{part}.parquet'
    d = pd.read_parquet(f, columns=['comp', 'match', 'inn', 'over', 'down', 'year', 'wide', 'wkt', 'runs', 'p_who', 'x_who'])
    d['ci'] = d.comp.cat.codes
    X, live = d[['p_who', 'x_who', 'inn', 'over', 'down', 'year', 'ci']].astype('float32').to_numpy(), ~d.wide.to_numpy()
    fold = np.random.default_rng(1).integers(0, 2, d.match.max() + 1)[d.match]
    kw = dict(max_iter=60, learning_rate=.12, min_samples_leaf=400, early_stopping=False)
    p, x = np.zeros(len(d), 'float32'), np.zeros(len(d), 'float32')
    for a in (0, 1):
        tr, te = live & (fold != a), live & (fold == a)
        p[te] = HistGradientBoostingClassifier(**kw).fit(X[tr], d.wkt[tr]).predict_proba(X[te])[:, 1]
        x[te] = HistGradientBoostingRegressor(**kw).fit(X[tr], d.runs[tr]).predict(X[te])
    # The trees overfit a little, and noise in log-odds pushes the average chance up on matches they never saw (5% in Tests, 15% for a
    # batter past 80 balls). So every expectation is settled against the results: a line through it, plus steps for the things its model knew.
    m = pd.read_parquet(f, columns=['p_full', 'x_full', 'p_any', 'x_any', 'bf']).assign(p_sit=p, x_sit=x, p_who=d.p_who, x_who=d.x_who)
    steps = {'bf': pd.cut(m.bf, [-1, 0, 4, 9, 19, 39, 79, 149, 9999]).cat.codes.to_numpy(), 'over': np.minimum(d.over // (10 if group == 'TEST' else 5 if group == 'ODI' else 2), 12), 'down': d.down, 'inn': d.inn}
    out = {}
    for name, use in (('full', ('bf', 'over', 'down', 'inn')), ('any', ('bf', 'over', 'down', 'inn')), ('sit', ('over', 'down', 'inn')), ('who', ())):
        out[f'p_{name}'], out[f'x_{name}'] = settle(m[f'p_{name}'].to_numpy(), m[f'x_{name}'].to_numpy(), d.wkt.to_numpy(), d.runs.to_numpy(), [steps[k] for k in use], live)
    pd.DataFrame(out).astype('float32').to_parquet(OUT / f'{group}_{part}_set.parquet')
    print(group, part, 'before', *(round(d.wkt[live].sum() / m[k][live].sum(), 3) for k in ('p_full', 'p_any', 'p_sit', 'p_who')),
          'after, by balls faced', (np.bincount(steps['bf'][live], d.wkt[live]) / np.bincount(steps['bf'][live], out['p_full'][live])).round(3).tolist(), flush=True)


def settle(p, x, wkt, runs, steps, live):
    """Recalibrated chance of a wicket and expected runs. Few numbers are fitted (about 30, on 250,000 balls or more), on predictions made for unseen matches."""
    lo = np.log(np.clip(p, 1e-5, .9) / (1 - np.clip(p, 1e-5, .9)))
    cols = [np.ones(len(p)), lo - lo[live].mean()]
    for s in steps:
        s = np.asarray(s)
        cols += [(s == v) * 1. for v in np.unique(s[live])[1:]]
    X = np.stack(cols, 1).astype('float32')
    Z, y = X[live], wkt[live].astype('float32')
    b = np.zeros(X.shape[1])
    b[:2] = lo[live].mean(), 1
    for _ in range(6):
        q = 1 / (1 + np.exp(-Z @ b.astype('float32')))
        b += np.linalg.solve(((Z * (q * (1 - q))[:, None]).T @ Z).astype(float) + np.eye(len(b)), (Z.T @ (y - q)).astype(float))
    X[:, 1] = x - x[live].mean()
    Z = X[live]
    c = np.linalg.solve((Z.T @ Z).astype(float) + np.eye(X.shape[1]), (Z.T @ runs[live].astype('float32')).astype(float))
    return np.where(live, 1 / (1 + np.exp(-(lo - lo[live].mean()) * b[1] - np.delete(X, 1, 1) @ np.delete(b, 1))), 0), np.where(live, X @ c, 0)


def balls(group, part):
    cols = [c for c in COLS if c not in ('bowler', 'non', 'winner', 'toss_won', 'target_overs')]
    if part == 'fresh':
        d = pd.read_parquet(OUT / 'associates.parquet', columns=cols)
        d = d[d.comp == {'ODI': 'ODI', 'T20': 'T20I'}[group]]
    else:
        d = load(group, cols)
        d = d[d.mid.map({m: half(m) for m in d.mid.unique()}) == part]
    d = enrich(d)
    d.to_parquet(OUT / f'{group}_{part}.parquet')
    x = d[~d.wide]
    print(group, part, d.mid.nunique(), len(d), 'wickets/expected', *(round(x.wkt.sum() / x[f'p_{k}'].sum(), 4) for k in ('full', 'who', 'any')), 'hand', round((d.hand > 0).mean(), 3), 'style', round((d.bowls > 0).mean(), 3), flush=True)


if __name__ == '__main__':
    if len(sys.argv) > 2:
        (situation if sys.argv[3:] == ['sit'] else balls)(*sys.argv[1:3])
    else:
        if not sys.argv[1:]:
            matches()
        for g in ('ODI', 'T20', 'TEST'):
            for p in ('look', 'confirm') + (('fresh',) if g != 'TEST' else ()):
                balls(g, p)
                situation(g, p)
