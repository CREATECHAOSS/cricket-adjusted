"""The Player File: everything the other pages say about one man, in one small record.

    python scripts/player_file.py        # build.py does this too, so the file follows every refresh

No figure is worked out here that a page doesn't show: each is copied from that page's own data file (or, for The Selectors and Getting In,
counted the way the page counts it), so the file can't disagree with the page it links to. Who is who comes from player_links.people(). A man
is joined to a figure by ID, by a name nobody shares, or by a career that only he had. Where that isn't certain the fact is left out.

data/player/index.json lists the men for the search box, and data/player/00.json to ff.json hold their records, a few men in each, so a
phone loads one small file for one man. The words are in assets/player-core.js."""
import json
import math
from collections import defaultdict
from pathlib import Path

import player_links
from player_links import NATIONS, ROOT, read

OUT = ROOT / 'data/player'
SHELVES = 256
FMT = {'test': 'TEST', 'odi': 'ODI', 't20i': 'T20I', 'ipl': 'IPL'}
only = lambda rows: rows[0] if len(rows) == 1 else None
surname = lambda n: n.split()[-1].lower()


def shelf(slug):
    """The file a man's record is in; assets/player-core.js has the same sum."""
    h = 0
    for c in slug:
        h = (h * 33 + ord(c)) % 65521
    return f'{h % SHELVES:02x}'


def getting_in(d):
    """Runs a man has coming as he walks in: Settle.play in assets/settle-engine.js, line for line (test_player.py holds the two together)."""
    T, start, top = d['table'], d['meta']['start'], len(d['table']['top'])

    def ahead(place, level, speed):
        slot, down, over, runs, out, stop = 1 if place == 2 else place, place - 2, start[str(place)], [], [], []
        for t in range(top):
            at = over + T['pace'] * t
            o, w = min(int(at), 19), min(int(math.floor(down + T['fall'] * t + .5)), 9)
            late = T['late'][0] if slot >= 8 else T['late'][1] if slot >= 5 else 0
            out.append(math.exp(T['base'] + T['over'][o] + T['slot'][slot] + T['down'][w] + T['top'][t] + T['early'][t] * late + level))
            stop.append(1 if at > 19 else T['cut'][o][w])
            runs.append(T['rpb'][T['kind'][t]][o] * speed)
        x = 0
        for t in reversed(range(top)):
            x = runs[t] + (1 - out[t]) * (1 - stop[t]) * x
        return x
    return ahead


def chosen(men):
    """What the selectors did with him, counted as career() and summary() in assets/selectors-core.js do: {ID: {'ODI-India': [picked, expected, did, free, over, unseen]}}"""
    out, tied = defaultdict(dict), player_links.ties(men)
    for path in sorted((ROOT / 'data/selectors').glob('*-*.json')):
        d, got = json.loads(path.read_text(encoding='utf-8')), defaultdict(lambda: [0, 0, 0, 0, 0, 0])
        for x in d['matches']:
            n, low = x[2], {}
            for k in range(0, len(n), 4):
                if n[k + 1] < 5:
                    low[n[k + 1]] = min(low.get(n[k + 1], 1e9), n[k + 2])
            for k in range(0, len(n), 4):
                g, state = got[n[k]], n[k + 1] // 5
                if state == 0:
                    g[0] += 1; g[1] += n[k + 2]; g[2] += n[k + 3]
                elif state == 2:
                    g[5] += 1
                else:
                    g[3] += 1; g[4] += n[k + 2] > low.get(n[k + 1] % 5, 1e9)
        for i, (k, e, did, free, over, unseen) in got.items():
            pid = tied.get(d['men'][i][1], d['men'][i][1])
            if pid in men:
                out[pid][path.stem] = [k, round(e / k / 10, 2) if k else 0, round(did / k / 10, 2) if k else 0, free, over, unseen]
    return out


def lineups(men):
    """{match on The Greatest Matches: IDs of the men who batted or bowled in it}, for Tests, ODIs, T20Is and the IPL"""
    g = read('greatest-matches/index')
    team, at = g['names']['team'], defaultdict(list)
    for r in g['rows']:
        at[r[0], r[2], frozenset((team[r[3]], team[r[4]]))].append(r[1])
    out = defaultdict(set)
    for file, fmt in (('tests/hist_tests_box', 'TEST'), ('white-ball/hist_odi_box', 'ODI')):
        d = read(file)
        ids = [only(at[fmt, m[0], frozenset((d['teams'][m[2]], d['teams'][m[3]]))]) for m in d['matches']]
        for rows in (d['bat'], d['bowl']):
            for r in rows:
                pid = d['player_ids'][r[0]]
                if ids[r[1]] and pid in men:
                    out[ids[r[1]]].add(pid)
    for fmt in ('T20I', 'IPL'):
        d = read(f'white-ball/wb_ml_{fmt}')
        c = [d['match_cols'].index(k) for k in ('date', 't1', 't2')]
        ids = [only(at['T20', m[c[0]], frozenset((d['teams'][m[c[1]]], d['teams'][m[c[2]]]))]) for m in d['matches']]
        who = {m['formats'][fmt]: k for k, m in men.items() if fmt in m.get('formats', {})}
        for job in ('bat', 'bowl'):
            p, m = d[f'{job}_cols'].index('p'), d[f'{job}_cols'].index('m')
            for r in d[job]:
                pid = who.get(d['players'][r[p]])
                if pid and ids[r[m]]:
                    out[ids[r[m]]].add(pid)
    return g, out


