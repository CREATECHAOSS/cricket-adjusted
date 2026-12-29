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
import player_links  # noqa: E402
import who_is_who  # noqa: E402
import wins_data  # noqa: E402
from number_pictures import PEACH, SOFT, svg, text  # noqa: E402
from cricsheet_io import eligible, matches  # noqa: E402
from every_ball import root  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT, WORK, CARDS = ROOT / 'data' / 'stands', ROOT / '.refresh' / 'stands', ROOT / 'data' / 'baselines' / 'stands.zip'
FORMATS = ('TEST', 'ODI', 'T20I')
FILES = {'TEST': 'tests_json.zip', 'ODI': 'odis_json.zip', 'T20I': 't20s_json.zip'}
HURT = {'retired hurt', 'retired not out'}
COLS = 'fmt mk date team opp city inn k wkt start runs out a b'.split()                    # out: 1 if it ended at a wicket
SHELVES = 256
WRONG = []
# T20 men who are on the old ODI scorecards too, but whom no match on both files ties together. Checked by hand, 30 December 2026. Left apart, because they are two men:
# the two Imran Khans of Pakistan, and Chris and Cameron Green
SAME = {'1fbef290': 15522, '2d8aae2f': 24700, '44321a66': 4660, '5ea51c25': 79157, '61646132': 53605, '62175638': 79163, '7e678d00': 70961, '9911ecbb': 70702, 'a3d329d7': 47136,
        'ba4d600a': 57628, 'c404f58a': 47695, 'd6dcb0c9': 60436, 'dca1ac2e': 59773, 'e3829b2a': 74913, 'fccebff9': 53755, 'x0f7b46f': 53809, 'xc5af4e0': 53606, 'xd083f01': 53767,
        'xf6a8949': 65399, '637b6fbd': 10404}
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
                             city=(M['Match Venue (City)'] if 'Match Venue (City)' in M else M['Match Venue (Stadium)']).fillna(''), no=M['TEST Match No' if fmt == 'TEST' else 'ODI Match No'].astype(int)))


def towns(k, fmt):
    """The frozen ODI scorecards give a ground and no town; the town comes from stands.zip, which got it from the archive."""
    if fmt == 'ODI':
        t = pd.read_csv(zipfile.ZipFile(CARDS).open('towns.csv'), dtype=str).dropna()
        return k.assign(city=k.mk.str[2:].map(dict(zip(t.mk, t.city))).fillna(k.city))
    return k


