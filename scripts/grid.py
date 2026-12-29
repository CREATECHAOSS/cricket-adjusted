"""The Grid: who has done what, for the daily nine-square puzzle.

    python scripts/heavy.py scripts/degrees_data.py      # who played in every men's international, one ID per man (Six Degrees makes it too)
    python scripts/heavy.py scripts/grid.py [RAW]        # -> data/grid/men.json, and .refresh/grid/facts.json for scripts/grid_check.py
    node scripts/grid_days.js                            # new days in data/grid/days.json; days once written stay

Facts come from the scorecards of Tests and ODIs (data/tests/hist_tests_box.json, data/white-ball/hist_odi_box.json), the elevens (degrees_data.py) and the
IPL's balls. Every fact is of a kind a man can't lose: "a Test hundred", "100 Tests", never an average or "hasn't". So a square's answers only grow, and a grid
drawn today still works in a year. T20 internationals count for having played for a side and for the World Cup finals only, as our files lack too many others.

men.json    facts [key, words, short words, kind], men in order of matches played, those with most first:
  names, also (what else he may be called, by place in the list), side (his main one), first and last (years), played (Tests, ODIs, T20Is, IPL), page (his page's
  address, 1 if it is his name in plain letters, 0 if none), has (for each fact, a bit for each man, eight to a byte, in base64)
"""
import base64
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import every_ball  # noqa: E402
import packed  # noqa: E402
import player_links  # noqa: E402
from cricsheet_io import matches  # noqa: E402
from degrees import slug  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT, SCRATCH = ROOT / 'data' / 'grid', ROOT / '.refresh' / 'grid'
SIDES = ['India', 'Australia', 'England', 'Pakistan', 'West Indies', 'South Africa', 'New Zealand', 'Sri Lanka', 'Bangladesh', 'Zimbabwe', 'Afghanistan', 'Ireland']
CLUBS = {'Mumbai Indians': 'MI', 'Chennai Super Kings': 'CSK', 'Royal Challengers': 'RCB', 'Kolkata Knight Riders': 'KKR', 'Rajasthan Royals': 'RR', 'Sunrisers Hyderabad': 'SRH',
         'Delhi': 'DC', 'Punjab': 'PBKS', 'Lucknow Super Giants': 'LSG', 'Gujarat Titans': 'GT', 'Deccan Chargers': 'DEC', 'Pune Warriors': 'PWI', 'Gujarat Lions': 'GL', 'Rising Pune': 'RPS', 'Kochi Tuskers Kerala': 'KTK'}
FORMER = {'Royal Challengers Bangalore': 'Royal Challengers', 'Royal Challengers Bengaluru': 'Royal Challengers', 'Delhi Daredevils': 'Delhi', 'Delhi Capitals': 'Delhi', 'Kings XI Punjab': 'Punjab',
          'Punjab Kings': 'Punjab', 'Rising Pune Supergiant': 'Rising Pune', 'Rising Pune Supergiants': 'Rising Pune'}
CLUB_WORDS = {'Delhi': 'Delhi Capitals or Daredevils', 'Punjab': 'Punjab Kings or Kings XI', 'Royal Challengers': 'Royal Challengers'}
IN_GRIDS = list(CLUBS)[:10]                                                   # the ten clubs of today; the others count towards "three IPL teams"
# the day of each men's World Cup final: 50 overs, then T20. A new one is added by hand; test_grid.py counts them against the winners it knows
CUPS = {'ODI': ['1975-06-21', '1979-06-23', '1983-06-25', '1987-11-08', '1992-03-25', '1996-03-17', '1999-06-20', '2003-03-23', '2007-04-28', '2011-04-02', '2015-03-29', '2019-07-14', '2023-11-19'],
        'T20I': ['2007-09-24', '2009-06-21', '2010-05-16', '2012-10-07', '2014-04-06', '2016-04-03', '2021-11-14', '2022-11-13', '2024-06-29', '2026-03-08']}
