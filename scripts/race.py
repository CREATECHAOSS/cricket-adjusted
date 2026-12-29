"""The Race: careers run against each other, and who led the world at every moment since 1877. After ask_data.py; weekly.

    python scripts/heavy.py --need 1 scripts/race.py       # data/ask and the birth dates -> data/race/*.json

THE RULES. It counts; nothing is forecast.
Matches    every official men's Test and ODI on file, any side, from Ask Cricket's tables (data/ask), so the totals are the ones people know.
T20Is      our files hold few of Afghanistan's (Cricsheet withholds them): Rashid Khan has 48 wickets there, a small part of his real total. So every T20I against Afghanistan is left out, for
           everybody alike; only men of the other full members race; and nobody is said to have led the world. A first count that ignored this gave leads that never happened.
Dates      a match counts from the day it began. Matches begun on one day count together.
The lead   the man with the most runs, hundreds or wickets in the format so far. Drawing level isn't enough: the leader keeps it until somebody has more. Men who go past him on the same day
           and are level share it until one of them is ahead alone.
Held       from the day a man took the lead to the day he lost it, or to the last match on file.
Innings    innings he batted in, or bowled in. Age: days since his birth, from data/baselines/selectors_people.zip, then data/scout/ages.csv. The full date or nothing.
The men    everybody with enough runs or wickets to race (ENOUGH), and everybody who ever led.
RACES WORTH WATCHING    two men in the first DEEP of a list today. Count how often the lead passed between them by date, from when both were a third of the way to the lesser man's total (before
           that it is noise). Most changes first; level, the one that stayed within a twentieth for the longer time. One race for each list with three changes or more, none with a man already in
           one for the same format. The page opens on the one with the most changes of all.
FIGHTS FOR THE WORLD LEAD    two men who took it straight from each other twice or more.
race_check.py counts it all again another way.
"""
from collections import Counter
import csv
import datetime
import io
from itertools import combinations, groupby
import json
from pathlib import Path
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import FULL_MEMBERS  # noqa: E402
from number_pictures import PEACH, SOFT, svg, text  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASK, OUT = ROOT / 'data/ask', ROOT / 'data/race'
LISTS = {'runs': 'bat', 'hundreds': 'bat', 'wickets': 'bowl'}
ENOUGH = {('TEST', 'bat'): 1500, ('ODI', 'bat'): 1500, ('T20I', 'bat'): 750, ('TEST', 'bowl'): 75, ('ODI', 'bowl'): 75, ('T20I', 'bowl'): 40}
DEEP, NEAR, SHORT = 25, .05, 'Afghanistan'
ZERO = datetime.date(1820, 1, 1).toordinal()
read = lambda p: json.loads((ROOT / p).read_text(encoding='utf-8'))
day = lambda s: datetime.date(int(s[:4]), int(s[-4:-2]) if '-' not in s else int(s[5:7]), int(s[-2:])).toordinal() - ZERO


def t20():
    """(game, man, runs) for each innings batted, (game, man, wickets) for each bowled, from the balls: the same reading as follow() in ask_data.py."""
    d = read('data/ask/balls-T20I.json')
    at, codes, fix, ends = {c: i for i, c in enumerate(d['chars'])}, d['codes'], {}, {}
    k = 0
    for g, s, n in zip(*[iter(d['fix'])] * 3):
        k += g
        fix[k] = (s, n)
    k = 0
    for g, m in zip(*[iter(d['ends'])] * 2):
        k += g
        ends.setdefault(k, []).append(m)
    bat, bowl, i, over = [], [], 0, 0
    for g, size, came in zip(d['inns']['game'], d['inns']['balls'], d['came']):
        runs, took, a, b, nxt, legal, stop = [0] * len(came), {}, 0, 1, 2, 0, i + size
        man, new = None, True
        while i < stop:
            if new:
                man, over, legal, new = d['overs'][over], over + 1, 0, False
            flip = False
            for m in ends.get(i, ()):
                if m == -1:
                    flip = True
                else:
                    man = m
            if i in fix:
                a, b = fix[i]
            nxt = max(nxt, a + 1, b + 1)
            r, wd, nb, byes, how, other = codes[at[d['b'][i]]]
            legal += not (wd or nb)
            new = (legal == 6 and not (wd or nb)) != flip
            runs[a] += int(r)
            took[man] = took.get(man, 0) + (1 <= how <= 5)
            if how:
                a, b = (a, nxt) if other else (nxt, b)
            if (((r if r in (1, 3, 5) else 0) + byes + max(wd - 1, 0)) % 2) != new:
                a, b = b, a
            i += 1
        bat += [(g, d['men'][m], x) for m, x in zip(came, runs)]
        bowl += [(g, d['men'][m], x) for m, x in took.items()]
    out = {i for i, (a, b) in enumerate(zip(d['games']['a'], d['games']['b'])) if SHORT in (d['teams'][a], d['teams'][b])}
    return d['games']['day'], *([r for r in rows if r[0] not in out] for rows in (bat, bowl))


