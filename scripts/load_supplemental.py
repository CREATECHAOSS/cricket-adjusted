"""Add the men's ODIs and T20Is that Cricsheet withholds (all Afghanistan internationals) from two public ball-by-ball CSV sets.

Sources (public GitHub repositories, fetched with `--fetch` into raw/supplemental/):
  A  Shivanshu2407/ICC-Cricket-World-Cup-2023-Data-Analysis-Project   deliveries.csv, 48 matches of the 2023 World Cup
     (Cricsheet-style player names and a non-striker column)
  B  Harry19s/Cricket-Ball-by-Ball-Dataset   International/Men's tournaments and tours
     (surnames only, no non-striker, no result or target, team abbreviations, mixed date formats)

What it does
  1. Reads Cricsheet's ODI and T20I ZIPs and keeps every (date, sorted teams, format) it already has. Only matches whose key is
     not there are kept, so nothing Cricsheet holds is duplicated. A match of B within a day of one Cricsheet holds for the same
     two teams is treated as a date slip and dropped too, and reported.
  2. Takes the format from the innings length, not the file name (two B files carry matches of the other format).
  3. Rebuilds what B lacks: the non-striker (from who faces each ball and who is dismissed), the winner (from the totals,
     super overs included) and the margin. A chase cut short by weather has no revised target in B, so its winner is left
     blank (a "no result" for the models) and it is listed in the report.
  4. Maps every player to the Cricsheet name and registry id (so Rashid Khan's rows join his IPL rows and data/bowler_styles.csv
     finds his bowling style); players Cricsheet has never seen get a stable id starting with "x".
  5. Writes raw/supplemental/odis_json.zip and t20s_json.zip in Cricsheet's own JSON layout, plus manifest.csv and name_map.csv.
     cricsheet_io.matches() reads a ZIP's supplemental twin right after the ZIP itself, so parse_wb.py, match_info.py,
     wb_wpa.py and wb_ridge_model.py all see the added matches without further changes.

    python scripts/load_supplemental.py --fetch       # clone both repositories (shallow) and keep only the CSVs it needs
    python scripts/load_supplemental.py               # build the supplemental ZIPs from raw/supplemental
"""
import argparse
import collections
import difflib
import hashlib
import json
import pickle
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import matches as read_matches  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPO_A = 'https://github.com/Shivanshu2407/ICC-Cricket-World-Cup-2023-Data-Analysis-Project'
REPO_B = 'https://github.com/Harry19s/Cricket-Ball-by-Ball-Dataset'
A_FILE = 'wc2023_shivanshu_deliveries.csv'
B_PREFIX = 'b__'
ZIPS = {'ODI': 'odis_json.zip', 'T20I': 't20s_json.zip'}
CRICSHEET_ZIPS = ['ipl_json.zip', 'odis_json.zip', 't20s_json.zip', 'tests_json.zip']

TEAMS = {'AFG': 'Afghanistan', 'AUS': 'Australia', 'BAN': 'Bangladesh', 'CAN': 'Canada', 'ENG': 'England', 'HK': 'Hong Kong',
         'IND': 'India', 'IRE': 'Ireland', 'NAM': 'Namibia', 'NED': 'Netherlands', 'NEP': 'Nepal', 'NZ': 'New Zealand',
         'OMAN': 'Oman', 'PAK': 'Pakistan', 'PNG': 'Papua New Guinea', 'RSA': 'South Africa', 'SCO': 'Scotland',
         'SL': 'Sri Lanka', 'UAE': 'United Arab Emirates', 'UGA': 'Uganda', 'USA': 'United States of America',
         'WI': 'West Indies', 'ZIM': 'Zimbabwe'}
# Series names Cricsheet uses for the same events; bilateral tours are named "<visitor> tour of <host>" from the folder name.
EVENTS = {'odi_wc_2023': 'ICC Cricket World Cup', 'ct_2025': 'ICC Champions Trophy', 't20_wc_2016': 'ICC World Twenty20',
          't20_wc_2021': "ICC Men's T20 World Cup", 't20_wc_2022': "ICC Men's T20 World Cup", 't20_wc_2024': "ICC Men's T20 World Cup"}
