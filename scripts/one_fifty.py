"""One Hundred and Fifty: Test cricket decade by decade since 1877, for 150/.

    python scripts/heavy.py --need 1 scripts/one_fifty.py      # after hist_tests, museum, great_build and wins; refresh_all.py runs it. About ten seconds

Counting only: no model is fitted here. Men's Tests. Runs, balls and how wickets fell come from the scorecards (Kaggle to March 2024, Cricsheet since). A second
program (test_one_fifty.py) reads every sentence back and counts again. Rules choose everything:

DECADES   by the year a Test began. The first chapter is 1877 to 1889, as only three Tests came before 1880.
CHANGE    of MEASURES, the one that moved most from the decade before, against how much it usually moves (the spread of its own moves between decades). Never the
          measure of the chapter before. The first chapter has nothing before it, so it gets the measure furthest from all later decades.
MATCH     the closest finish: a tie, then the fewest runs. A wicket in hand counts as five runs, and a win by runs goes first if two are level.
NUMBER    of the RECORDS below that still stand, the one set in the decade that is furthest ahead of second place. The list was chosen by hand, once.
MAN       the most matches won above a stand-in in the decade's years (Match Winners). Nobody is the man twice, or both the man and the number of one decade.
NEXT      the Test runs record's chance of falling, from The Record Book, whose forecasts passed. Left out if they hadn't, or if it has fallen.
RULED     the largest share of its Tests won, of sides that played ten in the decade.
STANDING  the best average of the decade over every batter's average together: 30 innings, or 20 before 1950.

Writes data/one-fifty/page.json, words and all.
"""
from collections import Counter, defaultdict
import csv
import io
import json
from pathlib import Path
import re
from statistics import mean, pstdev
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packed  # noqa: E402
from every_ball import root  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
D, OUT = ROOT / 'data', ROOT / 'data' / 'one-fifty'
FIRST = 1880                                # the first chapter runs from 1877: only three Tests were played before 1880


