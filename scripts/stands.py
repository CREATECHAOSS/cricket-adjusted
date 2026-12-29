"""The Pairs: every batting partnership on file, in men's Tests, ODIs and T20 internationals. After wins_data.py (who is who); weekly.

    python scripts/stands.py cards ARCHIVES                    # once, by hand: data/baselines/stands.zip, from the full Kaggle scorecards (raw/historical)
    python scripts/heavy.py --need 1 scripts/stands.py         # .refresh/stands/stands.parquet, then data/stands/
    python scripts/heavy.py --need 1 scripts/stands_check.py   # the second program

THE RULES, written on 30 December 2026 before any list was looked at. This is counting. Myth Lab and Better Together (scripts/pairs.py) looked for pairs who lift each
other and found none, so nothing here says that a pair did.
1. A STAND is two men together, from the ball after the last wicket (or retirement) to the next one. Its runs are everything the side added, extras too. The wicket it is for is
   one more than the wickets down. It ENDS at a wicket: run-outs, 'retired out' and 'timed out' are wickets. A man retired hurt, or an innings that stops, leaves it NOT OUT.
   If the two come back together later in the innings, that is a second stand. Penalty runs given between balls belong to nobody. Super overs don't count.
2. AVERAGE TOGETHER is the runs of their stands over the stands that ended at a wicket. WITH EVERYONE ELSE is the same sum over all a man's other stands in that format.
3. WHICH MATCHES. Every men's Test and ODI on file, whoever played. T20 internationals between full members, and all of the World Cup's, as on White-Ball. Where the
   ball-by-ball is on file it is used; before that, and where it is missing, the scorecards: who was in from the partnership card, the runs from the fall of wickets.
4. BEST FOR EACH WICKET. By average, among pairs with at least 10 stands for that wicket (5 for the seventh and later); by runs; and the highest single stands.
   Any wicket together: 20 stands. T20 internationals are fewer: 5 for a wicket, 3 for the seventh and later, 10 for any.
5. RESCUES. Four or more down, for less than half the usual score. The usual score is the middle one (median) at the fall of that wicket in that format, over the ten years the
   match is in the middle of. Ranked by runs added, or by how many times over they added the score they started from.
"""
import json
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hist_odi  # noqa: E402
import wins_data  # noqa: E402
from cricsheet_io import eligible, matches  # noqa: E402
from every_ball import root  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT, WORK, CARDS = ROOT / 'data' / 'stands', ROOT / '.refresh' / 'stands', ROOT / 'data' / 'baselines' / 'stands.zip'
FORMATS = ('TEST', 'ODI', 'T20I')
FILES = {'TEST': 'tests_json.zip', 'ODI': 'odis_json.zip', 'T20I': 't20s_json.zip'}
HURT = {'retired hurt', 'retired not out'}
COLS = 'fmt mk date team opp city inn k wkt start runs out a b'.split()                    # out: 1 if it ended at a wicket
SHELVES = 256
LEAST = {'TEST': (20, 10, 5), 'ODI': (20, 10, 5), 'T20I': (10, 5, 3)}                       # any wicket, the first six, the rest
TOP, RESCUES = 10, 25


# ------------------------------------------------------------------------------------------------------------------ the balls
def wanted(i, fmt):
    kind = {'TEST': 'Test', 'ODI': 'ODI', 'T20I': 'T20'}[fmt]
    return i.get('gender') == 'male' and len(i.get('teams', [])) == 2 and i.get('match_type') == kind and (fmt != 'T20I' or eligible(i, fmt))


def innings(inn, who):
    """[wickets down, score, runs, ended at a wicket, one man, the other] for each stand of an innings"""
    out, now = [], None
    down, score = 0, inn.get('penalty_runs', {}).get('pre', 0)
    for over in inn.get('overs', []):
        for b in over['deliveries']:
            pair = {who.get(b[k], b[k]) for k in ('batter', 'non_striker')}
            if now and now[4] != pair:                          # somebody left and the file doesn't say why
                out.append(now)
                now = None
            now = now or [down, score, 0, 0, pair]
            now[2] += b['runs']['total']
            score += b['runs']['total']
            for w in b.get('wickets', []):
                man, gone = who.get(w['player_out'], w['player_out']), w['kind'] not in HURT
                if now and man in now[4]:
                    now[3] = int(gone)
                    out.append(now)
                    now = None
                elif gone and out:                               # timed out: he never faced, but it was a stand, and a wicket
                    out.append([down, score, 0, 1, {man, *(out[-1][4] - {who.get(x['player_out'], x['player_out']) for x in b['wickets']})}])
                down += gone
    return [[*x[:4], *sorted(x[4])] for x in out + [now] * bool(now) if len(x[4]) == 2]


def balls(fmt, raw):
    rows, games, names = [], [], {}
    for stem, d in matches(raw / FILES[fmt]):
        i = d['info']
        if not wanted(i, fmt):
            continue
        who = i.get('registry', {}).get('people', {})
        names.update({f'c:{v}': k for k, v in who.items()})
        t, city = i['teams'], i.get('city') or (i.get('venue') or '').split(',')[-1].strip()
        games.append((f'c:{stem}', i['dates'][0], *t, city, i.get('match_type_number') or 0))
        for n, inn in enumerate((x for x in d.get('innings', []) if not x.get('super_over')), 1):
            for k, (down, score, runs, ended, a, b) in enumerate(innings(inn, who)):
                rows.append((fmt, f'c:{stem}', i['dates'][0], inn['team'], t[inn['team'] == t[0]], city, n, k, down + 1, score, runs, ended, f'c:{a}', f'c:{b}'))
    return pd.DataFrame(rows, columns=COLS), pd.DataFrame(games, columns='mk date t1 t2 city no'.split()), names