ABBR = {v: k for k, v in TEAMS.items()}
KINDS = {'runout': 'run out', 'run out': 'run out', 'caught': 'caught', 'bowled': 'bowled', 'lbw': 'lbw', 'stumped': 'stumped',
         'retired hurt': 'retired hurt', 'caught and bowled': 'caught and bowled', 'hit wicket': 'hit wicket'}
NOT_BATTER_OUT = {'retired hurt', 'retired not out'}

# B writes Afghan players by surname, short name or an older spelling; this maps those to the Cricsheet spelling.
# (team, name as written) -> Cricsheet name. Checked at run time: a target Cricsheet has never seen gets a stable "x" id.
ALIASES = {
    ('Afghanistan', 'Gurbaz'): 'Rahmanullah Gurbaz', ('Afghanistan', 'Nabi'): 'Mohammad Nabi',
    ('Afghanistan', 'Mujeeb'): 'Mujeeb Ur Rahman', ('Afghanistan', 'Gulbadin'): 'Gulbadin Naib',
    ('Afghanistan', 'Azmatullah'): 'Azmatullah Omarzai', ('Afghanistan', 'Shahidi'): 'Hashmatullah Shahidi',
    ('Afghanistan', 'Rahmat'): 'Rahmat Shah', ('Afghanistan', 'Najibullah'): 'Najibullah Zadran',
    ('Afghanistan', 'Allah Ghazanfar'): 'AM Ghazanfar', ('Afghanistan', 'Hamid'): 'Hamid Hassan',
    ('Afghanistan', 'Asghar Afghan'): 'Asghar Stanikzai',
    ('India', 'Rohit'): 'RG Sharma', ('India', 'Rinku'): 'RK Singh', ('India', 'Axar'): 'AR Patel',
    ('India', 'Suryakumar Yadav'): 'SA Yadav',
    ('Sri Lanka', 'Dhananjaya'): 'DM de Silva', ('Sri Lanka', 'Hasaranga'): 'PWH de Silva',
    ('Bangladesh', 'Litton Das'): 'Liton Das', ('Bangladesh', 'Mehidy Hasan Miraz'): 'Mehedi Hasan Miraz', ('Namibia', 'Pikky Ya France'): 'HN Ya France',
    ('Uganda', 'Cosy'): 'C Kyewuta', ('Uganda', 'Bilal Hassan'): 'Bilal Hassun',
}


def norm(text):
    text = unicodedata.normalize('NFKD', str(text)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]+', ' ', text.replace("'", '')).split()


def is_initials(token):
    return token.isalpha() and len(token) <= 4 and token not in {'de', 'van', 'von', 'ul', 'ur', 'al', 'el', 'da', 'du', 'le', 'la', 'di', 'dos'}


def pseudo_id(team, name):
    return 'x' + hashlib.sha1(f'{team}|{name}'.encode()).hexdigest()[:7]


# ---------------------------------------------------------------- Cricsheet index
def cricsheet_index(raw, cache=None):
    """Match keys, name/id registry, per-team squads (with years) and venues of the local men's Cricsheet archives."""
    stamp = [(z, (raw / z).stat().st_size) for z in CRICSHEET_ZIPS]
    if cache and Path(cache).exists():
        with open(cache, 'rb') as f:
            blob = pickle.load(f)
        if blob.get('stamp') == stamp:
            return blob['idx']
    keys, dates = set(), collections.defaultdict(list)
    ids = collections.defaultdict(collections.Counter)
    squads = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    venues = collections.Counter()
    for z in CRICSHEET_ZIPS:
        fmt = {'odis_json.zip': 'ODI', 't20s_json.zip': 'T20I'}.get(z)
        for stem, d in read_matches(str(raw / z)):
            i = d['info']
            if i.get('gender') != 'male':
                continue
            people = i.get('registry', {}).get('people', {})
            for name, pid in people.items():
                ids[name][pid] += 1
            teams = i.get('teams', [])
            year = str(i['dates'][0])[:4]
            if z != 'ipl_json.zip':
                for team, plist in i.get('players', {}).items():
                    for name in plist:
                        squads[team][name][year] += 1
            if fmt and i.get('match_type') == ('ODI' if fmt == 'ODI' else 'T20') and len(teams) == 2:
                key = (str(i['dates'][0]), tuple(sorted(teams)), fmt)
                keys.add(key)
                dates[(tuple(sorted(teams)), fmt)].append(str(i['dates'][0]))
                venues[(i.get('venue', ''), i.get('city', ''))] += 1
    idx = dict(keys=keys, dates=dict(dates), ids={k: dict(v) for k, v in ids.items()},
               squads={t: {n: dict(c) for n, c in p.items()} for t, p in squads.items()}, venues=dict(venues))
    if cache:
        with open(cache, 'wb') as f:
            pickle.dump(dict(stamp=stamp, idx=idx), f)
    return idx


