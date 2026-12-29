"""Name That Match's clues, looked up again from other files by a program that shares no code with scripts/name_match.py.

    python scripts/heavy.py scripts/name_match_check.py      # -> data/name-match/checked.json; stops if a clue is false, or says too much

name_match.py reads Cricsheet's files innings by innings. This adds up the site's table of every ball (raw/every_ball), and takes the chances from the line itself.
1. Every clue and every line of the story is true of its match, and so is the result.
2. No clue names the other side, the year, the tournament or the stage; only the third names a side at all; and the man in the fourth played for that side.
3. fits: how many of the 9,000 and more matches on The Greatest Matches page have the same clues, after each one.
"""
import base64
import json
from pathlib import Path
import re
import sys
import unicodedata

import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent))
from every_ball import root  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KINDS = {'A Test': 'TEST', 'A one-day international': 'ODI', 'A T20 international': 'T20I', 'An IPL match': 'IPL'}
HIS = ['bowled', 'caught', 'lbw', 'stumped', 'hit wicket', 'caught and bowled']
COLUMNS = 'mid date venue inn bat bowl striker bowler runs extras byes wide kind out'.split()
letters = lambda s: re.sub('[^a-z]', '', unicodedata.normalize('NFD', s).lower())
KNOWN_AS = {('Muthiah Muralidaran', 'M Muralitharan'), ('Boeta Dippenaar', 'HH Dippenaar'), ('Pramod Madushan', 'PM Liyanagamage')}          # looked up one by one


def same_man(full, short):
    """One surname, and the first letter of his name among his initials."""
    return letters(full) == letters(short) or (full, short) in KNOWN_AS or letters(full.split()[-1]) == letters(short.split()[-1]) and letters(full)[0] in letters(short.split()[0])



def figures(d, text, inns):
    """(side, true?) for 'X made 84 not out off 98 balls in the chase' and 'Y took 3 for 43'."""
    m = re.fullmatch(r"(.+?) (?:made (\d+)( not out)? off (\d+) balls|took (\d+) for (\d+))(?: (batting first|in the chase|in the (first|second|third|fourth) innings))?", text)
    assert m, text
    when = {'batting first': 0, 'in the chase': 1, None: None}.get(m[7], ('first', 'second', 'third', 'fourth').index(m[8]) if m[8] else None)
    found = []
    for (inn, bat, bowl), x in d.groupby(['inn', 'bat', 'bowl']):
        if when is not None and inn != when or inns > 2 and when is None:
            continue
        if m[2]:
            for n, y in x.groupby('striker'):
                out = (x.out == n).any()
                if same_man(m[1], n) and (y.runs.sum(), int((~y.wide).sum()), bool(out)) == (int(m[2]), int(m[4]), not m[3]):
                    found.append(bat)
        else:
            for n, y in x.groupby('bowler'):
                if same_man(m[1], n) and (y.kind.isin(HIS).sum(), (y.runs + y.extras - y.byes).sum()) == (int(m[5]), int(m[6])):
                    found.append(bowl)
    return found


def result(d):
    """The result from the runs and wickets alone; None where they can't say (a tie, a target set by rain, an innings' win is worked out too)."""
    s = d.assign(t=d.runs + d.extras, w=d.out != '').groupby(['inn', 'bat', 'bowl'], as_index=False)[['t', 'w']].sum()
    total = s.groupby('bat').t.sum().to_dict()
    a, b = s.bat[0], s.bowl[0]
    x, y, end = total.get(a, 0), total.get(b, 0), s.iloc[-1]
    if x == y:
        return 'Tied'
    won, lost = (a, b) if x > y else (b, a)
    if end.bat == won:
        n = 10 - end.w
        return f"{won} won by {n} wicket{'s' * int(n != 1)}"
    by = abs(x - y)
    return f"{won} won by {'an innings and ' if len(s) == 3 else ''}{by} run{'s' * int(by != 1)}"


def worst(rec, row):
    """The winner's worst chance and the loser's before the end, off the line."""
    raw, w = base64.b64decode(rec['o']), 4 if row[0] == 'TEST' else 2
    a = [raw[i] / 2.5 for i in range(0, len(raw), w)]
    d = [raw[i + 1] / 2.5 for i in range(0, len(raw), w)] if w == 4 else [0] * len(a)
    his = a if row[5] == 0 else [100 - x - y for x, y in zip(a, d)]
    return min(his), 100 - his[-1]


