"""Who reaches the World Test Championship final? The finished championships, rewound.

    python scripts/heavy.py scripts/wtc_model.py practice     # as-if championships, 1999 to 2019 -> .refresh/wtc/practice.json
    python scripts/heavy.py scripts/wtc_model.py final        # the one look at the three real ones -> data/wtc/check.json

No new rating. Every Test's odds are The Ledger's (ledger_model.py): past results (Elo), home, and how often Tests are drawn there. They were
tested on the Tests of 2021 to 2026. Here they play the rest of a championship out many times over: assets/wtc-core.js, the code the page runs.

PRACTICE, on two-year spans from July 1999 to June 2019, with the nine sides' Tests scored as today and the top two "through": one choice only,
whether a side's strength should go on moving with the results inside each imagined season ("hot") or stay where it is ("cold").

THE RULE, written on 28 December 2026 before `final` was run.
  The three finished championships (2019-21, 2021-23, 2023-25) are stopped when a quarter, half, three quarters and nine tenths of their Tests
  had been played. At each stop we use only what was known then: results so far, points docked so far, and odds learnt from earlier Tests.
  Each stop gives nine chances to reach the final, one a side. The mark is the mean squared miss (Brier), lower is better. To pass, over all
  108 chances our mark must be lower than both of
    the table as it stands   the top two get a chance h each and the other seven share the rest. h is the best possible one for these very
                             stops, chosen knowing the answers, which flatters this rival;
    equal strength           the same table and the same Tests to come, played out with nine equally good sides (home edge and draws kept);
  and it must be lower than each of them in at least two of the three championships.
  If it fails, the page shows the table, the fixtures and the what-if without any chances.

SAID IN ADVANCE. Three championships are three pairs of finalists: a weak test, whatever it says. The better evidence is the match odds
themselves, tested on hundreds of Tests, and the practice spans. The chance of the TITLE can't be tested at all beyond those match odds.
Two things helped us that nobody had then: the list of Tests is the one played in the end (the pandemic called some off), and 2019-21 is ranked by
percentage from the start, though the ICC only switched to that in November 2020. Every rival gets the same help, except the table as it stands,
which needs no fixtures. The Elo's settings were chosen on Tests up to 2020, so 2019-21 isn't quite unseen.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent
WORK, OUT = ROOT / '.refresh' / 'wtc', ROOT / 'data' / 'wtc'
STOPS = (.25, .5, .75, .9)
PLAYS = 20000


def run(jobs, name='jobs'):
    WORK.mkdir(parents=True, exist_ok=True)
    f = WORK / f'{name}.json'
    f.write_text(json.dumps(jobs), encoding='utf-8')
    r = subprocess.run(['node', str(HERE / 'wtc_play.js'), str(f)], capture_output=True, text=True, encoding='utf-8')
    if r.returncode:
        raise SystemExit(r.stderr)
    return json.loads(r.stdout)


def cycles():
    return json.loads((OUT / 'cycles.json').read_text(encoding='utf-8'))['cycles']


def scorecards():
    m = pd.read_parquet(ROOT / '.refresh' / 'sides' / 'TEST_match.parquet', columns=['mk', 'date', 'venue', 'country', 't0', 't1', 'res'])
    m['date'] = m.date.astype(str).str[:10]
    return m.sort_values(['date', 'mk']).reset_index(drop=True)


def joined(name, C, m):
    """The championship's Tests in order of date, each with its result for the home side from our own scorecards (None: not there yet)."""
    start, size, out = min(t['date'] for t in C['tests']), {}, []
    for t in C['tests']:
        size[t['home'], t['away']] = size.get((t['home'], t['away']), 0) + 1
    last = f'{int(name[:4]) + 2}-07-01'
    on = m[(m.date >= start) & (m.date < last)]
    cards = {k: on[(on.country == k[0]) & (((on.t0 == k[0]) & (on.t1 == k[1])) | ((on.t0 == k[1]) & (on.t1 == k[0])))] for k in size}
    seen = {}
    for t in sorted(C['tests'], key=lambda t: (t['date'], t['n'])):
        if t.get('off'):
            continue
        k = (t['home'], t['away'])
        i = seen[k] = seen.get(k, -1) + 1
        r = cards[k].iloc[i] if i < len(cards[k]) else None
        res = None if r is None or r.res != r.res else float(r.res if r.t0 == k[0] else 1 - r.res)
        out.append(dict(t, worth=120 // size[k] if name == '2019-21' else 12, res=res, played=r.date if r is not None else None))
    return out


def state(tests, sides, F, scale, r=None, final='England', hot=True):
    """What assets/wtc-core.js needs. F: ledger_model.fixed() on the day."""
    from sides import ELO
    at = {s: i for i, s in enumerate(sides)}
    return dict(sides=sides, r=[r if r is not None else F['sides'][s]['r'] for s in sides], final=final,
                tests=[dict(h=at[t['home']], a=at[t['away']], worth=t['worth'], docked=[[at[s], n] for s, n in t['docked']], res=t['res']) for t in tests],
                odds=dict(scale=[float(v) for v in scale], home=F['elo_home'], draw=F['draw'], land=F['draw_land'], K=ELO['TEST']['K'] / 400, hot=hot))


def snaps(days):
    """What The Ledger's method knew of every side on each day, and how far it trusted a lead then."""
    import ledger_model as M
    days = sorted(set(days))
    X, _ = M.replay('TEST')
    H, date, site, cut, states, D = M.snapshots('TEST', days)
    return {d: (M.fixed('TEST', H, states[c], D[c]), M.scales('TEST', X, M.quarter(d))[0]) for d, c in zip(days, cut)}


def stopped(champs, kinds):
    """Each championship stopped at each point, and played on in each way. champs: {name: (tests, sides)}."""
    at = {}
    for name, (tests, sides) in champs.items():
        for f in STOPS:
            at[name, f] = tests[int(round(f * len(tests)))]['played']
    S, jobs = snaps(at.values()), {}
    for (name, f), day in at.items():
        tests, sides = champs[name]
        now = [dict(t, res=t['res'] if t['played'] < day else None) for t in tests]
        F, scale = S[day]
        for k, o in kinds.items():
            jobs[f'{name}|{f}|{k}'] = dict(n=PLAYS, C=state(now, sides, F, scale, **o))
    for name, (tests, sides) in champs.items():
        jobs[f'{name}|end'] = dict(C=state(tests, sides, *S[max(d for (n, _), d in at.items() if n == name)]))
    return at, run(jobs)


def marks(champs, at, got, kinds):
    rows = []
    for name, (tests, sides) in champs.items():
        through = {t['side'] for t in got[f'{name}|end']['table'][:2]}
        for f in STOPS:
            top = [t['side'] for t in got[f'{name}|{f}|{next(iter(kinds))}']['table'][:2]]
            for i, s in enumerate(sides):
                rows.append(dict(name=name, stop=f, day=at[name, f], side=s, yes=int(s in through), top=int(s in top), **{k: got[f'{name}|{f}|{k}']['final'][i] for k in kinds}))
    d = pd.DataFrame(rows)
    n = d.groupby(['name', 'stop']).side.transform('size')
    grid = np.linspace(.2, 1, 161)
    say = lambda h: np.where(d.top == 1, h, (2 - 2 * h) / (n - 2))
    h = grid[np.argmin([((say(g) - d.yes) ** 2).mean() for g in grid])]
    d['table'] = say(h)
    return d, round(float(h), 3)


def brier(d, k):
    return round(float(((d[k] - d.yes) ** 2).mean()), 4)


def asif(m):
    """Two-year spans before the championship existed, scored the same way."""
    from wtc_data import SIDES
    out = {}
    for y in range(1999, 2019, 2):
        on = m[(m.date >= f'{y}-07-01') & (m.date < f'{y + 2}-07-01') & m.t0.isin(SIDES) & m.t1.isin(SIDES) & m.res.notna()]
        n = pd.concat([on.t0, on.t1]).value_counts()
        old = m[m.date < f'{y}-07-01']
        sides = sorted(t for t in n.index[n >= 8] if ((old.t0 == t) | (old.t1 == t)).sum() >= 8)            # Bangladesh from 2003: The Ledger's odds need 8 Tests
        tests = []
        for r in on[on.t0.isin(sides) & on.t1.isin(sides)].itertuples():
            home, away = (r.t1, r.t0) if r.country == r.t1 else (r.t0, r.t1)
            tests.append(dict(date=r.date, played=r.date, home=home, away=away, worth=12, docked=[], res=float(r.res if home == r.t0 else 1 - r.res)))
        out[f'{y}-{(y + 2) % 100:02d}'] = (tests, sides)
    return out


def main(look):
    m = scorecards()
    kinds = dict(ours={}, cold=dict(hot=False), equal=dict(r=0., hot=False)) if look == 'practice' else dict(ours=dict(hot=HOT), equal=dict(r=0., hot=False))
    if look == 'practice':
        champs = asif(m)
    else:
        champs = {k: (joined(k, C, m), sorted(C['published'])) for k, C in cycles().items() if k != '2025-27'}
        assert all(t['res'] is not None for v, _ in champs.values() for t in v)
    at, got = stopped(champs, kinds)
    d, h = marks(champs, at, got, kinds)
    cols = [*kinds, 'table']
    out = dict(look=look, stops=list(STOPS), h=h, chances=len(d), all={k: brier(d, k) for k in cols}, by={n: {k: brier(g, k) for k in cols} for n, g in d.groupby('name')},
               at_stop={str(f): {k: brier(g, k) for k in cols} for f, g in d.groupby('stop')},
               bins=[[round(float(g.ours.mean()), 3), round(float(g.yes.mean()), 3), len(g)] for _, g in d.groupby(pd.cut(d.ours, [-1, .02, .1, .25, .5, .75, .9, 1.01]), observed=True)],
               rows=[[r.name_, r.stop, r.day, r.side, r.yes, r.top, round(r.ours, 3), round(r.equal, 3)] for r in d.rename(columns={'name': 'name_'}).itertuples()])
    if look == 'final':
        a = out['all']
        out['passed'] = all(a['ours'] < a[k] and sum(b['ours'] < b[k] for b in out['by'].values()) >= 2 for k in ('table', 'equal'))
        (OUT / 'check.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    else:
        (WORK / 'practice.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != 'rows'}, indent=1))
    for n in champs:
        g = d[(d.name == n) & ((d.ours > .15) | (d.yes == 1))]
        print(n, [(r.stop, r.side, r.yes, round(r.ours, 2), round(r.equal, 2)) for r in g.itertuples()])


HOT = True                                                                            # settled by `practice`: 0.0935 against 0.0949 for cold (equal strength 0.0986, the table 0.1211)
if __name__ == '__main__':
    main(sys.argv[1])