class Resolver:
    """Maps a player as written in a source to (Cricsheet name, id)."""

    def __init__(self, idx):
        self.ids = idx['ids']
        self.squads = idx['squads']
        self.canon = {}                     # id -> the spelling Cricsheet uses most
        count = collections.defaultdict(collections.Counter)
        for name, c in self.ids.items():
            for pid, n in c.items():
                count[pid][name] += n
        for pid, c in count.items():
            self.canon[pid] = c.most_common(1)[0][0]
        self.tokens = {}                    # Cricsheet name -> normalised tokens
        for name in self.ids:
            self.tokens[name] = norm(name)
        self.log = {}                       # (team, written name) -> (name, id, how)
        self.by_surname = collections.defaultdict(list)
        for name, toks in self.tokens.items():
            for t in toks:
                if not is_initials(t) or len(toks) == 1:
                    self.by_surname[t].append(name)

    def pick_id(self, name, team=None):
        c = self.ids[name]
        if len(c) == 1:                     # it may still be another country's man: scripts/who_is_who.py puts those right as the file is read
            return next(iter(c))
        # the same spelling can belong to different people: prefer the id of the one who played for this team
        return max(c, key=lambda k: c[k])

    def _fits(self, written, cs_name):
        """Every word of the written name is a word of the Cricsheet name, or a given name whose first letter is one of its initials."""
        a, rest = norm(written), norm(cs_name)
        if not a:
            return False
        first = cs_name.split()[0] if len(cs_name.split()) > 1 else ''
        initials = first.lower() if first.isalpha() and first.isupper() and len(first) <= 4 else ''
        if initials:
            rest = rest[1:]
        for t in a:
            if t in rest:
                rest.remove(t)
            elif initials and len(a) > 1 and t[0] in initials:
                initials = ''
            else:
                return False
        return True

    def resolve(self, written, team, year):
        k = (team, written)
        if k in self.log:
            return self.log[k][:2]
        name, how = ALIASES.get(k, written), None
        if name != written:
            how = 'alias'
        elif written in self.ids and (team == 'Afghanistan' or written in self.squads.get(team, {})):
            how = 'exact'
        if how is None:
            squad = self.squads.get(team, {})
            cand = [n for n in squad if self._fits(written, n)]
            if cand:
                def weight(n):
                    return sum(v / (1 + abs(int(y) - int(year))) for y, v in squad[n].items())
                cand.sort(key=weight, reverse=True)
                name = cand[0]
                how = 'squad' if len(cand) == 1 or weight(cand[0]) > 1.5 * weight(cand[1]) else 'squad-ambiguous'
        if how is None and written in self.ids and len(self.ids[written]) == 1 and len(norm(written)) > 1:
            how = 'registry'
        if name in self.ids:
            out = (name, self.pick_id(name, team))
        else:
            out, how = (name, pseudo_id(team, name)), 'new' if how in (None, 'alias') else how
        self.log[k] = out + (how,)
        return out


