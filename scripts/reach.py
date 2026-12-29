"""Within Reach: the milestones, places and records that men now playing are closest to. After ask_data.py and belt.py; weekly.

    python scripts/heavy.py --need 1.5 scripts/reach.py       # the box scores and Cricsheet's archives -> data/reach/page.json

THE RULES. It is arithmetic; nothing is forecast. Written on 29 December 2026 before the first list, but for two added after seeing it: Quiet (a man who had stopped came top), and the
year before a man's first match on file under Missing.
Matches    every official men's Test, ODI and T20I on file, whoever played. Runs, hundreds and wickets come from the box scores behind the Tests and White-ball pages and from the T20I archive;
           elevens and catches from the full scorecards (data/baselines/wins_field.zip) and from Cricsheet since. A match counts from the day it began. A stumping isn't a catch.
Who        men of the full members who have played that format in the last MONTHS months. Matches means matches he was picked for.
Targets    1. the next round number: every 1,000 runs, 5 hundreds, 50 wickets, 50 catches, 50 matches.
           2. the next place on the world's all-time list, if that is in the first TOP. A man must pass the total, not equal it. Passing the first is the world record.
           3. his side's record, counting only what each man did for that side.
Near       what he still needs, over what he has made a match in his last RECENT matches of that format (all, if he has played fewer; FEWEST at least). Shown up to FAR matches. No rate, no row.
Missing    data/belt/added.json lists, by official number, every match our files lack. Those his side has played since a year before his first on file are matches he may
           have played in.
           Tests and ODIs: a target is shown only if it is further off than that many matches, and marked. If it isn't, he may have reached it already.
           T20Is: any such match leaves him out, for Afghanistan's are nearly all missing. Afghanistan's own men are left out of everything.
           For the same reason T20Is have round numbers only: on the all-time lists too many other men's totals are short.
           Catches: matches we hold without the fielders' names (Afghanistan's, from another source) count as missing.
           Numbers missing since the list was last checked: in Tests and ODIs each counts against every side; in T20Is, where most are between small sides, the page gives a warning.
Just happened    round numbers, first places in the world's TEN and side records reached in the last DAYS days, by men with no missing match. A side record or a place already his doesn't count again.
Quiet      we don't hold retirements, so men who haven't played the format for QUIET months are listed apart.
reach_check.py counts it all again another way.
"""
from bisect import bisect_left
from collections import Counter, defaultdict
import csv
import datetime
import io
import json
from pathlib import Path
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ask_data import every_match, joined  # noqa: E402
from cricsheet_io import FULL_MEMBERS, who_is_who  # noqa: E402
from every_ball import root  # noqa: E402
from number_pictures import PEACH, SOFT, svg, text  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT, OURS = ROOT / 'data/reach', ROOT / 'data/baselines/supplemental'
MONTHS, RECENT, FEWEST, FAR, TOP, TEN, DAYS, QUIET, AWAY = 18, 20, 5, 10, 50, 10, 60, 6, 'Afghanistan'
KINDS = ['runs', 'hundreds', 'wickets', 'catches', 'matches']
ROUND = dict(runs=1000, hundreds=5, wickets=50, catches=50, matches=50)
FILES = dict(TEST='tests_json.zip', ODI='odis_json.zip', T20I='t20s_json.zip')
BOX = dict(TEST='data/tests/hist_tests_box.json', ODI='data/white-ball/hist_odi_box.json')
BOWLER = ('bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket')
read = lambda p: json.loads((ROOT / p).read_text(encoding='utf-8'))


def archive(fmt, after, who):
    """{(day, sides): {man: [side, runs, hundreds, wickets, catches]}} for Cricsheet's matches begun after a day, the days we hold without fielders, and the official numbers held."""
    out, bare, numbers, names = {}, [], {}, {}
    ours = {n for n in zipfile.ZipFile(OURS / FILES[fmt]).namelist()} if (OURS / FILES[fmt]).exists() else set()
    for stem, d in every_match(root() / FILES[fmt]):
        i = d['info']
        if i.get('gender') != 'male' or i.get('match_type') not in ('Test', 'ODI', 'T20') or len(i['teams']) != 2:
            continue
        day, ids = i['dates'][0], i.get('registry', {}).get('people', {})
        if i.get('match_type_number'):
            numbers[i['match_type_number']] = day
        if day <= after:
            continue
        man = lambda n: who.get(ids.get(n, n), 'c:' + ids.get(n, n))
        rows = {}
        for t in i['teams']:
            for n in i.get('players', {}).get(t, []):
                rows[man(n)] = [t, 0, 0, 0, 0]
                names[man(n)] = n
        for inn in d.get('innings', []):
            if inn.get('super_over'):
                continue
            runs = Counter()
            for o in inn.get('overs', []):
                for b in o['deliveries']:
                    runs[b['batter']] += b['runs']['batter']
                    for w in b.get('wickets', []):
                        if w['kind'] in BOWLER and man(b['bowler']) in rows:
                            rows[man(b['bowler'])][3] += 1
                        f = [b['bowler']] if w['kind'] == 'caught and bowled' else [x['name'] for x in w.get('fielders', [])[:1] if 'name' in x and not x.get('substitute')] if w['kind'] == 'caught' else []
                        for n in f:
                            if man(n) in rows:
                                rows[man(n)][4] += 1
            for n, r in runs.items():
                if man(n) in rows:
                    rows[man(n)][1] += r
                    rows[man(n)][2] += r >= 100
        out[day, frozenset(i['teams']), stem] = rows
        if f'{stem}.json' in ours:
            bare.append((day, frozenset(i['teams'])))
    return out, bare, numbers, names


