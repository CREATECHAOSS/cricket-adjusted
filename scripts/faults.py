"""What can't be true in the matches we hold: every men's Test, ODI, T20I and T20 league match, ball by ball and on the frozen scorecards.

    python scripts/faults.py RAW [--all]    # RAW: the folder with Cricsheet's ZIPs. Prints what isn't on the list; --all prints everything. About two minutes

data/matches/faults.json is the list of faults a person has looked at and left as they are, with why. What another source proves is put right instead, in put_right.json
(put_right.py), and is gone by the time the checks run. The weekly refresh runs the same checks on each match as it reads it
(refresh_all.take_stock) and puts any fault that isn't on the list into its summary. It never stops the refresh: a fault is somebody's typing, not our failure.

What is allowed, because it happens: a chase shortened by rain (`method`), a target set by the umpires, a Super Over, an awarded match, five- and seven-ball overs the
umpires are known to have miscounted, a man who retires and comes back, a side that bats short (`absent hurt`), and a substitute for a man with concussion.
"""
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / 'data' / 'matches' / 'faults.json'
BACK = {'retired hurt', 'retired not out'}              # he may bat again, and no wicket falls
NOT_TAKEN = BACK | {'retired out'}
QUOTA = {'ODI': 60, 'T20': 24}


def totals(inn):
    """Runs, wickets, legal balls and men who couldn't bat, counted from the balls."""
    r = w = b = 0
    for o in inn.get('overs', []):
        for x in o['deliveries']:
            r += x['runs']['total']
            w += sum(k['kind'] not in BACK for k in x.get('wickets', []))
            b += not {'wides', 'noballs'} & set(x.get('extras', {}))
    r += inn.get('penalty_runs', {}).get('pre', 0) + inn.get('penalty_runs', {}).get('post', 0)
    return r, w, b, len(inn.get('absent_hurt', []))