# ---------------------------------------------------------------- fetching
def fetch(dest):
    """Shallow-clone both repositories into a temp folder and keep only the CSVs that hold a match Cricsheet lacks."""
    dest.mkdir(parents=True, exist_ok=True)
    idx = cricsheet_index(dest.parent, dest / '.index.pkl')
    with tempfile.TemporaryDirectory(prefix='supplemental_') as tmp:
        for url, name in ((REPO_A, 'a'), (REPO_B, 'b')):
            subprocess.run(['git', 'clone', '--depth', '1', '--quiet', url, str(Path(tmp) / name)], check=True)
        shutil.copyfile(Path(tmp) / 'a' / 'deliveries.csv', dest / A_FILE)
        kept = 0
        base = Path(tmp) / 'b' / 'International' / "Men's"
        for f in sorted(base.rglob('*.csv')):
            if 'odi_wc_2023' in f.name:
                continue                                        # the same World Cup is in A, with full names and the non-striker
            for m in read_b_file(f):
                if (m['date'], tuple(sorted(m['teams'])), m['fmt']) not in idx['keys']:
                    shutil.copyfile(f, dest / (B_PREFIX + '__'.join(f.relative_to(base).parts)))
                    kept += 1
                    break
        print(f'kept {kept} CSVs of repository B and the 2023 World Cup file of A in {dest}')


# ---------------------------------------------------------------- reading
DELIVERY_COLS = ['mid', 'src', 'date', 'venue', 'inn', 'ball', 'bat_team', 'bowl_team', 'striker', 'non_striker', 'bowler', 'r_bat',
                 'extras', 'wides', 'noballs', 'byes', 'legbyes', 'penalty', 'kind1', 'out1', 'kind2', 'out2', 'fielder']


def parse_date(text):
    text = re.sub(r'\s+', ' ', str(text)).strip()
    try:
        return pd.to_datetime(text, format='mixed').strftime('%Y-%m-%d')
    except (ValueError, TypeError):
        return None


def kind_of(text):
    return KINDS.get(str(text).strip().lower(), str(text).strip().lower()) if isinstance(text, str) else None


def num(df, col):
    return pd.to_numeric(df[col], errors='coerce').fillna(0).astype(int) if col in df else 0


def read_a(path):
    d = pd.read_csv(path)
    out = pd.DataFrame(dict(
        mid='A:' + d.match_id.astype(str), src='A', date=d.start_date, venue=d.venue, inn=d.innings, ball=d.ball,
        bat_team=d.batting_team, bowl_team=d.bowling_team, striker=d.striker, non_striker=d.non_striker, bowler=d.bowler,
        r_bat=d.runs_off_bat.astype(int), extras=num(d, 'extras'), wides=num(d, 'wides'), noballs=num(d, 'noballs'),
        byes=num(d, 'byes'), legbyes=num(d, 'legbyes'), penalty=num(d, 'penalty'),
        kind1=d.wicket_type.map(kind_of), out1=d.player_dismissed, kind2=d.other_wicket_type.map(kind_of),
        out2=d.other_player_dismissed, fielder=None))
    out['event'] = 'ICC Cricket World Cup'
    out['hint'] = 'ODI'
    out['file'] = Path(path).name
    return out