def careers(fmt, who):
    """{man: [(day, side, runs, hundreds, wickets, catches), ...]}, a row a match he was picked for."""
    men, names = defaultdict(list), {}
    if fmt == 'T20I':
        got, bare, numbers, names = archive(fmt, '', who)
    else:
        d = read(BOX[fmt])
        k, z = zipfile.ZipFile(ROOT / f'data/baselines/kaggle_{fmt.lower()}s.zip'), zipfile.ZipFile(ROOT / 'data/baselines/wins_field.zip')
        M = {}
        for r in csv.DictReader(io.TextIOWrapper(k.open(f'{fmt.lower()}_Matches_Data.csv'), encoding='utf-8')):
            M[r['Match ID']] = (r.get('Match Start Date') or r['Match Date'], r['Team1 Name'], r['Team2 Name'])
        names = dict(zip(d['player_ids'], d['players']))
        did = defaultdict(lambda: [0, 0, 0])                                             # the box scores, a man a match
        col = {c: i for i, c in enumerate(d['bat_cols'])}
        for r in d['bat']:
            x = did[d['player_ids'][r[col['p']]], r[col['m']]]
            x[0] += r[col['runs']]
            x[1] += sum(int(''.join(filter(str.isdigit, s)) or 0) >= 100 for s in r[col['sc']].split('&')) if fmt == 'TEST' else r[col['runs']] >= 100
        col = {c: i for i, c in enumerate(d['bowl_cols'])}
        for r in d['bowl']:
            did[d['player_ids'][r[col['p']]], r[col['m']]][2] += r[col['wkts']]
        side = {(d['player_ids'][r[0]], r[1]): d['teams'][r[2]] for r in (*d['bat'], *d['bowl'])}
        on = defaultdict(list)
        for (p, m), x in did.items():
            on[p, d['matches'][m][0]].append((side[p, m], x))
        for r in csv.DictReader(io.TextIOWrapper(z.open('wins_field.csv'), encoding='utf-8')):
            if r['fmt'] == fmt[0].lower():
                day, *t = M[r['match']]
                men['k:' + r['player']].append((day, t[int(r['side']) - 1], int(float(r['ct'] or 0))))
        last = max(day for day, *_ in M.values())
        got, bare, numbers, more = archive(fmt, last, who)
        names = {**more, **names}
        for (day, _, _), rows in got.items():
            for p, (t, *_, c) in rows.items():
                men[p].append((day, t, c))
        full = {}
        for p in {p for p, _ in on} | set(men):
            days = {day: (t, c) for day, t, c in men.get(p, [])}
            for day in {day for q, day in on_days(on, p)}:                               # batted or bowled but not in the eleven: a substitute for a man hurt
                days.setdefault(day, (on[p, day][0][0], 0))
            full[p] = [(day, t, *(sum(x[j] for _, x in on.get((p, day), [])) for j in range(3)), c) for day, (t, c) in sorted(days.items())]
        return full, bare, numbers, names, last
    for (day, _, _), rows in got.items():
        for p, (t, *x) in rows.items():
            men[p].append((day, t, *x))
    return {p: sorted(v) for p, v in men.items()}, bare, numbers, names, ''


memo = {}


def on_days(on, p):
    if id(on) not in memo:
        memo[id(on)] = by = defaultdict(list)
        for q, day in on:
            by[q].append((q, day))
    return memo[id(on)].get(p, [])


def gone(fmt, held, numbers):
    """The matches our files lack, as (day it ended, sides), and how many official numbers since the last check are neither on file nor on the list."""
    book = read('data/belt/added.json')
    near = lambda day: {str(datetime.date.fromisoformat(day) - datetime.timedelta(k)) for k in range(8 if fmt == 'TEST' else 2)}
    out = [(day, frozenset((a, b))) for _, day, a, b, *_ in book['matches'][fmt] if not any((x, frozenset((a, b))) in held for x in near(day))]
    known, top = {m[0] for m in book['matches'][fmt]} | set(numbers), book['checked'][fmt]
    last = max((n for n in numbers if n < top + 1500 and not (fmt == 'T20I' and n == 4931)), default=top)              # 4931 is a slip in the file (belt.py)
    return out, sum(n not in known for n in range(top + 1, last + 1))


