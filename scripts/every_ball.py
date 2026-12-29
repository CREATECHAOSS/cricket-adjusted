"""Every ball on file in one shape: men's Tests, ODIs and T20Is between full members, and the 11 T20 leagues.

    python scripts/every_ball.py            # writes raw/every_ball/<COMP>.parquet (about 4.5 million balls, a few minutes)

    from every_ball import load, expected
    d = expected(load('ODI'))               # 'TEST', 'ODI' or 'T20'; adds p (chance of a wicket to the bowler) and xr (runs)

`p` and `xr` for a match come from a model fitted on the other half of the matches, which knows the batter's and bowler's
records in every other match, the over, wickets down, balls faced and the year. It is not told the batter's score.
Those records include later matches, so use this to explain the past, never to test a forecast.
"""
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from cricsheet_io import FULL_MEMBERS
from put_right import put_right
from who_is_who import right_ids

OURS = Path(__file__).resolve().parent.parent / 'data' / 'baselines' / 'supplemental' / 't20s_json.zip'
LEAGUES = 'BBL PSL CPL NTB SMA SAT ILT MLC BPL LPL'.split()
GROUPS = {'TEST': ['TEST'], 'ODI': ['ODI'], 'T20': ['T20I', 'IPL'] + LEAGUES}
FILES = {'TEST': 'tests_json.zip', 'ODI': 'odis_json.zip', 'T20I': 't20s_json.zip', 'IPL': 'ipl_json.zip'}
COLS = ('comp mid date venue inn bat bowl over ball legal striker non bowler striker_id non_id bowler_id runs extras byes wide nb '
        'kind out winner toss_won target_runs target_overs overs').split()
BOWLERS = ['bowled', 'caught', 'lbw', 'stumped', 'hit wicket', 'caught and bowled']