def read_b_file(path):
    """Matches of one B file as dicts with date, teams, format and the delivery frame."""
    d = pd.read_csv(path)
    name = Path(path).name
    stem = name[len(B_PREFIX):] if name.startswith(B_PREFIX) else name
    stem = stem.split('__')[-1].replace('_deliveries.csv', '')
    low = ('/'.join(Path(path).parts) + name).lower()
    key = next((k for k in EVENTS if k in low.replace('-', '_')), None)
    hint = 'ODI' if (key in ('odi_wc_2023', 'ct_2025') or '_odi' in low) else 'T20I' if (key and key.startswith('t20_wc') or 't20i' in low) else None
    if hint is None:
        return []
    d['date'] = d.date.map(parse_date)
    folder = re.search(r'([a-z]{2,3}_[a-z]{2,3})_20\d\d', (str(path) + name).lower())
    out = []
    for mid, g in d.groupby('match_id', sort=False):
        if g.date.isna().all():
            continue
        g = g.copy()
        bat = g.batting_team.map(TEAMS)
        bowl = g.bowling_team.map(TEAMS)
        if bat.isna().any() or bowl.isna().any():
            unknown = set(g.batting_team[bat.isna()]) | set(g.bowling_team[bowl.isna()])
            raise ValueError(f'{name}: unmapped team codes {unknown}')
        flag = lambda c: pd.to_numeric(g[c], errors='coerce').fillna(0).astype(int) if c in g else 0  # noqa: E731
        ex = flag('extras')
        wide, nb, by, lb = flag('wide'), flag('noballs'), flag('byes'), flag('legbyes')
        rest = ex.copy()
        wides = (wide * ex).where(wide > 0, 0)
        wides = wides.where(~((wide > 0) & ((by > 0) | (lb > 0))), 1)
        rest = rest - wides
        nbs = (nb > 0).astype(int) * 1
        nbs = nbs.where(nbs <= rest, rest)
        rest = rest - nbs
        byes = rest.where(by > 0, 0)
        legbyes = rest.where((lb > 0) & (by == 0), 0)
        frame = pd.DataFrame(dict(
            mid='B:' + stem + ':' + g.match_id.astype(str), src='B', date=g.date, venue=g.venue, inn=g.innings.astype(int),
            ball=g.over, bat_team=bat, bowl_team=bowl, striker=g.striker, non_striker=None, bowler=g.bowler,
            r_bat=flag('runs_of_bat'), extras=ex, wides=wides, noballs=nbs, byes=byes, legbyes=legbyes, penalty=0,
            kind1=g.wicket_type.map(kind_of), out1=g.player_dismissed, kind2=None, out2=None, fielder=g.fielder))
        frame['event'] = EVENTS.get(key) or tour_event(folder.group(1) if folder else '')
        frame['hint'] = hint
        frame['tournament'] = key is not None
        frame['file'] = name
        teams = sorted(set(frame.loc[frame.inn <= 2, 'bat_team']) | set(frame.loc[frame.inn <= 2, 'bowl_team']))
        out.append(dict(date=frame.date.iloc[0], teams=teams, fmt=infer_format(frame, hint, key is not None), frame=frame))
    return out


def tour_event(folder):
    a, _, b = folder.partition('_')
    if a.upper() in TEAMS and b.upper() in TEAMS:
        return f'{TEAMS[a.upper()]} tour of {TEAMS[b.upper()]}'
    return 'Tour'


def over_index(ball):
    return int(float(ball) + 1e-6)


def infer_format(frame, hint, tournament):
    """ODI or T20I from the length of the innings, not the file name. A match whose first innings is unfinished and short
    (a washout) can't be told by length, so the file's label stands, as it does for a tournament file."""
    main = frame[frame.inn <= 2]
    longest = main.groupby('inn').ball.apply(lambda x: over_index(x.iloc[-1]) + 1).max() if len(main) else 0
    if longest > 20:
        return 'ODI'
    if tournament:
        return hint
    first = main[main.inn == 1]
    ended = longest >= 20 or (first.kind1.notna().sum() + first.kind2.notna().sum()) >= 10
    return 'T20I' if ended else hint