def matches(men, who):
    """His matches with the most drama, and the best single ball he hit and bowled, of the three that moved each match most and the list of the biggest."""
    g, played = lineups(men)
    team, ground, event, rounds = (g['names'][k] for k in ('team', 'ground', 'event', 'round'))
    row = {r[1]: r for r in g['rows']}

    def tell(r):
        text = f'{team[r[3 + int(r[6][0])]]}{r[6][1:]}' if r[6][:2] in ('0 ', '1 ') else r[6]
        what = event[r[8]] + (f' {rounds[r[9]]}' if r[9] else '') if r[8] >= 0 else {'TEST': 'Test', 'ODI': 'ODI', 'T20': 'T20 international'}[r[0]]
        return [r[1], team[r[3]], team[r[4]], r[2], text, what, ground[r[7]]]

    his, out = defaultdict(list), defaultdict(dict)
    for mid, ids in played.items():
        for pid in ids:
            his[pid].append(mid)
    for pid, l in his.items():
        l.sort(key=lambda i: (-row[i][10], i))
        out[pid]['m'] = [len(l), *[[*tell(row[i]), row[i][10]] for i in l[:3]]]
    best = {}

    def ball(job, name, side, r, b):                    # b: [gain, runs, how out, the other man, chance before, after, ball]
        pid = who(name, side, int(r[2][:4]))
        if pid and b[0] > best.get((pid, job), ([0],))[0][0]:
            best[pid, job] = b, r
    for path in sorted((ROOT / 'data/greatest-matches').glob('*-*.json')):
        comp = path.stem.split('-')[0]
        for mid, rec in json.loads(path.read_text(encoding='utf-8')).items():
            r = row[f'{comp}-{mid}']
            of = r[5] if r[5] < 2 else 0 if comp == 'TEST' else 1                    # whose chance the file gives: the winner's
            for at, bat, bowl, runs, extra, how, gone, before, after in rec['big']:
                k = inn = 0
                while at >= k + rec['n'][inn]:
                    k += rec['n'][inn]; inn += 1
                side = rec['s'][inn] if 's' in rec else inn
                if after > before and side == of and runs and not how:
                    ball('bat', bat, team[r[3 + side]], r, [round(after - before, 1), runs, '', bowl, before, after, at])
                if after > before and side != of and how and how != 'run out' and gone == bat:
                    ball('bowl', bowl, team[r[4 - side]], r, [round(after - before, 1), runs, how, bat, before, after, at])
    for (pid, job), (b, r) in best.items():
        out[pid].setdefault('b', {})[job] = [*b, *tell(r)]
    return out


def ratings(men, who):
    """{ID: rows}: [format, 'bat' or 'bowl', rating, low, high, balls], since 2001; and [first, last, average, against his own time] from 1877"""
    out, era = defaultdict(list), defaultdict(dict)
    at = {(fmt, name): k for k, m in men.items() for fmt, name in m.get('formats', {}).items()}
    for fmt, file, cols in (('TEST', 'tests/tests_ridge', ('true_avg', 'ci_low', 'ci_high')), *((f, f'white-ball/wb_ridge_{f}', ('true_raa_100', 'ci_low', 'ci_high')) for f in ('ODI', 'T20I', 'IPL'))):
        for r in read(file)['rows']:
            pid = at.get((fmt, r['name']))
            if pid and not (pid.startswith('c:') and pid != 'c:' + r['id']):
                out[pid].append([fmt, r['role'], *(r[c] for c in cols), r['balls']])
    h = read('tests/hist_tests_careers')['rows']['all']
    career = [dict(zip(h['cols'], r)) for r in h['data']]
    for file, job, k, av in (('tests/alltime_batting', 'bat', 'runs', 'avg'), ('tests/alltime_bowling', 'bowl', 'wkts', 'bowl_avg')):
        by, short = defaultdict(list), defaultdict(list)
        for m in career:
            by[m['first'], m[k], surname(m['name'])].append(m)
            if m['cs']:
                short[m['cs']].append(m)
        for r in read(file)['rows']:                    # the one man who started that year and made exactly those runs, or a name nobody shares
            m = only(by[r['first'], r[k], surname(r['player'])]) or (only(short[r['player']]) if r['player'] not in who.shared else None)
            if m and r['team'] in m['teams'] and m['first'] == r['first'] and m['id'] in men and abs(m[av] - r['avg']) < .015:      # that list lacks a Test or two for 40 men: no second average
                era[m['id']][job] = [r['first'], r['last'], r['avg'], r['adj_avg'], r['mat'], r[k]]
    return out, era