FACTS = [('t100', 'made a Test hundred', 'Test hundred'), ('t200', 'made a Test double hundred', 'Test double hundred'), ('t99', 'was out for 99, or left on it, in a Test', '99 in a Test'),
         ('tpair', 'was out for nought twice in one Test', 'A pair in a Test'), ('tdebut', 'made a hundred in his first Test', 'Hundred on Test debut'),
         ('t5w', 'took five wickets in a Test innings', 'Test five-for'), ('t10w', 'took ten wickets in one Test', 'Ten wickets in a Test'), ('t8w', 'took eight or more in a Test innings', 'Eight in a Test innings'),
         ('tboth', 'made a hundred and took five in an innings in one Test', 'Hundred and five-for, same Test'),
         ('t5000', 'made 5,000 Test runs', '5,000 Test runs'), ('t10000', 'made 10,000 Test runs', '10,000 Test runs'), ('t200w', 'took 200 Test wickets', '200 Test wickets'), ('t300w', 'took 300 Test wickets', '300 Test wickets'),
         ('t100m', 'played 100 Tests', '100 Tests'), ('trunswk', 'made 1,000 runs and took 100 wickets in Tests', '1,000 runs and 100 wickets in Tests'),
         ('o100', 'made an ODI hundred', 'ODI hundred'), ('o150', 'made 150 or more in an ODI', '150 in an ODI'), ('o5w', 'took five wickets in an ODI', 'ODI five-for'),
         ('o5000', 'made 5,000 ODI runs', '5,000 ODI runs'), ('o200w', 'took 200 ODI wickets', '200 ODI wickets'), ('o200m', 'played 200 ODIs', '200 ODIs'), ('orunswk', 'made 1,000 runs and took 100 wickets in ODIs', '1,000 runs and 100 wickets in ODIs'),
         ('i100', 'made an IPL hundred', 'IPL hundred'), ('i5w', 'took five wickets in an IPL match', 'IPL five-for'), ('i3000', 'made 3,000 IPL runs', '3,000 IPL runs'), ('i100w', 'took 100 IPL wickets', '100 IPL wickets'),
         ('i100m', 'played 100 IPL matches', '100 IPL matches'), ('i3t', 'played for three IPL teams or more', 'Three IPL teams'), ('iwon', 'played in a side that won an IPL final', 'Won an IPL final'),
         ('cup', 'played in a World Cup final of 50 overs', 'World Cup final (50 overs)'), ('cupwon', 'played in a side that won a World Cup final of 50 overs', 'Won a World Cup final (50 overs)'),
         ('t20cup', 'played in a T20 World Cup final', 'T20 World Cup final')]
TIMES = [('b1970', 'played a Test before 1970', 'A Test before 1970', '1877', '1969'), ('d1970', 'played a Test in the 1970s', 'A Test in the 1970s', '1970', '1979'), ('d1980', 'played a Test in the 1980s', 'A Test in the 1980s', '1980', '1989'),
         ('d1990', 'played a Test in the 1990s', 'A Test in the 1990s', '1990', '1999'), ('d2000', 'played a Test in the 2000s', 'A Test in the 2000s', '2000', '2009'), ('d2010', 'played a Test in the 2010s', 'A Test in the 2010s', '2010', '2019'),
         ('d2020', 'played a Test in the 2020s', 'A Test in the 2020s', '2020', '2029')]
ALSO = {'Mohammad Yousuf': 'Yousuf Youhana', 'Tillakaratne Dilshan': 'Tuwan Dilshan', 'Muthiah Muralidaran': 'Muttiah Muralitharan', 'Andrew Flintoff': 'Freddie Flintoff', 'Glenn McGrath': 'Pigeon McGrath', 'VVS Laxman': 'Vangipurapu Laxman',
        'MS Dhoni': 'Mahendra Singh Dhoni', 'AB de Villiers': 'Abraham de Villiers', 'Asghar Afghan': 'Asghar Stanikzai', 'Nishan Madushka': 'Nishan Fernando', 'Wanindu Hasaranga': 'Wanindu de Silva'}