# ------------------------------------------------------------------------------------------------------------------ the scorecards
def card_matches(fmt):
    """Every match of the frozen scorecards, as the other pages read them."""
    name = 'tests' if fmt == 'TEST' else 'odis'
    f = name[:-1]
    M = pd.read_csv(zipfile.ZipFile(ROOT / 'data' / 'baselines' / f'kaggle_{name}.zip').open(f'{f}_Matches_Data.csv'), low_memory=False)
    M['date'] = M['Match Start Date' if fmt == 'TEST' else 'Match Date']
    M = M.dropna(subset=['date']).drop_duplicates('Match ID')
    alias = hist_odi.TEAM_ALIAS
    return pd.DataFrame(dict(mk='k:' + M['Match ID'].astype(int).astype(str), date=M.date.str[:10], t1=M['Team1 Name'].replace(alias), t2=M['Team2 Name'].replace(alias),
                             city=M['Match Venue (City)'].fillna(M['Match Venue (Stadium)']).fillna(''), no=M['TEST Match No' if fmt == 'TEST' else 'ODI Match No'].astype(int)))


def cards(fmt, archives):
    f, z = ('test', 'archive (2).zip') if fmt == 'TEST' else ('odi', 'archive (3).zip')
    z = zipfile.ZipFile(Path(archives) / z)
    get = lambda n, *need: pd.read_csv(z.open(f'{f}_{n}_Card.csv'), low_memory=False).dropna(subset=list(need))
    P, F, B = get('Partnership', 'for wicket'), get('Fow', 'player', 'runs'), get('Batting', 'batsman').drop_duplicates()
    M = pd.read_csv(z.open(f'{f}_Matches_Data.csv'), low_memory=False).drop_duplicates('Match ID').set_index('Match ID')
    G, key = card_matches(fmt).set_index('mk'), ['Match ID', 'innings']
    B = B[~B.wicketType.isin(['DNB', 'not out', 'retired not out']) & (B.isOut.astype(str) == 'True')]
    gone = {k: set(g.batsman.astype(int)) for k, g in B.groupby(key)}
    falls = {k: list(zip(g.player.astype(int), g.runs.astype(int))) for k, g in F.groupby(key, sort=False)}
    rows, note, seen = [], Counter(), Counter()
    P['team'] = P.team.replace(hist_odi.TEAM_ALIAS)
    for (m, n), g in P.sort_values('for wicket').groupby(key):
        mk, team = f'k:{int(m)}', g.team.iloc[0]
        if mk not in G.index:
            note['innings of a match without a date'] += 1
            continue
        t = G.loc[mk]
        side = 1 if M.loc[m, 'Team1 Name'] == M.loc[m, 'Team1 Name'] and t.t1 == team else 2
        seen[m, side] += 1
        total = M.loc[m].get(f'Innings{seen[m, side]} Team{side} Runs Scored' if fmt == 'TEST' else f'Team{side} Runs Scored')
        w, out = falls.get((m, n), []), gone.get((m, n), set())
        pairs, given = [(int(a), int(b)) for a, b in zip(g.player1, g.player2)], g['partnership runs'].astype(int).tolist()
        last = {p: i for i, (p, _) in enumerate(w)}               # a man on the list twice was hurt the first time
        ended = [int(p in out and last[p] == i) for i, (p, _) in enumerate(w)]
        if len(w) not in (len(pairs), len(pairs) - 1) or any(p not in pairs[i] for i, (p, _) in enumerate(w)) or any(b[1] < a[1] for a, b in zip(w, w[1:])) or sum(ended) != len(out):
            note['innings whose lists disagree'] += 1
            note.setdefault('which', []).append((mk, int(n), team))
        score = down = 0
        for i, (a, b) in enumerate(pairs):
            end = w[i][1] if i < len(w) else total if total == total and total is not None and total >= score else score + given[i]
            stop = ended[i] if i < len(w) else 0
            rows.append((fmt, mk, t.date, team, t.t2 if t.t1 == team else t.t1, t.city, int(n), i, down + 1, score, int(end) - score, stop, *sorted((f'k:{a}', f'k:{b}'))))
            score, down = int(end), down + stop
    return pd.DataFrame(rows, columns=COLS), note


def freeze(archives):
    keep = []
    for fmt in ('TEST', 'ODI'):
        d, note = cards(fmt, archives)
        d.to_parquet(WORK / f'cards_{fmt}.parquet')
        have = set(wins_data.read(f'pairs_{fmt}').values())
        print(fmt, d.mk.nunique(), 'matches', len(d), 'stands', dict(note))
        keep.append(d[~d.mk.isin(have)])
    d = pd.concat(keep)
    info = zipfile.ZipInfo('stands.csv', (2026, 12, 30, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    with zipfile.ZipFile(CARDS, 'w') as z:                        # only the matches with no ball-by-ball; dates and sides come from the other scorecard files
        z.writestr(info, d['fmt mk team inn k wkt start runs out a b'.split()].assign(mk=d.mk.str[2:], a=d.a.str[2:], b=d.b.str[2:]).to_csv(index=False, lineterminator='\n'), compresslevel=9)
    print(CARDS.name, CARDS.stat().st_size // 1024, 'KB', d.mk.nunique(), 'matches', len(d), 'stands')


if __name__ == '__main__':
    WORK.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:2] == ['cards']:
        freeze(sys.argv[2])
