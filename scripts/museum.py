"""The Long Room (museum/): what stands in each room of the Test museum, and every word on its labels.

    python scripts/museum.py        # after hist_tests.py and globe.py; standard library only, a few seconds

Reads data/tests/hist_tests_box.json and hist_tests_careers.json (every men's Test since 1877, from scorecards), data/globe/globe.json (who was
at home, who won) and data/galaxy/players.json (who has a star to link to). Nothing here is typed in by hand: no name, date or figure.

THE ROOMS    A room holds WALL years, counted from the year of its first Test. It closes early if no Test is played for GAP years, and the gap
             becomes a dark passage to the next room.
THE EXHIBITS The same ten in every room, each picked by one rule (see exhibits()), so a reader can walk through and see them change. The eleventh is
             the room's own: from MEASURES, the one in which the room stands furthest from the other rooms (own_measures()).
THE HALL     Records of RECORDS that belong to one man or match alone and have stood for STOOD years. The roof is set at second place, so a column
             comes through it by as much as the record is ahead.
A SERIES     Tests between the same two sides with the same host, each starting within SERIES_GAP days of the one before.

Writes data/museum/museum.json (rooms, exhibits, labels, links and the numbers the 3D page draws from) and data/museum/walls.json (one row for each
Test and each player, for the two long walls). build.py prints the labels into the page; assets/museum-core.js places everything.
"""
import json
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import mean, pstdev
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from globe import winner  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'museum'
WALL, GAP, SERIES_GAP, STOOD, MIN_INNS, MIN_WKTS = 25, 5, 60, 15, 20, 50
MONTHS = 'January February March April May June July August September October November December'.split()
DRAW, HOME, AWAY, NEUTRAL, TIE = range(5)
# What the eleventh exhibit can be: the thing on show, its name, its unit, and a sentence for the label.
MEASURES = {
    'ducks': ('Ducks', 'in 100 innings', 'One wooden duck for each batter in 100 who was out for nothing.'),
    'draws': ('The hourglass', '% drawn', 'The sand still in the top is the share of Tests that ran out of time.'),
    'trunks': ('The luggage', '% won by the visitors', 'One trunk for each Test in 100 that the visiting side won.'),
    'dial': ('The dial', 'runs an over', 'The needle shows how many runs six balls cost.'),
    'raised': ('Raised bats', 'hundreds in 10 Tests', 'One bat in the air for each hundred made in ten Tests.'),
    'dominoes': ('Fifty stumps', '% won by an innings', 'The stumps lying flat are the share of Tests won by an innings.'),
    'candle': ('The candle', 'overs a Test', 'The candle is a centimetre tall for each over in an average Test.'),
    'caps': ('First caps', 'new players in 10 Tests', 'One cap for each new player in ten Tests.'),
}


def day(d):
    return f'{d.day} {MONTHS[d.month - 1]} {d.year}'


def count(n, one, many=None):
    return f'{n:,} {one if n == 1 else many or one + "s"}'


def listed(words):
    return words[0] if len(words) == 1 else ', '.join(words[:-1]) + ' and ' + words[-1] if words else ''


def scores(sc):
    """'27 & 14*' -> [(27, False), (14, True)]"""
    return [(int(m[1]), bool(m[2])) for m in re.finditer(r'(\d+)(\*?)', sc or '')]


def fold(name):
    """The galaxy page's address for a player (GalaxyCore.load)."""
    import unicodedata
    plain = ''.join(c for c in unicodedata.normalize('NFD', name) if not '\u0300' <= c <= '\u036f').lower()
    return re.sub(r'[^a-z0-9]+', '-', plain).strip('-')


