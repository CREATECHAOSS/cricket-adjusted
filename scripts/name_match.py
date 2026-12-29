"""Name That Match: which matches, their clues and their stories. By hand, not weekly: a new famous match can wait.

    python scripts/heavy.py scripts/name_match.py           # -> data/name-match/matches.json
    python scripts/heavy.py scripts/name_match_check.py     # every clue again, from other files, by a program that shares no code with this one

The line itself is The Greatest Matches' own, fetched from its files when a match is played. The rule below was written from that page's figures: how a match
ended, how near the winner came to losing, how alive the loser was before the last ball. No match is put in or left out by hand.
Days: `order` is shuffled once and then only added to, so a day that has begun never changes; after the last the list goes round again.
"""
import json
from pathlib import Path
import random
import re
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import every_ball  # noqa: E402
import player_links  # noqa: E402
from cricsheet_io import FULL_MEMBERS  # noqa: E402
from put_right import put_right  # noqa: E402
from who_is_who import right_ids  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data/name-match/matches.json'
FIRST = '2026-12-30'
EIGHT = {'Australia', 'England', 'India', 'New Zealand', 'Pakistan', 'South Africa', 'Sri Lanka', 'West Indies'}
WORLD = ('World Cup', 'T20 World Cup', 'Champions Trophy')
ONE = {'Royal Challengers Bangalore': 'Royal Challengers', 'Royal Challengers Bengaluru': 'Royal Challengers', 'Delhi Daredevils': 'Delhi', 'Delhi Capitals': 'Delhi', 'Kings XI Punjab': 'Punjab', 'Punjab Kings': 'Punjab',
       'Rising Pune Supergiant': 'Rising Pune', 'Rising Pune Supergiants': 'Rising Pune'}
KIND = {'TEST': 'A Test', 'ODI': 'A one-day international', 'T20I': 'A T20 international', 'IPL': 'An IPL match'}
BOWLERS = {'bowled', 'caught', 'lbw', 'stumped', 'hit wicket', 'caught and bowled'}


def why(r, names):
    """The first rule a match passes, or None. r: a row of The Greatest Matches' index (its order is at the top of great_build.py's add)."""
    comp, sides = r[1].split('-')[0], {names['team'][r[3]], names['team'][r[4]]}
    event, stage = re.sub(r' \d.*', '', names['event'][r[8]]) if r[8] >= 0 else '', names['round'][r[9]]
    won, swing, low, last = r[5], r[10], r[11] / 10, r[12] / 10                    # swing: 100 is an average match; low: the winner's worst chance; last: the loser's before the last ball
    m = re.search(r'won by (\d+) (run|wicket)', r[6])
    runs, wickets = (int(m[1]) if m and m[2] == k else 999 for k in ('run', 'wicket'))
    tie = r[6].startswith('Tied')
    if stage == 'final' and event in (*WORLD, 'Asia Cup', 'World Test Championship', 'IPL'):
        return 'final'
    if stage and event in WORLD:
        return 'knockout'
    if event in WORLD[:2] and won < 2 and (last >= 30 or low <= 2):
        return 'cup'
    if comp == 'TEST' and sides <= EIGHT and (tie or won < 2 and (runs <= 30 or wickets <= 3 and swing >= 150 or wickets <= 2 or low <= 3)):
        return 'test'
    if comp in ('ODI', 'T20I') and sides <= EIGHT and swing >= 150 and (tie or runs == 1 or wickets == 1):
        return 'close'
    if comp == 'IPL' and won < 2 and low <= 1 and last >= 10:
        return 'escape'
    return None


def cards(d, full):
    """Each innings' best with the bat and the ball: [(side, innings, 'bat' or 'bowl', name, figures, worth)]"""
    out, sides, name = [], d['info']['teams'], lambda n: full.get(n, n)
    for k, inn in enumerate(x for x in d['innings'] if not x.get('super_over')):
        runs, balls, gone, wk, gave = {}, {}, set(), {}, {}
        for b in (b for o in inn['overs'] for b in o['deliveries']):
            e, s, w = b.get('extras', {}), b['batter'], b['bowler']
            runs[s] = runs.get(s, 0) + b['runs']['batter']
            balls[s] = balls.get(s, 0) + ('wides' not in e)
            gave[w] = gave.get(w, 0) + b['runs']['total'] - e.get('byes', 0) - e.get('legbyes', 0) - e.get('penalty', 0)
            for x in b.get('wickets', []):
                if x['kind'] not in ('retired hurt', 'retired not out'):
                    gone.add(x['player_out'])
                wk[w] = wk.get(w, 0) + (x['kind'] in BOWLERS)
        s = max(runs, key=lambda n: (runs[n], -balls[n]))
        out.append((inn['team'], k, 'bat', name(s), f"{runs[s]}{'' if s in gone else ' not out'} off {balls[s]} balls", runs[s]))
        w = max(gave, key=lambda n: (wk.get(n, 0), -gave[n]))
        if wk.get(w, 0):
            out.append((next(t for t in sides if t != inn['team']), k, 'bowl', name(w), f"{wk[w]} for {gave[w]}", 22 * wk[w]))
    return out


