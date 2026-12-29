"""The second program for The Pairs. It shares only the list of who is who with stands.py, and stops if any figure in data/stands/ differs.

    python scripts/stands_check.py old ARCHIVES                      # by hand, once: the frozen stands of data/baselines/stands.zip
    python scripts/heavy.py --need 1 scripts/stands_check.py         # weekly: everything the page shows, from the match files

old   works out who was in from the batting order and the list of who fell when, and never opens the partnership card the first program reads. A man comes in where
      the order says, unless he had gone off hurt. The outcome is in data/stands/old.json.
else  lays every ball in a row, starts a new stand wherever the pair, the wickets down or the count of men gone off changes, and adds up by dictionary, with fractions for averages.
"""
import json
import sys
import zipfile
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction
from itertools import groupby
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cricsheet_io import eligible, matches  # noqa: E402
from every_ball import root  # noqa: E402

ROOT = HERE.parent
FMT = ['TEST', 'ODI', 'T20I']
wrong = []


def same(what, page, here):
    if page != here:
        wrong.append(f'{what}: page {str(page)[:160]}, here {str(here)[:160]}')


# ------------------------------------------------------------------------------------------------------------------ the old scorecards
def old(archives):
    import csv
    import io
    frozen = defaultdict(list)
    for r in csv.DictReader(io.TextIOWrapper(zipfile.ZipFile(ROOT / 'data/baselines/stands.zip').open('stands.csv'), 'utf-8')):
        frozen[r['fmt'], r['mk'], r['inn']].append((frozenset((r['a'], r['b'])), int(r['wkt']), int(r['start']), int(r['runs']), int(r['out'])))
    tally, apart = Counter(), []
    for fmt, f, z in (('TEST', 'test', 'archive (2).zip'), ('ODI', 'odi', 'archive (3).zip')):
        z = zipfile.ZipFile(Path(archives) / z)
        read = lambda n: csv.DictReader(io.TextIOWrapper(z.open(f'{f}_{n}_Card.csv'), 'utf-8'))
        num = lambda x: str(int(float(x)))
        order, falls = defaultdict(list), defaultdict(list)
        for r in read('Batting'):
            if r['batsman'] and r['wicketType'] != 'DNB' and num(r['batsman']) not in (o := order[fmt, num(r['Match ID']), num(r['innings'])]):
                o.append(num(r['batsman']))
        for r in read('Fow'):
            if r['player'] and r['runs']:
                falls[fmt, num(r['Match ID']), num(r['innings'])].append((int(float(r['runs'])), int(float(r['wicket'])), num(r['player'])))
        for key, theirs in frozen.items():
            if key[0] != fmt:
                continue
            queue, off, at, down, mine = list(order[key]), [], 0, 0, []
            inside = {queue.pop(0), queue.pop(0)} if len(queue) > 1 else set()
            for runs, number, man in sorted(falls[key]):
                if man not in inside or len(inside) < 2:
                    break
                out = number > down
                mine.append((frozenset(inside), down + 1, at, runs - at, int(out)))
                inside.discard(man)
                off += [] if out else [man]
                at, down = runs, down + out
                if queue:
                    inside.add(queue.pop(0))
                elif off:
                    inside.add(off.pop(0))
            body = theirs[:-1] if not theirs[-1][4] else theirs                       # an unbroken last stand has no fall to end it: the men and the start are compared, the runs can't be
            ok = mine[:len(body)] == body and (body is theirs or theirs[-1][:3] == (frozenset(inside), down + 1, at))
            tally[fmt, 'innings'] += 1
            tally[fmt, 'stands'] += len(theirs)
            hurt = any(not x[4] for x in theirs[:-1])
            for runs, number, man in falls[key]:                                      # whatever the order did: every fall must end a stand, at that score, with that man in it
                tally[fmt, 'falls'] += 1
                tally[fmt, 'falls that fit'] += any(man in two and at + got == runs for two, _, at, got, _ in theirs)
            if ok:
                tally[fmt, 'same'] += len(theirs)
            else:
                a, b = Counter(mine), Counter(theirs)
                miss = sum((b - a).values())
                tally[fmt, 'same'] += len(theirs) - miss
                tally[fmt, 'apart, a man had gone off' if hurt else 'apart'] += miss
                if not hurt:
                    apart.append([fmt, key[1], int(key[2]), miss])
    out = {f: {k[1]: v for k, v in tally.items() if k[0] == f} for f in ('TEST', 'ODI')}
    out['apart'] = apart
    (ROOT / 'data/stands/old.json').write_text(json.dumps(out, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    print({k: v for k, v in out.items() if k != 'apart'}, len(apart), apart[:12])


# ------------------------------------------------------------------------------------------------------------------ every stand, again
def by_ball(fmt, folder):
    for stem, d in matches(folder / {'TEST': 'tests_json.zip', 'ODI': 'odis_json.zip', 'T20I': 't20s_json.zip'}[fmt]):
        i = d['info']
        if i.get('gender') != 'male' or len(i['teams']) != 2 or i.get('match_type') != {'TEST': 'Test', 'ODI': 'ODI', 'T20I': 'T20'}[fmt] or fmt == 'T20I' and not eligible(i, fmt):
            continue
        ids, out, n = i['registry']['people'], [], 0
        for inn in d.get('innings', []):
            if inn.get('super_over'):
                continue
            n += 1
            line, down, off, late = [], 0, 0, []
            for b in (b for o in inn.get('overs', []) for b in o['deliveries']):
                two = tuple(sorted(ids.get(x, x) for x in (b['batter'], b['non_striker'])))
                gone = [(ids.get(w['player_out'], w['player_out']), w['kind'] not in ('retired hurt', 'retired not out')) for w in b.get('wickets', [])]
                fell = sum(k for p, k in gone if p in two)
                line.append((two, down, off, b['runs']['total'], fell))
                down, off = down + fell, off + sum(not k for p, k in gone if p in two)
                for p, k in gone:
                    if p not in two and k:                                 # timed out: he and the man left standing
                        late.append((len(line), tuple(sorted((p, *(set(two) - {q for q, _ in gone})))), down))
                        down += 1
            score, k, seen, rows = inn.get('penalty_runs', {}).get('pre', 0), 0, 0, []
            for (two, dn, _), g in groupby(line, key=lambda x: x[:3]):
                g = list(g)
                runs = sum(x[3] for x in g)
                rows.append((two, dn + 1, score, runs, int(any(x[4] for x in g))))
                score, seen = score + runs, seen + len(g)
                rows += [(p, dl + 1, score, 0, 1) for at, p, dl in late if at == seen]
            out += [(n, inn['team'], *r) for r in rows if len(set(r[0])) == 2]
        yield f'c:{stem}', i['dates'][0], i['teams'], i.get('city') or (i.get('venue') or '').split(',')[-1].strip(), out


def gather():
    import csv
    import io
    import stands
    link, table = stands.links(), lambda n: json.loads((ROOT / f'.refresh/wins/{n}.json').read_text(encoding='utf-8'))
    old_rows = defaultdict(list)
    for r in csv.DictReader(io.TextIOWrapper(zipfile.ZipFile(ROOT / 'data/baselines/stands.zip').open('stands.csv'), 'utf-8')):
        old_rows[r['fmt'], 'k:' + r['mk']].append((int(r['inn']), r['team'], (f"k:{r['a']}", f"k:{r['b']}"), int(r['wkt']), int(r['start']), int(r['runs']), int(r['out'])))
    every, games = [], Counter()
    global afghan
    afghan = defaultdict(list)
    for f, fmt in enumerate(FMT):
        have = set()
        for mk, day, teams, city, rows in by_ball(fmt, root()):
            have.add(mk)
            games[f] += 1
            afghan[f] += [day] * ('Afghanistan' in teams)
            every += [(f, day, mk, n, tuple(link.get('c:' + p, 'c:' + p) for p in two), side, teams[teams[0] == side], city, w, s, r, o) for n, side, two, w, s, r, o in rows]
        if fmt == 'T20I':
            continue
        pairs = table(f'pairs_{fmt}')
        covered = {pairs[m] for m in have if m in pairs}
        for m in stands.towns(stands.card_matches(fmt), fmt).itertuples():
            if m.mk not in covered:
                games[f] += 1
                afghan[f] += [m.date] * ('Afghanistan' in (m.t1, m.t2))
                every += [(f, m.date, m.mk, n, two, side, m.t2 if m.t1 == side else m.t1, m.city, w, s, r, o) for n, side, two, w, s, r, o in old_rows[fmt, m.mk]]
    return every, games


def main():
    P, men = (json.loads((ROOT / 'data/stands' / f'{k}.json').read_text(encoding='utf-8')) for k in ('page', 'men'))
    every, games = gather()
    nameless = [s for s in every if any('Unknown' in p for p in s[4])]
    every = [s for s in every if not any('Unknown' in p for p in s[4])]
    same('stands', P['stands'], len(every))
    same('stands with a man not named', P['nameless'], len(nameless))
    shelves = {f.stem: json.loads(f.read_text(encoding='utf-8')) for f in (ROOT / 'data/stands').glob('??.json')}
    where = {s: k for k, v in shelves.items() for s in v}
    same('men on the shelves', len(where), len(men))
    same('one address each', len({m[1] for m in men}), len(men))
    # who is who: a man's place in the list must follow from his own stands alone, so match them up by when and how often each batted
    ids = {}
    for s in sorted(every, key=lambda s: (s[1], s[0], s[2], s[3])):
        for p in s[4]:
            ids.setdefault(p, []).append(s)
    same('men', len(men), len(ids))
    # every stand as the page has it, against every stand as counted here
    town = lambda s: (s[0], s[1], s[5], s[6], s[7], s[8], s[9], s[10], s[11])
    base, shown, of = date(1877, 3, 15), defaultdict(Counter), defaultdict(Counter)
    for i, m in enumerate(men):
        for q, rows in shelves[where[m[1]]][m[1]][1].items():
            for f, day, side, opp, city, w, start, runs, out in rows:
                x = (f, (base + timedelta(day)).isoformat(), P['sides'][side], P['sides'][opp], P['cities'][city], w, start, runs, out)
                shown[i][x] += 1
                shown[int(q)][x] += 1
    for p, own in ids.items():
        of[p] = Counter(map(town, own))
    seat, print_of = {}, defaultdict(list)
    for i in shown:
        print_of[frozenset(shown[i].items())].append(i)
    twins = 0
    for p in of:
        got = print_of.get(frozenset(of[p].items()), [])
        if len(got) == 1:
            seat[p] = got[0]
        elif got:                                                         # two men with the very same stands, always together: the order of the pair can't matter to any figure
            twins += 1
            seat[p] = got.pop()
        else:
            wrong.append(f'{p}: nobody on the page has his {sum(of[p].values())} stands')
    if wrong:
        return done(every, games)
    same('every man has his own seat', len(set(seat.values())), len(men))
    # pairs, formats, averages
    pair, alone, pw = defaultdict(list), defaultdict(lambda: [0, 0, 0]), defaultdict(list)
    for s in every:
        a, b = sorted(seat[p] for p in s[4])
        pair[s[0], a, b].append(s)
        for w in (0, s[8]):
            pw[s[0], w, a, b].append(s)
        for p in (a, b):
            t = alone[s[0], p]
            t[0] += 1; t[1] += s[11]; t[2] += s[10]
    figure = lambda g: [len(g), sum(s[11] for s in g), sum(s[10] for s in g), max(2 * s[10] + (not s[11]) for s in g)]
    mine = {k: figure(g) + [sum(s[10] >= 100 for s in g), sum(50 <= s[10] < 100 for s in g)] for k, g in pair.items()}
    count = 0
    for i, m in enumerate(men):
        rows = shelves[where[m[1]]][m[1]][0]
        for f in range(3):
            for q, *v in rows[f]:
                count += 1
                same(f'{m[0]} and {men[q][0]}, {FMT[f]}', v, mine.get((f, min(i, q), max(i, q))))
            same(f'{m[0]} in all, {FMT[f]}', [sum(r[1] for r in rows[f]), sum(r[2] for r in rows[f]), sum(r[3] for r in rows[f])], alone[f, i] if (f, i) in alone else [0, 0, 0])
    same('pairs in the lists of partners', count, 2 * len(mine))
    same('pairs', P['pairs'], len({k[1:] for k in mine}))
    for p, i in seat.items():
        days = [s[1] for s in ids[p]]
        same(f'{men[i][0]}: years, side, stands', [men[i][3], men[i][4], men[i][7]], [int(min(days)[:4]), int(max(days)[:4]), len(days)])
        sides = Counter(s[5] for s in ids[p])
        same(f'{men[i][0]}: side', sides[men[i][2]], max(sides.values()))
    # the lists
    card = lambda s: [*sorted(seat[p] for p in s[4]), s[10], s[11], s[8], s[9], P['sides'].index(s[5]), P['sides'].index(s[6]), P['cities'].index(s[7]), (date.fromisoformat(s[1]) - base).days]
    for f, F in enumerate(P['formats']):
        mark, here = {0: (20, 10, 5), 1: (20, 10, 5), 2: (10, 5, 3)}[f], [s for s in every if s[0] == f]
        same(f'{FMT[f]} matches and stands', [F['matches'], F['stands'], F['pairs']], [games[f], len(here), sum(k[0] == f for k in mine)])
        same(f'{FMT[f]} Afghanistan', F['afghan'], [len(afghan[f]), max(afghan[f])])
        for w in range(11):
            B, least = F['best'][str(w)], mark[0 if not w else 1 if w <= 6 else 2]
            got = {k[2:]: figure(g) for k, g in pw.items() if k[0] == f and k[1] == w}
            fit = [(Fraction(v[2], v[1]), v[2], k, v) for k, v in got.items() if v[0] >= least and v[1]]
            fit.sort(key=lambda x: (-x[0], -x[1], x[2]))
            same(f'{FMT[f]} wicket {w} by average', [B['least'], B['of'], B['avg']], [least, len(fit), [[*k, *v] for *_, k, v in fit[:10]]])
            same(f'{FMT[f]} wicket {w} by runs', B['runs'], [[*k, *v] for k, v in sorted(got.items(), key=lambda x: (-x[1][2], x[1][0], x[0]))[:10]])
            top = sorted((s for s in here if w in (0, s[8])), key=lambda s: (-s[10], s[11], s[1]))
            same(f'{FMT[f]} wicket {w}, highest', [(x[2], x[3]) for x in B['high']], [(s[10], s[11]) for s in top[:10]])
            pool = [card(s) for s in top[:40]]
            for x in B['high']:
                same(f'{FMT[f]} wicket {w}, a high stand', x in pool, True)
        # rescues: the usual score at each fall, over the ten years around it
        fall = {}
        for s in here:
            if s[8] >= 5:
                k = s[2], s[3], s[8]
                fall[k] = min(fall.get(k, (10 ** 6, '')), (s[9], s[1]))
        line = defaultdict(list)
        for (_, _, w), (score, day) in fall.items():
            line[w].append((day, score))
        shift = lambda day, y: (lambda Y, r: f'{Y}{r}' if r != '-02-29' or Y % 4 == 0 and (Y % 100 or Y % 400 == 0) else f'{Y}-02-28')(int(day[:4]) + y, day[4:])
        known, low = {}, []
        for w in line:
            line[w].sort()
        for s in here:
            if s[8] < 5:
                continue
            w, day = s[8], s[1]
            if (w, day) not in known:
                days = line[w]
                known[w, day] = median(x for _, x in days[bisect_left(days, (shift(day, -5),)):bisect_right(days, (shift(day, 5), 10 ** 9))])
            if 2 * s[9] < known[w, day]:
                low.append((s, known[w, day]))
        R = F['rescues']
        same(f'{FMT[f]} rescues counted', R['of'], len(low))
        by_runs = sorted(low, key=lambda x: (-x[0][10], x[0][9]))
        by_times = sorted((x for x in low if x[0][9]), key=lambda x: (-Fraction(x[0][10], x[0][9]), -x[0][10]))
        for name, lot in (('runs', by_runs), ('times', by_times)):
            same(f'{FMT[f]} rescues by {name}', [(x[2], x[5]) for x in R[name]], [(s[10], s[9]) for s, _ in lot[:25]])
            pool = [(card(s), round(u)) for s, u in lot[:60]]
            for x in R[name]:
                same(f'{FMT[f]} a rescue', (x[:10], x[10]) in pool, True)
        # do regulars beat what both do with others?
        yes = no = 0
        for (g, a, b), v in mine.items():
            if g == f and v[0] >= mark[0] and v[1]:
                rest = [(alone[f, p][2] - v[2], alone[f, p][1] - v[1]) for p in (a, b)]
                yes += all(o and Fraction(v[2], v[1]) > Fraction(r, o) for r, o in rest)
                no += 1
        same(f'{FMT[f]} regulars', P['beat'][f], [yes, no])
    for i, n in P['names'].items():
        same('a name', n, men[int(i)][:2])
    done(every, games, twins)


def done(every, games, twins=0):
    for w in wrong[:40]:
        print('  ', w)
    print(f'{len(every):,} stands in {sum(games.values()):,} matches counted again; {twins} men told apart from nobody; {len(wrong)} differences')
    sys.exit(bool(wrong))


if __name__ == '__main__':
    old(sys.argv[2]) if sys.argv[1:2] == ['old'] else main()