class Book:
    """The scorecards, with what the museum asks of them."""

    def __init__(self, box, careers, globe, galaxy):
        self.names, self.ids, self.teams = box['players'], box['player_ids'], box['teams']
        self.matches = [dict(zip(box['match_cols'], m)) for m in box['matches']]
        placed = {m[1]: m for m in globe['matches']}
        for i, m in enumerate(self.matches):
            if m['test_no'] in placed:
                _, _, ground, _, _, won, home, _, _ = placed[m['test_no']]
            else:                                                                    # a ground not yet in data/globe/grounds.csv: nobody is at home
                ground, home, won = None, -1, winner(m['result'], [self.teams[m['t1']], self.teams[m['t2']]])
                won = [m['t1'], m['t2']][won] if won >= 0 else won
            m.update(i=i, day=date.fromisoformat(m['date']), home=home, won=won, globe='' if ground is None else globe['grounds'][ground]['id'])
            m['kind'] = {-1: DRAW, -2: TIE}.get(won, NEUTRAL if home < 0 else HOME if won == home else AWAY)
            m['place'] = m['ground'] if not m['city'] or m['city'] in m['ground'] else f"{m['ground']}, {m['city']}"
            m['said'] = m['result'].replace('by 1 innings', 'by an innings')
        assert all(a['day'] <= b['day'] for a, b in zip(self.matches, self.matches[1:]))
        self.bat = [dict(zip(box['bat_cols'], r)) for r in box['bat']]
        self.bowl = [dict(zip(box['bowl_cols'], r)) for r in box['bowl']]
        cols = careers['rows']['all']['cols']
        self.careers = [{k: v or 0 if k in ('inns', 'runs', 'outs', 'c100', 'conceded', 'wkts') else v for k, v in zip(cols, r)} for r in careers['rows']['all']['data']]
        self.first, self.side, self.played = {}, {}, defaultdict(set)
        for r in sorted(self.bat + self.bowl, key=lambda r: r['m']):
            self.first.setdefault(r['p'], r['m'])
            self.side.setdefault(r['p'], r['t'])
            self.played[r['p']].add(r['m'])
        self.star = self.stars(galaxy)
        self.missing = len(box['meta']['checks']['added_test_numbers_missing'])      # Tests in neither source
        self.series()

    @staticmethod
    def stars(galaxy):
        out, taken = {}, set()
        at = {c: i for i, c in enumerate(galaxy['cols'])}
        for p in sorted(galaxy['players'], key=lambda p: -p[at['tests']]):
            s = fold(p[at['name']])
            if s in taken:
                s += f"-{p[at['first']]}"
            while s in taken:
                s += 'x'
            taken.add(s)
            out[p[at['id']]] = s
        return out

    def series(self):
        last, self.of = {}, {}
        self.tests_in = defaultdict(list)
        for m in self.matches:
            key = (frozenset((m['t1'], m['t2'])), m['home'])
            before = last.get(key)
            m['series'] = before['series'] if before and (m['day'] - before['day']).days <= SERIES_GAP else m['i']
            last[key] = m
            self.tests_in[m['series']].append(m)

    def person(self, p):
        """Where to read more about a player."""
        s = self.star.get(self.ids[p])
        return [f'../galaxy/?star={s}', f'{self.names[p]} in The Galaxy'] if s else ['../tests/#ht-greatest', 'The greatest performances']


# ---- the rooms --------------------------------------------------------------------------------------------------------

def split(matches):
    """[[match, ...], ...]: one list for each room."""
    rooms = []
    for m in matches:
        if not rooms or m['year'] >= rooms[-1][0]['year'] + WALL or (m['day'] - rooms[-1][-1]['day']).days > GAP * 365.25:
            rooms.append([])
        rooms[-1].append(m)
    return rooms


def measures(book, matches):
    inside = {m['i'] for m in matches}
    bats = [s for r in book.bat if r['m'] in inside for s in scores(r['sc'])]
    balls = [(r['conc'], r['balls']) for r in book.bowl if r['m'] in inside and r['balls']]
    hosted = [m for m in matches if m['home'] >= 0]
    n = len(matches)
    return {
        'ducks': 100 * sum(s == (0, False) for s in bats) / len(bats),
        'draws': 100 * sum(m['kind'] == DRAW for m in matches) / n,
        'trunks': 100 * sum(m['kind'] == AWAY for m in hosted) / max(1, len(hosted)),
        'dial': 6 * sum(c for c, _ in balls) / sum(b for _, b in balls),
        'raised': 10 * sum(s[0] >= 100 for s in bats) / n,
        'dominoes': 100 * sum('inning' in m['result'] for m in matches) / n,
        'candle': sum(b for _, b in balls) / 6 / n,
        'caps': 10 * sum(m in inside for m in book.first.values()) / n,
    }