# ---------------------------------------------------------------- building a match
def rebuild_non_strikers(rows, resolve):
    """Non-striker of each ball when the source lacks one. rows: list of dict(striker, out=[names]) in ball order (names already
    mapped to one spelling per person). Works on tokens for the two batters at the crease: the openers, then one new batter
    per dismissal, named at first sight. Returns (non-striker per ball, how many balls had no name for him)."""
    named, cre = {}, ['t1', 't2']
    first = rows[0]['striker']
    named['t1'] = first
    nxt = 3
    name_tok = {first: 't1'}
    pairs, last_wicket_at_strike = [], False
    anomalies = 0
    for k, r in enumerate(rows):
        s = r['striker']
        tok = name_tok.get(s)
        if tok is None or tok not in cre:
            unnamed = [t for t in cre if t not in named]
            if unnamed:
                tok = unnamed[-1] if (last_wicket_at_strike and len(unnamed) > 1) else unnamed[0]
            else:
                anomalies += 1                                  # a name the crease cannot hold: swap out the one not just facing
                prev = rows[k - 1]['striker'] if k else None
                tok = next((t for t in cre if named.get(t) != prev), cre[0])
                if named.get(tok) in name_tok and name_tok[named[tok]] == tok:
                    del name_tok[named[tok]]
            named[tok] = s
            name_tok[s] = tok
        other = cre[1] if cre[0] == tok else cre[0]
        pairs.append((tok, other))
        last_wicket_at_strike = False
        for out, kind in r.get('out', []):
            if kind in NOT_BATTER_OUT and kind != 'retired hurt':
                continue
            t = name_tok.get(out)
            if t is None or t not in cre:
                unnamed = [x for x in cre if x not in named and x != tok]
                if unnamed:
                    t = unnamed[0]
                    named[t] = out
                    name_tok[out] = t
                else:
                    continue
            cre[cre.index(t)] = f't{nxt}'
            nxt += 1
            last_wicket_at_strike = (t == tok)
        # a wicket that left the crease without the striker's token (run out of the non-striker) keeps the striker token
    result, unknown = [], 0
    for tok, other in pairs:
        n = named.get(other)
        if n is None:
            unknown += 1
        result.append(n)
    return result, unknown, anomalies


def build_match(m, resolver, idx, vmap, report):
    f = m['frame']
    fmt, date = m['fmt'], m['date']
    year = date[:4]
    f = f.reset_index(drop=True)
    first_bat = f.loc[f.inn == 1, 'bat_team'].iloc[0]
    other_team = next(t for t in m['teams'] if t != first_bat) if len(m['teams']) == 2 else f.loc[f.inn == 1, 'bowl_team'].iloc[0]
    teams = [first_bat, other_team]
    people, players = {}, {t: [] for t in teams}

    def person(written, team):
        if written is None or (isinstance(written, float) and pd.isna(written)):
            return None
        name, pid = resolver.resolve(str(written).strip(), team, year)
        people[name] = pid
        if name not in players.setdefault(team, []):
            players[team].append(name)
        return name

    innings, bat_sides = [], {}
    for inn_no, g in f.groupby('inn', sort=True):
        bat, bowl = g.bat_team.iloc[0], g.bowl_team.iloc[0]
        rows = []
        for r in g.itertuples(index=False):
            outs = []
            for out, kind in ((r.out1, r.kind1), (r.out2, r.kind2)):
                kind = kind if isinstance(kind, str) and kind else None
                has_out = isinstance(out, str) and out.strip()
                if kind and not has_out and kind != 'retired not out':
                    out, has_out = r.striker, True      # a dismissal type with no name: the batter facing
                if has_out:
                    # a name with no type (one B delivery, off a wide): off a wide only a stumping or a run out is possible
                    outs.append((person(out, bat), kind or ('stumped' if int(r.wides) > 0 else 'run out')))
            rows.append(dict(r=r, striker=person(r.striker, bat), bowler=person(r.bowler, bowl), out=outs))
        if g.src.iloc[0] == 'B':
            ns, unknown, anomalies = rebuild_non_strikers(rows, resolver)
            report['unknown_ns'] += unknown
            report['ns_anomalies'] += anomalies
            report['balls'] += len(rows)
            placeholder = f'Unknown {bat} opener'
            ns = [n or placeholder for n in ns]
        else:
            ns = [person(r['r'].non_striker, bat) for r in rows]
        deliveries_by_over = collections.OrderedDict()
        for r, nstr in zip(rows, ns):
            x = r['r']
            ex = {k: int(getattr(x, k)) for k in ('wides', 'noballs', 'byes', 'legbyes', 'penalty') if int(getattr(x, k)) > 0}
            extras_total = int(x.extras)
            if sum(ex.values()) != extras_total and extras_total > 0:
                diff = extras_total - sum(ex.values())
                ex['byes' if 'legbyes' not in ex else 'legbyes'] = ex.get('byes' if 'legbyes' not in ex else 'legbyes', 0) + diff
            d = {'batter': r['striker'], 'bowler': r['bowler'], 'non_striker': nstr,
                 'runs': {'batter': int(x.r_bat), 'extras': extras_total, 'total': int(x.r_bat) + extras_total}}
            if ex:
                d['extras'] = ex
            if r['out']:
                d['wickets'] = [{'player_out': n, 'kind': k} for n, k in r['out']]
            deliveries_by_over.setdefault(over_index(x.ball), []).append(d)
        inn = {'team': bat, 'overs': [{'over': o, 'deliveries': dl} for o, dl in deliveries_by_over.items()]}
        if inn_no > 2:
            inn['super_over'] = True
        innings.append(inn)
        bat_sides[inn_no] = (bat, bowl)
    outcome, summary = match_outcome(innings, fmt, teams)
    ven = vmap(f.venue.iloc[0])
    info = {'balls_per_over': 6, 'city': ven[1], 'dates': [date],
            'event': {'name': f.event.iloc[0]}, 'gender': 'male', 'match_type': 'ODI' if fmt == 'ODI' else 'T20',
            'outcome': outcome, 'overs': 50 if fmt == 'ODI' else 20, 'players': {t: players.get(t, []) for t in teams},
            'registry': {'people': people}, 'season': season_of(f, date), 'teams': teams, 'venue': ven[0]}
    stem = 'sup_' + fmt + '_' + date + '_' + '_'.join(ABBR.get(t, t[:3].upper()) for t in sorted(teams))
    return stem, {'info': info, 'innings': innings}, summary