def totals(men):
    """What he made, from the scorecards: {ID: {'TEST': [matches, first, last, runs, average, hundreds or None, wickets, average]}}"""
    out = defaultdict(dict)
    h = read('tests/hist_tests_careers')['rows']['all']
    for r in h['data']:
        m = dict(zip(h['cols'], r))
        out[m['id']]['TEST'] = [m['tests'], m['first'], m['last'], m.get('runs') or 0, m.get('avg'), m.get('wkts') or 0, m.get('bowl_avg')]
    for m in read('white-ball/hist_odi_careers')['rows']:
        out[m['id']]['ODI'] = [m['matches'], m['first'], m['last'], m.get('runs') or 0, m.get('avg'), m.get('wkts') or 0, m.get('bowl_avg')]
    tidy = lambda v: round(v, 2) if isinstance(v, float) else v
    tied = player_links.ties(men)                          # his scorecards may have him under another ID
    return {tied.get(k, k): {f: [tidy(v) for v in r] for f, r in x.items()} for k, x in out.items() if tied.get(k, k) in men}


def build():
    men, _ = player_links.people()
    shorts, fulls, names = defaultdict(list), defaultdict(list), defaultdict(list)
    for k, m in men.items():
        if 'short' in m: shorts[m['short']].append(k)
        if 'full' in m: fulls[m['full']].append(k)
        for n in {m.get('short'), m.get('full')} - {None}: names[n].append(k)

    def who(name, side, year):
        """The man a page calls this, if nobody shares the name and he played for that side about then."""
        k = only(shorts[name]) if name not in who.shared and '(' not in name else None
        m = men.get(k)
        if not m or side in NATIONS and m['sides'] and side not in m['sides'] or m['last'] and year > m['last'] + 8:
            return None
        return k
    who.shared = set(read('players/shared_names'))

    file = {k: dict(n=m.get('full') or m['short'], **({'o': m['short']} if m.get('full') and m.get('short') not in (None, m['full']) else {}), t=sorted(m['sides'])) for k, m in men.items()}
    w, years = read('wins/players'), read('wins/years')
    col, ycol = w['cols'].index, years['cols'].index
    for p, by in zip(w['players'], years['players']):
        f = file[p[0]]
        f['w'] = {fmt: [r[col(c)] for c in ('n', 'first', 'last', 'won', 'bat', 'bowl', 'half')] for fmt, r in p[3].items()}
        sums = defaultdict(float)
        for rows in by.values():
            for r in rows:
                sums[r[ycol('year')]] += r[ycol('bat')] + r[ycol('bowl')]
        run, line = 0, []
        for y in sorted(sums):
            run += sums[y]
            line.append([y, round(run, 1)])
        f['wy'] = line
    for k, x in totals(men).items():
        file[k]['c'] = x
    rated, era = ratings(men, who)
    for k, x in rated.items(): file[k]['r'] = x
    for k, x in era.items(): file[k]['e'] = x
    for k, x in matches(men, who).items(): file[k].update(x)
    for k, x in chosen(men).items(): file[k]['p'] = x

    for g in ('test-bat', 'test-bowl', 'odi-bat', 'odi-bowl'):
        d = read(f'twins/{g}')
        for i, m in enumerate(d['men']):
            if m[0] in men and men[m[0]].get('twin') == f'{g}/{m[0]}' and d['twins']['card'][i]:
                file[m[0]]['tw'] = [g, *[[d['men'][j][0], d['men'][j][1], d['men'][j][2], d['men'][j][3], d['men'][j][4], s] for j, s in d['twins']['card'][i][:3]]]
    records = read('careers/records')['records']
    for fmt in FMT:
        d = read(f'careers/{fmt}') if fmt != 'ipl' else {'men': []}
        his = {name: k for k, m in men.items() for f, name in m.get('careers', []) if f == fmt}
        twice = {m[0] for m in d['men'] if sum(x[0] == m[0] for x in d['men']) > 1}
        for m in d['men']:
            k = his.get(m[0])
            if k is None or m[0] in twice:
                continue
            fan = m[6]
            f = file[k].setdefault('f', {})
            f[FMT[fmt]] = dict(now=m[5][-1], y=m[4], h=m[5], fan=[[q[0], q[2], q[4]] for q in fan], over=m[7], till=m[8], last=m[3], cut=d['meta']['cut'],
                               **({'marks': m[9][:3]} if m[9] and fmt != 't20i' else {}))
            odds = [[r[1], r[2], r[3], o[1]] for r in records if r[0] == fmt and r[1] in ('World', m[1]) for o in r[6] if o[0] == m[0]]
            if odds: f[FMT[fmt]]['rec'] = odds
    book = read('records/records')
    for fmt, d in book['formats'].items():                          # the records he holds, by a full name nobody else has
        for r in d['records']:
            k = only(names[r['who']])
            if k and r['who'] not in who.shared and (fmt == 'ipl' or FMT[fmt] in file[k].get('w', {}) or FMT[fmt] in file[k].get('c', {})):
                file[k].setdefault('rb', []).append([FMT[fmt], r['key'], r['value'], *([r['next'][1]['p'], book['end'][1]] if r.get('next') else [])])
    for g in read('lost-years/lost')['gaps']:
        if g['id'] in men and ('R' in g or 'W' in g):
            file[g['id']].setdefault('l', []).append(dict(a=g['from'], b=g['to'], kind=g['kind'], why=g.get('why', ''), tot=g['tot'][1:], **{j: g[j]['v'] for j in 'RW' if j in g}))
    d = read('settle/settle')
    ahead = getting_in(d)
    for name, side, place, first, last, inns, balls, outs, level, sd, speed in d['players']:
        k = who(name, side, first)
        if k and men[k].get('bats'):
            less = lambda x: round(math.exp(x) - 1, 3)
            file[k]['g'] = [place, inns, less(level), less(level - 1.96 * sd), less(level + 1.96 * sd), round(ahead(place, level, speed), 1), round(ahead(place, 0, d['meta']['speed']), 1)]
    s = read('scout/scout')
    tied = player_links.ties(men)
    for k, m in s['men'].items():
        k = tied.get(k, k)
        if k in men: file[k]['s'] = dict(marked=s['marked'], rows=[r[:6] + r[7:9] for r in m[2]])
    for group, rows in read('grounds/men').items():
        fmt, job = group.split('.')
        for r in rows:
            k = only(names[r[0]])
            if k and r[0] not in who.shared:
                file[k].setdefault('gr', []).append([fmt, job, r[1], r[2], r[3], r[4], r[-2], r[-1]])

    links, slugs, rows = {r[12]: r[:12] for r in player_links.build()}, {}, []
    for k, m in men.items():
        f = file[k]
        if m['file'] in links or set(f) - {'n', 'o', 't', 'm', 'gr'}:
            slugs[m['file']] = k
            f.update(id=k, x=links.get(m['file'], 0))
    for k in slugs.values():                                                           # his twins by their address here
        for t in file[k].get('tw', [])[1:]:
            t[0] = men[t[0]]['file'] if t[0] in men and men[t[0]]['file'] in slugs else 0
    shelves = defaultdict(dict)
    for slug, k in slugs.items():
        f = file[k]
        shelves[shelf(slug)][slug] = f
        got = [r[i] for c in (f.get('w', {}), f.get('c', {})) for r in c.values() for i in (1, 2)]
        weight = sum(r[0] for r in f.get('w', {}).values()) or max([r[5] / 120 for r in f.get('r', [])] or [0])
        rows.append([f['n'], slug, f['t'][0] if len(f['t']) else '', min(got, default=0), max(got, default=0), f.get('o', 0), weight])
    rows.sort(key=lambda r: (-r[6], r[1]))
    return [r[:6] for r in rows], shelves


def write():
    rows, shelves = build()
    OUT.mkdir(parents=True, exist_ok=True)
    pack = lambda d: json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    text = {'index.json': '[' + ',\n'.join(map(pack, rows)) + ']\n'}
    for i in range(SHELVES):
        text[f'{i:02x}.json'] = '{' + ',\n'.join(f'{pack(k)}:{pack(v)}' for k, v in sorted(shelves.get(f'{i:02x}', {}).items())) + '}\n'
    for name, t in text.items():
        (OUT / name).write_text(t, encoding='utf-8', newline='\n')
    return rows, shelves


if __name__ == '__main__':
    rows, shelves = write()
    sizes = sorted(p.stat().st_size for p in OUT.glob('??.json'))
    print(f'{len(rows):,} men; index {(OUT / "index.json").stat().st_size / 1024:.0f} KB; a shelf is {sizes[128] / 1024:.0f} KB, the biggest {sizes[-1] / 1024:.0f}; {sum(sizes) / 1e6:.1f} MB in all')
    for slug in ('virat-kohli', 'donald-bradman'):
        print(json.dumps(shelves[shelf(slug)][slug], ensure_ascii=False)[:3500])