def own_measures(table):
    """{room: measure}: the largest distance from the other rooms' average, in standard deviations, takes its pair first; none is used twice."""
    far = []
    for k in MEASURES:
        spread = pstdev(t[k] for t in table) or 1
        for i, t in enumerate(table):
            rest = [x[k] for j, x in enumerate(table) if j != i] or [t[k]]
            far.append((-abs(t[k] - mean(rest)) / spread, i, k))
    out = {}
    for _, i, k in sorted(far):
        if i not in out and k not in out.values():
            out[i] = k
    return out


def exhibits(book, rooms, n, table, own):
    """The eleven things in room n, in the order the page lists them. v holds what the 3D page draws."""
    matches = rooms[n]
    inside = {m['i'] for m in matches}
    bat, bowl = ([r for r in rows if r['m'] in inside] for rows in (book.bat, book.bowl))
    names, teams, at = book.names, book.teams, book.matches
    out = []

    def show(id, title, label, facts, link, **v):
        out.append(dict(id=id, title=title, label=label, facts=[[a, str(b)] for a, b in facts], link=link, v=v))

    # 1. The bat: runs off the bat for each wicket that fell
    level = [sum(r['runs'] for r in book.bat if r['m'] in k) / sum(r['outs'] for r in book.bat if r['m'] in k) for k in ({m['i'] for m in room} for room in rooms)]
    here = level[n]
    facts = [('A wicket cost here', f'{here:.1f} runs')] + ([('In the room before', f'{level[n - 1]:.1f}')] if n else []) + [
        ('Shortest bat', f'{min(level):.1f}, {years(rooms[level.index(min(level))])}'), ('Tallest bat', f'{max(level):.1f}, {years(rooms[level.index(max(level))])}')]
    show('bat', f'A bat {here / 10:.2f} metres tall', f'Ten centimetres for every run a wicket cost. In these years it was {here:.1f}. The marks on the post beside it are the bats in the other rooms.',
         facts, ['../tests/#alltime', 'Averages allowing for the era'], level=round(here, 2), others=[round(x, 2) for x in level])

    # 2. The closest finish, by runs
    close = min((m for m in matches if margin(m) is not None), key=lambda m: (margin(m), m['i']), default=None)
    if close:
        gap, sides = margin(close), ' v '.join(teams[t] for t in sorted((close['t1'], close['t2']), key=lambda t: t != close['home']))
        label = (f"{sides}, {close['place']}, {day(close['day'])}: a tie. The scales are level." if not gap else
                 f"{sides}, {close['place']}, {day(close['day'])}. {close['said']}. The beam drops one degree for each run.")
        wickets = sum(m['result'].endswith('by 1 wicket') for m in matches)
        show('scales', 'Closest finish: ' + ('a tie' if not gap else count(gap, 'run')), label,
             [('Result', close['said']), ('Closest by wickets', count(wickets, 'win') + ' by one wicket')], [f"../globe/#{close['globe']}".rstrip('#'), 'The ground on the globe'], gap=gap)

    # 3. The floor: who played whom
    met, caps = Counter(tuple(sorted((m['t1'], m['t2']))) for m in matches), Counter(t for m in matches for t in (m['t1'], m['t2']))
    before = {t for m in at if m['i'] < matches[0]['i'] for t in (m['t1'], m['t2'])}
    order = sorted(caps, key=lambda t: (-caps[t], teams[t]))
    new = [t for t in order if t not in before]
    top = sorted(met.items(), key=lambda x: (-x[1], x[0]))
    pair = lambda k: f'{teams[k[0]]} and {teams[k[1]]}'
    label = f"{count(len(order), 'side')}, joined by a line for each pair that met. A thicker line means more Tests. {pair(top[0][0])} met most, {count(top[0][1], 'time')}." + (
        f" New in this room: {listed([teams[t] for t in new])}." if new and n else '')
    show('floor', 'Who played whom', label, [(pair(k), count(c, 'Test')) for k, c in top[:5]], ['../globe/', 'Follow the tours on the globe'],
         sides=[[teams[t], caps[t], int(t in new)] for t in order], pairs=[[order.index(a), order.index(b), c] for (a, b), c in top])

    # 4. The balls: most wickets by one bowler in a Test
    best = min(bowl, key=lambda r: (-r['wkts'], r['conc'], r['m']))
    m = at[best['m']]
    hauls = [[int(x) for x in s.split('/')] for s in best['fig'].split(' & ')]
    show('balls', f"Best bowling: {best['wkts']} for {best['conc']}", f"{names[best['p']]} for {teams[best['t']]} against {teams[best['o']]}, {m['place']}, {day(m['day'])}. Nobody took more in a Test in these years. "
         f"A ball hangs for each, {'a ring to an innings' if len(hauls) > 1 else 'all in one innings'}.",
         [('Figures', best['fig'].replace(' & ', ' and ')), ('Result', m['said'])], book.person(best['p']), rings=[h[0] for h in hauls])

    # 5 and 6. The statues: the batter and the bowler whose work was worth most
    for id, rows, word in (('batter', bat, 'batting'), ('bowler', bowl, 'bowling')):
        worth, mine = Counter(), defaultdict(list)
        for r in rows:
            worth[r['p']] += r['pni']
            mine[r['p']].append(r)
        (p, w), (q, x) = sorted(worth.items(), key=lambda t: (-t[1], t[0]))[:2]
        them = mine[p]
        if id == 'batter':
            runs, outs = sum(r['runs'] for r in them), sum(r['outs'] for r in them)
            facts = [('Tests here', len(them)), ('Runs', f'{runs:,}'), ('Average', f'{runs / outs:.2f}' if outs else 'never out')]
        else:
            conc, wkts = sum(r['conc'] for r in them), sum(r['wkts'] for r in them)
            facts = [('Tests here', len(them)), ('Wickets', wkts), ('Average', f'{conc / wkts:.2f}')]
        show(id, f'The {id}: {names[p]}', f"In {count(len(them), 'Test')} in this room, {names[p]}’s {word} for {teams[them[-1]['t']]} was worth {round(w):,} runs more than average, set against everyone else in the same matches on a normal pitch. Nobody else’s was worth as much.",
             facts + [('Next', f'{names[q]}, {round(x):,}')], book.person(p), worth=round(w))

    # 7. The tower: most runs by one batter in a series
    made = Counter()
    for r in bat:
        made[at[r['m']]['series'], r['p']] += r['runs']
    # A series that began in one room and ended in the next counts here only for its Tests here.
    (s, p), runs = min(made.items(), key=lambda t: (-t[1], t[0]))
    mine = sorted((r for r in bat if r['p'] == p and at[r['m']]['series'] == s), key=lambda r: r['m'])
    tests = [m for m in book.tests_in[s] if m['i'] in inside]
    show('tower', f'A tower of {runs:,} runs', f"{names[p]} made {runs:,} runs for {teams[mine[0]['t']]} against {teams[mine[0]['o']]} in the {count(len(tests), 'Test')} that began between {day(tests[0]['day'])} and {day(tests[-1]['day'])}. "
         f"No one made more in a series in this room. One brick is one run, and the colour changes with each Test.",
         [(day(at[r['m']]['day']), r['sc'].replace(' & ', ' and ')) for r in mine], book.person(p), tests=[r['runs'] for r in mine])

    # 8. The room's own
    k = own[n]
    name, unit, says = MEASURES[k]
    rest = mean(t[k] for i, t in enumerate(table) if i != n) if len(table) > 1 else table[n][k]
    fine = lambda v: f'{v:.0f}' if k == 'candle' else f'{v:.1f}'
    join = lambda v: fine(v) + (unit if unit[0] == '%' else ' ' + unit)
    show('own', name, f"{says} Here it was {join(table[n][k])}; the other rooms average {fine(rest)}{'%' if unit[0] == '%' else ''}.",
         [(years(room), join(t[k])) for room, t in zip(rooms, table)], ['../globe/', 'More about home and away'] if k in ('draws', 'trunks', 'dominoes') else ['../galaxy/', 'Every player with ten Tests, in The Galaxy'] if k == 'caps' else ['../tests/#alltime', 'How the game has changed'],
         what=k, value=round(table[n][k], 2), rest=round(rest, 2))

    # 9. The scoreboard: the highest innings
    hs, out_, r = max(((s[0], s[1], r) for r in bat for s in scores(r['sc'])), key=lambda t: (t[0], t[1], -t[2]['m']))
    m = at[r['m']]
    show('board', f"Highest score: {hs}{'*' if out_ else ''}", f"{names[r['p']]} for {teams[r['t']]} against {teams[r['o']]}, {m['place']}, {day(m['day'])}. Nobody made more in an innings in these years." + (' The star means not out.' if out_ else ''),
         [('Result', m['said'])], book.person(r['p']), score=f"{hs}{'*' if out_ else ''}", name=names[r['p']], side=f"{teams[r['t']]} v {teams[r['o']]}", year=m['year'])

    # 10 and 11. The two long walls, a metre for each year
    came = [p for p, i in book.first.items() if i in inside]
    big = min(came, key=lambda p: (-len(book.played[p]), book.first[p]))
    show('stars', count(len(came), 'star'), f'One for each player whose first Test was in this room, by year. A bigger star went on to play more Tests: the biggest is {names[big]}, with {len(book.played[big])}. Tap one to see who it is.',
         [('First Tests', f'{len(came):,}'), ('Played only one', f'{sum(len(book.played[p]) == 1 for p in came):,}')], ['../galaxy/', 'Every player with ten Tests, in The Galaxy'])
    kinds = Counter(m['kind'] for m in matches)
    show('studs', count(len(matches), 'stud'), 'One for each Test, a column to a year. Gold: the home side won. Blue: the visitors won. White: a draw.' + (' Red: a tie.' if kinds[TIE] else '') + (' Grey: won on neutral ground.' if kinds[NEUTRAL] else '') + ' Tap one to see which Test it is.',
         [(w, kinds[k]) for w, k in (('Home wins', HOME), ('Away wins', AWAY), ('Draws', DRAW), ('Ties', TIE), ('Won on neutral ground', NEUTRAL)) if kinds[k]], ['../globe/', 'Every Test on the globe'])
    return out