def main():
    G = json.loads((ROOT / 'data/greatest-matches/index.json').read_text(encoding='utf-8'))
    N, raw = G['names'], Path(sys.argv[1]) if len(sys.argv) > 1 else every_ball.root()
    who, _ = player_links.people()
    shared, short = set(json.loads((ROOT / 'data/players/shared_names.json').read_text(encoding='utf-8'))), {}
    for m in who.values():
        if m.get('short') and m['short'] not in shared:
            short.setdefault(m['short'], []).append(m.get('full'))
    full = {k: v[0] for k, v in short.items() if len(v) == 1 and v[0]}                      # a short name two men have stays short
    this_year = G['last'][:4]                                    # this year's Tests can still be given new chances by The Long Game
    picked = [(r, why(r, N)) for r in G['rows'] if not (r[0] == 'TEST' and r[2][:4] == this_year)]
    picked, zips, out, left = [x for x in picked if x[1]], {}, {}, []
    for r, rule in picked:
        comp, mid = r[1].split('-', 1)
        if comp not in zips:
            zips[comp] = zipfile.ZipFile(raw / every_ball.FILES[comp])
        d = right_ids(put_right(f'{mid}.json', json.loads(zips[comp].read(f'{mid}.json'))))
        i, a, b = d['info'], N['team'][r[3]], N['team'][r[4]]
        assert {a, b} == set(i['teams']) and i['dates'][0] == r[2] and (comp == 'IPL' or {a, b} <= FULL_MEMBERS), r[1]
        words = {w for t in (a, b) for w in re.findall(r'[a-z]{4,}', t.lower())}
        told = lambda s: words & set(re.findall(r'[a-z]{4,}', s.lower()))
        ground, city = N['ground'][r[7]], i.get('city') or i['venue'].split(',')[-1].strip()
        if told(ground):
            left.append(f'{r[1]} {ground}')                       # the ground's own name says who played
            continue
        where = ground if city.lower() in ground.lower() or told(city) else f'{ground}, {city}'
        c = cards(d, full)
        best = max(c, key=lambda x: x[5])
        inns = len({x[1] for x in c})
        when = lambda k: ('in the first innings', 'in the second innings', 'in the third innings', 'in the fourth innings')[k] if inns > 2 else 'batting first' if k == 0 else 'in the chase'
        line = lambda x: f"{x[3]} made {x[4]} {when(x[1])}" if x[2] == 'bat' else f"{x[3]} took {x[4]}" + (f' {when(x[1])}' if inns > 2 else '')
        kind = f"{KIND[comp]} in the {r[2][:3]}0s"
        text = re.sub(r'^([01]) won', lambda m: f'{(a, b)[int(m[1])]} won', r[6])
        event = N['event'][r[8]] if r[8] >= 0 else ''
        stars = [line(max((x for x in c if x[0] == t), key=lambda x: x[5])) for t in (a, b)]
        out[r[1]] = dict(g=r[0], date=r[2], sides=[a, b], won=r[5], result=text, event=event, round=N['round'][r[9]], rule=rule, low=r[11], last=r[12],
                         clues=[f'{kind}.', f'Played at {where}.', f"One of the sides was {best[0]}, who batted {'first' if best[0] == a else 'second'}.", f'{line(best)}.'], stars=stars)
    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else dict(order=[])
    order = [k for k in old['order'] if k in out]
    assert order == old['order'], f"a match in the running order no longer passes: {set(old['order']) - set(out)}"
    new = sorted(set(out) - set(order))
    random.Random('name that match').shuffle(new)
    while new:                                                  # not two running of the same kind, or with the same pair of sides, while there is a choice
        last = out[order[-1]] if order else None
        k = next((k for k in new if not last or (k.split('-')[0] != order[-1].split('-')[0] and set(out[k]['sides']) != set(last['sides']))), new[0])
        new.remove(k)
        order.append(k)
    data = dict(through=G['last'], first=FIRST, one=ONE, order=order, matches=out)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('},"', '},\n"') + '\n', encoding='utf-8', newline='\n')
    count = {k: sum(x['rule'] == k for x in out.values()) for k in ('final', 'knockout', 'cup', 'test', 'close', 'escape')}
    print(len(out), 'matches', count, OUT.stat().st_size // 1024, 'KB; ground says too much:', left)


if __name__ == '__main__':
    main()
