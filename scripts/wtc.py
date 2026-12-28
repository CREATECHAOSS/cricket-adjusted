"""The Road to the Final: the World Test Championship table from our own scorecards, and everybody's chance of the final.

    python scripts/heavy.py scripts/wtc.py weekly       # what the refresh runs, after sides_data.py -> data/wtc/live.json
    python scripts/heavy.py scripts/wtc.py freeze       # once, 28 December 2026: today's forecast into The Ledger
    python scripts/wtc.py picture                       # the home page's picture, once

Fixtures and points docked are in cycles.json, made by hand from public pages (wtc_data.py). The odds and their test: wtc_model.py.
live.json: C       what assets/wtc-core.js needs to play the rest out, the same in the browser as here
           say     each side's chances, and where its percentage should end
           tests   every Test to come: its odds, how much it matters, and every side's chance after each result
           story   the chances at the start of each month, from what was known then. Worked out afterwards, not forecasts made at the time
           late    Tests that should be over but have no scorecard yet
"""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wtc_model import OUT, ROOT, cycles, joined, run, scorecards, snaps, state  # noqa: E402

NOW, HOME, PLAYS = '2025-27', 'England', 200000                                       # the final is at The Oval, London, in June 2027
FINAL = dict(venue='The Oval, London', when='June 2027')


def r(v, n=4):
    return [round(float(x), n) for x in v]


def months(first, last):
    y, k = int(first[:4]), int(first[5:7]) + 1
    while f'{y + (k - 1) // 12}-{(k - 1) % 12 + 1:02d}-01' <= last:
        yield f'{y + (k - 1) // 12}-{(k - 1) % 12 + 1:02d}-01'
        k += 1


def live():
    C, m = cycles()[NOW], scorecards()
    tests, sides = joined(NOW, C, m), sorted(C['published'])
    last = m.date.max()
    after = str(datetime.date.fromisoformat(last) + datetime.timedelta(1))
    days = [*months(min(t['date'] for t in tests), last), after]
    S, jobs = snaps(days), {}
    for d in days:
        now = [dict(t, res=t['res'] if t['played'] and t['played'] < d else None, docked=t['docked'] if t['played'] and t['played'] < d else []) for t in tests]
        jobs[d] = dict(n=PLAYS if d == after else 20000, C=state(now, sides, *S[d], final=HOME))
    jobs['equal'] = dict(n=PLAYS, C=state(tests, sides, *S[after], r=0., final=HOME, hot=False))
    got = run(jobs, 'live')
    G = got[after]
    core = jobs[after]['C']
    core['odds']['land'] = {k: v for k, v in core['odds']['land'].items() if k in {*sides, HOME}}
    todo = [i for i, t in enumerate(tests) if t['res'] is None]
    assert [e['k'] for e in G['each']] == todo
    more = [dict(date=t['date'], month=t.get('month', False), n=t['n'], of=sum((x['home'], x['away']) == (t['home'], t['away']) for x in tests), venue=t['venue'], played=t['played']) for t in tests]
    old = str(datetime.date.fromisoformat(last) - datetime.timedelta(12))
    out = dict(cycle=NOW, last=last, read=json.loads((OUT / 'cycles.json').read_text(encoding='utf-8'))['read'], final=FINAL, C=core, more=more, table=G['table'],
               say={k: r(G[k]) for k in ('final', 'title', 'shared')}, range=[r(v, 1) for v in G['range']], equal={k: r(got['equal'][k]) for k in ('final', 'title')}, pairs=[[a, b, round(p, 4)] for a, b, p in G['pairs'][:6]],
               tests=[dict(k=e['k'], p=r(e['p']), go=[r(v) if n else None for v, n in zip(e['go'], e['p'])]) for e in G['each']],
               story=[[d if d != after else last, r(got[d]['final'], 3)] for d in days], late=[i for i in todo if tests[i]['date'] < old and not tests[i].get('month')], plays=PLAYS)
    return out