def innings(fmt):
    """The day each match began, and a row an innings with the bat and with the ball, in order of play."""
    if fmt == 'T20I':
        days, bat, bowl = t20()
    else:
        days, (B, W) = read(f'data/ask/cards-{fmt}.json')['games']['day'], (read(f'data/ask/cards-{fmt}-{k}.json') for k in ('bat', 'bowl'))
        bat, bowl = ([(g, d['men'][w], x) for g, _, w, x in sorted(zip(d['rows']['g'], d['rows']['n'], d['rows']['w'], d['rows'][c]), key=lambda r: r[:2])] for d, c in ((B, 'r'), (W, 'k')))
    return [day(x) for x in days], bat, bowl


def leads(days, rows):
    """[[day, [men], total]] each time the lead passes, and everybody's total."""
    total, hold, out = {}, [], []
    for d, group in groupby(sorted(rows, key=lambda r: days[r[0]]), key=lambda r: days[r[0]]):
        for _, m, x in group:
            total[m] = total.get(m, 0) + x
        top = max(total.values())
        level = sorted(m for m, x in total.items() if x == top)
        new = [m for m in hold if total[m] == top] or level
        if top and new != hold:
            out.append([d, new, top])
            hold = new
    return out, total


def births():
    who = {**{f'c:{c}': k for c, k in read('data/players/who_is_who.json')['scorecards'].items()}}
    out = {who.get(r['pid'], r['pid']): r['born'] for r in csv.DictReader(open(ROOT / 'data/scout/ages.csv', encoding='utf-8'))}
    with zipfile.ZipFile(ROOT / 'data/baselines/selectors_people.zip') as z:
        out.update({'k:' + r['player_id']: r['dob'] for r in csv.DictReader(io.TextIOWrapper(z.open('players.csv'), encoding='utf-8')) if len(r['dob']) == 10})
    slug = {s: r['id'] for f in (ROOT / 'data/player').glob('??.json') for s, r in json.loads(f.read_text(encoding='utf-8')).items()}
    return {s: day(out[p]) for s, p in slug.items() if len(out.get(p, '')) == 10}


def close(days, A, B):
    """How often the lead passed between two men, and for how many days they were within a twentieth, once both were a third of the way to the lesser total."""
    ev = sorted([(days[g], 0, x) for g, x in A] + [(days[g], 1, x) for g, x in B])
    t, start, ahead, n, near, last, tight = [0, 0], min(sum(x for _, x in A), sum(x for _, x in B)) / 3, None, 0, 0, 0, False
    for d, group in groupby(ev, key=lambda e: e[0]):
        near += (d - last) * tight
        for _, k, x in group:
            t[k] += x
        last, tight = d, min(t) >= start and abs(t[0] - t[1]) <= NEAR * max(t)
        if t[0] != t[1]:
            now = t[1] > t[0]
            n, ahead = n + (ahead is not None and now != ahead and min(t) >= start), now
    return n, near


