"""Every men's Test by ground, for the globe page (assets/globe-core.js does the sums).

    python scripts/globe.py        # standard library only; a second or two

Reads data/tests/hist_tests_box.json (scripts/hist_tests.py: every men's Test since No. 1 in 1877, from scorecards) and
data/globe/grounds.csv, and writes data/globe/globe.json.

data/globe/grounds.csv is written by hand, one row per ground: where it is, and every name the source has used for it. A Test is
placed when both the source's ground name (up to its first comma) and its city are on the row, so Lord's in Durban can't land in
London. A Test whose ground isn't listed is left off the globe, counted in `unplaced` and printed as a `note:` line, which
refresh_all.py puts in its summary; add a row, or a name to an old row, and run this again.

globe.json
  matches  one row per Test in date order: ground, sides, winner (-1 for a draw, -2 for a tie), host (-1 when neither side was at home),
           runs off the bat and wickets that fell. Extras aren't in the box-score file, so runs per wicket is a batting average.
  level    runs per wicket in all Tests within WINDOW years of each year. A ground against its time is its runs over
           the sum of (wickets x that year's level). Who played there isn't allowed for.
  grounds  the table's rows, with the leading run-scorer and wicket-taker at each ground.
  teams    each side and the ground its tours are drawn from: its most used home ground (Kabul for Afghanistan, which has none).
"""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'data' / 'tests' / 'hist_tests_box.json'
GROUNDS = ROOT / 'data' / 'globe' / 'grounds.csv'
OUT = ROOT / 'data' / 'globe' / 'globe.json'
WINDOW = 5
# The Test side at home in each country of grounds.csv. Nobody is at home in the Emirates.
SIDE = {'Wales': 'England', 'Northern Ireland': 'Ireland', 'United Arab Emirates': None,
        **{c: 'West Indies' for c in ('Antigua', 'Barbados', 'Dominica', 'Grenada', 'Guyana', 'Jamaica', 'St Kitts', 'St Lucia',
                                      'St Vincent', 'Trinidad')}}
KABUL = [34.53, 69.17]


def load_grounds():
    with open(GROUNDS, encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    for g in rows:
        g.update(lat=float(g['lat']), lon=float(g['lon']), names=g['names'].split('|'), cities=g['cities'].split('|'))
    return rows


def lookup(grounds):
    """(source name, city) -> row number"""
    out = {}
    for i, g in enumerate(grounds):
        for key in ((n, c) for n in g['names'] for c in g['cities']):
            if out.setdefault(key, i) != i:
                raise ValueError(f'{key} is on two rows of grounds.csv')
    return out


def host(country, year):
    if country == 'Bangladesh' and year < 1971:        # Dhaka was in Pakistan
        return 'Pakistan'
    return SIDE.get(country, country)


def winner(result, sides):
    """The winning side's place in `sides`, -1 for a draw, -2 for a tie. An abandoned Test counts as drawn, as in the records."""
    if result == 'Match tied':
        return -2
    for i, s in enumerate(sides):
        if result.startswith((f'{s} won', f'{s} awarded')):
            return i
    if result != 'Match drawn':
        print(f'note: a Test between {" and ".join(sides)} has the result {result!r}; the globe page counts it as drawn.')
    return -1


def build(source, grounds):
    where, names = lookup(grounds), source['teams']
    col = {c: i for i, c in enumerate(source['match_cols'])}
    b, w = ({c: i for i, c in enumerate(source[k])} for k in ('bat_cols', 'bowl_cols'))
    runs, outs, made, took = Counter(), Counter(), defaultdict(Counter), defaultdict(Counter)
    placed, unplaced = {}, Counter()
    for k, m in enumerate(source['matches']):
        g = where.get((m[col['ground']].split(',')[0].strip(), m[col['city']]))
        if g is None:
            unplaced[m[col['ground']], m[col['city']]] += 1
        else:
            placed[k] = g
    for r in source['bat']:
        runs[r[b['m']]] += r[b['runs']]
        outs[r[b['m']]] += r[b['outs']]
        if r[b['m']] in placed:
            made[placed[r[b['m']]]][r[b['p']]] += r[b['runs']]
    for r in source['bowl']:
        if r[w['m']] in placed:
            took[placed[r[w['m']]]][r[w['p']]] += r[w['wkts']]

    by_year = defaultdict(lambda: [0, 0])
    for k, m in enumerate(source['matches']):
        by_year[m[col['year']]][0] += runs[k]
        by_year[m[col['year']]][1] += outs[k]
    level = {}
    for y in sorted(by_year):
        near = [v for z, v in by_year.items() if abs(z - y) <= WINDOW]
        level[y] = round(sum(v[0] for v in near) / sum(v[1] for v in near), 2)

    matches, homes = [], defaultdict(Counter)
    for k, g in placed.items():
        m = source['matches'][k]
        year, sides = m[col['year']], [names[m[col['t1']]], names[m[col['t2']]]]
        won, home = winner(m[col['result']], sides), host(grounds[g]['country'], year)
        home = home if home in sides else None
        if home:
            homes[home][g] += 1
        matches.append([m[col['date']], m[col['test_no']], g, m[col['t1']], m[col['t2']], won if won < 0 else names.index(sides[won]),
                        names.index(home) if home else -1, runs[k], outs[k]])
    matches.sort(key=lambda r: (r[0], r[1]))

    best = lambda c: min(c.items(), key=lambda x: (-x[1], source['players'][x[0]])) if c else None
    top = lambda c: [source['players'][best(c)[0]], best(c)[1]] if c else None
    rows = [dict(id=g['id'], name=g['name'], place=g['place'], country=g['country'], lat=g['lat'], lon=g['lon'], names=g['names'],
                 note=g['note'], runs=top(made[i]), wickets=top(took[i])) for i, g in enumerate(grounds)]
    base = {t: homes[t].most_common(1)[0][0] for t in homes}
    teams = [dict(name=t, base=[grounds[base[t]]['lat'], grounds[base[t]]['lon']] if t in base else KABUL if t == 'Afghanistan' else None)
             for t in names]
    checks = source['meta']['checks']
    return dict(
        meta=dict(script='scripts/globe.py', source='data/tests/hist_tests_box.json', tests=len(source['matches']), placed=len(matches),
                  first=matches[0][0], last=matches[-1][0], window=WINDOW, missing=checks.get('added_test_numbers_missing', [])),
        unplaced=[dict(ground=g, city=c, tests=n) for (g, c), n in sorted(unplaced.items())],
        teams=teams, level=level, grounds=rows,
        match_cols=['date', 'no', 'g', 't1', 't2', 'won', 'home', 'runs', 'outs'], matches=matches)


def main():
    out = build(json.loads(SOURCE.read_text(encoding='utf-8')), load_grounds())
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    for u in out['unplaced']:
        print(f"note: {u['tests']} Tests at {u['ground']} ({u['city']}) aren't on the globe: add the ground to `data/globe/grounds.csv`.")
    idle = [g['id'] for i, g in enumerate(out['grounds']) if not any(m[2] == i for m in out['matches'])]
    if idle:
        print('Grounds without a Test:', ', '.join(idle))
    print(f"{out['meta']['placed']:,} of {out['meta']['tests']:,} Tests at {len(out['grounds'])} grounds, {OUT.stat().st_size / 1024:.0f} KB")


if __name__ == '__main__':
    main()
