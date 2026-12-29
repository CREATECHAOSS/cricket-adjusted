"""Career Stories: what is true of every man's career, for the words in assets/story-core.js.

    python scripts/heavy.py scripts/stories.py             # writes data/stories/00.json to ff.json, only those that changed

A man's story is in the shelf his Player File is in, and holds only what his Player File doesn't: the page writes both into one story.
{address: {
  m: [format, job]                                                 the strand the chart shows
  t: {job: {format: [matches, runs, outs, average the match went at, runs better than the average man a match]}}   (bowling: runs given up, wickets)
  s: [figures of his first ten, what a newcomer of his time averaged over his]   never called good or bad for real: 94 men start further from the
                                                                   usual than 1 newcomer in 20 does by luck, where luck alone would give 75
  e: figures of his last ten
  c: {job: [peak, low]}, each [1 if we can be sure of it, from, to, matches, {format: figures}, {format: figures in the rest of his career},
                                                                   the format that shows it best, its figures in the matches after] or 0.
                                                                   The rule: scripts/story_form.py. A peak we can't be sure of is kept for its figures; a low isn't
  r: [from, to, his place, of how many, who was ahead]             his peak, or all he did, among men with half as many matches in those years
  d: {job: [format, day, other side, ground, what he did, won / lost / drew]}     his best match by the scorecard sum
  g: [from, to, matches his side played without him]               his longest absence
  y: [[year, matches, runs better than the average man a match], ...]              for the chart
  w: {k: share of his matches as keeper, p: place in the order, c: catches, s: stumpings, b: 'Pace' or 'Spin'}}}
"""
import csv
import json
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict

import numpy as np

import player_file
import player_links
import story_form as F
import story_rule as R

OUT = R.ROOT / 'data/stories'
WEIGHT = dict(TEST=3, ODI=.9, T20I=.8, IPL=.6)            # whose chart: a Test is worth over three ODIs of a career of a career
TEN = 10


def figures(job, rows):
    """[matches, runs, outs, what the match went at, score a match]"""
    a, b = ('runs', 'outs') if job == 'bat' else ('conc', 'wkts')
    out = sum(r[b] for r in rows)
    par = sum(r['par'] * r[b] for r in rows) / out if out and rows[0].get('par') is not None else None
    return [len(rows), int(sum(r[a] for r in rows)), int(out), None if par is None else round(par, 1), round(float(np.mean([r['x'] for r in rows])), 1)]


def by_format(job, rows):
    got = defaultdict(list)
    for f, r in rows:
        got[f].append(r)
    return {f: figures(job, got[f]) for f in R.FILES if f in got}


def result(m, cols, side):
    text = m[cols['result']] if 'result' in cols else None
    return None if not text else 'won' if text.startswith(side + ' won') else 'lost' if ' won by' in text else 'drew' if 'draw' in text.lower() else 'tied' if 'tie' in text.lower() else None


def what(job, r):
    if job == 'bat':
        return r['sc'] if r.get('sc') else f"{r['runs']}{'' if r['outs'] else '*'}" + (f" off {r['balls']}" if r.get('balls') else '')
    return r['fig'] if r.get('fig') else f"{r['wkts']}/{r['conc']}"