def season_of(f, date):
    return str(date[:4])


def match_outcome(innings, fmt, teams):
    main = [i for i in innings if not i.get('super_over')]
    sup = [i for i in innings if i.get('super_over')]

    def stats(i):
        runs = wk = balls = 0
        for ov in i['overs']:
            for d in ov['deliveries']:
                runs += d['runs']['total']
                wk += sum(1 for w in d.get('wickets', []) if w['kind'] not in NOT_BATTER_OUT)
                balls += 0 if ('wides' in d.get('extras', {}) or 'noballs' in d.get('extras', {})) else 1
        return runs, wk, balls
    sched = 300 if fmt == 'ODI' else 120
    if len(main) < 2:
        return {'result': 'no result'}, 'no 2nd innings'
    (r1, w1, b1), (r2, w2, b2) = stats(main[0]), stats(main[1])
    t1, t2 = main[0]['team'], main[1]['team']
    if r2 > r1:
        return {'winner': t2, 'by': {'wickets': 10 - w2}}, 'chase'
    if r2 < r1:
        if w2 >= 10 or b2 >= sched:
            return {'winner': t1, 'by': {'runs': r1 - r2}}, 'defended'
        return {'result': 'no result'}, 'chase cut short, revised target unknown'
    if w2 < 10 and b2 < sched and not sup:
        return {'result': 'no result'}, 'chase ends level, balls missing'
    if len(sup) >= 2:
        for a in range(0, len(sup) - 1, 2):
            sa, sb = stats(sup[a])[0], stats(sup[a + 1])[0]
            if sa != sb:
                win = sup[a]['team'] if sa > sb else sup[a + 1]['team']
                return {'result': 'tie', 'eliminator': win}, 'super over'
    return {'result': 'tie'}, 'tie'