def main():
    M = json.loads((ROOT / 'data/name-match/matches.json').read_text(encoding='utf-8'))
    G = json.loads((ROOT / 'data/greatest-matches/index.json').read_text(encoding='utf-8'))
    rows, team, ground = {r[1]: r for r in G['rows']}, G['names']['team'], G['names']['ground']
    lines, wrong, early, rain, fits = {}, [], [], [], {}
    for comp in ('TEST', 'ODI', 'T20I', 'IPL'):
        mine = {k.split('-', 1)[1]: v for k, v in M['matches'].items() if k.startswith(comp + '-')}
        t = pq.read_table(root() / f'every_ball/{comp}.parquet', columns=COLUMNS, filters=[('mid', 'in', list(mine))]).to_pandas()
        for mid, d in t.groupby('mid'):
            v, key = mine.pop(mid), f'{comp}-{mid}'
            one, two = v['sides']
            bad = lambda what: wrong.append(f'{key}: {what}')
            first = d[d.inn == 0].iloc[0]
            inns = d.inn.nunique()
            if (first.bat, first.bowl, first.date) != (one, two, v['date']):
                bad('sides or date')
            c = v['clues']
            kind = re.fullmatch(r'(.+) in the (\d{3})0s\.', c[0])
            if KINDS[kind[1]] != comp or not v['date'].startswith(kind[2]):
                bad(c[0])
            where = re.fullmatch(r'Played at (.+)\.', c[1])[1]
            if letters(where.split(', ')[0]) not in letters(first.venue) and letters(first.venue.split(',')[0]) not in letters(where):
                bad(f'{c[1]} {first.venue}')
            side, place = re.fullmatch(r'One of the sides was (.+), who batted (first|second)\.', c[2]).groups()
            if side != (one if place == 'first' else two):
                bad(c[2])
            if side not in figures(d, c[3].rstrip('.'), inns):
                bad(c[3])
            for s, star in zip((one, two), v['stars']):
                if s not in figures(d, star, inns):
                    bad(star)
            real, said = result(d), v['result'].split(';')[0]
            if real != said:
                (rain if real.split(' won')[0] == said.split(' won')[0] or said == 'Tied' else wrong).append(f'{key}: {said}, by the runs {real}')
            r = rows[key]
            f = f"{comp}-{v['date'][:4]}"
            lines.setdefault(f, json.loads((ROOT / f'data/greatest-matches/{f}.json').read_text(encoding='utf-8')))
            low, last = worst(lines[f][mid], r)
            if v['won'] < 2 and (abs(low - v['low'] / 10) > 1.5 or comp != 'TEST' and abs(last - v['last'] / 10) > 1.5):
                bad(f"chances {low:.1f} {last:.1f}, said {v['low']} {v['last']}")
            other = two if side == one else one
            for i, text in enumerate(c):
                has = lambda s: any(re.search(rf'\b{w}\b', text) for w in re.findall(r'[A-Z]\w{3,}', s))
                if has(other) or i < 2 and has(side) or re.search(r'(19|20)\d\d(?!s)', text) or re.search(r'\b(cup|trophy|final|semi|championship|won|tied?|lost)\b', text.lower()):
                    early.append(f'{key}: {text}')
            decade, his = v['date'][:3], [x for x in G['rows'] if x[1].startswith(comp + '-') and x[2].startswith(v['date'][:3])]
            there = [x for x in his if x[7] == r[7]]
            fits[key] = [len(his), len(there), sum(team[x[3 if place == 'first' else 4]] == side for x in there)]
        wrong += [f'{comp}-{k}: not in the table of balls' for k in mine]
    n = sorted(fits.values(), key=lambda x: x[1])
    out = dict(matches=len(M['matches']), wrong=len(wrong), early=len(early), by_runs_differs=rain, fits=dict(median=[sorted(x[i] for x in fits.values())[len(fits) // 2] for i in range(3)], one_after_ground=sorted(k for k, x in fits.items() if x[1] == 1)))
    (ROOT / 'data/name-match/checked.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(out, ensure_ascii=False), n[:12])
    if wrong or early:
        raise SystemExit('\n'.join(wrong + early))


if __name__ == '__main__':
    main()
