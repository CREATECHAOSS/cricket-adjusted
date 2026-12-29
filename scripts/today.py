"""On This Day: the best that cricket has from each date of the year, for today/ and the home page.

    python scripts/today.py            # after great_build.py; refresh_all.py runs it. About ten seconds

Nothing is worked out afresh: every story comes from a file another page is drawn from, and the rules below only choose. A second program
(test_today.py) reads each sentence back and looks its facts up in the scorecards.

WHAT CAN BE SAID. Files give the day a match began. A Test, and any one-day match not shown to have been over in a day, only "began on this day". A
match "happened" on a day only where Cricsheet lists that one date and no other. Runs and wickets in a Test are never put on a day.

THE RULES. Each story has a rank among its kind, times what the kind weighs; the lowest score leads.
  match      its place by swing among its format in The Greatest Matches: Tests and ODIs x3, T20Is x6, IPL x8. (At first Tests x1 and ODIs x2,
             which let in matches with hardly more swing than usual.) Other leagues aren't told.
             Tied Tests and those won by a run or a wicket before ball data count as 10
  final      World Cup 1, T20 World Cup 2, World Test Championship 4, Champions Trophy 8, IPL 15, Asia Cup 20
  innings    a batter's or a bowler's match, by runs better than par on a normal pitch: Tests x1, ODIs x2
  record     highest score and best figures when made, two years in or later: 1 if it still stands, else 12
  first      the first men's Test, ODI, T20I and IPL match: 1
  career     a man's first or last match, by his place in Match Winners: Tests x4, ODIs x8. Last: only if he hasn't played for three years
  collapse   its place among The Collapse Files: x6
  ball       the famous balls of The Turning Points: 3; Dates of over a day left out
A match is told once, but a famous ball may join its final. After the lead, a kind already used counts double, then three times. At most 5 stories, none scoring over 500: a thin date says less.

Writes data/today/01.json to 12.json: {"days": {"29": [[year, kind, headline, sentences, page, words of the link], ...]}, "n": {"29": [matches, first year]}}
       data/today/all-01.json to all-12.json, loaded only for a birthday: {"29": [[year, format, first side, second side, how it ended], ...]}
"""
from collections import defaultdict
import csv
from datetime import date as Date
import io
import json
from pathlib import Path
import re
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packed  # noqa: E402
from cricsheet_io import matches as read_matches  # noqa: E402
from every_ball import FILES, FULL_MEMBERS, OURS, root  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
D, OUT = ROOT / 'data', ROOT / 'data' / 'today'
MOST, WORST = 5, 500
ONE = dict(TEST='Test', ODI='ODI', T20I='T20I', IPL='IPL match')
AN = dict(TEST='a Test', ODI='an ODI', T20I='a T20I', IPL='an IPL match')
WEIGH = dict(TEST=1, ODI=2, T20I=4, IPL=8)
SWING = dict(TEST=3, ODI=3, T20I=6, IPL=8)
CUPS = (('T20 World Cup', 2), ('World Test Championship', 4), ('World Cup', 1), ('Champions Trophy', 8), ('Asia Cup', 20), ('IPL', 15))
# World Cup finals that The Greatest Matches doesn't have (before ball data, and 2007): the scorecards have the matches, and the full Kaggle table names them as finals
FINALS = {'1975-06-21': 65049, '1979-06-23': 65063, '1983-06-25': 65090, '1987-11-08': 65117, '1992-03-25': 65156, '1996-03-17': 65192, '1999-06-20': 65234, '2007-04-28': 247507}
LEAGUE = dict(BBL='Big Bash', PSL='Pakistan Super League', CPL='Caribbean Premier League', NTB='T20 Blast', SMA='Syed Mushtaq Ali Trophy', SAT='SA20', ILT='ILT20',
              MLC='Major League Cricket', BPL='Bangladesh Premier League', LPL='Lanka Premier League')


def load(name):
    return packed.load(D / name)


def table(z, name):
    with zipfile.ZipFile(D / 'baselines' / f'{z}.zip') as f:
        return list(csv.DictReader(io.TextIOWrapper(f.open(name), encoding='utf-8')))


