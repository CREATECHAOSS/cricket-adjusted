"""A second look at Six Degrees, by a program that shares no code with the page.

    python scripts/heavy.py --need 2 scripts/degrees_check.py [RAW]        # after degrees_find.js; writes data/degrees/check.json, and stops if anything differs

1. Distances. The page walks from man to man; this multiplies tables of who played with whom. Every man's average, his furthest and how many he reaches must agree, both ways
   of counting and without the World, Asia and Africa XIs.
2. Links. Every match in the printed chains, and in the shortest chains of the first 400 daily puzzles, is looked up again in the source files, straight from the scorecards
   and Cricsheet's zips, by date, sides and surnames: were these two men named on that day, on the same side or on opposite ones, as the page says?
"""
import csv
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
import zipfile

import numpy as np
import scipy.sparse as sp

sys.path.insert(0, str(Path(__file__).resolve().parent))
import every_ball  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / '.refresh' / 'degrees'
SPELT = {'Muthiah Muralidaran': 'M Muralitharan', 'Wanindu Hasaranga': 'PWH de Silva'}          # as Cricsheet has them
MIXED = {'ICC World XI', 'Asia XI', 'Africa XI'}


def distances(rows, order, opp, mixed=True):
    n, man, team, k = len(order), [], [], 0
    for r in rows:
        teams = [x for t, x in ((r[5], r[7]), (r[6], r[8])) if mixed or t not in MIXED]
        for x in ([sum(teams, [])] if opp else teams):
            man += [order[p] for p in x]
            team += [k] * len(x)
            k += 1
    m = sp.csr_matrix((np.ones(len(man), np.float32), (man, team)), shape=(n, k))
    a = (m @ m.T).tocsr()
    a.data[:] = 1
    total, most, reached = np.zeros(n), np.zeros(n, int), np.zeros(n, int)
    for s in range(0, n, 1000):
        here = np.arange(s, min(n, s + 1000))
        x = np.zeros((n, len(here)), np.float32)
        x[here, here - s] = 1
        seen, step = x > 0, 0
        while x.any():
            count = x.sum(0)
            total[here] += step * count
            reached[here] += count.astype(int)
            most[here[count > 0]] = step
            new = (a @ x > 0) & ~seen
            seen |= new
            x, step = new.astype(np.float32), step + 1
    return total, most, reached


plain = lambda s: re.sub('[^a-z]+', ' ', unicodedata.normalize('NFD', s.lower()).encode('ascii', 'ignore').decode()).split()


def source(raw, wanted):
    """{(format, day): [({side: [names]})]} from the files themselves, for the days wanted."""
    out = {}
    for fmt, name, book, day, code in (('TEST', 'kaggle_tests', 'test_Matches_Data.csv', 'Match Start Date', 't'), ('ODI', 'kaggle_odis', 'odi_Matches_Data.csv', 'Match Date', 'o')):
        text = lambda z, f: csv.DictReader(io.TextIOWrapper(z.open(f), encoding='utf-8'))
        with zipfile.ZipFile(ROOT / f'data/baselines/{name}.zip') as z:
            games = {r['Match ID']: r for r in text(z, book) if (fmt, r[day][:10]) in wanted}
        with zipfile.ZipFile(ROOT / 'data/baselines/selectors_people.zip') as z:
            names = {r['player_id']: r['player_name'] for r in text(z, 'players.csv')}
        with zipfile.ZipFile(ROOT / 'data/baselines/wins_field.zip') as z:
            sides = {}
            for r in text(z, 'wins_field.csv'):
                if r['fmt'] == code and r['match'] in games:
                    sides.setdefault((r['match'], r['side']), []).append(names.get(r['player'], ''))
        cards = {}                                                                 # and whoever batted or bowled: the substitutes of 2005 and 2006
        with zipfile.ZipFile(ROOT / f'data/baselines/{name}.zip') as z:
            for f, who in ((book.replace('Matches_Data', 'Batting_Card'), 'batsman'), (book.replace('Matches_Data', 'Bowling_Card'), 'bowler id')):
                for r in text(z, f):
                    if r['Match ID'] in games and r[who]:
                        cards.setdefault((r['Match ID'], r['team']), set()).add(names.get(str(int(float(r[who]))), ''))
        for i, g in games.items():
            out.setdefault((fmt, g[day][:10]), []).append({g[f'Team{s} Name']: [*sides.get((i, s), []), *cards.get((i, g[f'Team{s} Name']), ())] for s in '12'})
    for folder in (raw, raw / 'supplemental', ROOT / 'data/baselines/supplemental'):
        for fmt, name in (('TEST', 'tests'), ('ODI', 'odis'), ('T20I', 't20s')):
            f = folder / f'{name}_json.zip'
            if f.exists():
                with zipfile.ZipFile(f) as z:
                    for n in z.namelist():
                        if n.endswith('.json'):
                            i = json.loads(z.read(n))['info']
                            if i.get('gender') == 'male' and (fmt, i['dates'][0]) in wanted:
                                out.setdefault((fmt, i['dates'][0]), []).append(i['players'])
    return out


def there(name, team):
    return named(name, team) or name in SPELT and named(SPELT[name], team)


def named(name, team):
    """Is a man of this surname in the team? A shared initial too, where the file gives one."""
    his = plain(name)
    return any(p and his and p[-1] == his[-1] and (p[0][0] == his[0][0] or len(p[0]) > 1 or len(his[0]) > 1) for p in map(plain, team))


def main():
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else every_ball.root()
    rows = json.loads((WORK / 'table.json').read_text(encoding='utf-8'))['rows']
    order = {p: i for i, p in enumerate(dict.fromkeys(p for r in rows for p in r[7] + r[8]))}
    theirs, out = json.loads((WORK / 'far.json').read_text(encoding='utf-8')), {'men': len(order)}
    for key, opp, mixed in (('mates', False, True), ('opp', True, True), ('bare', False, False)):
        mine = distances(rows, order, opp, mixed)
        wrong = sum(int((np.array(a) != b).sum()) for a, b in zip(theirs[key], mine))
        out[key] = wrong
        print(key, 'men whose figures differ:', wrong)
    chains = json.loads(subprocess.run(['node', str(ROOT / 'scripts/degrees_chains.js'), '400'], capture_output=True, text=True, encoding='utf-8', check=True).stdout) + theirs['chains']
    links = {json.dumps([c['men'][i]['n'], c['men'][i + 1]['n'], x['f'], x['d'], x['t'], x['same']]) for c in chains for i, x in enumerate(c['links'])}
    links, formats = [json.loads(x) for x in sorted(links)], ['TEST', 'ODI', 'T20I']
    book, bad = source(raw, {(formats[x[2]], x[3]) for x in links}), []
    for a, b, f, day, sides, same in links:
        ok = False
        for game in book.get((formats[f], day), []):
            teams = list(game.values())
            ok |= set(sides) <= {'Eswatini' if t == 'Swaziland' else t for t in game} and any(there(a, x) and there(b, y) for x in teams for y in teams if (x is y) == same)
        if not ok:
            bad.append([a, b, formats[f], day, sides])
    out.update(chains=len(chains), links=len(links), missing=bad)
    print(len(chains), 'chains,', len(links), 'different links,', len(bad), 'not found', bad[:10])
    (ROOT / 'data/degrees/check.json').write_text(json.dumps(out, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    if bad or out['mates'] or out['opp'] or out['bare']:
        raise SystemExit('the two programs disagree')


if __name__ == '__main__':
    main()
