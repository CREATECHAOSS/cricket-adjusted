"""Freeze every non-Cricsheet input into data/baselines/, so refresh_all.py needs no local files. Run once, by hand.

These sources never change (or can no longer be downloaded), so this is not part of the weekly refresh. Re-run it only to
change a baseline, with the originals in raw/ (all kept out of git):
  raw/historical/archive (2).zip, archive (3).zip   Kaggle exports of ESPNcricinfo Test and ODI scorecards
  raw/supplemental/{odis,t20s}_json.zip             Afghanistan matches (load_supplemental.py)
  raw/supplemental/ipl_auction/, wikipedia/         IPL salary sources (ipl_value.py)
  raw/tests_json.zip                                Cricsheet Tests, used only to name players and split careers at 2019

Writes
  kaggle_tests.zip, kaggle_odis.zip   the same CSVs, only the columns hist_tests.py / hist_odi.py read
  supplemental/*.zip                  copied as they are
  ipl_salaries.csv                    ipl_value.read_sources(): one row per contract
  test_batting_2019.csv               career Test batting of every player to the end of 2019, in the layout of the Statsguru
                                      export alltime.py was written for. That export is lost; this is the same table added up
                                      from the Kaggle scorecards. All 1,004 careers in the published alltime_batting.json that
                                      ended by 2019 equal it on every column. Kaggle drops one player from each Test with a
                                      concussion substitute; those innings are added from Cricsheet.
  test_bowling_50w.csv                the 436 Statsguru bowlers with 50+ wickets, from the published alltime_bowling.json, taken
                                      back to the last Test before 9 December 2026 (BOWLING_THROUGH) so alltime_bowl2.py can
                                      add later Tests from Cricsheet; `cs` is the bowler's Cricsheet name (active ones only)

    python scripts/freeze_baselines.py [--raw raw] [--out data/baselines]
"""
import argparse
import ast
import json
import shutil
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import hist_tests  # noqa: E402
import ipl_value  # noqa: E402

CUTOFF = '2020-01-01'
CODES = {'India': 'INDIA', 'Australia': 'AUS', 'England': 'ENG', 'South Africa': 'SA', 'New Zealand': 'NZ', 'Pakistan': 'PAK',
         'Sri Lanka': 'SL', 'West Indies': 'WI', 'Bangladesh': 'BDESH', 'Zimbabwe': 'ZIM', 'Afghanistan': 'AFG', 'Ireland': 'IRE',
         'ICC World XI': 'ICC'}
# Statsguru was saved on 9 December 2026 with the Perth Test (Australia v New Zealand) in its first day: these five bowlers
# already had it in their figures, as far as it had gone (balls, runs, wickets).
BOWLING_THROUGH = '2026-12-08'
PERTH_SO_FAR = {'MJ Henry': (72, 58, 1), 'KA Jamieson': (72, 38, 1), 'MA Starc': (0, 0, 0), 'PJ Cummins': (0, 0, 0), 'SM Boland': (0, 0, 0)}
OCR_NAMES = {'Taskin Anmed': 'Taskin Ahmed', 'INT Seales': 'JNT Seales'}
CRICSHEET_NAMES = {'Mehidy Hasan Miraz': 'Mehedi Hasan Miraz', 'Ebadot Hossain': 'Ebadat Hossain', 'Noman Ali': 'Nauman Ali'}
CARD = ['Match ID', 'innings', 'team']
BAT = CARD + ['batsman', 'runs', 'balls', 'fours', 'sixes', 'isOut', 'wicketType']
BOWL = CARD + ['bowler id', 'balls', 'conceded', 'wickets']
PLACE = ['Match Venue (Stadium)', 'Match Venue (Country)', 'Match Result Text']
SIDES = ('Team1', 'Team2')
KEEP = {
    'test': {'test_Matches_Data.csv': ['TEST Match No', 'Match ID', 'Match Start Date', 'Match End Date', 'Match Venue (City)', *PLACE]
             + [f'{t} {c}' for t in SIDES for c in ('Name', 'Playing 11')]
             + [f'Innings{i} {t} {c}' for i in (1, 2) for t in SIDES for c in ('Runs Scored', 'Extras Rec')],
             'test_Batting_Card.csv': BAT, 'test_Bowling_Card.csv': BOWL},
    'odi': {'odi_Matches_Data.csv': ['ODI Match No', 'Match ID', 'Match Date', *PLACE]
            + [f'{t} {c}' for t in SIDES for c in ('Name', 'Runs Scored', 'Extras Rec')],
            'odi_Batting_Card.csv': BAT, 'odi_Bowling_Card.csv': BOWL},
}


