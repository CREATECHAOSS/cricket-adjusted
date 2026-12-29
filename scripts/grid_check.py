"""The Grid's facts counted again, by a program that shares no counting with scripts/grid.py.

    python scripts/heavy.py scripts/grid_check.py [RAW]      # after grid.py; stops if a man is in one list and not the other, else draws new days (grid_days.js)

grid.py reads the site's own tables. This goes back to the sources: the scorecard CSVs up to March 2024, then every ball of Cricsheet's files. Only who is who
is shared (degrees_data.py's join of the two sources' numbers), and for that the surname on the source is held against the name we print.
"""
import ast
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
import zipfile

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import every_ball  # noqa: E402
from put_right import put_right  # noqa: E402
from who_is_who import right_ids  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / 'data' / 'baselines'
CREDIT = {'bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket'}
OUT = CREDIT | {'run out', 'retired out', 'obstructing the field', 'handled the ball', 'hit the ball twice', 'timed out'}
# The two sides in each T20 final, typed apart from grid.py; a year not here yet is only counted
T20_FINALS = {'2007': {'India', 'Pakistan'}, '2009': {'Pakistan', 'Sri Lanka'}, '2010': {'England', 'Australia'}, '2012': {'West Indies', 'Sri Lanka'}, '2014': {'Sri Lanka', 'India'}, '2016': {'West Indies', 'England'},
              '2021': {'Australia', 'New Zealand'}, '2022': {'England', 'Pakistan'}, '2024': {'India', 'South Africa'}}


def cards(kind, link):
    """Innings and spells of the scorecards, one row each, and the elevens where they are given."""
    z = zipfile.ZipFile(BASE / f"kaggle_{'tests' if kind == 'test' else 'odis'}.zip")
    m = pd.read_csv(z.open(f'{kind}_Matches_Data.csv'), dtype={'Match ID': str})
    day = 'Match Start Date' if kind == 'test' else 'Match Date'
    m = m.dropna(subset=[day]).drop_duplicates('Match ID')
    when = dict(zip(m['Match ID'], m[day].str[:10]))
    bat = pd.read_csv(z.open(f'{kind}_Batting_Card.csv'), dtype={'Match ID': str}).dropna(subset=['batsman'])
    bowl = pd.read_csv(z.open(f'{kind}_Bowling_Card.csv'), dtype={'Match ID': str}).dropna(subset=['bowler id'])
    tag = lambda s: 'k:' + s.astype(float).astype(int).astype(str)
    B = pd.DataFrame(dict(m='k:' + bat['Match ID'], day=bat['Match ID'].map(when), inn=bat.innings, p=tag(bat.batsman), side=bat.team, runs=bat.runs, out=bat.isOut.astype(str) == 'True')).dropna(subset=['day', 'runs']).drop_duplicates(['m', 'inn', 'p'])
    W = pd.DataFrame(dict(m='k:' + bowl['Match ID'], day=bowl['Match ID'].map(when), inn=bowl.innings, p=tag(bowl['bowler id']), side=bowl.team, wk=bowl.wickets)).dropna(subset=['day']).drop_duplicates(['m', 'inn', 'p'])
    xi = []
    if kind == 'test':
        for i, a, b, x, y in zip(m['Match ID'], m['Team1 Name'], m['Team2 Name'], m['Team1 Playing 11'], m['Team2 Playing 11']):
            xi += [('k:' + i, when[i], t, 'k:' + str(int(float(p)))) for t, l in ((a, x), (b, y)) for p in ast.literal_eval(l)]
        xi += [(m, d, t, p) for x in (B, W) for m, d, t, p in zip(x.m, x.day, x.side, x.p)]                    # a substitute for a man hurt isn't in the eleven
    return B, W, xi, max(when.values()), {(when[i], a, b): str(t) for i, a, b, t in zip(m['Match ID'], m['Team1 Name'], m['Team2 Name'], m['Match Result Text'])}


def balls(paths, link, after='', only=None):
    """The same from ball-by-ball files."""
    bat, bowl, xi, finals, names, seen = [], [], [], [], {}, set()
    for path in paths:
        if not path.exists():
            continue
        z = zipfile.ZipFile(path)
        for f in z.namelist():
            if not f.endswith('.json') or only and f[:-5] not in only:
                continue
            d = right_ids(put_right(f, json.loads(z.read(f))))
            i = d['info']
            day, key = str(i['dates'][0]), f'c:{f[:-5]}'
            if i.get('gender') != 'male' or day <= after or key in seen:
                continue
            seen.add(key)
            reg = i['registry']['people']
            me = lambda n: link.get('c:' + reg.get(n, n), 'c:' + reg.get(n, n))
            for t, squad in i['players'].items():
                for n in squad:
                    xi.append((key, day, t, me(n)))
                    names.setdefault(me(n), n)
            e = i.get('event', {})
            if e.get('stage') == 'Final':
                finals.append((key, day, e.get('name', ''), i['outcome'].get('winner') or i['outcome'].get('eliminator')))
            for k, inn in enumerate(x for x in d.get('innings', []) if not x.get('super_over')):
                r, o, w = {}, set(), {}
                for ball in (x for over in inn.get('overs', []) for x in over['deliveries']):
                    r[ball['batter']] = r.get(ball['batter'], 0) + ball['runs']['batter']
                    w.setdefault(ball['bowler'], 0)
                    for x in ball.get('wickets', ()):
                        o |= {x['player_out']} if x['kind'] in OUT else set()
                        w[ball['bowler']] += x['kind'] in CREDIT
                side = inn['team']
                other = next(t for t in i['teams'] if t != side)
                bat += [(key, day, k, me(n), side, r.get(n, 0), n in o) for n in set(r) | o]
                bowl += [(key, day, k, me(n), other, x) for n, x in w.items()]
    return pd.DataFrame(bat, columns='m day inn p side runs out'.split()), pd.DataFrame(bowl, columns='m day inn p side wk'.split()), xi, finals, names