# ---------------------------------------------------------------- venues
def make_venue_map(idx):
    known = list(idx['venues'])
    cache = {}

    def split(v):
        v = str(v).strip()
        return v, v.rsplit(',', 1)[-1].strip() if ',' in v else ''

    def venue(text):
        if text in cache:
            return cache[text]
        text = str(text).strip()
        names = {v for v, c in known}
        if text in names:
            c = next(c for v, c in known if v == text)
            cache[text] = (text, c)
            return cache[text]
        best = difflib.get_close_matches(text, list(names), n=1, cutoff=0.8)
        if best:
            c = next(c for v, c in known if v == best[0])
            cache[text] = (best[0], c)
        else:
            cache[text] = split(text)
        return cache[text]
    return venue


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--raw', type=Path, default=ROOT / 'raw')
    ap.add_argument('--fetch', action='store_true', help='clone the two repositories and keep only the CSVs needed')
    ap.add_argument('--cache', type=Path, default=None, help='pickle of the Cricsheet index, to skip re-reading the ZIPs')
    args = ap.parse_args(argv)
    sup = args.raw / 'supplemental'
    if args.fetch:
        fetch(sup)
        return
    idx = cricsheet_index(args.raw, args.cache or (sup / '.index.pkl'))
    resolver = Resolver(idx)
    vmap = make_venue_map(idx)
    candidates = []
    a_path = sup / A_FILE
    if a_path.exists():
        a = read_a(a_path)
        for mid, g in a.groupby('mid', sort=False):
            teams = sorted(set(g.bat_team) | set(g.bowl_team))
            candidates.append(dict(date=g.date.iloc[0], teams=teams, fmt='ODI', frame=g, source='A'))
    for f in sorted(sup.glob(B_PREFIX + '*.csv')):
        for m in read_b_file(f):
            m['source'] = 'B'
            candidates.append(m)
    seen, kept, dropped, near = set(idx['keys']), [], collections.Counter(), []
    report = collections.Counter()
    for m in candidates:
        key = (m['date'], tuple(sorted(m['teams'])), m['fmt'])
        if key in seen:
            dropped['already in Cricsheet' if key in idx['keys'] else 'already taken from A'] += 1
            continue
        slip = [d for d in idx['dates'].get((tuple(sorted(m['teams'])), m['fmt']), [])
                if abs((pd.Timestamp(d) - pd.Timestamp(m['date'])).days) == 1]
        if slip:
            near.append((m['source'], key, slip))
            dropped['one-day date slip of a Cricsheet match'] += 1
            continue
        if m['frame'].inn.nunique() < 1 or len(m['teams']) != 2:
            dropped['abandoned (one side only)'] += 1
            continue
        seen.add(key)
        kept.append(m)
    out = {fmt: [] for fmt in ZIPS}
    manifest, summaries = [], collections.Counter()
    for m in kept:
        stem, js, how = build_match(m, resolver, idx, vmap, report)
        out[m['fmt']].append((stem, js))
        i = js['info']
        manifest.append(dict(file=stem, source=m['source'], fmt=m['fmt'], date=m['date'], team1=i['teams'][0], team2=i['teams'][1],
                             event=i['event']['name'], venue=i['venue'], city=i['city'], result=json.dumps(i['outcome']), how=how,
                             balls=sum(len(o['deliveries']) for inn in js['innings'] for o in inn['overs'])))
        summaries[how] += 1
    for fmt, items in out.items():
        path = sup / ZIPS[fmt]
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            for stem, js in sorted(items):
                z.writestr(stem + '.json', json.dumps(js, separators=(',', ':')))
    pd.DataFrame(manifest).sort_values(['fmt', 'date']).to_csv(sup / 'manifest.csv', index=False)
    names = pd.DataFrame([dict(team=t, written=w, name=n, id=i, how=h) for (t, w), (n, i, h) in resolver.log.items()])
    names.sort_values(['team', 'how', 'written']).to_csv(sup / 'name_map.csv', index=False)
    print('candidates', len(candidates), '| kept', len(kept), '| dropped', dict(dropped))
    for s, k, d in near:
        print('  date slip', s, k, 'Cricsheet has', d)
    print('kept by format', {fmt: len(v) for fmt, v in out.items()}, '| how decided', dict(summaries))
    print('name resolution', dict(names.how.value_counts()))
    print(f"non-striker rebuilt for {report['balls']} balls; no name for {report['unknown_ns']}, crease anomalies {report['ns_anomalies']}")


if __name__ == '__main__':
    main()