def margin(m):
    """Runs between the sides at the end; 0 for a tie; None if the Test was drawn or won by wickets or an innings."""
    if m['kind'] == TIE:
        return 0
    x = re.search(r'won by (\d+) runs?$', m['result'])
    return int(x[1]) if x else None


def years(matches):
    a, b = matches[0]['year'], matches[-1]['year']
    return f'{a}–{b}' if a != b else str(a)


# ---- the hall ---------------------------------------------------------------------------------------------------------

def records(book):
    """[(what, unit, [(value, who, extra, date it was set, link), ...] best first, True if less is better)]"""
    at, names, teams = book.matches, book.names, book.teams
    number = {pid: i for i, pid in enumerate(book.ids)}
    end = lambda c: at[max(book.played[number[c['id']]])]['day']
    begin = lambda c: at[min(book.played[number[c['id']]])]['day']
    who = lambda c: (c['name'], listed([t for t in c['teams'] if t != 'ICC World XI']), end(c), book.person(number[c['id']]))
    runs, wkts, tons = Counter(), Counter(), Counter()
    for r in book.bat:
        runs[at[r['m']]['series'], r['p']] += r['runs']
        tons[at[r['m']]['series'], r['p']] += sum(s[0] >= 100 for s in scores(r['sc']))
    for r in book.bowl:
        wkts[at[r['m']]['series'], r['p']] += r['wkts']

    def in_series(c):
        out = []
        for (s, p), v in c.items():
            tests = book.tests_in[s]
            sides = {tests[0]['t1'], tests[0]['t2']} - {book.side[p]}
            out.append((v, names[p], f"against {teams[min(sides)]}, {count(len(tests), 'Test')}", tests[-1]['day'], book.person(p)))
        return out

    def in_test(rows, value):
        return [(value(r), names[r['p']], f"for {teams[r['t']]} against {teams[r['o']]}, {at[r['m']]['place']}", at[r['m']]['day'], book.person(r['p'])) for r in rows]

    def wins(pattern):
        out = []
        for m in at:
            x = re.search(pattern, m['result'])
            if x:
                other = m['t1'] if m['won'] == m['t2'] else m['t2']
                out.append((int(x[1]), teams[m['won']], f"against {teams[other]}, {m['place']}", m['day'], [f"../globe/#{m['globe']}".rstrip('#'), 'The ground on the globe']))
        return out
    c = book.careers
    span = [((end(x) - begin(x)).days, *who(x)) for x in c]
    out = [
        ('Batting average', f'at least {MIN_INNS} innings', [(x['runs'] / x['outs'], *who(x)) for x in c if x['inns'] >= MIN_INNS and x['outs']], False),
        ('Bowling average', f'at least {MIN_WKTS} wickets', [(x['conceded'] / x['wkts'], *who(x)) for x in c if x['wkts'] >= MIN_WKTS], True),
        ('Runs in a career', '', [(x['runs'], *who(x)) for x in c], False),
        ('Wickets in a career', '', [(x['wkts'], *who(x)) for x in c], False),
        ('Tests played', '', [(x['tests'], *who(x)) for x in c], False),
        ('Hundreds in a career', '', [(x['c100'], *who(x)) for x in c], False),
        ('Longest career', 'days from first Test to last', span, False),
        ('Runs in a series', '', in_series(runs), False),
        ('Wickets in a series', '', in_series(wkts), False),
        ('Hundreds in a series', '', in_series(tons), False),
        ('Highest score', '', in_test(book.bat, lambda r: max([s[0] for s in scores(r['sc'])], default=0)), False),
        ('Runs in a Test', '', in_test(book.bat, lambda r: r['runs']), False),
        ('Wickets in a Test', '', in_test(book.bowl, lambda r: r['wkts']), False),
        ('Biggest win by an innings', 'runs', wins(r'won by (?:an|1|\d+) innings and (\d+) runs?$'), False),
        ('Biggest win by runs', 'runs', wins(r'won by (\d+) runs?$'), False),
    ]
    return [(what, unit, sorted(rows, key=lambda r: (r[0] if less else -r[0], r[3])), less) for what, unit, rows, less in out]