def count(rows, side=None):
    r = [x for x in rows if side is None or x[1] == side]
    return [*(sum(x[2 + j] for x in r) for j in range(4)), len(r)]


def main(DAYS=DAYS, to='page'):
    who = {**joined(), **who_is_who()['scorecards']}
    slug = {r['id']: s for f in (ROOT / 'data/player').glob('??.json') for s, r in json.loads(f.read_text(encoding='utf-8')).items()}
    shown = {r['id']: r['n'] for f in (ROOT / 'data/player').glob('??.json') for r in json.loads(f.read_text(encoding='utf-8')).values()}
    men, done, warn, last_days, left, numbers_ = [], [], {}, {}, Counter(), {}
    for fmt in FILES:
        C, bare, numbers, names, cut = careers(fmt, who)
        held = {(x[0], None) for v in C.values() for x in v}
        name = lambda p: shown.get(p) or shown.get(who.get(p.removeprefix('c:'))) or names.get(p, p)
        last = last_days[fmt] = max(v[-1][0] for v in C.values())
        sides_on = pairs_on(fmt, who, cut)
        lost, late = gone(fmt, sides_on, numbers)
        warn[fmt] = late
        total = {p: count(v) for p, v in C.items()}
        A = [sorted(t[j] for t in total.values()) for j in range(5)]
        by_total = [defaultdict(list) for _ in KINDS]
        for p, t in total.items():
            for j in range(5):
                by_total[j][t[j]].append(p)
        best = {}                                                                         # each side's record: (total, men)
        for t in FULL_MEMBERS:
            for p, v in C.items():
                if any(x[1] == t for x in v):
                    for j, n in enumerate(count(v, t)):
                        if n >= best.get((t, j), (1,))[0]:
                            best[t, j] = (n, [*(best[t, j][1] if best.get((t, j), (0,))[0] == n else []), p])
        d = datetime.date.fromisoformat(last)
        y, m = divmod(d.year * 12 + d.month - 1 - MONTHS, 12)
        since, fresh = f'{y}-{m + 1:02d}-{min(d.day, 28):02d}', str(d - datetime.timedelta(DAYS))
        y, m = divmod(d.year * 12 + d.month - 1 - QUIET, 12)
        lately = f'{y}-{m + 1:02d}-{min(d.day, 28):02d}'
        for p, v in C.items():
            t = v[-1][1]
            if v[-1][0] < since or t not in FULL_MEMBERS:
                continue
            if t == AWAY:
                left[fmt, 'Afghanistan'] += 1
                continue
            mine = {x[1] for x in v}
            off = [sum(day >= year_before(next(x[0] for x in v if x[1] in s)) for day, s in L if s & mine) for L in (lost, lost + bare)]
            off = [n + (late if fmt != 'T20I' else 0) for n in off]
            if fmt == 'T20I' and off[0]:
                left[fmt, 'missing'] += 1
                continue
            recent, own = v[-RECENT:], count(v, t)
            if len(recent) < FEWEST:
                continue
            for j, k in enumerate(KINDS):
                now, miss, gain = total[p][j], off[k == 'catches'], [x[2 + j] for x in recent] if j < 4 else [1] * len(recent)
                rate = sum(gain) / len(recent)
                if fmt == 'T20I' and k == 'catches' and miss:
                    continue
                goals = [['round', (now // ROUND[k] + 1) * ROUND[k]]]
                if fmt != 'T20I' and now:
                    i = bisect_left(A[j], now + 1)
                    if i < len(A[j]) and len(A[j]) - i <= TOP:
                        nxt = A[j][i]
                        goals.append(['place', nxt + 1, len(A[j]) - bisect_left(A[j], nxt + 1) + 1, some(name(q) for q in by_total[j][nxt])])
                    n, holders = best[t, j]
                    if p not in holders:
                        goals.append(['side', now + n + 1 - own[j], n, some(name(q) for q in holders)])
                out = []
                for g in goals:
                    need = g[1] - now
                    if rate and need <= FAR * rate:
                        if need > miss * rate or not miss:
                            out.append([g[0], g[1], *g[2:]])
                        else:
                            left[fmt, 'may be there already'] += 1
                if out:
                    men.append([name(p), slug.get(p) or slug.get(who.get(p.removeprefix('c:'))) or 0, t, fmt, k, now, [sum(gain), len(recent)], miss, v[-1][0], int(v[-1][0] < lately), sorted(out, key=lambda g: g[1])])
                # what has just happened
                if miss or late and fmt == 'T20I':
                    continue
                was = upto(v, j, fresh)
                step, run = ROUND[k], was
                for x in v:
                    if x[0] <= fresh:
                        continue
                    a, run = run, run + (x[2 + j] if j < 4 else 1)
                    if run // step > a // step:
                        done.append([x[0], name(p), slug.get(p) or slug.get(who.get(p.removeprefix('c:'))) or 0, t, fmt, k, 'round', run // step * step])
                if fmt == 'T20I' or now == was:
                    continue
                place, sole = len(A[j]) - bisect_left(A[j], now + 1) + 1, best[t, j][1] == [p]
                if place > TEN and not sole:
                    continue
                at = [fresh, *sorted({x[0] for x in v if x[0] > fresh})]                          # his place, and his standing for his side, after each match he has played since
                stood = [(1 + sum(upto(w, j, day) > upto(v, j, day) for w in C.values()), upto(v, j, day, t) > max((upto(w, j, day, t) for q, w in C.items() if q != p), default=0)) for day in at]
                for day, a, b in zip(at[1:], stood, stood[1:]):
                    if b[0] < a[0] and b[0] <= TEN:
                        done.append([day, name(p), slug.get(p) or slug.get(who.get(p.removeprefix('c:'))) or 0, t, fmt, k, 'place', b[0], upto(v, j, day)])
                    if b[1] and not a[1]:
                        done.append([day, name(p), slug.get(p) or slug.get(who.get(p.removeprefix('c:'))) or 0, t, fmt, k, 'side', upto(v, j, day, t)])
        numbers_[fmt] = dict(matches=len(sides_on), missing=len(lost))
    men.sort(key=lambda m: (min(g[1] - m[5] for g in m[10]) * m[6][1] / m[6][0], m[0], m[3], m[4]))
    done.sort(key=lambda r: (r[0], r[1], r[4], r[5], r[6]), reverse=True)
    page = dict(last=max(last_days.values()), lasts=last_days, months=MONTHS, recent=RECENT, far=FAR, top=TOP, quiet=QUIET, days=DAYS, warn=warn, files=numbers_, men=men, done=done)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f'{to}.json').write_text(json.dumps(page, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    print((OUT / f'{to}.json').stat().st_size // 1024, 'KB', len(men), 'rows', len({m[1] or m[0] for m in men}), 'men', Counter(m[3] + ' ' + m[4] for m in men), dict(left), 'warn', warn, numbers_, last_days)
    return page


def some(names):
    """Three names at most, and how many others."""
    n = sorted(names)
    return n if len(n) < 4 else [*n[:2], f'{len(n) - 2} others']


def year_before(day):
    return str(datetime.date.fromisoformat(day) - datetime.timedelta(365))


def upto(v, j, day, side=None):
    return sum(x[2 + j] if j < 4 else 1 for x in v if x[0] <= day and side in (None, x[1]))


def pairs_on(fmt, who, cut):
    """Every (day begun, sides) on file."""
    out = set()
    if fmt != 'T20I':
        with zipfile.ZipFile(ROOT / f'data/baselines/kaggle_{fmt.lower()}s.zip') as z:
            out |= {(r.get('Match Start Date') or r['Match Date'], frozenset((r['Team1 Name'], r['Team2 Name']))) for r in csv.DictReader(io.TextIOWrapper(z.open(f'{fmt.lower()}_Matches_Data.csv'), encoding='utf-8'))}
    return out | {(d['info']['dates'][0], frozenset(d['info']['teams'])) for _, d in every_match(root() / FILES[fmt]) if d['info'].get('gender') == 'male'}


def picture(page):
    """The home page's picture: five men nearest to a round number of runs, each bar nearly at its line."""
    near, seen = [], set()
    for m in page['men']:
        g = next((g for g in m[10] if g[0] == 'round'), None)
        if g and m[4] == 'runs' and not m[9] and m[0] not in seen and len(near) < 5:
            near.append((m[0], m[5], g[1]))
            seen.add(m[0])
    parts = [f'<path d="M800 50V470" stroke="{SOFT}" stroke-width="3" stroke-dasharray="8 8"/>']
    for i, (n, now, at) in enumerate(near):
        y = 60 + 84 * i
        parts += [f'<rect x="60" y="{y + 32}" width="{740 * now / at:.0f}" height="26" rx="5" fill="{PEACH}"/>', text(60, y + 20, n, 26), text(815, y + 54, f'{at:,}', 26)]
    return svg(parts)


if __name__ == '__main__':
    trial = len(sys.argv) > 2                                                            # days and a name: a trial with a longer "just happened"
    P = main(*([int(sys.argv[1]), sys.argv[2]] if trial else []))
    if not trial:
        (ROOT / 'data/home/reach.svg').write_text(picture(P), encoding='utf-8', newline='\n')