def trim(src, dest, tables):
    """The same CSV files with only the listed columns; players_info only for players in the cards. Values stay as text."""
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(dest, 'w', zipfile.ZIP_LZMA) as out:
        used = set()

        def put(name, d):
            info = zipfile.ZipInfo(name, (2024, 5, 9, 0, 0, 0))      # fixed time stamp: the same input gives the same file
            info.compress_type = zipfile.ZIP_LZMA
            out.writestr(info, d.to_csv(index=False, lineterminator='\n'))

        for name, cols in tables.items():
            d = pd.read_csv(z.open(name), usecols=cols, dtype=str, keep_default_na=False)
            for c in {'batsman', 'bowler id'} & set(cols):
                used |= {int(float(x)) for x in d[c] if x}
            put(name, d)
        p = pd.read_csv(z.open('players_info.csv'), usecols=['player_id', 'player_name'], dtype=str, keep_default_na=False)
        put('players_info.csv', p[p.player_id.map(lambda x: int(float(x)) in used)])


def careers_2019(kaggle, tests_zip):
    """One row per player who batted in a Test that began before 2020, named the way Statsguru and Cricsheet do."""
    z = zipfile.ZipFile(kaggle)
    M = pd.read_csv(z.open('test_Matches_Data.csv'))
    M = M[M['Match Start Date'] < CUTOFF]
    B = pd.read_csv(z.open('test_Batting_Card.csv'))
    B = B[B['Match ID'].isin(M['Match ID']) & B.wicketType.ne('DNB') & B.runs.notna()].copy()
    B['runs'] = B.runs.astype(int)
    B['out'] = B.isOut.astype(bool) & ~B.wicketType.isin(hist_tests.K_NOT_OUT)
    played, sides = defaultdict(list), defaultdict(list)
    for t in SIDES:
        for d0, d1, team, xi in zip(M['Match Start Date'], M['Match End Date'].fillna(M['Match Start Date']), M[f'{t} Name'],
                                    M[f'{t} Playing 11']):
            for p in ast.literal_eval(xi):
                played[int(p)].append((d0, d1))
                if CODES[team] not in sides[int(p)]:
                    sides[int(p)].append(CODES[team])
    # Cricsheet spelling of the players both sources know
    km, kb, kw, ka, kn, _ = hist_tests.load_kaggle(kaggle)
    cm, cb, cw, _, cn = hist_tests.load_cricsheet(tests_zip)
    pairs, _ = hist_tests.pair_matches(km, cm)
    link, _ = hist_tests.link_ids(pairs, kb, kw, cb, cw)
    spelling = {int(k[2:]): cn[c] for c, k in link.items() if c in cn}
    # Kaggle lists eleven players a side, so a Test with a concussion substitute loses one: add their innings from Cricsheet
    xi, start = set(zip(ka.mk, ka.pid)), dict(zip(km.key, km.date))
    end = dict(zip('k:' + M['Match ID'].astype(str), M['Match End Date'].fillna(M['Match Start Date'])))
    extra = cb.assign(k=cb.mk.map(pairs), pid=cb.pid.map(link)).dropna(subset=['k', 'pid'])
    extra = extra[[start[k] < CUTOFF and (k, p) not in xi for k, p in zip(extra.k, extra.pid)]]
    for (k, p), g in extra.groupby(['k', 'pid']):
        print(f'  added from Cricsheet: {kn.get(p, p)}, Test starting {start[k]}, {len(g)} innings')
        played[int(p[2:])].append((start[k], end[k]))
    B = pd.concat([B, pd.DataFrame({'batsman': extra.pid.str[2:].astype(int), 'runs': extra.runs, 'out': extra.outs.astype(bool)})])
    rows = []
    for pid, g in B.groupby('batsman'):
        best = g.sort_values(['runs', 'out'], ascending=[False, True]).iloc[0]
        first, last = min(played[pid])[0], max(d1 for _, d1 in played[pid])
        rows.append(dict(pid=pid, name=spelling.get(pid) or kn.get(f'k:{pid}') or f'Unnamed {pid}', teams='/'.join(sides[pid]),
                         start=int(first[:4]), end=int(last[:4]), Mat=len(played[pid]), Inn=len(g), NO=int((~g.out).sum()),
                         Runs=int(g.runs.sum()), HS=f'{best.runs}' + ('' if best.out else '*'), c100=int((g.runs >= 100).sum()),
                         c50=int(g.runs.between(50, 99).sum()), c0=int(((g.runs == 0) & g.out).sum())))
    return pd.DataFrame(rows)