def check(d, ours=False):
    """[(kind, what)] for one match in Cricsheet's layout. ours: one of our own Afghanistan files, which name only the men who batted, bowled or were in."""
    i, out = d['info'], []
    say = lambda kind, what: out.append((kind, what))
    teams, o, days = i['teams'], i.get('outcome', {}), [str(x) for x in i['dates']]
    kind = {'Test': 'TEST', 'MDM': 'TEST', 'ODI': 'ODI', 'ODM': 'ODI'}.get(i.get('match_type'), 'T20')
    squads = i.get('players', {})
    if len(set(teams)) != 2: say('sides', f'{teams}')
    if days != sorted(set(days)) or (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days > (12 if kind == 'TEST' else 2): say('dates', ' '.join(days))
    if days[0] > date.today().isoformat(): say('dates', f'{days[0]} is still to come')
    y = str(i.get('season', ''))[:4]
    if y.isdigit() and not 0 <= int(days[0][:4]) - int(y) <= 1: say('season', f'{days[0]} in the season of {i["season"]}')
    for t in (o.get('winner'), o.get('eliminator'), o.get('bowl_out'), i.get('toss', {}).get('winner')):
        if t and t not in teams: say('sides', f'{t} did not play')
    if set(squads) - set(teams): say('sides', f'men of {set(squads) - set(teams)}')
    both = set(squads.get(teams[0], [])) & set(squads.get(teams[1], []))
    if both: say('both sides', ', '.join(sorted(both)))
    for t, men in squads.items():
        if len(set(men)) != len(men): say('squad', f'{t} names a man twice')
        if not ours and not 11 <= len(men) <= 13: say('squad', f'{t}: {len(men)} men')
    ids = Counter(i.get('registry', {}).get('people', {}).get(n) for men in squads.values() for n in men)
    if any(k and v > 1 for k, v in ids.items()): say('squad', f'one ID for two men: {[k for k, v in ids.items() if v > 1]}')

    main, T = [x for x in d.get('innings', []) if not x.get('super_over')], defaultdict(int)
    if len(main) > (4 if kind == 'TEST' else 2): say('innings', f'{len(main)} innings')
    done = []
    for n, inn in enumerate(main, 1):
        bat = inn['team']
        other = next((t for t in teams if t != bat), '')
        if bat not in teams:
            say('sides', f'{bat} bat')
            continue
        r, w, b, absent = totals(inn)
        T[bat] += r
        done.append((bat, r, w, b, absent, inn))
        where = f'innings {n}, {bat} {r}/{w}'
        gone, bowled, last, numbers = set(), Counter(), None, []
        declared = {x['over'] for x in inn.get('miscounted_overs', [])} if isinstance(inn.get('miscounted_overs'), list) else {int(k) for k in inn.get('miscounted_overs', {})}
        for ov in inn.get('overs', []):
            numbers.append(ov['over'])
            legal, bowlers = 0, Counter(x['bowler'] for x in ov['deliveries'])
            for x in ov['deliveries']:
                e, q = x.get('extras', {}), x['runs']
                if q['batter'] + q['extras'] != q['total'] or sum(e.values()) != q['extras']: say('runs', f'{where}, over {ov["over"] + 1}: {q} {e}')
                if x['batter'] == x['non_striker']: say('batter', f'{where}, over {ov["over"] + 1}: {x["batter"]} at both ends')
                if {x['batter'], x['non_striker']} & gone:
                    who = ({x['batter'], x['non_striker']} & gone).pop()
                    say('out twice', f'{where}: {who} bats on after he was out')
                    gone.discard(who)
                for m, t in ((x['batter'], bat), (x['non_striker'], bat), (x['bowler'], other)):
                    if squads.get(t) and m not in squads[t] and not (ours and m.startswith('Unknown ')): say('wrong side', f'{where}: {m} is not one of {t}')
                for k in x.get('wickets', []):
                    if k['kind'] not in BACK:
                        if k['player_out'] in gone: say('out twice', f'{where}: {k["player_out"]}')
                        gone.add(k['player_out'])
                    if k['kind'] not in BACK and k['player_out'] not in (x['batter'], x['non_striker']) and k['kind'] not in ('timed out', 'retired out'):
                        say('batter', f'{where}: {k["player_out"]} out ({k["kind"]}) without being in')
                if 'wides' in e and (q['batter'] or 'noballs' in e): say('runs', f'{where}, over {ov["over"] + 1}: runs off the bat from a wide')
                ok = not {'wides', 'noballs'} & set(e)
                legal += ok
                bowled[x['bowler']] += ok
            if legal > 6 and i.get('balls_per_over', 6) == 6 and ov['over'] not in declared: say('long over', f'{where}, over {ov["over"] + 1}: {legal} balls')
            if set(bowlers) == {last}: say('two overs running', f'{where}, over {ov["over"] + 1}: {last}')
            last = next(iter(bowlers)) if len(bowlers) == 1 else None
        if numbers != list(range(len(numbers))): say('overs', f'{where}: an over is missing or twice')
        if w > 10: say('wickets', where)
        limit = i.get('overs')
        if kind != 'TEST' and limit:
            if len(numbers) > limit: say('overs', f'{where}: {len(numbers)} overs of {limit}')
            for m, k in bowled.items():
                if k > -(-limit // 5) * 6 + len(declared): say('quota', f'{where}: {m} bowls {k} balls')
        t = inn.get('target', {})
        if t.get('runs') and n > 1:
            need = (done[0][1] if kind != 'TEST' else sum(x[1] * (-1 if x[0] == bat else 1) for x in done[:-1])) + 1
            if t['runs'] != need and not o.get('method') and (kind == 'TEST' or t.get('overs') == limit): say('target', f'{where}: set {t["runs"]}, but the innings before it make it {need}')
    out += result(o, done, kind, teams)
    return list(dict.fromkeys(out))


def result(o, done, kind, teams):
    """Does the result follow from the innings?"""
    if o.get('method') == 'Awarded' or not done: return []
    by, won, T = o.get('by', {}), o.get('winner'), defaultdict(int)
    for bat, r, *_ in done: T[bat] += r
    a, b = teams
    if won:
        lost, lead, rain = b if won == a else a, T[won] - T[b if won == a else a], o.get('method')
        said = f'{won} won by {by}, but it is {", ".join(f"{x[0]} {x[1]}/{x[2]}" for x in done)}'
        if kind != 'TEST' and len(done) < 2: return [('result', said)]
        chased = done[-1][0] == won
        if 'innings' in by: return [('result', said)] if lead != by.get('runs') or len(done) != 3 else []
        if rain and 'wickets' not in by: return []                                                  # ahead of the target when rain ended it: won by runs, batting second
        if rain: return [('result', said)] if not chased or 10 - done[-1][2] - done[-1][4] != by['wickets'] else []
        if 'runs' in by: return [('result', said)] if chased or lead != by['runs'] else []
        if 'wickets' in by: return [('result', said)] if not chased or lead <= 0 or 10 - done[-1][2] - done[-1][4] != by['wickets'] else []
        return []
    if o.get('result') == 'tie': return [] if T[a] == T[b] or o.get('method') else [('result', f'a tie, but {dict(T)}')]
    if o.get('result') == 'draw':
        return [('result', f'drawn, but {[x[:3] for x in done]}')] if len(done) == 4 and (done[3][2] == 10 or T[done[3][0]] > T[done[2][0]]) else []
    if kind != 'TEST' and len(done) == 2 and (done[1][1] > done[0][1] or done[1][2] + done[1][4] == 10):       # a side bowled out, or past the other: that is a result
        return [('result', f'no result, but {[x[:3] for x in done]}')]
    return []


class Across:
    """What takes more than one match to see: a match on file twice, or dated outside its series."""

    def __init__(self):
        self.seen, self.series, self.numbers = {}, defaultdict(list), defaultdict(list)

    def add(self, comp, stem, d):
        i, balls = d['info'], [(x['batter'], x['bowler'], x['runs']['total']) for q in d.get('innings', []) for o in q.get('overs', []) for x in o['deliveries']]
        out, day = [], str(i['dates'][0])
        for key in ([('balls', hash(tuple(balls)))] if len(balls) > 30 else []) + [('day', comp, day, *sorted(i['teams']), *(str((i.get('event') or {}).get(k)) for k in ('match_number', 'stage') if isinstance(i.get('event'), dict)))]:
            if key in self.seen: out.append(('twice', f'the same as {self.seen[key]} ({key[0]})'))
            self.seen.setdefault(key, f'{comp} {stem}')
        event = i.get('event') or {}
        self.series[comp, event.get('name', '') if isinstance(event, dict) else event, str(i.get('season')), *([] if comp not in ('Tests', 'ODIs', 'T20Is') else sorted(i['teams']))].append((day, stem))
        if i.get('match_type_number'): self.numbers[comp].append((i['match_type_number'], day, stem))
        return out

    def end(self):
        out = []
        for (comp, name, *_), rows in self.series.items():
            rows.sort()
            if name:
                for (a, _), (b, s) in zip(rows, rows[1:]):
                    if (date.fromisoformat(b) - date.fromisoformat(a)).days > 75: out.append((comp, s, 'outside the series', f'{name}: {b}, the one before {a}'))
        for comp, rows in self.numbers.items():
            rows.sort()
            for k, n in Counter(r[0] for r in rows).items():
                if n > 1: out.append((comp, '/'.join(r[2] for r in rows if r[0] == k), 'number', f'No. {k} on {n} matches'))
            for j in range(3, len(rows) - 3):
                near = sorted(r[1] for r in rows[j - 3:j] + rows[j + 1:j + 4])
                off = min(abs((date.fromisoformat(rows[j][1]) - date.fromisoformat(near[k])).days) for k in (0, -1))
                if not near[0] <= rows[j][1] <= near[-1] and off > 21: out.append((comp, rows[j][2], 'number', f'No. {rows[j][0]} on {rows[j][1]}, its neighbours {near[0]} to {near[-1]}'))
        return out


class Sweep:
    """Fed one match at a time; `new()` has the faults nobody has looked at."""

    def __init__(self):
        self.across, self.found = Across(), []

    def add(self, comp, stem, d):
        if d['info'].get('gender') == 'male':
            try:
                seen = check(d, stem.startswith('sup_')) + self.across.add(comp, stem, d)
            except Exception as e:                              # a file so odd that the checks trip over it is a fault too, and mustn't stop the refresh
                seen = [('unreadable', repr(e))]
            self.found += [(comp, stem, k, w) for k, w in seen]

    def all(self):
        return self.found + self.across.end()

    def new(self):
        known = {(f['match'], f['kind']) for f in json.loads(LIST.read_text(encoding='utf-8'))['known']}
        return [f for f in self.all() if (f[1], f[2]) not in known]


def words(new):
    """For the weekly summary."""
    if not new: return 'Match files: nothing new that can\u2019t be true.'
    lines = [f'- {comp} {stem}, {kind}: {what}' for comp, stem, kind, what in new[:20]]
    return '\n'.join([f'{len(new)} thing{"s" * (len(new) > 1)} in the match files can\u2019t be true. Put right what is proven in `data/matches/put_right.json`, list the rest in `data/matches/faults.json`:', '', *lines, *([f'- and {len(new) - 20} more'] if len(new) > 20 else [])])


if __name__ == '__main__':
    import sys
    from refresh_all import ARCHIVES, matches
    raw, S = Path(sys.argv[1]), Sweep()
    for name, file in ARCHIVES.items():
        for stem, d in matches(raw / file):
            S.add(name, stem, d)
    for f in S.all() if '--all' in sys.argv else S.new():
        print(*f, sep=' | ')