def weekly():
    out = live()
    (OUT / 'live.json').write_text(json.dumps(out, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    s = out['C']['sides']
    for t in out['table']:
        i = t['i']
        print(f"{t['side']:14}{t['played']:4}{t['points']:5}{t['pct']:7.2f}  final {100 * out['say']['final'][i]:5.1f}  title {100 * out['say']['title'][i]:5.1f}  ends {out['range'][i]}  equal {100 * out['equal']['final'][i]:.1f}")
    print(len(out['tests']), 'Tests to come;', [(s[a], s[b], p) for a, b, p in out['pairs']], 'late:', [out['more'][i] for i in out['late']])


def freeze():
    import ledger
    d = json.loads((OUT / 'live.json').read_text(encoding='utf-8'))
    ledger.lock(dict(id='wtc-2027', kind='wtc', title='The Road to the Final', made=str(datetime.date.today()), upto=d['last'], page='wtc/', by='refresh', first='2027-05-01', last='2027-07-31', count=18, settles='June 2027',
                     says='Each side’s chance to reach the World Test Championship final of 2027, and to win it.',
                     rule='The two sides that play the final reached it. The winner is whoever wins the final; if it is drawn the title is shared and nobody has won it.',
                     guess='The same table and the same Tests to come, with nine equally good sides.',
                     note='Made from Tests that had finished. Two more were under way that day, Australia v New Zealand in Melbourne and South Africa v England in Centurion, and their scores weren’t used.',
                     sides={s: [d['say']['final'][i], d['say']['title'][i], d['equal']['final'][i], d['equal']['title'][i]] for i, s in enumerate(d['C']['sides'])},
                     tests=[[d['C']['sides'][d['C']['tests'][t['k']]['h']], d['C']['sides'][d['C']['tests'][t['k']]['a']], d['more'][t['k']]['n'], *t['p']] for t in d['tests']]))


def picture():
    """data/home/wtc.svg: every side's chance of the final, month by month. Drawn once."""
    d = json.loads((OUT / 'live.json').read_text(encoding='utf-8'))
    S, n = d['story'], len(d['story'])
    top = sorted(range(9), key=lambda i: -d['say']['final'][i])
    X, Y = (lambda k: 90 + 690 * k / (n - 1)), (lambda v: 470 - 390 * v)
    line = lambda i: 'M' + 'L'.join(f'{X(k):.0f} {Y(v[i]):.0f}' for k, (_, v) in enumerate(S))
    ink = ['#ffc24b', '#7fd1c1', '#e8876b']
    body = ''.join(f'<path d="{line(i)}" fill="none" stroke="#3a4d7c" stroke-width="3"/>' for i in top[3:]) + ''.join(f'<path d="{line(i)}" fill="none" stroke="{c}" stroke-width="7" stroke-linejoin="round"/>' for i, c in zip(top[:3][::-1], ink[::-1]))
    ys = []
    for i in top[:3]:
        y = Y(S[-1][1][i]) + 9
        while any(abs(y - q) < 32 for q in ys):
            y += 4
        ys.append(y)
    names = ''.join(f'<text x="796" y="{y:.0f}" font-size="26" fill="{c}">{dict(zip(("South Africa", "New Zealand"), ("S Africa", "N Zealand"))).get(d["C"]["sides"][i], d["C"]["sides"][i])}</text>' for i, c, y in zip(top[:3], ink, ys))
    grid = ''.join(f'<path d="M90 {Y(v):.0f}H780" stroke="#26375f" stroke-width="1.5"/>' for v in (0, .5, 1))
    (ROOT / 'data/home/wtc.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1226"/></linearGradient></defs>'
        f'<rect width="960" height="540" fill="url(#g)"/>{grid}{body}{names}</svg>\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    dict(weekly=weekly, freeze=freeze, picture=picture)[sys.argv[1]]()
