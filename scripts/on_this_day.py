"""On this day: the best performances in Tests that began on each day of the year, for the home page.

    python scripts/on_this_day.py            # after hist_tests.py; refresh_all.py runs it too

Reads data/tests/hist_tests_box.json, where every batter's and bowler's Test has a worth in runs against the others who batted or bowled in it
(`imp`), and the same put on a normal pitch (`pni`, see hist_tests.py). Performances are ranked by pni among batters, and among bowlers, and each
day keeps its best three from different Tests, with a batter and a bowler among them where it can. The page shows `imp`.

Writes data/onthisday/01.json to 12.json: {"26": [[year, ground, for, against, player, score, worth, 1 if bowling, result], ...], ...}
Days are when the Test began: scorecards don't say on which day of the match a man did what.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOX, OUT, KEEP = ROOT / 'data/tests/hist_tests_box.json', ROOT / 'data/onthisday', 3


def pick(box):
    """{'MM-DD': [row, ...]}, the best first."""
    m = {k: i for i, k in enumerate(box['match_cols'])}
    days = {}
    for bowling, rows, cols, score in ((0, box['bat'], box['bat_cols'], 'sc'), (1, box['bowl'], box['bowl_cols'], 'fig')):
        c = {k: i for i, k in enumerate(cols)}
        for rank, r in enumerate(sorted(rows, key=lambda r: (-r[c['pni']], r[c['m']], r[c['p']]))):
            if r[c['imp']] <= 0:
                continue
            t = box['matches'][r[c['m']]]
            ground, city = t[m['ground']], t[m['city']]
            if city and city not in ground:                                 # Durban had a Lord's too
                ground += f', {city}'
            row = [t[m['year']], ground, box['teams'][r[c['t']]], box['teams'][r[c['o']]], box['players'][r[c['p']]], r[c[score]], round(r[c['imp']]), bowling, t[m['result']]]
            days.setdefault(t[m['date']][5:], []).append((rank, r[c['m']], row))
    out = {}
    for day, all_ in days.items():
        all_.sort(key=lambda x: x[:2])
        best = all_[:1]
        for other in (lambda x: x[2][7] != best[0][2][7], lambda x: True, lambda x: True):          # one of the other trade, then the best left
            if len(best) < KEEP:
                best += [x for x in all_ if x[1] not in {b[1] for b in best} and other(x)][:1]
        out[day] = [x[2] for x in best]
    return out


def main():
    days = pick(json.loads(BOX.read_text(encoding='utf-8')))
    OUT.mkdir(parents=True, exist_ok=True)
    for month in (f'{i:02d}' for i in range(1, 13)):
        d = {k[3:]: days[k] for k in sorted(days) if k[:2] == month}
        (OUT / f'{month}.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    print(f'{len(days)} days, {sum(map(len, days.values()))} performances')


if __name__ == '__main__':
    main()