def hall(book):
    """The records that belong to one alone and have stood for STOOD years, the oldest first."""
    today, out = book.matches[-1]['day'], []
    for what, unit, rows, less in records(book):
        (a, who, extra, set_, link), (b, second, *_) = rows[0], rows[1]
        if a == b or (set_.year + STOOD, set_.month, set_.day) > (today.year, today.month, today.day):
            continue
        say = (lambda v: f'{v:.2f}') if isinstance(a, float) else (lambda v: f'{v:,}')
        lead = (b / a if less else a / b) - 1
        whole = today.year - set_.year - ((today.month, today.day) < (set_.month, set_.day))
        year, level = f'{set_.year}', len({r[1] for r in rows if r[0] == b})            # how many share second place
        second = f'{second} with {say(b)}' if level == 1 else f'{say(b)}, shared by {level}'
        out.append((set_, dict(
            id=re.sub(r'[^a-z]+', '-', what.lower()), title=f'{what}: {say(a)}',
            label=f"{who}, {extra}. {'Nobody has been lower' if less else 'Nobody has passed it'} since {day(set_)}. {'Second is' if level == 1 else 'Second place is'} {second}, so the column stands {100 * lead:.0f}% clear of the roof.",
            facts=[['Record', say(a) + (f' ({unit})' if unit else '')], ['Second', second.replace(' with ', ', ')], ['Has stood for', count(whole, 'year')]],
            link=link, v=dict(what=what, value=say(a), who=who, lead=round(lead, 4), year=year))))
    return [x for _, x in sorted(out, key=lambda x: (x[0], x[1]['id']))]