def heads(comp):
    """What every Cricsheet match of a competition says before its first ball."""
    out = {}
    with zipfile.ZipFile(root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip')) as z:
        for n in z.namelist():
            if n.endswith('.json'):
                with z.open(n) as f:
                    t = f.read(24000)
                    while b'"innings"' not in t:
                        more = f.read(24000)
                        if not more:
                            break
                        t += more
                i = json.loads(t[:t.index(b'"innings"')].rstrip().rstrip(b',') + b'}')['info']
                if i.get('gender') == 'male':
                    out[n[:-5]] = i
    if comp in ('ODI', 'T20I'):                                # and the Afghanistan matches it withholds, from our own file
        key = lambda i, slip=0: (Date.fromisoformat(i['dates'][0]).toordinal() + slip, *sorted(i['teams']))
        seen = {key(i, k) for i in out.values() for k in (-1, 0, 1)}
        out.update({n: d['info'] for n, d in read_matches(OURS.with_name(FILES[comp]), supplemental=False) if key(d['info']) not in seen})
    return out


def ended(i):
    o = i.get('outcome', {})
    if 'winner' in o:
        by = o.get('by', {})
        how = 'an innings and ' if 'innings' in by else ''
        for k in ('runs', 'wickets'):
            if k in by:
                return f'{o["winner"]} won by {how}{by[k]} {k if by[k] != 1 else k[:-1]}'
        return f'{o["winner"]} won'
    if o.get('eliminator') or o.get('bowl_out'):
        return f'Tied; {o.get("eliminator") or o.get("bowl_out")} won the tie-break'
    return {'tie': 'Tied', 'draw': 'Match drawn'}.get(o.get('result'), 'No result')


def tidy(s):
    return re.sub(r'\s*\((?!England won on b).*?\)', '', s or '').replace('Match tied', 'Tied').replace('by 1 innings', 'by an innings').strip()


class Files:
    def __init__(self):
        self.test, self.odi = load('tests/hist_tests_box.json'), load('white-ball/hist_odi_box.json')
        self.great = load('greatest-matches/index.json')
        self.head = {c: heads(c) for c in ('ODI', 'T20I', 'IPL')}
        self.oneday = {(i['dates'][0], *sorted(i['teams'])) for n, i in self.head['ODI'].items() if len(i['dates']) == 1 and n[:4] != 'sup_'}      # our own file gives a first day only
        self.odi_end = {(r['Match Date'], *sorted((r['Team1 Name'], r['Team2 Name']))): tidy(r['Match Result Text']) for r in table('kaggle_odis', 'odi_Matches_Data.csv')}
        for i in self.head['ODI'].values():
            self.odi_end.setdefault((i['dates'][0], *sorted(i['teams'])), ended(i))
        self.last = max(self.great['last'], max(m[0] for m in self.test['matches']))
        slugs = defaultdict(list)
        for r in json.loads((D / 'player/index.json').read_text(encoding='utf-8')):
            slugs[r[0]].append(r)
        self.slug = {k: v[0] for k, v in slugs.items() if len(v) == 1}

    def man(self, name, year, other):
        """His Player File, if only one man has the name and was playing that year."""
        r = self.slug.get(name)
        return (f'player/#{r[1]}', f'{name}’s Player File') if r and r[3] <= int(year) <= r[4] else other


def on(fmt, date, a, b, F):
    """'an ODI on this day', or the most that is known."""
    return f'{AN[fmt]} on this day' if fmt in ('T20I', 'IPL') or fmt == 'ODI' and (date, *sorted((a, b))) in F.oneday else f'{AN[fmt]} that began on this day'


def place(ground, city=''):
    return f'{ground}, {city}' if city and city not in ground else ground


def full_stop(s):
    return f' {s}.' if s and s != 'No result' else ''


def matches(F):
    g = F.great
    N = g['names']
    rank, seen = {}, defaultdict(int)
    for r in sorted(g['rows'], key=lambda r: -r[10]):
        c = r[1].split('-')[0]
        kind = c if c in WEIGH else 'other'
        seen[kind] += 1
        rank[r[1]] = seen[kind]
    of = dict(seen)
    for r in g['rows']:
        c, i = r[1].split('-', 1)
        a, b, ev, rnd = N['team'][r[3]], N['team'][r[4]], N['event'][r[8]], N['round'][r[9]]
        end = re.sub(r'^([01]) won', lambda m: f'{(a, b)[int(m[1])]} won', r[6])
        won, how = (a, b)[r[5]] if r[5] < 2 else None, end.split(' won by ')[-1]
        fmt = c if c in WEIGH else None
        long = fmt in F.head and len(F.head[fmt][i]['dates']) > 1   # a one-day match that took more than a day
        when = f'{AN[fmt]} that began on this day' if fmt == 'TEST' or long else f'{AN[fmt]} on this day' if fmt else f'a {LEAGUE[c]} match'
        ground, ev = N['ground'][r[7]], re.sub(r'^(.+) (\d{4})(–\d\d)?$', lambda m: f'{r[2][:4] if m[3] else m[2]} {m[1]}', ev)
        link = (f'greatest-matches/?m={r[1]}', 'Both sides’ chances, ball by ball')
        key = (r[2], *sorted((a, b)))
        cup = next(((k, w) for k, w in CUPS if k in ev and not (k == 'World Cup' and 'T20' in ev)), None) if rnd == 'final' else None
        if cup and won:
            said = f'{won} beat {b if won == a else a} by {how} at {ground} in the {ev} final'
            yield cup[1], key, r[2], 'final', f'{won} win the {cup[0]}', said + (', a Test that began on this day.' if fmt == 'TEST' else ', which began on this day.' if long else '.'), *link
        elif cup and 'won the tie-break' in end:
            won = end.split('; ')[1].split(' won')[0]
            yield cup[1], key, r[2], 'final', f'{won} win the {cup[0]} on a tie-break', f'{a} and {b} finished level at {ground} in the {ev} final. {won} won the tie-break.', *link
        if not fmt:
            continue                                            # other leagues: their dates aren't checked here, and none would get near the line
        swing = f' The chances swung {r[10] / 100:.1f} times as much as in an average {ONE[fmt]}: No. {rank[r[1]]:,} of {of[fmt]:,}.'
        if won:
            pct = f'{r[11] / 10:.0f}'
            low = f' {won} had been down to {"an" if pct in ("8", "11", "18") else "a"} {pct}% chance.' if 5 <= r[11] < 250 else f' {won} had been down to less than a 1% chance.' if r[11] < 5 else ''
            head, say = f'{won} win by {how}', f'{won} beat {b if won == a else a} by {how} at {ground} in {when}.'
        else:
            low, head = '', f'{a} and {b} {"tie" if "Tied" in end else "draw"}'
            say = f'{a} and {b} {"tied" if "Tied" in end else "drew"} at {ground} in {when}.' + (f' {end.split("; ")[1]}.' if '; ' in end else '')
        yield rank[r[1]] * SWING[fmt], key, r[2], 'match', head, say + low + swing, *link
    for date, a, b, ground, end in g['old']:
        link = ('greatest-matches/', 'The Greatest Matches')
        if end == 'Tied':
            yield 2, (date, *sorted((a, b))), date, 'match', f'{a} and {b} tie', f'{a} and {b} tied at {ground} in a Test that began on this day. Only two Tests have ever been tied.', *link
        elif re.search(r'by 1 (run|wicket)$', end):
            won, how = end.split(' won by ')
            yield 10, (date, *sorted((a, b))), date, 'match', f'{won} win by {how}', f'{won} beat {b if won == a else a} by {how} at {ground} in a Test that began on this day.', *link
    for r in table('kaggle_odis', 'odi_Matches_Data.csv'):
        if FINALS.get(r['Match Date']) == int(r['Match ID']):
            a, b = r['Team1 Name'], r['Team2 Name']
            won, how = tidy(r['Match Result Text']).split(' won by ')
            yield 1, (r['Match Date'], *sorted((a, b))), r['Match Date'], 'final', f'{won} win the World Cup', \
                f'{won} beat {b if won == a else a} by {how} at {r["Match Venue (Stadium)"]} in the {r["Match Date"][:4]} World Cup final{"" if (r["Match Date"], *sorted((a, b))) in F.oneday else ", which began on this day"}.', 'sides/', 'The Greatest Sides'


def innings(F):
    for fmt, box in (('TEST', F.test), ('ODI', F.odi)):
        M = [dict(zip(box['match_cols'], m)) for m in box['matches']]
        T, P = box['teams'], box['players']
        start = min(m['year'] for m in M)
        for kind in ('bat', 'bowl'):
            rows = [dict(zip(box[f'{kind}_cols'], r)) for r in box[kind]]
            for r in rows:
                if kind == 'bat':
                    r['say'] = r['sc'] if fmt == 'TEST' else f'{r["runs"]}{"" if r["outs"] else "*"}'
                    r['best'] = (max(map(int, re.findall(r'\d+', r['say'])), default=0),)
                else:
                    r['say'] = r['fig'] if fmt == 'TEST' else f'{r["wkts"]}/{r["conc"]}'
                    r['best'] = max((int(w), -int(c)) for w, c in re.findall(r'(\d+)/(\d+)', r['say'])) if '/' in r['say'] else (0, 0)
            record, best, now = {}, (0, 0), None
            for i in sorted(range(len(rows)), key=lambda i: (M[rows[i]['m']]['date'], [-x for x in rows[i]['best']])):
                if rows[i]['best'] > best:
                    best, now = rows[i]['best'], i
                    if M[rows[i]['m']]['year'] >= start + 2:
                        record[i] = 12
            record[now] = 1
            order = sorted(range(len(rows)), key=lambda i: (-(rows[i]['pni'] or 0), rows[i]['m'], rows[i]['p']))
            for n, i in enumerate(order, 1):
                r = rows[i]
                score = n * WEIGH[fmt]
                if (score > WORST or r['imp'] <= 0) and i not in record:
                    continue
                m, who, t, o = M[r['m']], P[r['p']], T[r['t']], T[r['o']]
                a, b = T[m['t1']], T[m['t2']]
                ground = place(m['ground'], m.get('city', ''))
                did = 'made' if kind == 'bat' else 'took'
                say = f'{who} {did} {r["say"].replace(" & ", " and ")} for {t} against {o} at {ground} in {on(fmt, m["date"], a, b, F)}'
                end = full_stop(tidy(m['result']) if fmt == 'TEST' else F.odi_end.get((m['date'], *sorted((a, b)))))
                worth = f', about {round(r["imp"]):,} runs better than par for that match.' if round(r['imp']) > 1 else '.'
                key, link = (m['date'], *sorted((a, b))), F.man(who, m['date'][:4], ('tests/', 'Test cricket') if fmt == 'TEST' else ('white-ball/', 'ODIs'))
                show = r['say'] if fmt == 'TEST' or kind == 'bowl' else f'{r["say"]} in an ODI'
                head = f'{who} {"makes" if kind == "bat" else "takes"} {show.replace(" & ", " and ")}'
                yield score, key, m['date'], kind, head, say + worth + end, *link
                if i in record:
                    what = 'highest score' if kind == 'bat' else 'best bowling in an innings'
                    much = best[0] if i == now else r['best'][0]
                    fig = f'{r["best"][0]}/{-r["best"][1]}' if kind == 'bowl' else much
                    tale = f' The {fig} is still the {what} in men’s {ONE[fmt]}s.' if i == now else f' The {fig} was then the {what} in men’s {ONE[fmt]}s.'
                    yield record[i], key, m['date'], 'record', head, say + '.' + tale + end, 'records/', 'The Record Book'


def careers(F):
    """First and last matches, from the elevens: a man who neither batted nor bowled still played."""
    W = load('wins/players.json')
    names = {**dict(zip(F.odi['player_ids'], F.odi['players'])), **dict(zip(F.test['player_ids'], F.test['players']))}
    for fmt, code, z, name, col, box, times in (('TEST', 't', 'kaggle_tests', 'test_Matches_Data.csv', 'Match Start Date', F.test, 4), ('ODI', 'o', 'kaggle_odis', 'odi_Matches_Data.csv', 'Match Date', F.odi, 8)):
        M = {r['Match ID']: r for r in table(z, name)}
        spans = {}
        for r in table('wins_field', 'wins_field.csv'):
            if r['fmt'] == code and r['match'] in M:
                m = M[r['match']]
                spans.setdefault(f'k:{r["player"]}', []).append((m[col], m[f'Team{r["side"]} Name'], m[f'Team{3 - int(r["side"])} Name'], place(m['Match Venue (Stadium)'], m.get('Match Venue (City)', '') if fmt == 'TEST' else '')))
        later = defaultdict(str)
        for kind in ('bat', 'bowl'):
            c = box[f'{kind}_cols']
            for r in box[kind]:
                p = box['player_ids'][r[c.index('p')]]
                later[p] = max(later[p], box['matches'][r[c.index('m')]][0])
        worth = best_men(W, fmt)
        for n, p in enumerate(worth[:WORST // times], 1):
            if p not in spans or p not in names:
                continue
            all_, who = sorted(spans[p]), names[p]
            for what, (d, t, o, ground), ok in (('first', all_[0], True), ('last', all_[-1], max(all_[-1][0], later[p]) == all_[-1][0] and int(all_[-1][0][:4]) < int(F.last[:4]) - 3)):
                if not ok:
                    continue
                when, link = on(fmt, d, t, o, F), F.man(who, d[:4], ('wins/', 'Match Winners'))
                began = 'began on this day' if 'began' in when else 'was on this day'
                yield n * times, (d, *sorted((t, o))), d, what, f'{who}’s {what} {ONE[fmt]}', \
                    f'{who}’s {what} {ONE[fmt]} {began}, for {t} against {o} at {ground}. He is No. {n} in Match Winners for {ONE[fmt]}s.', *link


def best_men(W, fmt):
    """Ids by matches won above a stand-in, most first."""
    rows = [(p[0], dict(zip(W['cols'], p[3][fmt]))) for p in W['players'] if fmt in p[3]]
    return [p for p, c in sorted(rows, key=lambda r: (-(r[1]['bat'] + r[1]['bowl']), r[0]))]


def collapses(F):
    page, big = load('collapse/page.json'), load('collapse/innings.json')
    link = ('collapse/', 'The Collapse Files')
    for n, c in enumerate(sorted((c for c in big if c['comp'] in WEIGH), key=lambda c: c['odds']), 1):
        a, z = c['falls'][c['first']], c['falls'][c['first'] + c['n'] - 1]
        yield n * 6, (c['date'], *sorted((c['side'], c['opp']))), c['date'], 'collapse', f'{c["side"]} lose {c["n"]} wickets for {c["runs"]} run{"" if c["runs"] == 1 else "s"}', \
            f'{c["side"]} lost {c["n"]} wickets for {c["runs"]} run{"" if c["runs"] == 1 else "s"} in {c["balls"]} balls against {c["opp"]} at {c["venue"]}, in {on(c["comp"], c["date"], c["side"], c["opp"], F)}. They were all out for {c["total"]}.' \
            if len(c['falls']) == 10 else '', *link
    for n, (date, side, opp, total, *_, r0, w0, r1, w1, _) in enumerate(page['worst'], 1):
        yield n * 6, (date, *sorted((side, opp))), date, 'collapse', f'{side} lose {w1 - w0} wickets for {r1 - r0} run{"" if r1 - r0 == 1 else "s"}', \
            f'{side} went from {r0} for {w0} to {f"{r1} all out" if w1 == 10 else f"{r1} for {w1}"} against {opp} in a Test that began on this day.', *link


def balls(F):
    page, B = load('turning/page.json'), load('turning/balls.json')
    famous = {f['i']: f for f in page['famous']}
    for i, r in enumerate(B['rows']):
        fx = B['fx'][r[0]]
        a, b = B['teams'][fx['a']], B['teams'][fx['b']]
        key = (fx['d'], *sorted((a, b)))
        if i in famous:
            f = famous[i]
            link = (f'turning/#{r[0]}-{r[2]}-{r[3]}-' + re.sub(r'\s+', '_', r[5]), 'The Turning Points')
            fmt = next(c for c in ('ODI', 'T20I') for h in F.head[c].values() if h['dates'][0] == fx['d'] and set(h['teams']) == {a, b})
            days = len(next(h for h in F.head[fmt].values() if h['dates'][0] == fx['d'] and set(h['teams']) == {a, b})['dates'])
            if days == 1:
                yield 3, (*key, 'ball'), fx['d'], 'ball', f['t'], f'{a} v {b}, the World Cup {fx["r"].lower().replace(" ", "-")}. {f["s"]}'.replace('the World Cup', f'the {"T20 " if fmt == "T20I" else ""}World Cup'), *link


def firsts(F):
    m = dict(zip(F.test['match_cols'], F.test['matches'][0]))
    T = F.test['teams']
    yield 1, (m['date'], *sorted((T[m['t1']], T[m['t2']]))), m['date'], 'start', 'The first Test', f'The first men’s Test, {T[m["t1"]]} against {T[m["t2"]]}, began on this day at {m["ground"]}. {m["result"]}.', 'museum/', 'The Long Room'
    m, T = dict(zip(F.odi['match_cols'], min(F.odi['matches']))), F.odi['teams']
    a, b = T[m['t1']], T[m['t2']]
    yield 1, (m['date'], *sorted((T[m['t1']], T[m['t2']]))), m['date'], 'start', 'The first one-day international', f'The first men’s ODI, {a} against {b}, began on this day at {m["ground"]}.' + full_stop(F.odi_end[(m['date'], *sorted((a, b)))]), 'white-ball/', 'ODIs'
    for c, h, page in (('T20I', 'The first T20 international', 'T20Is'), ('IPL', 'The first IPL match', 'The IPL')):
        i = min(F.head[c].values(), key=lambda i: i['dates'][0])
        a, b = i['teams']
        yield 1, (i['dates'][0], *sorted((a, b))), i['dates'][0], 'start', h, f'The first men’s {ONE[c]} was on this day: {a} against {b} at {i["venue"]}. {ended(i)}.', 'white-ball/', page


def choose(stories):
    """The lead and up to four more."""
    left, out, used, told = sorted(stories, key=lambda s: (s[0], s[2], s[4])), [], defaultdict(int), set()
    group = lambda k: {'bat': 'innings', 'bowl': 'innings', 'last': 'career', 'first': 'career'}.get(k, k)
    while left and len(out) < MOST:
        left = [s for s in left if s[1] not in told and s[0] * (1 + used[group(s[3])]) <= WORST]
        if not left:
            break
        s = min(left, key=lambda s: (s[0] * (1 + used[group(s[3])]), s[2], s[4]))
        out.append(s)
        told.add(s[1])
        used[group(s[3])] += 1
    return out


def every(F):
    """Every match by the date it began: men's Tests, ODIs, T20Is between full members, and the IPL."""
    out = [(m[0], 'Test', F.test['teams'][m[2]], F.test['teams'][m[3]], tidy(m[8])) for m in F.test['matches']]
    for m in F.odi['matches']:
        a, b = F.odi['teams'][m[2]], F.odi['teams'][m[3]]
        out.append((m[0], 'ODI', a, b, F.odi_end.get((m[0], *sorted((a, b))), '')))
    for c in ('T20I', 'IPL'):
        out += [(i['dates'][0], c, *i['teams'], ended(i)) for i in F.head[c].values() if c == 'IPL' or set(i['teams']) <= FULL_MEMBERS]
    return sorted(set(out))


def write(name, d):
    (OUT / f'{name}.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')


def main():
    F = Files()
    days = defaultdict(list)
    for make in (matches, innings, careers, collapses, balls, firsts):
        for s in make(F):
            if s[0] <= WORST and s[5]:
                days[s[2][5:]].append(s)
    all_ = defaultdict(list)
    for m in every(F):
        all_[m[0][5:]].append([int(m[0][:4]), *m[1:]])
    OUT.mkdir(parents=True, exist_ok=True)
    shown, n = {d: choose(s) for d, s in days.items()}, 0
    for i in range(1, 13):
        k = f'{i:02d}'
        mine = sorted(d for d in all_ if d[:2] == k)
        write(k, dict(days={d[3:]: [[int(s[2][:4]), s[3], *(w.replace("'", '’') for w in s[4:6]), *s[6:]] for s in shown[d]] for d in mine if shown.get(d)}, n={d[3:]: [len(all_[d]), all_[d][0][0]] for d in mine}))
        write(f'all-{k}', {d[3:]: all_[d] for d in mine})
        n += sum(len(shown.get(d, [])) for d in mine)
    write('through', dict(last=F.last, stories=n, days=sum(bool(v) for v in shown.values())))
    print(f'{n} stories on {sum(bool(v) for v in shown.values())} dates; matches on {len(all_)}')


if __name__ == '__main__':
    main()