NOT_OUT = ('run out', 'retired hurt', 'retired out', 'obstructing the field', 'handled the ball', 'timed out', 'retired not out')      # not the bowler's


def ipl(path):
    """[(date, final, {side: {id}}, winner, {id: runs}, {id: wickets})] and {id: name}"""
    out, names = [], {}
    for _, d in matches(path):
        i = d['info']
        who = i['registry']['people']
        men = {t: {f'c:{who[n]}' for n in x} for t, x in i['players'].items()}
        names.update({f'c:{who[n]}': n for x in i['players'].values() for n in x})
        runs, wk = Counter(), Counter()
        for inn in d.get('innings', []):
            if inn.get('super_over'):
                continue
            for b in (b for o in inn['overs'] for b in o['deliveries']):
                runs[f"c:{who[b['batter']]}"] += b['runs']['batter']
                wk[f"c:{who[b['bowler']]}"] += sum(w['kind'] not in NOT_OUT for w in b.get('wickets', []))
        out.append((str(i['dates'][0]), i.get('event', {}).get('stage') == 'Final', men, i.get('outcome', {}).get('winner') or i.get('outcome', {}).get('eliminator'), runs, wk))
    return sorted(out, key=lambda m: m[0]), names


def full_names(games, short):
    """{id: his name in full} for men the IPL's balls know by initials, from the lists of salaries and squads: one man of that surname and initial in that club that year"""
    out = {}
    with open(ROOT / 'data/draft/ipl_2027_squads.csv', encoding='utf-8') as f:
        out.update({f"c:{r['cricsheet_id']}": r['player'] for r in csv.DictReader(f) if r['cricsheet_id']})
    club = defaultdict(set)
    for day, _, men, *_ in games:
        for t, x in men.items():
            club[day[:4], CLUBS[FORMER.get(t, t)]] |= x
    found = defaultdict(Counter)
    with open(ROOT / 'data/baselines/ipl_salaries.csv', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            w = r['player'].split()
            fit = [p for p in club[r['year'], r['team']] if short[p].split()[-1].lower() == w[-1].lower() and short[p][0] == w[0][0]]
            if len(fit) == 1 and len(w) > 1 and not w[0].isupper():
                found[fit[0]][r['player']] += 1
    for p, c in found.items():
        out.setdefault(p, c.most_common(1)[0][0])
    return out


def main():
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else every_ball.root()
    table = json.loads((ROOT / '.refresh/degrees/table.json').read_text(encoding='utf-8'))
    link, rows, names = table['link'], table['rows'], table['names']
    one = lambda p: link.get(p, p)
    has, played, years, main_side = defaultdict(set), defaultdict(lambda: [0, 0, 0, 0]), defaultdict(set), defaultdict(Counter)
    tests, won = defaultdict(list), {}
    for fmt, _, day, _, _, a, b, x, y in rows:
        for side, team in ((a, x), (b, y)):
            for p in team:
                played[p][('TEST', 'ODI', 'T20I').index(fmt)] += 1
                years[p].add(day[:4])
                main_side[p][side] += 1
                if side in SIDES:
                    has[side].add(p)
                if fmt == 'TEST':
                    tests[p].append(day)
    for key, *_, lo, hi in TIMES:
        has[key] = {p for p, d in tests.items() if any(lo <= x[:4] <= hi for x in d)}
    has['t100m'] = {p for p in played if played[p][0] >= 100}
    has['o200m'] = {p for p in played if played[p][1] >= 200}
    # Tests and ODIs: what each did in each match
    total = defaultdict(Counter)
    for fmt, f in (('t', 'tests/hist_tests_box'), ('o', 'white-ball/hist_odi_box')):
        d = packed.loads((ROOT / f'data/{f}.json').read_text(encoding='utf-8'))
        ids, day = [one(p) for p in d['player_ids']], [m[d['match_cols'].index('date')] for m in d['matches']]
        col = {k: d['bat_cols'].index(k) for k in d['bat_cols']}
        hundred = set()
        for r in d['bat']:
            p, m = ids[r[col['p']]], r[col['m']]
            total[p][fmt + 'runs'] += r[col['runs']]
            inns = [r[col['runs']]] if fmt == 'o' else [int(x.strip().rstrip('*')) for x in str(r[col['sc']]).split('&')]
            if max(inns) >= 100:
                has[fmt + '100'].add(p)
                hundred.add((p, m))
                if fmt == 't' and day[m] == min(tests[p]):
                    has['tdebut'].add(p)
            if fmt == 't':
                has['t200'] |= {p} if max(inns) >= 200 else set()
                has['t99'] |= {p} if 99 in inns else set()
                has['tpair'] |= {p} if len(inns) == 2 and r[col['runs']] == 0 and r[col['outs']] == 2 else set()
            elif max(inns) >= 150:
                has['o150'].add(p)
        col = {k: d['bowl_cols'].index(k) for k in d['bowl_cols']}
        for r in d['bowl']:
            p, m, w = ids[r[col['p']]], r[col['m']], r[col['wkts']]
            total[p][fmt + 'wk'] += w
            best = w if fmt == 'o' else max(int(x.split('/')[0]) for x in r[col['fig']].split('&'))
            if best >= 5:
                has[fmt + '5w'].add(p)
                if fmt == 't' and (p, m) in hundred:
                    has['tboth'].add(p)
            if fmt == 't':
                has['t10w'] |= {p} if w >= 10 else set()
                has['t8w'] |= {p} if best >= 8 else set()
    # the IPL
    games, short = ipl(raw / 'ipl_json.zip')
    for day, final, men, winner, runs, wk in games:
        for t, team in men.items():
            for p in map(one, team):
                played[p][3] += 1
                years[p].add(day[:4])
                has['at ' + FORMER.get(t, t)].add(p)
                if final and t == winner:
                    has['iwon'].add(p)
        for p, n in runs.items():
            total[one(p)]['iruns'] += n
            if n >= 100: has['i100'].add(one(p))
        for p, n in wk.items():
            total[one(p)]['iwk'] += n
            if n >= 5: has['i5w'].add(one(p))
    has['i100m'] = {p for p in played if played[p][3] >= 100}
    has['i3t'] = {p for p in played if sum(p in has['at ' + c] for c in CLUBS) >= 3}
    for key, what, n in (('t5000', 'truns', 5000), ('t10000', 'truns', 10000), ('t200w', 'twk', 200), ('t300w', 'twk', 300), ('o5000', 'oruns', 5000), ('o200w', 'owk', 200), ('i3000', 'iruns', 3000), ('i100w', 'iwk', 100)):
        has[key] = {p for p, c in total.items() if c[what] >= n}
    for f in 'to':
        has[f + 'runswk'] = {p for p, c in total.items() if c[f + 'runs'] >= 1000 and c[f + 'wk'] >= 100}
    # World Cup finals
    box = packed.loads((ROOT / 'data/white-ball/hist_odi_box.json').read_text(encoding='utf-8'))
    bat, t, o = box['bat_cols'], *(box['bat_cols'].index(k) for k in 'to')
    for fmt, days in CUPS.items():
        for r in rows:
            if r[0] == fmt and r[2] in days and r[5] in SIDES and r[6] in SIDES:
                has['cup' if fmt == 'ODI' else 't20cup'] |= set(r[7]) | set(r[8])
                won.setdefault(fmt, []).append(r)
    scores = {}
    for r in box['bat']:
        m = box['matches'][r[bat.index('m')]]
        if m[0] in CUPS['ODI']:
            scores.setdefault(m[0], Counter())[box['teams'][r[t]]] += r[bat.index('runs')]
    winners = json.loads((ROOT / 'data/grid/finals.json').read_text(encoding='utf-8'))
    for r in won['ODI']:
        assert winners[r[2]][0] in r[5:7], r[2]
        has['cupwon'] |= set(r[7] if r[5] == winners[r[2]][0] else r[8])
    assert len(won['ODI']) == len(CUPS['ODI']) and len(won['T20I']) == len(CUPS['T20I']), {k: len(v) for k, v in won.items()}

    facts = [[s, f'played for {s}', s, 'side'] for s in SIDES] + [['at ' + c, f"played for {CLUB_WORDS.get(c, c)} in the IPL", {'Delhi': 'Delhi (IPL)', 'Punjab': 'Punjab (IPL)'}.get(c, c), 'club'] for c in IN_GRIDS]
    facts += [[*f, 'deed'] for f in FACTS] + [[*f[:3], 'time'] for f in TIMES]
    men = {p for f in facts for p in has[f[0]]} | {p for p in played if played[p][3]}
    who, _ = player_links.people()
    for p, n in full_names(games, short).items():
        full = who.get(one(p), {}).get('full')
        names[one(p)] = full or n
    for p, n in short.items():
        names.setdefault(one(p), n)
    pages = {p: who[p]['file'] for p in men if p in who and who[p].get('file')}
    names.update({p: who[p]['full'] for p in men if who.get(p, {}).get('full')})
    order = sorted(men, key=lambda p: (-sum(played[p]), min(years[p]), names[p], p))
    clean = {p: re.sub(r' \(\d+\)$', '', re.sub(r'(?<=[A-Z])\.(?=[A-Z ])', '', names[p])).strip() for p in order}
    also = {}
    for i, p in enumerate(order):
        x = {ALSO.get(clean[p])} | {short[c] for c in short if one(c) == p and short[c].split()[-1] != clean[p].split()[-1]}
        x = [n for n in sorted(x - {None}) if n != clean[p]]
        if x: also[i] = ' / '.join(x)
    bits = lambda s: base64.b64encode(bytes(sum((p in s) << k for k, p in enumerate(order[i:i + 8])) for i in range(0, len(order), 8))).decode()
    country = lambda p: main_side[p].most_common(1)[0][0] if main_side[p] else ''
    sides = sorted({country(p) for p in order})
    last = max(max(r[2] for r in rows), games[-1][0])
    out = dict(through=last, facts=facts, names=[clean[p] for p in order], also=also, sides=sides, side=[sides.index(country(p)) for p in order], first=[int(min(years[p])) for p in order], last=[int(max(years[p])) for p in order],
               played=[played[p] for p in order], page=[(1 if pages[p] == slug(clean[p]) else pages[p]) if p in pages else 0 for p in order], has=[bits(has[f[0]]) for f in facts])
    OUT.mkdir(parents=True, exist_ok=True)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    (OUT / 'men.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    (SCRATCH / 'facts.json').write_text(json.dumps(dict(ids=order, names=out['names'], has={f[0]: sorted(has[f[0]]) for f in facts}, played={p: played[p] for p in order}, missing={f: table['report'][f]['missing'] for f in ('TEST', 'ODI', 'T20I')})), encoding='utf-8')
    print(len(order), 'men', (OUT / 'men.json').stat().st_size // 1024, 'KB; missing', {f: table['report'][f]['missing'] for f in ('TEST', 'ODI', 'T20I')})
    print({f[0]: len(has[f[0]]) for f in facts})
    twins = Counter(out['names'])
    print('same names', sum(n > 1 for n in twins.values()), 'still told apart by years and side?', len({(n, s, a, b) for n, s, a, b in zip(out['names'], out['side'], out['first'], out['last'])}) == len(order))


if __name__ == '__main__':
    main()