def match_published(c, published, inns):
    """Give every published career its published (Statsguru) name and teams, and its totals where Kaggle misses a line."""
    code = lambda team: '/'.join(CODES.get(t, t) for t in team.split('/'))  # noqa: E731
    post = inns[inns.date >= CUTOFF]
    post = post.assign(code=post.bat_team.map(CODES))
    exact = patched = 0
    for r in published:
        if r['first'] >= 2020:
            continue
        want = dict(Mat=r['mat'], Inn=r['inns'], NO=r['not_outs'], Runs=r['runs'], c100=r['hundreds'], c50=r['fifties'], c0=r['ducks'])
        if r['through_2025']:                    # played on after 2019: take the Cricsheet innings off again
            p = post[(post.batter == r['player']) & post.code.isin(code(r['team']).split('/'))]
            for k, v in dict(Mat=p.mid.nunique(), Inn=len(p), NO=int((p.out == 0).sum()), Runs=int(p.runs.sum()),
                             c100=int((p.runs >= 100).sum()), c50=int(p.runs.between(50, 99).sum()),
                             c0=int(((p.runs == 0) & (p.out == 1)).sum())).items():
                want[k] -= v
        near = c[(c.start == r['first']) & ((c.Mat - want['Mat']).abs() <= 1) & ((c.Inn - want['Inn']).abs() <= 2)
                 & ((c.Runs - want['Runs']).abs() <= 5)]
        same = near[(near[list(want)] == pd.Series(want)).all(axis=1)]
        pool = same if len(same) else near
        if len(pool) > 1:                        # tiny careers can share a stat line
            s = r['player'].split()[-1]
            pool = pool[pool.name.str.split().str[-1] == s]
        assert len(pool) == 1, (r['player'], want, near.to_dict('records'))
        i = pool.index[0]
        if len(same):
            exact += 1
        else:
            patched += 1
            print('  taken from the published table:', r['player'], want, 'Kaggle has', c.loc[i, list(want)].to_dict())
            for k, v in want.items():
                c.loc[i, k] = v
        c.loc[i, 'name'], c.loc[i, 'teams'] = r['player'], code(r['team'])
        if not r['through_2025']:
            assert c.loc[i, 'end'] == r['last'] and c.loc[i, 'HS'] == r['hs'], (r, c.loc[i].to_dict())
    print(f'test_batting_2019: {len(c)} careers; {exact} published ones equal, {patched} patched')
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--raw', type=Path, default=ROOT / 'raw')
    ap.add_argument('--out', type=Path, default=ROOT / 'data' / 'baselines')
    ap.add_argument('--inns', type=Path, required=True, help='inns.parquet from parse.py + innings.py on the same tests_json.zip')
    ap.add_argument('--published', type=Path, default=ROOT / 'data' / 'tests', help='alltime_batting.json / alltime_bowling.json as '
                    'made from the original Statsguru files (commit 9cc0979)')
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / 'supplemental').mkdir(exist_ok=True)
    for fmt, src, dest in (('test', 'archive (2).zip', 'kaggle_tests.zip'), ('odi', 'archive (3).zip', 'kaggle_odis.zip')):
        trim(a.raw / 'historical' / src, a.out / dest, KEEP[fmt])
    for f in ('odis_json.zip', 't20s_json.zip'):
        shutil.copyfile(a.raw / 'supplemental' / f, a.out / 'supplemental' / f)

    sal, notes = ipl_value.read_sources(a.raw)
    sal = sal[['year', 'player', 'team', 'usd', 'lakh', 'kind', 'source']]
    sal.to_csv(a.out / 'ipl_salaries.csv', index=False, lineterminator='\n')
    print(f'ipl_salaries: {len(sal)} contracts, {sal.year.min()}-{sal.year.max()}', *notes)

    published = json.loads((a.published / 'alltime_batting.json').read_text(encoding='utf-8'))['rows']
    c = match_published(careers_2019(a.out / 'kaggle_tests.zip', a.raw / 'tests_json.zip'), published, pd.read_parquet(a.inns))
    pd.DataFrame({'Player Profile': 'player/' + c.pid.astype(str), 'Player': c.name + ' (' + c.teams + ')',
                  'Span': c.start.astype(str) + '-' + c.end.astype(str), 'Mat': c.Mat, 'Inn': c.Inn, 'NO': c.NO, 'Runs': c.Runs,
                  'HS': c.HS, '100': c.c100, '50': c.c50, '0': c.c0}).to_csv(a.out / 'test_batting_2019.csv', index=False,
                                                                            lineterminator='\n', encoding='utf-8')
    cols = ['player', 'team', 'first', 'last', 'mat', 'balls', 'runs', 'wkts', 'five_w', 'ten_w', 'best']
    b = pd.DataFrame(json.loads((a.published / 'alltime_bowling.json').read_text(encoding='utf-8'))['rows'])[cols]
    for k in ('five_w', 'ten_w'):
        b[k] = b[k].astype('Int64')
    for name, (balls, runs, wkts) in PERTH_SO_FAR.items():
        i = b.index[b.player == name]
        assert len(i) == 1, name
        b.loc[i, ['mat', 'balls', 'runs', 'wkts']] -= [1, balls, runs, wkts]
    b['player'] = b.player.replace(OCR_NAMES)
    b['cs'] = b.player.replace(CRICSHEET_NAMES).where(b['last'] >= 2023, '')
    b.sort_values(['first', 'player']).to_csv(a.out / 'test_bowling_50w.csv', index=False, lineterminator='\n', encoding='utf-8')
    print(f'test_bowling_50w: {len(b)} bowlers')
    total = 0
    for f in sorted(a.out.rglob('*')):
        if f.is_file():
            total += f.stat().st_size
            print(f'  {f.relative_to(a.out).as_posix():32} {f.stat().st_size / 1024:8.0f} KB')
    print(f'  {"total":32} {total / 1024:8.0f} KB')


if __name__ == '__main__':
    main()