def main():
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else every_ball.root()
    T = json.loads((ROOT / '.refresh/degrees/table.json').read_text(encoding='utf-8'))
    G = json.loads((ROOT / '.refresh/grid/facts.json').read_text(encoding='utf-8'))
    link, mine, seen = T['link'], {}, {}
    ours = {r[1] for r in T['rows']}
    for f, kind, name in (('t', 'test', 'tests'), ('o', 'odi', 'odis')):
        B, W, xi, last, said = cards(kind, link)
        b, w, x, ends, names = balls([raw / f'{name}_json.zip', raw / 'supplemental' / f'{name}_json.zip'], link, last, {m[2:] for m in ours if m[0] == 'c'})
        seen.update(names)
        B, W, xi = pd.concat([B, b]), pd.concat([W, w]), xi + x
        B['p'], W['p'] = B.p.map(lambda p: link.get(p, p)), W.p.map(lambda p: link.get(p, p))
        men = lambda s: set(s.index[s])
        runs, wk = B.groupby('p').runs.sum(), W.groupby('p').wk.sum()
        mine[f + '100'], mine[f + '5w'] = set(B.p[B.runs >= 100]), set(W.p[W.wk >= 5])
        mine[f + 'runswk'] = men(runs >= 1000) & men(wk >= 100)
        mine[f + '5000'], mine[f + '200w'] = men(runs >= 5000), men(wk >= 200)
        if f == 'o':
            mine['o150'] = set(B.p[B.runs >= 150])
            odi_cards, result = B, said
            new = [d for _, d, e, _ in ends if re.fullmatch(r"(ICC )?(Men's )?(Cricket )?World Cup", e)]
            assert not new, f'a World Cup final to add by hand to CUPS in grid.py, finals.json and here: {new}'
            continue
        mine['t200'], mine['t99'], mine['t10000'], mine['t300w'] = set(B.p[B.runs >= 200]), set(B.p[B.runs == 99]), men(runs >= 10000), men(wk >= 300)
        duck = B[(B.runs == 0) & B.out].groupby(['m', 'p']).size()
        mine['tpair'] = {p for _, p in duck.index[duck == 2]}
        mine['t8w'] = set(W.p[W.wk >= 8])
        match = W.groupby(['m', 'p']).wk.sum()
        mine['t10w'] = {p for _, p in match.index[match >= 10]}
        mine['tboth'] = {p for _, p in set(zip(B.m[B.runs >= 100], B.p[B.runs >= 100])) & set(zip(W.m[W.wk >= 5], W.p[W.wk >= 5]))}
        X = pd.DataFrame(xi, columns='m day side p'.split())
        X['p'] = X.p.map(lambda p: link.get(p, p))
        X = X.drop_duplicates(['m', 'p'])
        n, first, year = X.groupby('p').size(), X.groupby('p').day.min(), X.day.str[:4].astype(int)
        mine['t100m'] = men(n >= 100)
        mine['tdebut'] = {p for p, d in zip(B.p[B.runs >= 100], B.day[B.runs >= 100]) if first[p] == d}
        for k, lo, hi in (('b1970', 0, 1969), *((f'd{y}', y, y + 9) for y in range(1970, 2030, 10))):
            mine[k] = set(X.p[(year >= lo) & (year <= hi)])
        test_xi = X
    # the IPL
    B, W, xi, finals, names = balls([raw / 'ipl_json.zip'], link)
    seen.update(names)
    X = pd.DataFrame(xi, columns='m day side p'.split())
    X['club'] = X.side.replace({'Royal Challengers Bangalore': 'Royal Challengers', 'Royal Challengers Bengaluru': 'Royal Challengers', 'Delhi Daredevils': 'Delhi', 'Delhi Capitals': 'Delhi', 'Kings XI Punjab': 'Punjab', 'Punjab Kings': 'Punjab',
                                'Rising Pune Supergiant': 'RPS', 'Rising Pune Supergiants': 'RPS'})
    for c in X.club.unique():
        mine['at ' + c] = set(X.p[X.club == c])
    runs, wk, n = B.groupby('p').runs.sum(), W.groupby('p').wk.sum(), X.groupby('p').m.nunique()
    mine.update(i100=set(B.p[B.runs >= 100]), i5w=set(W.p[W.wk >= 5]), i3000=men(runs >= 3000), i100w=men(wk >= 100), i100m=men(n >= 100), i3t=men(X.groupby('p').club.nunique() >= 3))
    win = {m: w for m, _, _, w in finals}
    assert len(win) == X.day.str[:4].nunique(), 'an IPL final is missing'
    mine['iwon'] = set(X.p[X.m.map(win) == X.side])
    # who played for whom, 200 ODIs and the World Cup finals: every man who batted or bowled must be in; the elevens of ODIs before 2024 are in one source only
    played = {}
    for r in T['rows']:
        for t, x in ((r[5], r[7]), (r[6], r[8])):
            for p in x:
                played.setdefault((r[0], t), {}).setdefault(p, []).append(r[2])
    t20 = balls([raw / 't20s_json.zip', raw / 'supplemental' / 't20s_json.zip'], link)
    seen.update(t20[4])
    seen = {p: re.sub(r' \(\d+\)$', '', n) for p, n in seen.items()}
    F = [(m, d, t, p) for m, d, t, p in t20[2]]
    for s in [k for k in G['has'] if not k.startswith('at ') and k[0].isupper()]:
        his = set(test_xi.p[test_xi.side == s]) | {p for p in played.get(('ODI', s), ())} | {p for _, _, t, p in F if t == s}
        mine[s] = his
        assert set(odi_cards.p[odi_cards.side == s]) <= set(G['has'][s]), s
    count = {}
    for r in T['rows']:
        if r[0] == 'ODI':
            for p in {*r[7], *r[8]}:
                count[p] = count.get(p, 0) + 1
    mine['o200m'] = {p for p, k in count.items() if k >= 200}
    last_day = dict(zip(odi_cards.m, odi_cards.day))
    years = {y: max(d for d in last_day.values() if a <= d <= b) for y, a, b in ((1975, '1975-06-07', '1975-06-30'), (1979, '1979-06-09', '1979-06-30'), (1983, '1983-06-09', '1983-06-30'), (1987, '1987-10-08', '1987-11-10'),
             (1992, '1992-02-22', '1992-03-30'), (1996, '1996-02-14', '1996-03-20'), (1999, '1999-05-14', '1999-06-20'), (2003, '2003-02-09', '2003-03-24'), (2007, '2007-03-13', '2007-04-29'), (2011, '2011-02-19', '2011-04-03'),
             (2015, '2015-02-14', '2015-03-30'), (2019, '2019-05-30', '2019-07-15'), (2023, '2023-10-05', '2023-11-20'))}
    finals50, champions = set(), set()
    for y, day in years.items():
        r, = [r for r in T['rows'] if r[0] == 'ODI' and r[2] == day and {r[5], r[6]} <= set(G['has'])]
        text, = [t for (d, *two), t in result.items() if d == day and set(two) == set(r[5:7])]
        won = 'England' if y == 2019 else next(t for t in r[5:7] if text.startswith(t))              # the final of 2019 is down as a tie
        finals50 |= set(r[7]) | set(r[8])
        champions |= set(r[7] if won == r[5] else r[8])
    mine['cup'], mine['cupwon'] = finals50, champions
    f20 = [(m, d) for m, d, e, _ in t20[3] if re.fullmatch(r"(ICC (Men's )?)?(World Twenty20|World T20|T20 World Cup)", e)]
    mine['t20cup'] = {p for m, _, _, p in F if m in {a for a, _ in f20}}
    for y, sides in T20_FINALS.items():
        assert {t for m, d, t, _ in F if m in {a for a, b in f20 if b[:4] == y}} == sides, y
    # compare
    keep, bad = set(G['ids']), {}
    for k, v in G['has'].items():
        if mine[k] & keep != set(v) or mine[k] - keep:
            bad[k] = dict(only_first=sorted(set(v) - mine[k])[:5], only_second=sorted(mine[k] - set(v))[:5])
    plain = lambda s: re.sub('[^a-z]', '', unicodedata.normalize('NFD', s).lower())
    name = dict(zip(G['ids'], G['names']))
    other = sorted((name[p], n) for p, n in seen.items() if p in name and plain(n.split()[-1]) != plain(name[p].split()[-1]))
    out = dict(men=len(keep), facts=len(G['has']), marks=sum(map(len, G['has'].values())), disagree=len(bad), other_surname=other, missing=G['missing'])
    (ROOT / 'data/grid/twice.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(out, ensure_ascii=False)[:3000])
    if not bad:
        print(subprocess.run(['node', str(ROOT / 'scripts/grid_days.js')], check=True, capture_output=True, text=True).stdout)          # new days, from facts that agree
    if bad:
        raise SystemExit(json.dumps({k: {a: [(p, name.get(p)) for p in x] for a, x in v.items()} for k, v in bad.items()}, ensure_ascii=False)[:5000])


if __name__ == '__main__':
    main()
