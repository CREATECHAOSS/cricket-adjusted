"""The numbers behind the careers page: data/careers/test.json, odi.json, t20i.json and past.json, and the home page's picture.

    python scripts/careers_page.py now       # every active man's rest of career, from the end of the last year on file; and the run records
    python scripts/careers_page.py past      # what the model would have said about men of 25, at every year-end since 1960
    python scripts/careers_page.py picture

Not part of the weekly refresh: the forecast stands as it was made, so it can be scored later. Only runs are here. Wickets failed the test in
scripts/careers_test.py, hundreds ran too high there, and the odds for T20Is were not honest enough (data/careers/tests/records.json), so
T20Is have ranges and no odds. Odds on a mark more than four times what a man has now were too bold as well, so there are none of those.
"""
import json
import sys

import numpy as np

from career_data import ROOT, load
from careers import Model, simulate
from careers_records import record_odds

OUT, YEARS, SIMS = ROOT / 'data' / 'careers', 24, 4000
MARKS = (1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 10000, 11000, 12000, 13000, 14000, 15000, 16000, 18000, 20000)
QS = [.1, .25, .5, .75, .9]


UNWELL = ('Phillip Hughes', 'James Taylor', 'Craig Kieswetter')         # died or had to stop: not a list to be on


def write(path, d):
    path.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    print(path.name, path.stat().st_size // 1024, 'KB')


def now():
    odi, records = load('odi'), []
    box = json.loads((ROOT / 'data' / 'tests' / 'hist_tests_careers.json').read_text(encoding='utf-8'))['rows']['all']
    caps = {m[box['cols'].index('id')]: m[box['cols'].index('tests')] for m in box['data']}          # Tests he was picked for; the other formats only know when he batted or bowled
    for f in ('test', 'odi', 't20i'):
        c = odi if f == 'odi' else load(f)
        cut = c.y1
        m = Model(c, cut, Model(odi, cut) if f == 't20i' else None)
        o = simulate(m, YEARS, SIMS, 11)
        who, had = o['who'], c.y['runs'].sum(1)
        cum = had[who][None, :, None] + np.cumsum(o['path']['runs'], 0)
        fan = np.quantile(cum, QS, 2).transpose(2, 1, 0).round().astype(int)            # man, year, quantile
        rows = []
        for i, p in enumerate(who):
            done = (o['last'][i] <= cut + 1 + np.arange(YEARS)[:, None]).mean(1)
            end = min(YEARS, int(np.argmax(done >= .97)) + 1 if (done >= .97).any() else YEARS)
            path = fan[i, :end].copy()
            path[-1] = fan[i, -1]
            last = np.maximum(o['last'][i], cut)
            first = int(np.argmax(c.y['m'][p] > 0))
            history = np.cumsum(c.y['runs'][p])[first:].astype(int).tolist()
            marks = [] if f == 't20i' else [[k, round(float(q), 3)] for k in MARKS if had[p] < k <= 4 * had[p] and (q := (cum[-1, i] >= k).mean()) >= .02]
            marks = [x for x in marks if x[1] <= .99] or marks[:1]
            marks = [marks[j] for j in sorted({round(j) for j in np.linspace(0, len(marks) - 1, 6)})] if len(marks) > 6 else marks
            rows.append([c.show[p], c.teams[m.team[p]], round(cut + 1 - c.born[p], 1) if np.isfinite(c.born[p]) else None, c.lastday[p], c.y0 + first,
                         history, path.tolist(), round(float((o['last'][i] == 0).mean()), 3), np.quantile(last, [.1, .5, .9]).round().astype(int).tolist(), marks,
                         caps[c.ids[p]] if f == 'test' else int(c.y['m'][p].sum())])
        rows.sort(key=lambda r: -r[6][-1][2])
        write(OUT / f'{f}.json', dict(meta=dict(format=f, cut=cut, through=c.last_date, men=len(rows), sims=SIMS, noage=sum(r[2] is None for r in rows)), men=rows))
        if f == 't20i':
            continue
        for side in [None, *np.where(c.full)[0]]:
            if side is not None and (m.team == side).sum() < 15:
                continue
            holder, mark, p, men = record_odds(had, m.team, who, o['runs'], side)
            records.append([f, 'World' if side is None else c.teams[side], c.show[holder], mark, int(holder in who), round(p, 3), [[c.show[a], round(b, 3), int(had[a])] for a, b in men if b >= .005 and 4 * had[a] >= mark][:3]])
    records.sort(key=lambda r: -r[5])
    write(OUT / 'records.json', dict(records=records))
    for r in records:
        print('  ', r)


def past():
    out = {}
    for f, start, least in (('test', 1960, 8000), ('odi', 1985, 8000)):
        c = load(f)
        real, rows = c.y['runs'].sum(1), []
        playing = c.y['m'][:, -2:].sum(1) > 0
        for cut in range(start, c.y1 - 5):
            m = Model(c, cut)
            age = cut + 1 - c.born
            who = np.where(m.active & (age >= 25) & (age < 26))[0]
            if len(who):
                had = c.y['runs'][who, :m.E].sum(1)
                q = np.quantile(had[:, None] + simulate(m, YEARS, 1500, cut, who)['runs'], [.1, .5, .9], 1).T.round().astype(int)
                rows += [[c.show[p], c.teams[m.team[p]], cut, int(h), *map(int, x), int(real[p]), int(playing[p])] for p, h, x in zip(who, had, q)]
        done = [r for r in rows if not r[8]]
        high = sorted(rows, key=lambda r: -r[5])[:40]
        inside = lambda l: round(float(np.mean([r[4] <= r[7] <= r[6] for r in l])), 3)
        top = [r for r in done if r[5] >= 4000]
        out[f] = dict(men=len(done), inside=inside(done), top=len(top), top_inside=inside(top), top_said=round(float(np.mean([r[5] for r in top]))), top_real=round(float(np.mean([r[7] for r in top]))),
                      since=start, great=sorted([r for r in rows if r[7] >= least], key=lambda r: -r[7]), missed=[r for r in sorted(done, key=lambda r: -r[5]) if r[7] < r[4] and r[0] not in UNWELL][:12], high=high[:12])
        print(f, {k: v for k, v in out[f].items() if not isinstance(v, list)})
        for k in ('great', 'missed', 'high'):
            print(k)
            for r in out[f][k]:
                print('  ', r)
    write(OUT / 'past.json', out)


def picture():
    """The home page's card: Joe Root's runs so far, and where his 4,000 futures end, against Tendulkar's record."""
    from number_pictures import LINE, PEACH, SOFT, WHITE, dot, svg, text
    read = lambda f: json.loads((OUT / f'{f}.json').read_text(encoding='utf-8'))
    m = next(r for r in read('test')['men'] if r[0] == 'Joe Root')
    record = next(r for r in read('records')['records'] if r[:2] == ['test', 'World'])[3]
    first, cut = m[4] - 1, m[4] + len(m[5]) - 1
    x, y = lambda v: 60 + 700 * (v - first) / (cut + len(m[6]) - first), lambda v: 470 - 400 * v / (m[6][-1][4] * 1.02)
    pts = lambda l: ' '.join(f'{x(a):.0f},{y(b):.0f}' for a, b in l)
    fan = [(cut, [m[5][-1]] * 5), *((cut + 1 + i, q) for i, q in enumerate(m[6]))]
    band = lambda a, b, o: f'<polygon points="{pts([(t, q[b]) for t, q in fan] + [(t, q[a]) for t, q in reversed(fan)])}" fill="{PEACH}" opacity="{o}"/>'
    end = m[6][-1][2]
    parts = [f'<path d="M60 470H900" stroke="{LINE}" stroke-width="2"/>', f'<path d="M60 {y(record):.0f}H760" stroke="{SOFT}" stroke-width="2" stroke-dasharray="9 8"/>',
             text(60, y(record) - 14, f'Tendulkar {record:,}', 26, SOFT, 'start', 400), band(0, 4, .28), band(1, 3, .4),
             f'<polyline points="{pts([(t, q[2]) for t, q in fan])}" fill="none" stroke="{PEACH}" stroke-width="5"/>',
             f'<polyline points="{pts([(first, 0), *((m[4] + i, v) for i, v in enumerate(m[5]))])}" fill="none" stroke="{WHITE}" stroke-width="5" stroke-linejoin="round"/>',
             dot(x(cut), y(m[5][-1]), 9, WHITE), text(774, y(end) + 11, f'{round(end, -2):,}', 34, PEACH), text(60, 510, first + 1, 24, SOFT, 'start', 400), text(x(cut), 510, cut, 24, SOFT, 'middle', 400),
             text(x(cut) - 10, y(m[5][-1]) + 76, 'Root', 34, WHITE)]
    (ROOT / 'data' / 'home' / 'careers.svg').write_text(svg(parts), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    {'now': now, 'past': past, 'picture': picture}[sys.argv[1]]()