# ---- everything -------------------------------------------------------------------------------------------------------

def build(book):
    rooms = split(book.matches)
    table = [measures(book, r) for r in rooms]
    own, out, walls, gaps = own_measures(table), [], [], []
    for n, matches in enumerate(rooms):
        inside, start = {m['i'] for m in matches}, matches[0]['year']
        if n and (matches[0]['day'] - rooms[n - 1][-1]['day']).days > GAP * 365.25:
            a, b = rooms[n - 1][-1]['day'], matches[0]['day']
            empty = [y for y in range(a.year, b.year + 1) if not any(m['year'] == y for m in book.matches)]
            gaps.append(dict(id=f'gap-{a.year}', before=n, days=(b - a).days, title=f'{(b - a).days:,} days', years=empty,
                             label=f'No Test began between {day(a)} and {day(b)}. There is a lamp here for each of the {len(empty)} years without one, {empty[0]} to {empty[-1]}. None is lit.'))
        players = [p for p, i in sorted(book.first.items(), key=lambda x: (x[1], x[0])) if i in inside]
        sides = {t for m in matches for t in (m['t1'], m['t2'])}
        out.append(dict(id=str(start), years=years(matches), start=start, tests=len(matches), sides=len(sides), debuts=len(players),
                        first=day(matches[0]['day']), last=day(matches[-1]['day']), exhibits=exhibits(book, rooms, n, table, own)))
        walls.append(dict(tests=[[m['date'], m['t1'], m['t2'], m['kind'], m['place'], m['said']] for m in matches], players=players))
    records_ = hall(book)
    career = {c['id']: c for c in book.careers}
    for w in walls:
        w['players'] = [[book.names[p], book.matches[book.first[p]]['year'], len(book.played[p]), book.side[p], career[book.ids[p]]['runs'], career[book.ids[p]]['wkts'],
                         book.star.get(book.ids[p], '')] for p in w['players']]
    meta = dict(script='scripts/museum.py', tests=len(book.matches), players=len(book.first), first=book.matches[0]['date'], last=book.matches[-1]['date'], wall=WALL, gap=GAP,
                stood=STOOD, series_gap=SERIES_GAP, measures=len(MEASURES), missing=book.missing)
    return dict(meta=meta, rooms=out, gaps=gaps, hall=dict(id='hall', records=records_)), dict(teams=book.teams, rooms=walls)


