"""One list of who is who, data/players/who_is_who.json, for every script that needs to know which man an ID is.

    named        the 55 men the scorecards leave without a name (scripts/unnamed.py): {scorecard ID: name, side, sources}
    moved        IDs that hold somebody else's matches: in `side`'s matches (between `from` and `to`, where given) the man is really `is`
    unsettled    IDs that may be two men, where what we hold can't say. They are left as one
    one_man      IDs that look like two men and are one
    scorecards   {Cricsheet ID: scorecard ID} for men whose figures alone don't join them
    alone        made-up IDs of our Afghanistan files (x and seven letters) that somebody has looked at and that need no entry above
    names        {ID: one name} for men the source calls two things, such as Yousuf Youhana, who became Mohammad Yousuf
    also         {name in the ball-by-ball: the site's ID} for men whose scorecards have another name (MG Bevan, Michael Bevan)

right_ids(match) puts a match from Cricsheet, or from the frozen Afghanistan files, right as it is read. cricsheet_io.matches() and every_ball.build() call it, so
whatever is made from them has it already. A script that opens the archives itself must call it too, unless it only reads names.
suspects() and clashes() look for IDs that are two men and aren't on the list yet: scripts/degrees_data.py runs them every week, and its test fails if they find one.
"""
from collections import defaultdict
from datetime import date
from functools import lru_cache
import json
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / 'data' / 'players' / 'who_is_who.json'
FULL_MEMBERS = {'Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan', 'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe'}
MIXED = {'ICC World XI', 'Asia XI', 'Africa XI', 'World XI'}


@lru_cache
def load():
    return json.loads(FILE.read_text(encoding='utf-8'))


@lru_cache
def moves():
    out = defaultdict(list)
    for m in load()['moved']:
        out[m['id']].append(m)
    return dict(out)


def right_ids(d):
    """The match with each man under his own ID. Two men of one name and ID in one match: the one who moves is given his side after his name."""
    i, M, ONE = d['info'], moves(), load()['names']
    people = i.get('registry', {}).get('people', {})
    for old, his in list(people.items()):
        new = ONE.get(his)
        if new and old != new and new not in people:        # unless his namesake is in the match under it
            people[new] = people.pop(old)
            for side, men in i.get('players', {}).items():
                if old in men:
                    men[men.index(old)] = new
                    _rename(d, side, old, new)
    if M.keys().isdisjoint(people.values()):
        return d
    day, squads, was = str(i['dates'][0]), i.get('players', {}), dict(people)
    for side, men in squads.items():
        for k, name in enumerate(men):
            for m in M.get(was.get(name), ()):
                if m['side'] != side or not m.get('from', '') <= day <= m.get('to', '9999'):
                    continue
                if any(name in other for t, other in squads.items() if t != side):
                    old, name = name, f'{name} ({side})'
                    men[k] = name
                    _rename(d, side, old, name)
                people[name] = m['is']
    return d


def _rename(d, side, old, new):
    swap = lambda x, k: x.get(k) == old and x.__setitem__(k, new)
    for inn in d.get('innings', []):
        bats = inn['team'] == side
        for ov in inn.get('overs', []):
            for b in ov['deliveries']:
                for k in ('batter', 'non_striker') if bats else ('bowler',):
                    swap(b, k)
                for w in b.get('wickets', []):
                    if bats:
                        swap(w, 'player_out')
                    else:
                        for f in w.get('fielders', []):
                            swap(f, 'name')


def spells(rows):
    """{ID: the countries he played for in order, as [side, first day, last day]}, from (day, side, IDs) in order of day"""
    out = defaultdict(list)
    for day, side, ids in rows:
        if side not in MIXED:
            for p in ids:
                if out[p] and out[p][-1][0] == side:
                    out[p][-1][2] = day
                else:
                    out[p].append([side, day, day])
    return out


def looks_like_two(runs):
    """He goes back to the first country after playing for the second, or turns up for a side that isn't a full member within two and a half years (the ICC asks for three)."""
    if len(runs) > len({t for t, *_ in runs}):
        return True
    years = lambda a, b: (date.fromisoformat(b) - date.fromisoformat(a)).days / 365.25  # noqa: E731
    return any(b[1] > '2010' and b[0] not in FULL_MEMBERS and years(a[2], b[1]) < 2.5 for a, b in zip(runs, runs[1:]))


def clashes(rows):
    """IDs in two places at once: {ID: (day, side, other side)}. rows: (first day, last day, side, IDs) from internationals and leagues."""
    seen, out = defaultdict(list), {}
    for a, b, side, ids in rows:
        for p in ids:
            seen[p].append((a, b, side))
    for p, x in seen.items():
        x.sort()
        for one, two in zip(x, x[1:]):
            if one[2] != two[2] and two[0] <= one[1]:
                out.setdefault(p, (two[0], one[2], two[2]))
    return out


def cleared():
    """IDs somebody has looked at and left as one man"""
    d = load()
    return set(d['one_man']) | set(d['unsettled'])