def build():
    who, born = read('data/ask/who.json'), births()
    files, races, fights = {}, [], []
    for fmt in ('TEST', 'ODI', 'T20I'):
        days, bat, bowl = innings(fmt)
        rows = {'runs': bat, 'hundreds': [(g, m, int(x >= 100)) for g, m, x in bat], 'wickets': bowl}
        L = {k: leads(days, r) for k, r in rows.items()}
        busy = set()
        for kind in ('bat', 'bowl'):
            mine = {}
            for g, m, x in dict(bat=bat, bowl=bowl)[kind]:
                mine.setdefault(m, []).append((g, x))
            total = L['runs' if kind == 'bat' else 'wickets'][1]
            led = set() if fmt == 'T20I' else {m for k in LISTS if LISTS[k] == kind for _, ms, _ in L[k][0] for m in ms}
            men = sorted((m for m in mine if m in led or total[m] >= ENOUGH[fmt, kind] and (fmt != 'T20I' or who[m][3] in FULL_MEMBERS - {SHORT})), key=lambda m: (-total[m], who[m][0]))
            at = {m: i for i, m in enumerate(men)}
            used = sorted({g for m in men for g, _ in mine[m]})
            step = {g: i for i, g in enumerate(used)}
            out = []
            for m in men:
                flat, last = [], 0
                for g, x in mine[m]:
                    flat += [step[g] - last, x]
                    last = step[g]
                out.append([who[m][0], who[m][2], who[m][3], born.get(who[m][2], 0), flat])
            files[f'{fmt}-{kind}'] = dict(days=[days[g] - (days[used[i - 1]] if i else 0) for i, g in enumerate(used)], last=max(days), men=out, leads={})
            for k in (k for k in LISTS if LISTS[k] == kind):
                if fmt != 'T20I':
                    files[f'{fmt}-{kind}']['leads'][k] = [[d, [at[m] for m in ms], x] for d, ms, x in L[k][0]]
                    pairs = Counter(tuple(sorted((a[1][0], b[1][0]))) for a, b in zip(L[k][0], L[k][0][1:]) if len(a[1]) == len(b[1]) == 1)
                    fights += [[f'{fmt}-{k}', [who[m][2] for m in sorted(p, key=at.get)], n, [who[m][0] for m in sorted(p, key=at.get)]] for p, n in pairs.items() if n > 1]
                best = sorted(men, key=lambda m: (-L[k][1][m], at[m]))[:DEEP]
                S = {m: [(g, int(x >= 100) if k == 'hundreds' else x) for g, x in mine[m]] for m in best}
                for n, near, a, b in sorted(((*close(days, S[a], S[b]), a, b) for a, b in combinations(best, 2)), key=lambda p: (-p[0], -p[1])):
                    if n > 2 and not busy & {a, b}:
                        busy |= {a, b}
                        races.append([f'{fmt}-{k}', [who[a][2], who[b][2]], n, [who[a][0], who[b][0]]])
                        break
    print('no address in The Player File:', sorted({m[0] for d in files.values() for m in d['men'] if not m[1]}))
    assert all(r[1].count(0) == 0 for r in races + fights)
    races.sort(key=lambda r: -r[2]), fights.sort(key=lambda r: -r[2])
    return files, dict(races=races, fights=fights)


def picture(d):
    """The home page's picture: every man's Test runs by date, the leader's line lit."""
    days = [sum(d['days'][:1])]
    for x in d['days'][1:]:
        days.append(days[-1] + x)
    a, z = days[0], d['last']
    X, Y, parts, lit = lambda t: 50 + 860 * (t - a) / (z - a), lambda v: 465 - 400 * v / 16000, [], {}
    for i, (_, _, _, _, flat) in enumerate(d['men']):
        g, t, P = 0, 0, []
        for q in range(0, len(flat), 2):
            g, t = g + flat[q], t + flat[q + 1]
            P.append((days[g], t))
        lit[i] = P
        if i < 60:
            parts.append(f'<path d="M{"L".join(f"{X(u):.0f} {Y(v):.0f}" for u, v in P[::12] + P[-1:])}" fill="none" stroke="{SOFT}" stroke-width="1.5" opacity=".45"/>')
    L = d['leads']['runs']
    line = [(u, v) for (s, ms, _), e in zip(L, [x[0] for x in L[1:]] + [z + 1]) for u, v in [(s, _), *lit[ms[0]]] if s <= u < e]
    parts.append(f'<path d="M{"L".join(f"{X(u):.0f} {Y(v):.0f}" for u, v in line[::6] + line[-1:])}" fill="none" stroke="{PEACH}" stroke-width="7" stroke-linejoin="round"/>')
    parts += [text(X(day(f'{y}-01-01')), 510, y, 25, anchor='middle') for y in (1900, 1940, 1980, 2020)] + [text(70, 90, 'most Test runs so far', 28)]
    return svg(parts)


if __name__ == '__main__':
    files, page = build()
    OUT.mkdir(parents=True, exist_ok=True)
    for k, v in (*files.items(), ('page', page)):
        (OUT / f'{k}.json').write_text(json.dumps(v, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
        print(k, (OUT / f'{k}.json').stat().st_size // 1024, 'KB', *([len(v['men']), 'men', sum(not m[3] for m in v['men']), 'with no birth date', {q: len(x) for q, x in v['leads'].items()}] if 'men' in v else []))
    for k in page:
        print(k, page[k])
    (ROOT / 'data/home/race.svg').write_text(picture(files['TEST-bat']), encoding='utf-8', newline='\n')