def build():
    men, _ = player_links.people()
    rows, _ = player_file.build()
    address = {k: m['file'] for k, m in men.items()}
    here = {r[1] for r in rows}
    jobs, got, info = R.everyone(men)
    rule = player_links.read('stories/form')
    can = {j: rule[j]['ok'] and rule['judged']['ok'] for j in ('bat', 'bowl')}
    unit = {j: {list(R.FILES).index(f): v for f, v in u.items()} for j, u in rule['unit'].items()}
    styles, seen = {}, Counter()
    with open(R.ROOT / 'data/bowler_styles.csv', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            seen[r['name']] += 1; styles[r['name']] = r['style']
    shared = set(player_links.read('players/shared_names'))
    wins = player_links.read('wins/players')
    wc = wins['cols'].index
    work = {p[0]: p[3] for p in wins['players']}

    main = {}
    for pid, by in got.items():                            # everyone, however few his matches
        worth = {j: sum((r['runs'] / 30 if j == 'bat' else r['wkts']) for l in f.values() for r in l) for j, f in by.items()}
        job = next(iter(jobs[pid]), None) or max(worth, key=lambda j: worth[j])
        main[pid] = max(by[job], key=lambda f: len(by[job][f]) * WEIGHT[f]), job
    first = defaultdict(list)                              # newcomers: the first ten matches of every man with that job who got to ten
    for p, (f, j) in main.items():
        if len(got[p][j][f]) >= TEN:
            first[f, j].append((int(got[p][j][f][0]['date'][:4]), *figures(j, got[p][j][f][:TEN])[1:3]))
    field = defaultdict(list)                              # everyone's matches in a format and job, to rank a man among those of his time
    for pid, by in got.items():
        if pid in address and address[pid] in here:
            for job in jobs[pid]:
                for f, l in by[job].items():
                    if len(l) >= 8:
                        field[f, job].append((pid, [r['date'] for r in l], np.r_[0, np.cumsum([r['x'] for r in l])]))
    side_days = {}
    for f, d in info.items():
        c = {k: i for i, k in enumerate(d['match_cols'])}
        side_days[f] = defaultdict(list)
        for m in d['matches']:
            for t in (m[c['t1']], m[c['t2']]):
                side_days[f][d['teams'][t]].append(m[c['date']])
        for l in side_days[f].values():
            l.sort()

    out = {}
    for pid in sorted(got):
        if pid not in address or address[pid] not in here:
            continue
        (f, job), m = main[pid], men[pid]
        his = got[pid][job][f]
        s = dict(m=[f, job], t={j: by_format(j, l) for j, l in jobs[pid].items() if l})
        if job not in s['t'] or f not in s['t'][job]:
            s['t'].setdefault(job, {})[f] = figures(job, his)
        if len(his) >= 2 * TEN:
            near = [(x, o) for y, x, o in first[f, job] if abs(y - int(his[0]['date'][:4])) <= 10]
            s['s'] = [figures(job, his[:TEN]), round(sum(x for x, _ in near) / sum(o for _, o in near), 1)]
            s['e'] = figures(job, his[-TEN:])
        for j, l in jobs[pid].items():
            if len(l) < R.ENOUGH:
                continue
            b, both = F.bins(l, unit[j]), []
            for k, (sure, p, q, gap) in enumerate(F.claims(b, tuple(rule[j]['how']))):
                a, z = b['first'][p], b['last'][q - 1]
                inn, out_ = [r for r in l if a <= r[1]['date'] <= z], [r for r in l if not a <= r[1]['date'] <= z]
                named = int(can[j] and sure >= rule['judged']['sure'])
                one, two, after = by_format(j, inn), by_format(j, out_), by_format(j, [r for r in l if r[1]['date'] > z])
                far = lambda q: (1 - 2 * k) * (one[q][4] - two[q][4]) / unit[j][list(R.FILES).index(q)] * (one[q][0] * two[q][0] / (one[q][0] + two[q][0])) ** .5
                fair = [q for q in one if q in two and min(one[q][0], two[q][0]) >= 8]
                show = f if f in fair and far(f) > (1.5 if named else 0) else max(fair, key=far, default=None)       # his main format if it shows it, else the one that shows it most
                both.append([named, a, z, len(inn), one, two, show, after.get(show, 0)] if show and far(show) > 0 and (named or not k) else 0)
            if any(both):
                s.setdefault('c', {})[j] = both
        a, b = his[0]['date'], his[-1]['date']
        top = (s.get('c', {}).get(job) or [0])[0]
        if top and top[0]:
            a, b = top[1:3]
        mine = [r['x'] for r in his if a <= r['date'] <= b]
        if len(mine) >= 10 and job in jobs[pid]:
            table = []
            for other, days, run in field[f, job]:
                i, k = bisect_left(days, a), bisect_right(days, b)
                if k - i >= max(8, len(mine) / 2):
                    table.append((-(run[k] - run[i]) / (k - i), other))
            table.sort()
            place = [o for _, o in table].index(pid)
            s['r'] = [a, b, place + 1, len(table), [men[o].get('full') or men[o]['short'] for _, o in table[:min(place, 2)]]]
        s['d'] = {}
        for j in jobs[pid] or [job]:
            fmt = f if j == job else max(got[pid][j], key=lambda k: len(got[pid][j][k]) * WEIGHT[k])
            best, d = max(got[pid][j][fmt], key=lambda r: r['x']), info[fmt]
            c = {k: i for i, k in enumerate(d['match_cols'])}
            row = d['matches'][best['m']]
            if best['x'] > 0 or len(got[pid][j][fmt]) == 1:
                s['d'][j] = [fmt, best['date'], best['o'], row[c['ground' if 'ground' in c else 'place']], what(j, best), result(row, c, best['t'])]
        if f != 'IPL':                                     # matches with the bat or the ball: he was in the side
            days = sorted({r['date'] for j in got[pid] for r in got[pid][j].get(f, ())})
            all_days = side_days[f][his[-1]['t']]
            gap = max(((bisect_left(all_days, q) - bisect_right(all_days, p), p, q) for p, q in zip(days, days[1:])), default=None)
            if gap and gap[0] >= dict(TEST=12, ODI=30, T20I=25)[f] and R.day(gap[2]) - R.day(gap[1]) >= 2 * (R.day('2002-01-01') - R.day('2001-01-01')):
                s['g'] = [gap[1], gap[2], gap[0]]
        year = defaultdict(list)
        for r in his:
            year[int(r['date'][:4])].append(r['x'])
        s['y'] = [[y, len(v), round(float(np.mean(v)), 1)] for y, v in sorted(year.items())]
        w = {}
        if pid in work and f in work[pid]:
            v = work[pid][f]
            w = dict(p=v[wc('place')], c=v[wc('ct')], **({'k': v[wc('keep')], 's': v[wc('st')]} if v[wc('keep')] >= .5 else {}))
        short = m.get('short')
        if 'bowl' in jobs[pid] and short and seen[short] == 1 and short not in shared and styles[short] in ('Pace', 'Spin'):
            w['b'] = styles[short]
        if w:
            s['w'] = w
        out[address[pid]] = s
    through = {f: max(m[{k: i for i, k in enumerate(d['match_cols'])}['date']] for m in d['matches']) for f, d in info.items()}
    return out, through


def write(stories, through):
    OUT.mkdir(exist_ok=True)
    pack = lambda d: json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    shelves, moved = defaultdict(dict), 0
    for slug, s in stories.items():
        shelves[player_file.shelf(slug)][slug] = s
    for i in range(player_file.SHELVES):
        path, text = OUT / f'{i:02x}.json', '{' + ',\n'.join(f'{pack(k)}:{pack(v)}' for k, v in sorted(shelves.get(f'{i:02x}', {}).items())) + '}\n'
        if not path.exists() or path.read_text(encoding='utf-8') != text:
            path.write_text(text, encoding='utf-8', newline='\n'); moved += 1
    (OUT / 'through.json').write_text(json.dumps(through) + '\n', encoding='utf-8', newline='\n')
    return moved


if __name__ == '__main__':
    stories, through = build()
    moved = write(stories, through)
    size = [p.stat().st_size for p in OUT.glob('??.json')]
    print(f"{len(stories):,} stories, {sum(any(x and x[0] for v in s.get('c', {}).values() for x in v) for s in stories.values())} with a peak or a low; {moved} files moved; "
          f'{sum(size) / 1e6:.1f} MB, a shelf {np.median(size) / 1024:.0f} KB')