def dec(year):
    return max(int(year) // 10 * 10, FIRST)


def table(name):
    with zipfile.ZipFile(D / 'baselines/kaggle_tests.zip') as f:
        return csv.DictReader(io.TextIOWrapper(f.open(name), encoding='utf-8'))


num = lambda s: int(float(s or 0))


def tests():
    """Every men's Test: who, how it ended, runs, balls, wickets by how they fell, and each batter's runs and outs."""
    box = packed.load(D / 'tests/hist_tests_box.json')
    T, P = box['teams'], box['players']
    M = []
    for m in box['matches']:
        m = dict(zip(box['match_cols'], m))
        M.append(dict(date=m['date'], year=m['year'], a=T[m['t1']], b=T[m['t2']], ground=m['ground'], city=m['city'], result=m['result'], src=m['src'], runs=0, balls=0, hows=Counter(), bat=[], bowl=[], sums=[]))
    for kind in ('bat', 'bowl'):
        for r in box[kind]:
            r = dict(zip(box[f'{kind}_cols'], r))
            M[r['m']][kind].append((P[r['p']], T[r['t']], r))
    by = {(m['date'], *sorted((m['a'], m['b']))): m for m in M}
    ids = {}
    for r in table('test_Matches_Data.csv'):
        m = by.get((r['Match Start Date'], *sorted((r['Team1 Name'], r['Team2 Name']))))
        if m is None or 'got' in m:
            raise SystemExit(f'No scorecard for {r["Match Start Date"]} {r["Team1 Name"]} v {r["Team2 Name"]}')
        ids[r['Match ID']], m['got'] = m, True
        m['sums'] = [(r[f'Team{t} Name'], num(r[f'Innings{i} Team{t} Runs Scored'])) for t in (1, 2) for i in (1, 2) if r[f'Innings{i} Team{t} Runs Scored']]
        m['runs'] = sum(s for _, s in m['sums'])
    for r in table('test_Bowling_Card.csv'):
        if r['Match ID'] in ids:
            ids[r['Match ID']]['balls'] += num(r['balls'])
    for r in table('test_Batting_Card.csv'):
        if r['Match ID'] in ids and r['isOut'] == 'True':
            ids[r['Match ID']]['hows'][r['wicketType']] += 1
    with zipfile.ZipFile(root() / 'tests_json.zip') as z:
        late = [m for m in M if 'got' not in m]
        need = min(m['date'] for m in late)
        for n in z.namelist():
            if not n.endswith('.json'):
                continue
            t = z.read(n)
            d = re.search(rb'"dates":\s*\[\s*"([\d-]+)"', t)[1].decode()
            if d < need:
                continue
            j = json.loads(t)
            m = by.get((d, *sorted(j['info']['teams'])))
            if m is None or 'got' in m or j['info']['gender'] != 'male':
                continue
            m['got'] = True
            for i in j['innings']:
                if i.get('super_over'):
                    continue
                tot = 0
                for b in (b for o in i.get('overs', []) for b in o['deliveries']):
                    tot += b['runs']['total']
                    m['balls'] += not ({'wides', 'noballs'} & set(b.get('extras', {})))
                    for w in b.get('wickets', []):
                        if w['kind'] not in ('retired hurt', 'retired not out'):
                            m['hows'][{'caught and bowled': 'caught', 'stumped': 'stumping', 'hit wicket': 'hitwicket'}.get(w['kind'], w['kind'])] += 1
                m['sums'].append((i['team'], tot))
                m['runs'] += tot
    short = [f'{m["date"]} {m["a"]} v {m["b"]}' for m in M if 'got' not in m]
    if short:
        raise SystemExit(f'No runs, balls and wickets for {short}')
    return sorted(M, key=lambda m: m['date'])


MEASURES = {                                # name, unit under it, figures after the point
    'price': ('Runs for each wicket', 'runs', 1), 'speed': ('Runs for every six balls', 'runs', 1), 'draw': ('Tests drawn', '%', 0), 'length': ('Length of a Test', 'overs', 0),
    'bowled': ('Wickets that were bowled', '%', 0), 'nations': ('Sides playing Tests', 'sides', 0), 'rule': ('Tests won by the best side', '%', 0), 'peak': ('Best batter against the average one', 'times', 1)}
FEW = 'no one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen'.split()
MONTHS = 'January February March April May June July August September October November December'.split()
WORLD = 'ICC World XI'
few = lambda n: FEW[n] if n < len(FEW) else f'{n:,}'
cap = lambda s: s[0].upper() + s[1:]
the = lambda d: 'the 1880s' if d == FIRST else f'the {d}s'
within = lambda d: 'before 1890' if d == FIRST else f'in the {d}s'
day = lambda s: f'{int(s[8:])} {MONTHS[int(s[5:7]) - 1]} {s[:4]}'
month = lambda s: f'{MONTHS[int(s[5:7]) - 1]} {s[:4]}'
winner = lambda m: (re.match(r'(.+?) won', m['result']) or [None, None])[1]
ran = lambda s: re.sub(r'\D', '', s) or '0'


def listed(w):
    return w[0] if len(w) == 1 else ', '.join(w[:-1]) + ' and ' + w[-1]


def men_of(L):
    """{(name, side): [runs, outs, innings, wickets, conceded]}"""
    out = defaultdict(lambda: [0] * 5)
    for m in L:
        for p, t, r in m['bat']:
            for i, k in enumerate(('runs', 'outs', 'inns')):
                out[p, t][i] += r[k]
        for p, t, r in m['bowl']:
            out[p, t][3] += r['wkts']
            out[p, t][4] += r['conc']
    return out


def figures(L):
    """The seven counts that a single year has too."""
    hows = sum((m['hows'] for m in L), Counter())
    w, runs, balls = sum(hows.values()), sum(m['runs'] for m in L), sum(m['balls'] for m in L)
    return dict(price=runs / w, speed=6 * runs / balls, draw=100 * sum('drawn' in m['result'] for m in L) / len(L), length=balls / len(L) / 6, bowled=100 * hows['bowled'] / w,
                nations=len({t for m in L for t in (m['a'], m['b'])} - {WORLD})), 100 * hows['caught'] / w


def decade(d, L):
    f, caught = figures(L)
    won, played = Counter(filter(None, map(winner, L))), Counter(t for m in L for t in (m['a'], m['b']))
    top = max((t for t in played if played[t] >= 10 and t != WORLD), key=lambda t: (won[t] / played[t], t))
    men = men_of(L)
    usual = sum(v[0] for v in men.values()) / sum(v[1] for v in men.values())
    avg, who = max((v[0] / v[1], k[0]) for k, v in men.items() if v[2] >= (30 if d >= 1950 else 20) and v[1])
    f.update(rule=100 * won[top] / played[top], peak=avg / usual)
    return dict(f=f, caught=caught, top=(top, won[top], played[top]), best=(who, avg, usual), men=men, sides={t for t in played if t != WORLD})


def moved(E):
    """Which measure each chapter is about."""
    ks = sorted(E)
    step = {c: pstdev([E[b]['f'][c] - E[a]['f'][c] for a, b in zip(ks, ks[1:])]) for c in MEASURES}
    rest = [E[k]['f'] for k in ks[1:]]
    out = {ks[0]: max(MEASURES, key=lambda c: abs(E[ks[0]]['f'][c] - mean(r[c] for r in rest)) / pstdev([r[c] for r in rest]))}
    for a, b in zip(ks, ks[1:]):
        out[b] = max((c for c in MEASURES if c != out[a]), key=lambda c: abs(E[b]['f'][c] - E[a]['f'][c]) / step[c])
    return out


def change(c, d, a, E, debut):
    """The heading and the words for a chapter about measure c; a is the decade before, or None."""
    x, y = E[d], E.get(a)
    v, u = x['f'][c], y and y['f'][c]
    up, then = a is None or v > u, a and cap(within(a))
    was = lambda s: f' {then} it was {s}.' if a else ''
    if c == 'price':
        head = 'Wickets were cheap' if a is None else 'Wickets cost more' if up else 'Wickets got cheaper'
        return head, f'Each wicket cost {v:.1f} runs on average.' + (was(f'{u:.1f}') if a else ' No decade since has been so low.')
    if c == 'speed':
        return 'Runs came faster' if up else 'Runs came slower', f'For every six balls, sides made {v:.1f} runs.' + was(f'{u:.1f}' if a else '')
    if c == 'draw':
        return 'More Tests had no winner' if up else 'More Tests had a winner', f'Of every 100 Tests, {v:.0f} were drawn.' + was(f'{u:.0f}' if a else '')
    if c == 'length':
        return 'Tests got longer' if up else 'Tests got shorter', f'A Test lasted {v:.0f} overs on average, counting six balls to an over.' + was(f'{u:.0f}' if a else '')
    if c == 'bowled':
        return 'More men were bowled' if up else 'Fewer men were bowled', f'Of every 100 wickets, {v:.0f} were bowled and {x["caught"]:.0f} were caught.' + (f' {then} it was {u:.0f} and {y["caught"]:.0f}.' if a else '')
    if c == 'nations':
        new = sorted((t for t in x['sides'] if dec(debut[t]) == d), key=lambda t: debut[t])
        back, gone = (sorted(t for t in x['sides'] - y['sides'] if t not in new), sorted(y['sides'] - x['sides'])) if a else ([], [])
        say = f'{cap(few(len(x["sides"])))} sides played Tests.' + was(few(len(y['sides'])) if a else '')
        say += f' {listed(new)} played for the first time.' if new else ''
        say += f' {listed(back)} came back.' if back else ''
        say += f' {listed(gone)} didn’t play.' if gone else ''
        return 'The game grew' if up else 'The game shrank', say
    if c == 'rule':
        t, w, n = x['top']
        return (f'{t} ruled' if up else 'Nobody ruled'), f'{t} won {w} of their {n} Tests, {v:.0f} in every 100.' + (f' {then} {"they won" if y["top"][0] == t else "the best was " + y["top"][0] + ", with"} {u:.0f}.' if a else '')
    who, avg, usual = x['best']
    return f'{who} stood above the rest' if up else 'Nobody stood so far above the rest', \
        f'{"He" if up else who} averaged {avg:.1f}. All batters together averaged {usual:.1f}, so he made {v:.1f} times as many.' + (f' {then} the best, {y["best"][0]}, made {u:.1f} times as many.' if a else '')


class Links:
    def __init__(self):
        slugs = defaultdict(list)
        for r in json.loads((D / 'player/index.json').read_text(encoding='utf-8')):
            slugs[r[0]].append(r[1])
        self.slug = {k: v[0] for k, v in slugs.items() if len(v) == 1}
        g = packed.load(D / 'greatest-matches/index.json')
        T = g['names']['team']
        self.great = {(r[2], *sorted((T[r[3]], T[r[4]]))): r[1] for r in g['rows'] if r[0] == 'TEST'}
        self.old = {(r[0], *sorted(r[1:3])) for r in g['old']}
        b = packed.load(D / 'globe/globe.json')
        c = {k: i for i, k in enumerate(b['match_cols'])}
        self.ground = {(m[c['date']], *sorted((b['teams'][m[c['t1']]]['name'], b['teams'][m[c['t2']]]['name']))): b['grounds'][m[c['g']]] for m in b['matches']}

    def man(self, who):
        return [f'player/#{self.slug[who]}', f'{who}’s Player File'] if who in self.slug else ['tests/', 'Test cricket']

    def place(self, m):
        g = self.ground.get(key(m))
        return [f'globe/#{g["id"]}', f'{g["name"]} on the globe'] if g else ['globe/', 'Test Grounds']

    def match(self, m):
        if key(m) in self.great:
            return [f'greatest-matches/?m={self.great[key(m)]}', 'Both sides’ chances, ball by ball']
        return ['greatest-matches/', 'The Greatest Matches'] if key(m) in self.old else self.place(m)


key = lambda m: (m['date'], *sorted((m['a'], m['b'])))
other = lambda m, t: m['b'] if t == m['a'] else m['a']


def closest(L, K, ties):
    def gap(m):
        r = m['result']
        if 'tied' in r.lower():
            return 0, 0
        n = int(re.search(r'by (\d+) (?:run|wicket)', r)[1])
        return (n * 5, 1) if 'wicket' in r else (n, 0)
    m = min((m for m in L if 'tied' in m['result'].lower() or ' won by ' in m['result'] and 'innings' not in m['result']), key=lambda m: (gap(m), m['date']))
    w, by = winner(m), re.sub(r'.* won by ', '', m['result'])
    head = f'{w} beat {other(m, w)} by {by}' if w else f'{m["a"]} and {m["b"]} tied'
    say = 'The closest finish of the decade.' if w else f'One of only {few(ties)} ties in all Tests.'
    say += f' It began on {day(m["date"])} at {m["ground"]}{"" if not m["city"] or m["city"] in m["ground"] else ", " + m["city"]}.'
    did = defaultdict(lambda: [0, 0, '', ''])
    for i, kind in enumerate(('bat', 'bowl')):
        for p, t, r in m[kind]:
            did[p, t][i], did[p, t][i + 2] = r['imp'] or 0, r['sc' if kind == 'bat' else 'fig']
    (who, t), (bat, bowl, sc, fig) = max(did.items(), key=lambda r: (r[1][0] + r[1][1], r[0]))
    parts = [f'made {sc}'] * (bat >= 15 or bat > bowl) + [f'took {fig}'] * (bowl >= 15 or bowl >= bat)
    return dict(head=head, say=say + f' By our count {who} of {t} did most: he {" and ".join(parts)}.'.replace(' & ', ' and '), link=K.match(m))


def records(M, K):
    """[(how far ahead of second, year, who, the number, words, link)] of the records that stand."""
    R = defaultdict(list)                   # kind: [(value, year, who, words, link)]; kinds with a minus are best low
    men = defaultdict(lambda: [0] * 5)
    runs = defaultdict(lambda: defaultdict(list))
    seen, on = set(), defaultdict(lambda: ['', ''])
    for m in M:
        y, w = m['year'], winner(m)
        sums = lambda t: [n for s, n in m['sums'] if s == t]
        for s, n in m['sums']:
            R['total'].append((n, y, s, f'{s} made {n} in one innings against {other(m, s)} in {y}, the highest total in Tests.', K.place(m)))
        R['balls'].append((m['balls'], y, '', f'Balls in one Test: {m["a"]} against {m["b"]} in {y}. No other Test has been so long.', K.place(m)))
        if w:
            t = other(m, w)
            R['-short'].append((m['balls'], y, '', f'Balls in one Test: {w} beat {t} in {y}. No Test with a winner has been shorter.', K.place(m)))
            by = re.search(r'by (\d+) runs?$', m['result'])
            if by and 'innings' not in m['result']:
                R['runs'].append((int(by[1]), y, w, f'{w} beat {t} by {by[1]} runs in {y}. Nobody has won by more runs.', K.place(m)))
                if len(sums(w)) == len(sums(t)) == 2:
                    need = sum(sums(w)) - sums(t)[0] + 1
                    R['-defended'].append((need, y, w, f'{t} needed {need} to win in {y}, and {w} got them out. Nobody has won a Test with fewer runs to defend.', K.place(m)))
            by = re.search(r'innings and (\d+) runs?$', m['result'])
            if by:
                R['innings'].append((int(by[1]), y, w, f'{w} beat {t} by an innings and {by[1]} runs in {y}. No win by an innings has been bigger.', K.place(m)))
        for t in (m['a'], m['b']):
            for k, ok, what in (('unbeaten', w in (t, None), 'went {n} Tests without losing one, from {a} to {b}. Nobody has gone longer.'), ('draws', w is None and 'drawn' in m['result'], 'drew {n} Tests in a row, from {a} to {b}. Nobody else has drawn so many.')):
                if ok:
                    runs[t][k].append(m['date'])
                    n = runs[t][k]
                    R[k].append((len(n), y, t, f'{t} {what.format(n=len(n), a=month(n[0]), b=month(n[-1]))}', ['unfinished/', 'Unfinished Business'] if k == 'draws' else ['museum/', 'The Long Room']))
                else:
                    runs[t][k] = []
        new = {p for k in ('bat', 'bowl') for p, *_ in m[k]} - seen
        seen |= new
        for p, t, r in m['bat']:
            o, top = other(m, t), max(int(ran(s)) for s in str(r['sc']).split('&'))
            R['score'].append((top, y, p, f'{p} made {top} in one innings for {t} against {o} in {y}. Nobody has made more.', K.man(p)))
            R['match runs'].append((r['runs'], y, p, f'{p} made {r["runs"]} runs in one Test for {t} against {o} in {y}. Nobody has made more.', K.man(p)))
            if p in new:
                R['first'].append((top, y, p, f'{p} made {top} in his first Test, for {t} against {o} in {y}. Nobody has made a higher score in his first.', K.man(p)))
            for i, k in enumerate(('runs', 'outs', 'inns')):
                men[p][i] += r[k]
            on[p] = [y, t]
        for p, t, r in m['bowl']:
            o = other(m, t)
            R['match wickets'].append((r['wkts'], y, p, f'{p} took {r["wkts"]} wickets in one Test for {t} against {o} in {y}. There are only 20 to take, and nobody has had more.', K.man(p)))
            if r['balls'] >= 180:
                R['-tight'].append((r['conc'] / r['balls'], y, p, f'{p} bowled {r["balls"]} balls for {r["conc"]} runs, for {t} against {o} in {y}. Nobody who bowled 180 balls in a Test has been so hard to score from.', K.man(p), str(r['conc'])))
            men[p][3] += r['wkts']
            men[p][4] += r['conc']
            on[p] = [y, t]
    for p, (r, o, i, w, c) in men.items():
        y, t = on[p]
        R['career runs'].append((r, y, p, f'{p} made {r:,} Test runs, the last in {y}. Nobody has made more.', K.man(p)))
        R['career wickets'].append((w, y, p, f'{p} took {w:,} Test wickets, the last in {y}. Nobody has taken more.', K.man(p)))
        if i >= 20 and o:
            R['average'].append((r / o, y, p, f'{p}’s average when he finished in {y}. Of men with 20 innings, nobody else has got past {{second:.2f}}.', K.man(p), f'{r / o:.2f}'))
        if w >= 50:
            R['-bowling'].append((c / w, y, p, f'Runs {p} gave away for each wicket, up to his last Test in {y}. Of men with 50 wickets, nobody has given fewer.', K.man(p), f'{c / w:.2f}'))
    out = []
    for k, v in R.items():
        v.sort(key=lambda r: r[0], reverse=k[0] != '-')
        a = v[0]
        b = next(r for r in v[1:] if r[2] != a[2]) if k in ('unbeaten', 'draws') else v[1]
        out.append((max(a[0], b[0]) / min(a[0], b[0]) - 1, a[1], a[2], a[5] if len(a) > 5 else f'{a[0]:,}', a[3].replace('{second:.2f}', f'{b[0]:.2f}'), a[4]))
    for r in packed.load(D / 'museum/museum.json')['hall']['records']:
        what = {'wickets-in-a-series': 'took {n} wickets', 'runs-in-a-series': 'made {n} runs'}.get(r['id'])
        if what:
            v = r['v']
            out.append((v['lead'], int(v['year']), v['who'], v['value'], f'{v["who"]} {what.format(n=v["value"])} in one series against {re.search(r"against (.+?), [0-9]", r["label"])[1]}, which ended in {v["year"]}. Nobody has had more in a series.', K.man(v['who'])))
    return sorted(out, key=lambda r: -r[0])


def worth():
    """{decade: [(matches won above a stand-in, Tests, name)], most first}"""
    y, w = packed.load(D / 'wins/years.json'), packed.load(D / 'wins/players.json')
    c, out = {k: i for i, k in enumerate(y['cols'])}, defaultdict(list)
    for p, v in zip(w['players'], y['players']):
        t = defaultdict(lambda: [0, 0])
        for s in v.get('TEST', []):
            t[dec(s[c['year']])][0] += s[c['bat']] + s[c['bowl']]
            t[dec(s[c['year']])][1] += s[c['n']]
        for d, (x, n) in t.items():
            out[d].append((x, n, p[1]))
    return {d: sorted(v, reverse=True) for d, v in out.items()}


def man(d, W, number, told, x, about, K):
    skipped = []
    for more, n, who in W:
        if who in told:
            skipped.append(f'{who}, our man of {the(told[who])},')
        elif who == number[2]:
            skipped.append(f'{who}, whose number is here too,')
        else:
            break
    told[who] = d
    t, v = max(((k[1], v) for k, v in x['men'].items() if k[0] == who), key=lambda r: r[1][0] + 25 * r[1][3])
    say = f'By our count he won {t} about {more:.1f} more Tests than a stand-in would have, in {n} played. ' + (f'Only {listed(skipped)} did more.' if skipped else 'Nobody did more in these years.')
    bat, bowl = f'made {v[0]:,} runs at {v[0] / v[1]:.1f}', f'took {v[3]:,} wicket{"s" * (v[3] != 1)} at {v[4] / v[3]:.1f}' if v[3] else ''
    both = [bat] * (v[0] >= 25 * v[3] / 2) + [bowl] * (25 * v[3] >= v[0] / 2 and v[3] > 0)
    return dict(head=who, say=f'{say} He {" and ".join(both)}.' + (f' That average was {x["f"]["peak"]:.1f} times everybody’s together.' if who == x['best'][0] and about != 'peak' else ''), link=K.man(who))


def main():
    M, K = tests(), Links()
    G, Y = defaultdict(list), defaultdict(list)
    for m in M:
        G[dec(m['year'])].append(m)
        Y[m['year']].append(m)
    E, debut = {d: decade(d, L) for d, L in sorted(G.items())}, {}
    for m in M:
        for t in (m['a'], m['b']):
            debut.setdefault(t, m['year'])
    lead, R, W = moved(E), records(M, K), worth()
    ties, told, out = sum('tied' in m['result'].lower() for m in M), {}, []
    last = M[-1]['date']
    for a, d in zip([None, *sorted(E)], sorted(E)):
        x = E[d]
        head, say = change(lead[d], d, a, E, debut)
        n = next(r for r in R if dec(r[1]) == d)
        t, w, p = x['top']
        out.append(dict(d=d, name='1877 to 1889' if d == FIRST else f'The {d}s' + (' so far' if int(last[:4]) < d + 9 else ''), tests=len(G[d]), sides=len(x['sides']), about=lead[d], head=head, say=say,
                        ruled='' if lead[d] == 'rule' else f'{t} won the largest share, {w} of their {p} Tests.', match=closest(G[d], K, ties),
                        man=man(d, W[d], n, told, x, lead[d], K), number=dict(head=n[3], say=n[4], link=n[5])))
    r = packed.load(D / 'records/records.json')
    k = next(k for k in r['formats']['test']['records'] if k['key'] == 'runs')
    c = packed.load(D / 'records/check.json')
    nxt = dict(value=int(k['value']), who=k['who'], by=r['end'][0], p=round(100 * k['next'][0]['p']), man=k['next'][0]['men'][0][0], passed=c['passed'], now=max(v[0] for q, v in men_of(M).items() if q[0] == k['next'][0]['men'][0][0]),
               asked=c['n'], said=round(c['said']), fell=c['fell'])
    late = [q for q in c['rows'] if q['fmt'] == 'test' and q['cut'] == max(v['cut'] for v in c['rows'])]        # its last ten years, Test records alone
    nxt.update(late=[round(sum(q['gen'][0] for q in late)), sum(q['fell'] for q in late)])
    if not c['passed'] or nxt['now'] >= nxt['value']:
        nxt = None                              # no forecast that passed fits any more: the page ends without one
    if min(m['balls'] for m in M) < 1:
        raise SystemExit('A Test with no count of balls')
    old, new = [], []                       # how often the scorecard says how many balls a batter faced, before 1950 and since 2000
    when = {r['Match ID']: r['Match Start Date'] for r in table('test_Matches_Data.csv')}
    for b in table('test_Batting_Card.csv'):
        (old if when[b['Match ID']] < '1950' else new if when[b['Match ID']] >= '2000' else []).append(b['balls'] != '')
    page = dict(faced=[round(100 * mean(old)), round(100 * mean(new))], last=last, tests=len(M), chapters=out, next=nxt, years=[[y, len(L)] for y, L in sorted(Y.items())],
                measures={c: dict(name=n, unit=u, dp=dp, decades=[round(E[d]['f'][c], 3) for d in sorted(E)], who=[E[d]['top'][0] if c == 'rule' else E[d]['best'][0] for d in sorted(E)] if c in ('rule', 'peak') else [],
                                  years=[[y, round(figures(L)[0][c], 2)] for y, L in sorted(Y.items())] if c not in ('rule', 'peak') else []) for c, (n, u, dp) in MEASURES.items()})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'page.json').write_text(json.dumps(page, ensure_ascii=False, separators=(',', ':')).replace("'", '’') + '\n', encoding='utf-8', newline='\n')
    print(f'{len(M):,} Tests to {last}, {len(out)} chapters, {(OUT / "page.json").stat().st_size:,} bytes')


if __name__ == '__main__':
    main()
