"""Packs the table for the page: every team in every men's international, in one small file the browser unpacks and searches by itself.

    python scripts/degrees.py          # .refresh/degrees/table.json -> data/degrees/web.bin, new days for the daily puzzle in data/degrees/days.json,
                                       # and, through degrees_find.js, the findings in data/degrees/page.json

web.bin is gzipped: four bytes giving the length of a JSON head, the head, then two streams of bytes. assets/degrees-core.js unpacks it.
  head     names (men in the order they first appear), page (the address of a man's own page, 1 if it's his name in plain letters, 0 if he has none), sides,
           formats, grounds, start (the first day), matches, teams (how many bytes), days and puzzles
  matches  four columns, one after another: days since the match before (two bytes), format, first side, second side; then the ground (two bytes)
  teams    each side of each match: how many men, then each man as his place in his country's list of men, latest used first, counted from the man before him.
           254: a man new to everybody (the next name). 253: a man known from another country, by number (two bytes). A place over 252 is 255 and two bytes.
The daily puzzle's pairs are kept in days.json by ID: a day, once written, stays as it is.
"""
import gzip
import json
from datetime import date, timedelta
from pathlib import Path
import random
import re
import subprocess
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_links  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / '.refresh' / 'degrees' / 'table.json'
OUT = ROOT / 'data' / 'degrees'
FORMATS = ['TEST', 'ODI', 'T20I']
AHEAD = 400                                                                       # days of puzzles kept ready
FULL = {'Australia', 'Bangladesh', 'England', 'India', 'New Zealand', 'Pakistan', 'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe'}
STEPS = [2, 3, 3, 4, 4, 5, 6]                                                     # Monday the shortest, Sunday the longest


def slug(name):
    plain = re.sub('[\u0300-\u036f]', '', unicodedata.normalize('NFD', name)).lower().replace('’', '').replace("'", '')
    return re.sub('[^a-z0-9]+', '-', plain).strip('-')


def ground(name):
    """The ground without its city, unless that leaves only an initial or two."""
    return name.split(',')[0].strip()


def men_in_order(rows):
    return list(dict.fromkeys(p for r in rows for p in r[7] + r[8]))


def pack(rows, names, pages, days, first_day):
    order = {p: i for i, p in enumerate(men_in_order(rows))}
    sides, grounds, start = {}, {}, date.fromisoformat(rows[0][2])
    cols, teams, lists, known, last = [bytearray() for _ in range(5)], bytearray(), {}, set(), start
    for fmt, _, day, _, where, a, b, x, y in rows:
        day = date.fromisoformat(day)
        cols[0] += (day - last).days.to_bytes(2, 'big')
        last = day
        cols[1].append(FORMATS.index(fmt))
        for c, t in ((2, a), (3, b)):
            cols[c].append(sides.setdefault(t, len(sides)))
        cols[4] += grounds.setdefault(ground(where), len(grounds)).to_bytes(2, 'big')
        for t, team in ((a, x), (b, y)):
            mine = lists.setdefault(t, [])
            here = set(team)
            at = [i for i, p in enumerate(mine) if p in here]
            new = sorted(here - set(mine), key=order.get)
            teams.append(len(here))
            was = -1
            for i in at:
                gap = i - was - 1
                teams += bytes([gap]) if gap < 253 else b'\xff' + gap.to_bytes(2, 'big')
                was = i
            for p in new:
                teams += b'\xfd' + order[p].to_bytes(2, 'big') if p in known else b'\xfe'
                known.add(p)
            lists[t] = [mine[i] for i in at] + new + [p for p in mine if p not in here]
    ids = list(order)
    head = dict(names=[names[p] for p in ids], page=[(1 if pages[p] == slug(names[p]) else pages[p]) if p in pages else 0 for p in ids],
                sides=list(sides), formats=FORMATS, grounds=list(grounds), start=rows[0][2], matches=len(rows), teams=len(teams), first=first_day,
                puzzles=[[order[a], order[b]] for a, b in days])
    head = json.dumps(head, ensure_ascii=False, separators=(',', ':')).encode()
    return len(head).to_bytes(4, 'big') + head + b''.join(cols) + teams


def reach(rows):
    """{man: his teammates}"""
    out = {}
    for r in rows:
        for team in r[7:9]:
            for p in team:
                out.setdefault(p, set()).update(team)
    return out


def steps(mates, a):
    far, edge, k = {a: 0}, {a}, 0
    while edge:
        k += 1
        edge = set().union(*(mates[p] for p in edge)) - far.keys()
        far.update(dict.fromkeys(edge, k))
    return far


def more_days(rows, kept, today):
    """The kept days, and new ones to AHEAD days from today: two men most people have heard of, as many steps apart as the weekday asks."""
    caps, sides, mates = {}, {}, reach(rows)
    for r in rows:
        for t, team in ((r[5], r[7]), (r[6], r[8])):
            for p in team:
                caps[p] = caps.get(p, 0) + (2 if r[0] == 'TEST' else 1)           # early men played only Tests, and few of those
                sides.setdefault(p, set()).add(t)
    stars = sorted((p for p, n in caps.items() if n >= 150 and sides[p] & FULL), key=lambda p: (-caps[p], p))
    first = date.fromisoformat(kept['first'])
    pairs = [tuple(x) for x in kept['pairs']]
    while first + timedelta(len(pairs)) < today + timedelta(AHEAD):
        day = first + timedelta(len(pairs))
        dice, recent = random.Random(f'degrees {day}'), {p for x in pairs[-60:] for p in x}
        for _ in range(500):
            a = dice.choice(stars)
            far = steps(mates, a)
            there = [p for p in stars if far.get(p) == STEPS[day.weekday()] and p not in recent and not (sides[p] & sides[a] - {'ICC World XI', 'Asia XI', 'Africa XI'})]
            if a not in recent and there:
                pairs.append((a, dice.choice(there)))
                break
        else:
            raise SystemExit(f'no puzzle for {day}')
    return dict(first=kept['first'], pairs=pairs)


def main():
    d = json.loads(TABLE.read_text(encoding='utf-8'))
    rows, names = d['rows'], d['names']
    who, _ = player_links.people()
    pages = {p: who[p]['file'] for p in names if p in who and who[p].get('full')}
    names.update({p: who[p]['full'] for p in pages})
    f = OUT / 'days.json'
    kept = json.loads(f.read_text(encoding='utf-8')) if f.exists() else dict(first='2026-12-30', pairs=[])
    days = more_days(rows, kept, date.fromisoformat(max(rows[-1][2], kept['first'])))
    f.write_text('{"first":"%s","pairs":[\n%s]}\n' % (days['first'], ',\n'.join(json.dumps(p, separators=(',', ':')) for p in days['pairs'])), encoding='utf-8', newline='\n')
    raw = pack(rows, names, pages, days['pairs'], days['first'])
    out = gzip.compress(raw, 9, mtime=0)
    (OUT / 'web.bin').write_bytes(out)
    print(len(names), 'men', len(rows), 'matches', len(raw) // 1024, 'KB', len(out) // 1024, 'KB packed', len(days['pairs']), 'days')
    subprocess.run(['node', str(ROOT / 'scripts/degrees_find.js')], check=True, stdout=subprocess.DEVNULL)          # and what it says


if __name__ == '__main__':
    main()