def load():
    read = lambda f: json.loads((ROOT / 'data' / f).read_text(encoding='utf-8'))
    return Book(read('tests/hist_tests_box.json'), read('tests/hist_tests_careers.json'), read('globe/globe.json'), read('galaxy/players.json'))


def main():
    museum, walls = build(load())
    OUT.mkdir(parents=True, exist_ok=True)
    rows = lambda key, items: f'"{key}":[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in items) + '\n]'       # a line each: small diffs
    text = '{' + f'"meta":{json.dumps(museum["meta"], separators=(",", ":"))},\n"gaps":{json.dumps(museum["gaps"], ensure_ascii=False)},\n"hall":' + '{"id":"hall",' + rows('records', museum['hall']['records']) + '},\n"rooms":[\n' + ',\n'.join(
        json.dumps({k: v for k, v in r.items() if k != 'exhibits'}, ensure_ascii=False)[:-1] + ',' + rows('exhibits', r['exhibits']) + '}' for r in museum['rooms']) + '\n]}\n'
    assert json.loads(text) == json.loads(json.dumps(museum))
    (OUT / 'museum.json').write_text(text, encoding='utf-8', newline='\n')
    text = json.dumps(walls['teams'], ensure_ascii=False)
    text = f'{{"teams":{text},\n"rooms":[\n' + ',\n'.join('{' + rows('tests', w['tests']) + ',\n' + rows('players', w['players']) + '}' for w in walls['rooms']) + '\n]}\n'
    assert json.loads(text) == json.loads(json.dumps(walls))
    (OUT / 'walls.json').write_text(text, encoding='utf-8', newline='\n')
    print(f"{len(museum['rooms'])} rooms ({', '.join(r['years'] for r in museum['rooms'])}), {len(museum['gaps'])} passages, {len(museum['hall']['records'])} records in the hall; "
          + ', '.join(f'{f} {(OUT / f).stat().st_size / 1024:.0f} KB' for f in ('museum.json', 'walls.json')))


if __name__ == '__main__':
    main()
