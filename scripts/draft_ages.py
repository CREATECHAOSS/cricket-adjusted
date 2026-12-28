"""Adds what is known about each Draft player's age to data/draft/profiles.json, for the game's long careers.

    python scripts/draft_ages.py            # after draft_profiles.py; refresh_all.py runs it too

born   the year of birth, for men who have played a Test: from data/baselines/test_people.csv, linked through the Cricsheet name in
       data/tests/hist_tests_careers.json. A link is kept only if nobody else in either file has the name and the years fit.
first  the first year he is seen in the published T20 data: the league tables, IPL scorecards and T20Is between full members.

Reads published files only. Where neither is known nothing is written, and the game says what it assumes (assets/draft-season.js).
"""
import collections
import csv
import json
from pathlib import Path
import packed

ROOT = Path(__file__).resolve().parent.parent
PROFILES = ROOT / 'data' / 'draft' / 'profiles.json'


def read(path):
    return packed.loads((ROOT / 'data' / path).read_text(encoding='utf-8'))


def births():
    """{Cricsheet name: (year of birth, first Test, last Test)}, for names only one Test player has."""
    with open(ROOT / 'data' / 'baselines' / 'test_people.csv', encoding='utf-8', newline='') as f:
        born = {r['id']: r['born'][:4] for r in csv.DictReader(f) if r['born']}
    table = read('tests/hist_tests_careers.json')['rows']['all']
    rows = [dict(zip(table['cols'], r)) for r in table['data']]
    names = collections.Counter(r['cs'] or r['name'] for r in rows)
    return {r['cs']: (int(born[r['id']]), r['first'], r['last']) for r in rows if r['cs'] and names[r['cs']] == 1 and r['id'] in born}


def firsts():
    """({Cricsheet id: first year}, {name: first year}): league tables go by id, the white-ball files by name."""
    by_id, by_name = {}, {}
    for path in sorted((ROOT / 'data' / 'leagues').glob('lg_*.json')):
        d = read(f'leagues/{path.name}')
        for k in ('bat', 'bowl'):
            i, y = d[f'{k}_cols'].index('id'), d[f'{k}_cols'].index('first')
            for r in d[k]:
                by_id[r[i]] = min(by_id.get(r[i], 9999), r[y])
    for fmt in ('IPL', 'T20I'):
        d = read(f'white-ball/wb_ml_{fmt}.json')
        year = [m[d['match_cols'].index('year')] for m in d['matches']]
        for k in ('bat', 'bowl'):
            p, m = d[f'{k}_cols'].index('p'), d[f'{k}_cols'].index('m')
            for r in d[k]:
                name = d['players'][r[p]]
                by_name[name] = min(by_name.get(name, 9999), year[r[m]])
    return by_id, by_name


def add(players):
    names, born, (by_id, by_name) = collections.Counter(q['name'] for q in players), births(), firsts()
    for q in players:
        q.pop('born', None), q.pop('first', None)
        alone = names[q['name']] == 1
        seen = [y for y in (by_id.get(q['id']), by_name.get(q['name']) if alone else None) if y and y <= q['last']]
        if seen:
            q['first'] = min(seen)
        b = born.get(q['name']) if alone else None
        # a namesake's dates seldom fit: 15 to 40 at his first T20, no older than 50 at his last, and the two careers close together
        if b and 15 <= q.get('first', q['last']) - b[0] <= 40 and q['last'] - b[0] <= 50 and b[1] - 12 <= q['last'] and q.get('first', q['last']) <= b[2] + 8:
            q['born'] = b[0]
    return players


def main():
    d = json.loads(PROFILES.read_text(encoding='utf-8'))
    add(d['players'])
    note = ' born: year of birth, for some who have played Tests; first: first year in the T20 data here (scripts/draft_ages.py).'
    d['meta']['note'] = d['meta']['note'].split(' born:')[0] + note
    PROFILES.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')
    n = len(d['players'])
    print(f'{PROFILES}: {sum("born" in q for q in d["players"])} of {n} players with a year of birth, {sum("first" in q for q in d["players"])} with a first year')


if __name__ == '__main__':
    main()