def root():
    """The main checkout, which holds raw/ (kept out of git), from any worktree."""
    git = subprocess.run(['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], capture_output=True, text=True,
                         cwd=Path(__file__).parent, check=True).stdout.strip()
    return Path(os.environ.get('CRICKET_RAW') or Path(git).parent / 'raw')


def build(comp, everyone=False, more=(), out=None):
    """everyone: every national side, not only full members. more: further archives to read. out: another folder for the table."""
    d = table(comp, [root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip'), *more], everyone)
    out = Path(out or root() / 'every_ball')
    out.mkdir(exist_ok=True)
    d.to_parquet(out / f'{comp}.parquet')
    return f'{comp} {d.mid.nunique()} matches {len(d)} balls'


def table(comp, paths, everyone=False):
    rows = []
    for path in paths:
      with zipfile.ZipFile(path) as z:
        for name in sorted(n for n in z.namelist() if n.endswith('.json')):
            d = right_ids(put_right(name, json.loads(z.read(name))))
            i = d['info']
            t = i['teams']
            if i.get('gender') != 'male' or len(t) != 2:
                continue
            if not everyone and comp in ('TEST', 'ODI', 'T20I') and not set(t) <= FULL_MEMBERS:
                continue
            if comp == 'TEST' and i.get('match_type') != 'Test':
                continue
            who = i.get('registry', {}).get('people', {})
            for n, inn in enumerate(x for x in d.get('innings', []) if not x.get('super_over')):
                bat, legal, tgt = inn['team'], 0, inn.get('target', {})
                for ov in inn.get('overs', []):
                    for q, b in enumerate(ov['deliveries']):
                        e = b.get('extras', {})
                        w = [x for x in b.get('wickets', []) if x['kind'] not in ('retired hurt', 'retired not out')]
                        a, o, c = b['batter'], b['non_striker'], b['bowler']
                        rows.append((comp, name[:-5], i['dates'][0], i.get('venue'), n, bat, t[1] if bat == t[0] else t[0], ov['over'], q,
                                     legal, a, o, c, who.get(a, a), who.get(o, o), who.get(c, c), b['runs']['batter'], b['runs']['extras'],
                                     e.get('byes', 0) + e.get('legbyes', 0), 'wides' in e, 'noballs' in e, w[0]['kind'] if w else '',
                                     w[0]['player_out'] if w else '', i.get('outcome', {}).get('winner') or '',
                                     i.get('toss', {}).get('winner') == bat, tgt.get('runs'), tgt.get('overs'), i.get('overs')))
                        legal += not ('wides' in e or 'noballs' in e)
    return pd.DataFrame(rows, columns=COLS)


def afghans(have):
    """Afghanistan's T20Is against full members, which Cricsheet withholds: the 23 we hold of about 117, less any it has since let out (a day's slip allowed).
    have: [(date, sides)] of its T20Is. Good for who batted, bowled and won. Not for ball-by-ball models: the source had no targets, tosses, fielders or man at
    the other end (load_supplemental.py worked him out, 97.6% right), and a few runs are missing."""
    d = table('T20I', [OURS])
    day, seen = lambda s: pd.Timestamp(s).toordinal(), {}
    for date, sides in have:
        seen.setdefault(frozenset(sides), set()).add(day(date))
    gone = [m for m, date, a, b in d[['mid', 'date', 'bat', 'bowl']].drop_duplicates('mid').itertuples(index=False)
            if {day(date) + k for k in (-1, 0, 1)} & seen.get(frozenset((a, b)), set())]
    return d[~d.mid.isin(gone)].reset_index(drop=True)


def load(group, columns=None, ours=False):
    """ours: with the Afghanistan T20Is of our own file."""
    parts = [pd.read_parquet(root() / 'every_ball' / f'{c}.parquet', columns=columns) for c in GROUPS[group]]
    if ours and group == 'T20':
        have = pd.read_parquet(root() / 'every_ball' / 'T20I.parquet', columns=['mid', 'date', 'bat', 'bowl']).drop_duplicates('mid')
        parts.append(afghans([(r.date, (r.bat, r.bowl)) for r in have.itertuples()])[columns or COLS])
    return pd.concat(parts, ignore_index=True)


def expected(d, seed=1, prior=300):
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    d['match'] = d.groupby(['comp', 'mid'], sort=False).ngroup()
    d['innings'] = d.match * 5 + d.inn
    d['wkt'] = d.kind.isin(BOWLERS).astype('int8')
    d['faced'] = (~d.wide).astype('int16')
    fell = (d.kind != '').astype('int8')
    d['down'] = fell.groupby(d.innings, sort=False).cumsum() - fell
    g = d.groupby(['innings', 'striker_id'], sort=False)
    d['bf'], d['score'] = g.faced.cumsum() - d.faced, g.runs.cumsum() - d.runs
    d['year'], d['ci'] = d.date.str[:4].astype(int), d.comp.astype('category').cat.codes
    X = ['inn', 'over', 'down', 'bf', 'year', 'ci']
    for k in ('striker_id', 'bowler_id'):
        for v in ('wkt', 'runs'):
            top, low = (d.groupby(k, sort=False)[c].transform('sum') - d.groupby([k, 'match'], sort=False)[c].transform('sum') for c in (v, 'faced'))
            X.append(f'{k}_{v}')
            d[X[-1]] = ((top + prior * d[v].sum() / d.faced.sum()) / (low + prior)).astype('float32')
    fold, live = np.random.default_rng(seed).integers(0, 2, d.match.max() + 1)[d.match], ~d.wide.to_numpy()
    kw = dict(max_iter=110, learning_rate=.08, min_samples_leaf=400, early_stopping=False)
    d['p'] = d['xr'] = 0.
    for a in (0, 1):
        tr, te = live & (fold != a), live & (fold == a)
        d.loc[te, 'p'] = HistGradientBoostingClassifier(**kw).fit(d.loc[tr, X], d.wkt[tr]).predict_proba(d.loc[te, X])[:, 1]
        d.loc[te, 'xr'] = HistGradientBoostingRegressor(**kw).fit(d.loc[tr, X], d.runs[tr]).predict(d.loc[te, X])
    return d


if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3) as pool:
        for line in pool.map(build, sys.argv[1:] or sorted(sum(GROUPS.values(), []), key='TEST ODI NTB'.find, reverse=True)):
            print(line, flush=True)