def cards(fmt, archives):
    f, z = ('test', 'archive (2).zip') if fmt == 'TEST' else ('odi', 'archive (3).zip')
    z = zipfile.ZipFile(Path(archives) / z)
    get = lambda n, *need: pd.read_csv(z.open(f'{f}_{n}_Card.csv'), low_memory=False).dropna(subset=list(need))
    P, F, B = get('Partnership', 'for wicket'), get('Fow', 'player', 'runs'), get('Batting', 'batsman').drop_duplicates()
    M = pd.read_csv(z.open(f'{f}_Matches_Data.csv'), low_memory=False).drop_duplicates('Match ID').set_index('Match ID')
    G, key = card_matches(fmt).set_index('mk'), ['Match ID', 'innings']
    B = B[~B.wicketType.isin(['DNB', 'not out', 'retired not out']) & (B.isOut.astype(str) == 'True')]
    gone = {k: set(g.batsman.astype(int)) for k, g in B.groupby(key)}
    F = F.sort_values(['runs', 'wicket'], kind='stable')
    falls = {k: list(zip(g.player.astype(int), g.runs.astype(int), g.wicket.astype(int))) for k, g in F.groupby(key, sort=False)}
    rows, note, seen = [], Counter(), Counter()
    P['team'] = P.team.replace(hist_odi.TEAM_ALIAS)
    for (m, n), g in P.sort_values('for wicket').groupby(key):
        mk, team = f'k:{int(m)}', g.team.iloc[0]
        if mk not in G.index:
            note['innings of a match without a date'] += 1
            continue
        t = G.loc[mk]
        side = 1 if t.t1 == team else 2
        seen[m, side] += 1
        total = M.loc[m].get(f'Innings{seen[m, side]} Team{side} Runs Scored' if fmt == 'TEST' else f'Team{side} Runs Scored')
        w, out = falls.get((m, n), []), gone.get((m, n), set())
        pairs, given = [(int(a), int(b)) for a, b in zip(g.player1, g.player2)], g['partnership runs'].astype(int).tolist()
        score = down = 0
        credited = set()
        for i, (a, b) in enumerate(pairs):
            left = {a, b} - set(pairs[i + 1]) if i + 1 < len(pairs) else {a, b}
            if w and w[0][0] in left:                             # the fall of wickets has him: hurt if the count of wickets didn't move
                man, end, number = w.pop(0)
                stop = int(number > down)
            elif i + 1 < len(pairs):                              # he left and that list hasn't got it: out if the scorecard says so and he never came back
                man, end, stop = min(left, default=0), score + given[i], 0
                stop = int(man in out - credited and not any(man in p for p in pairs[i + 1:]))
                note['stands whose end is only on the partnership card'] += 1
            else:
                rest = out - credited                             # one man out and no wicket for him: it was this one
                man, stop, end = min(rest & left, default=0), int(len(rest) == 1 and rest <= left), total if total == total and total is not None and total >= score else score + given[i]
            end = min(end, w[0][1]) if w else end
            credited |= {man} if stop else set()
            rows.append((fmt, mk, t.date, team, t.t2 if t.t1 == team else t.t1, t.city, int(n), i, down + 1, score, int(end) - score, stop, *sorted((f'k:{a}', f'k:{b}'))))
            score, down = int(end), down + stop
        if w or credited != out:
            note['innings whose lists disagree'] += 1
            WRONG.append((mk, int(n), team, len(w), len(credited), len(out)))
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
        t = pd.read_csv(zipfile.ZipFile(Path(archives) / 'archive (3).zip').open('odi_Matches_Data.csv'), low_memory=False)[['Match ID', 'Match Venue (City)']].dropna().drop_duplicates('Match ID')
        t['Match ID'] = t['Match ID'].astype(int)
        info = zipfile.ZipInfo('towns.csv', (2026, 12, 30, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, t.set_axis(['mk', 'city'], axis=1).to_csv(index=False, lineterminator='\n'), compresslevel=9)
    print(CARDS.name, CARDS.stat().st_size // 1024, 'KB', d.mk.nunique(), 'matches', len(d), 'stands')


# ------------------------------------------------------------------------------------------------------------------ all of them
def links():
    """{a man's number on the ball-by-ball files: his number on the scorecards}"""
    return {**{f'c:{c}': k for c, k in who_is_who.load()['scorecards'].items()}, **{f'c:{c}': f'k:{k}' for c, k in SAME.items()}, **wins_data.linked()}


def everything():
    """Every stand once, the men by one number each; every match on file; every man's name"""
    link, raw = links(), root()
    old = pd.read_csv(zipfile.ZipFile(CARDS).open('stands.csv'), dtype=dict(mk=str, a=str, b=str))
    old['mk'], old['a'], old['b'] = 'k:' + old.mk, 'k:' + old.a, 'k:' + old.b
    parts, games, names = [], {}, {}
    for fmt in FORMATS:
        d, g, n = balls(fmt, raw)
        names.update(n)
        g['src'] = 'balls'
        if fmt != 'T20I':
            k, pairs = towns(card_matches(fmt), fmt), wins_data.read(f'pairs_{fmt}')
            k = k[~k.mk.isin(set(pairs[x] for x in g.mk if x in pairs))].assign(src='cards')
            o = old[(old.fmt == fmt) & old.mk.isin(k.mk)].merge(k[['mk', 'date', 't1', 't2', 'city']], on='mk')
            o['opp'] = np.where(o.team == o.t1, o.t2, o.t1)
            d, g = pd.concat([o[COLS], d]), pd.concat([k, g])
        parts.append(d)
        games[fmt] = g.assign(fmt=fmt, seen=g.mk.isin(d.mk))
    d = pd.concat(parts, ignore_index=True)
    for x in 'ab':
        d[x] = d[x].map(lambda p: link.get(p, p))
    names = {**{link.get(k, k): v for k, v in names.items()}, **wins_data.names()}
    names = {**names, **{k: v for k, v in wins_data.read('names_TEST').items() if k[0] == 'k'}, **{k: v for k, v in wins_data.read('names_ODI').items() if k[0] == 'k'}}
    lost = d.a.str.startswith('c:Unknown') | d.b.str.startswith('c:Unknown')     # Afghanistan's file doesn't name one man in a few innings
    d, nameless = d[~lost].copy(), int(lost.sum())
    d['f'] = d.fmt.map(FORMATS.index)
    return d.sort_values(['date', 'f', 'mk', 'inn', 'k'], kind='stable').reset_index(drop=True), pd.concat(games.values(), ignore_index=True), names, nameless


def who(d, names):
    """The men in the order they first batted with somebody: [name, address, side, first year, last year, short name, on The Player File, stands], and {ID: place}"""
    known, _ = player_links.people()
    long = pd.concat([d[[x, 'team', 'date']].set_axis(['id', 'team', 'date'], axis=1) for x in 'ab']).sort_index(kind='stable')
    first = {p: i for i, p in enumerate(dict.fromkeys(x for ab in zip(d.a, d.b) for x in ab))}
    g = long.groupby('id')
    side, lo, hi, n = g.team.agg(lambda t: t.value_counts().index[0]), g.date.min().str[:4].astype(int), g.date.max().str[:4].astype(int), g.size()
    taken = {m['file'] for m in known.values() if m.get('file')}
    pages = {r[1] for r in json.loads((ROOT / 'data/player/index.json').read_text(encoding='utf-8'))}
    rows, used = [], set()
    for p in first:
        m = known.get(p, {})
        name, slug = m.get('full') or names[p], m.get('file')
        if not slug or slug in used:
            base = slug = player_links.slug_of(name)
            for more in (side[p], str(lo[p]), p[2:]):
                if slug not in taken and slug not in used:
                    break
                slug = f'{base}-{player_links.slug_of(more)}'
        used.add(slug)
        short = m.get('short') or 0
        rows.append([name, slug, side[p], int(lo[p]), int(hi[p]), short if short != name else 0, int(slug in taken and slug in pages), int(n[p])])
    assert len(used) == len(rows), 'two men at one address'
    return rows, first


def best(d):
    """{wicket, 0 for any: {avg, runs, high}} for one format"""
    out = {}
    for w in range(11):
        x = d if w == 0 else d[d.wkt == w]
        g = x.groupby(['p', 'q']).agg(n=('runs', 'size'), outs=('out', 'sum'), runs=('runs', 'sum'), top=('mark', 'max')).reset_index()
        least = LEAST[d.fmt.iloc[0]][0 if w == 0 else 1 if w < 7 else 2]
        row = lambda r: [int(r.p), int(r.q), int(r.n), int(r.outs), int(r.runs), int(r.top)]
        a = g[(g.n >= least) & (g.outs > 0)].assign(avg=lambda t: t.runs / t.outs).sort_values(['avg', 'runs', 'p', 'q'], ascending=[False, False, True, True])
        out[w] = dict(least=least, of=len(a), avg=[row(r) for r in a.head(TOP).itertuples()],
                      runs=[row(r) for r in g.sort_values(['runs', 'n', 'p', 'q'], ascending=[False, True, True, True]).head(TOP).itertuples()],
                      high=[one(r) for r in x.sort_values(['mark', 'day', 'p'], ascending=[False, True, True], kind='stable').head(TOP).itertuples()])
    return out


def one(r):
    return [int(r.p), int(r.q), int(r.runs), int(r.out), int(r.wkt), int(r.start), int(r.side), int(r.opp), int(r.city), int(r.day)]


def rescues(d):
    """Rule 5, for one format"""
    falls = d[d.wkt >= 5].sort_values('k').drop_duplicates(['mk', 'inn', 'wkt'])
    usual, when = {}, lambda s: pd.to_datetime(s)
    for w, g in falls.groupby('wkt'):
        g = g.assign(t=when(g.date)).sort_values('t', kind='stable')
        t, s = g.t.to_numpy(), g.start.to_numpy()
        for x in np.unique(t):
            lo, hi = (np.datetime64(pd.Timestamp(x) + pd.DateOffset(years=y)) for y in (-5, 5))
            usual[w, x] = float(np.median(s[np.searchsorted(t, lo, 'left'):np.searchsorted(t, hi, 'right')]))
    x = d[d.wkt >= 5]
    x = x.assign(usual=[usual[w, t] for w, t in zip(x.wkt, when(x.date).to_numpy())])
    x = x[x.start < x.usual / 2]
    tell = lambda t: [[*one(r), round(r.usual)] for r in t.head(RESCUES).itertuples()]
    y = x[x.start > 0].assign(times=lambda t: t.runs / t.start)
    return dict(of=len(x), runs=tell(x.sort_values(['runs', 'start', 'day', 'p'], ascending=[False, True, True, True])),
                times=tell(y.sort_values(['times', 'runs', 'day', 'p'], ascending=[False, False, True, True])))


def write(d, g, names, nameless):
    men, place = who(d, names)
    a, b = d.a.map(place).to_numpy(), d.b.map(place).to_numpy()
    d['p'], d['q'] = np.minimum(a, b), np.maximum(a, b)
    d['mark'] = 2 * d.runs + 1 - d.out                              # 120 not out beats 120
    d['day'] = [(date.fromisoformat(x) - date(1877, 3, 15)).days for x in d.date]
    sides, cities = (list(dict.fromkeys(x)) for x in ([v for ab in zip(d.team, d.opp) for v in ab], d.city))
    d['side'], d['opp'], d['city'] = d.team.map(sides.index), d.opp.map(sides.index), d.city.map({c: i for i, c in enumerate(cities)})
    # one record a man: his partners by format, and each stand with a man who came after him
    t = d.assign(h=d.runs >= 100, f50=d.runs.between(50, 99)).groupby(['f', 'p', 'q']).agg(n=('runs', 'size'), outs=('out', 'sum'), runs=('runs', 'sum'), top=('mark', 'max'),
                                                                                             h=('h', 'sum'), f50=('f50', 'sum')).reset_index()
    recs = {i: [[[], [], []], defaultdict(list)] for i in range(len(men))}
    for f, p, q, *v in t.itertuples(index=False):
        recs[p][0][f].append([int(q), *map(int, v)])
        recs[q][0][f].append([int(p), *map(int, v)])
    for f, p, q, day, side, opp, city, w, start, runs, out in d['f p q day side opp city wkt start runs out'.split()].itertuples(index=False):
        recs[p][1][int(q)].append([int(x) for x in (f, day, side, opp, city, w, start, runs, out)])
    shelves = defaultdict(dict)
    for i, (rows, own) in recs.items():
        shelves[shelf(men[i][1])][men[i][1]] = [[sorted(r) for r in rows], {str(q): own[q] for q in sorted(own)}]
    # how often two regulars together beat what both do with others: most do, because the others include the tail
    every = [defaultdict(lambda: [0, 0]) for _ in FORMATS]
    for r in t.itertuples():
        for p in (r.p, r.q):
            every[r.f][p][0] += r.runs
            every[r.f][p][1] += r.outs
    rate = lambda e, r: (e[0] - r.runs) / (e[1] - r.outs) if e[1] > r.outs else None
    beat = []
    for f, name in enumerate(FORMATS):
        reg = [r for r in t[(t.f == f) & (t.n >= LEAST[name][0]) & (t.outs > 0)].itertuples()]
        yes = [r for r in reg if all((v := rate(every[f][p], r)) is not None and r.runs / r.outs > v for p in (r.p, r.q))]
        beat.append([len(yes), len(reg)])
    page = dict(last=d.date.max(), sides=sides, cities=cities, formats=[], beat=beat, nameless=nameless, men=len(men), stands=len(d), pairs=int(d.groupby(['p', 'q']).ngroups))
    for f, name in enumerate(FORMATS):
        x, m = d[d.f == f], g[g.fmt == name]
        top = max(int(m.no.max()), 0) if name != 'T20I' else 0
        af = m[(m.t1 == 'Afghanistan') | (m.t2 == 'Afghanistan')]
        page['formats'].append(dict(afghan=[len(af), af.date.max()], first=m.date.min(), last=m.date.max(), matches=len(m), cards=int((m.src == 'cards').sum()), empty=int((~m.seen).sum()), missing=top - len(m) if top else None,
                                    stands=len(x), pairs=int(x.groupby(['p', 'q']).ngroups), best=best(x), rescues=rescues(x)))
    used = {str(i) for F in page['formats'] for L in ([v for b in F['best'].values() for v in (b['avg'], b['runs'], b['high'])] + [F['rescues']['runs'], F['rescues']['times']]) for r in L for i in r[:2]}
    page['names'] = {i: men[int(i)][:2] for i in sorted(used, key=int)}
    OUT.mkdir(exist_ok=True)
    pack = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'))
    text = {'page.json': pack(page) + '\n', 'men.json': '[' + ',\n'.join(map(pack, men)) + ']\n'}
    text.update({f'{k}.json': '{' + ',\n'.join(f'{pack(s)}:{pack(v)}' for s, v in sorted(x.items())) + '}\n' for k, x in shelves.items()})
    for f in OUT.glob('??.json'):
        if f.name not in text:
            f.unlink()
    for k, v in text.items():
        if not (OUT / k).exists() or (OUT / k).read_text(encoding='utf-8') != v:
            (OUT / k).write_text(v, encoding='utf-8', newline='\n')
    (ROOT / 'data/home/pairs.svg').write_text(picture(page), encoding='utf-8', newline='\n')
    size = sorted(len(v.encode()) for k, v in text.items() if len(k) == 7)
    print(f'{len(d):,} stands, {len(men):,} men; page {len(text["page.json"]) // 1024} KB, men {len(text["men.json"].encode()) // 1024} KB, shelves {sum(size) / 1e6:.1f} MB, biggest {size[-1] // 1024} KB; {beat}')


def picture(page):
    """The home page's picture: the biggest Test stand for each wicket, first to last."""
    parts = []
    for w in range(1, 11):
        p, q, runs, out = page['formats'][0]['best'][w]['high'][0][:4]
        y, wide, lit = 14 + 47 * (w - 1), 540 * runs / 700, w == 3
        names = ' and '.join(page['names'][str(i)][0].split()[-1] for i in (p, q))
        parts += [text(66, y + 29, str(w), 24, anchor='end'), f'<rect x="84" y="{y + 4}" width="{wide:.0f}" height="34" rx="4" fill="{PEACH if lit else SOFT}" opacity="{1 if lit else .5}"/>',
                  text(84 + wide + 14, y + 29, f'{runs}{"" if out else "*"} {names}', 22, *([PEACH] if lit else []))]
    return svg(parts + [text(84, 516, 'biggest Test stand for each wicket', 24)])


def shelf(slug):
    """The file a man is in; assets/pairs.js has the same sum, and so has The Player File."""
    h = 0
    for c in slug:
        h = (h * 33 + ord(c)) % 65521
    return f'{h % SHELVES:02x}'


if __name__ == '__main__':
    WORK.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:2] == ['cards']:
        freeze(sys.argv[2])
    else:
        write(*everything())
