"""Everything the Rain Rule page reads.

    python scripts/rain_build.py WORK wickets N    # N = 0, 1, 2: the price of a wicket in three spells of years, matches redrawn
    python scripts/rain_build.py WORK              # data/rain/rain.json (after scripts/rain_real.py WORK WORK/real.json)

The last step is run every Monday. RESULT, the final look, never changes, and the price of a wicket stays as published unless the slow step before has been run.
"""
import json
import sys
from pathlib import Path

import numpy as np
from every_ball import load
from rain_dl import STD_B, STD_F, reconstruct
from rain_rule import USUAL, chance, fit, states, to_come, unpack, z_score
from rain_test import first_yearly, need_after, total_fit, total_from, yearly

SPELLS = [(2008, 2014), (2015, 2020), (2021, 2026)]
POINTS = {'1st, after 3 overs': (17, 0), '2nd, after 6 overs': (14, 1), '4th, after 10 overs': (10, 3), '6th, after 15 overs': (5, 5)}
OVERS_SHOWN = [19, 18, 16, 14, 12, 10, 8, 6, 5, 4, 3, 2, 1]
# the final look (scripts/rain_test.py), T20 2022-26
RESULT = dict(chases=2737, years=[2022, 2026],
              leader={'Ours': 84.9, 'D/L published table': 82.5, 'DLS, our rebuild': 82.4, 'Run rate': 79.4},
              moved={'Ours': 3.6, 'D/L published table': 8.0, 'DLS, our rebuild': 7.7, 'Run rate': 12.6},
              cut={'Ours': 7.2, 'D/L published table': 12.3, 'DLS, our rebuild': 11.8, 'Run rate': 30.6},
              total={'Ours': 19.6, 'D/L published table': 20.8, 'Run rate': 25.7},
              # scripts/rain_why.py: chasers within 5 runs of DLS's par, or called 40-60% by ours, and how often they won
              level=dict(targets=['Under 152', '165 to 182', '193 and up'], dls=[[83, 79, 86], [57, 50, 63], [26, 21, 30]], ours=[[53, 46, 60], [57, 51, 64], [53, 47, 60]]),
              odi=dict(chases=342, leader={'Ours': 88.0, 'D/L published table': 86.8, 'DLS, our rebuild': 87.3, 'Run rate': 80.0}))


def par_need(p, u, w, target):
    """Runs still wanted that make it one in two."""
    m = to_come(p, u, w, target, USUAL['T20'])
    f = u / 20
    return m + .5 + (p['shift'][0] * f + p['shift'][1] * f * f) * np.sqrt(p['c0'] * m + p['c1'] * m * m + 1)


def wickets(work, spell, draws=20):
    """What a wicket costs: in a chase (runs the par moves) and in a first innings (runs off the total), chasing 171."""
    a, b = SPELLS[int(spell)]
    c, d = states(work, 'T20')
    r, got = np.random.default_rng(5), []
    k = (c['year'] >= a) & (c['year'] <= b) & ((c['left'] // 6 + c['match']) % 3 == 0)
    j = (d['year'] >= a) & (d['year'] <= b) & ((d['left'] // 6 + d['match']) % 3 == 0)
    c, d = {q: v[k] for q, v in c.items()}, {q: v[j] for q, v in d.items()}
    top = max(c['match'].max(), d['match'].max()) + 1
    ids = np.unique(d['match'])
    n = np.bincount(c['match'], minlength=top)[c['match']]
    for t in range(draws + 1):
        m = np.bincount(r.integers(0, len(ids), len(ids)), minlength=len(ids)) if t else np.ones(len(ids))
        w = np.zeros(top)
        w[ids] = m
        p = unpack(fit('T20', *(c[q] for q in ('u', 'down', 'need', 'target', 'won')), 5. / n * w[c['match']])[0])
        f = unpack(np.r_[total_fit(d, 'T20', w[d['match']])[:12], np.zeros(5)])
        got.append([[par_need(p, u, w0, 171.) - par_need(p, u, w0 + 1, 171.) for u, w0 in POINTS.values()],
                    [to_come(f, u, w0, 1., 1.) - to_come(f, u, w0 + 1, 1., 1.) for u, w0 in POINTS.values()]])
    g = np.array(got, float)
    out = dict(spell=[a, b], innings=len(ids), points=list(POINTS))
    for i, name in enumerate(('chase', 'first')):
        e = 1.96 * g[1:, i].std(0, ddof=1)
        out[name] = [[round(float(v), 1) for v in (m, m - x, m + x)] for m, x in zip(g[0, i], e)]
    print(out)
    json.dump(out, open(f'{work}/rain_wickets_{spell}.json', 'w'))


def picture(p):
    """The home page's card: what is left of a chase of 170, one line for each wicket down."""
    x, y = lambda u: 130 + 760 * (20 - u) / 20, lambda v: 470 - 3.9 * v
    whole = par_need(p, 20., 0, 171.)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs><rect width="960" height="540" fill="url(#g)"/>']
    out += [f'<path d="M{a} {b}l-14 46" stroke="#5b76b5" stroke-width="3" stroke-linecap="round" opacity=".55"/>' for a, b in ((560, 40), (640, 96), (720, 34), (800, 120), (870, 60), (690, 170), (780, 214), (880, 190))]
    for v in (0, 50, 100):
        out.append(f'<path d="M130 {y(v):.0f}H890" stroke="#33446e" stroke-width="2"/><text x="112" y="{y(v) + 9:.0f}" font-size="26" fill="#b9c6e4" text-anchor="end">{v}%</text>')
    for w in range(8, -1, -2):
        us = np.arange(20 - w * 1.5, -.01, -.5)
        line = ' '.join(f'{x(u):.1f},{y(100 * float(par_need(p, u, w, 171.)) / whole if u > 0 else 0):.1f}' for u in us)
        out.append(f'<polyline points="{line}" fill="none" stroke="{"#ffb27a" if w == 0 else "#8fa6d8"}" stroke-width="{6 if w == 0 else 4}" stroke-linecap="round" stroke-linejoin="round" opacity="{1 - .08 * w:.2f}"/>')
    out.append('<text x="130" y="515" font-size="26" fill="#b9c6e4">20 overs left</text><text x="890" y="515" font-size="26" fill="#b9c6e4" text-anchor="end">None</text></svg>')
    (Path(__file__).parent.parent / 'data/home/rain.svg').write_text('\n'.join(out), encoding='utf8', newline='\n')


def priced(work):
    new = [Path(work) / f'rain_wickets_{i}.json' for i in range(len(SPELLS))]
    if all(f.exists() for f in new):
        return [json.loads(f.read_text()) for f in new]
    return json.loads((Path(__file__).parent.parent / 'data/rain/rain.json').read_text(encoding='utf8'))['wickets']


def main(work):
    c, d = states(work, 'T20')
    after = int(max(load('T20', ['date']).date)[:4]) + 1                         # everything on file
    p = yearly(c, 'T20', after, after)[after]
    q, usual = first_yearly(d, 'T20', after, after)[after]
    dls, e, r = reconstruct(json.load(open(work + '/rain_hits.json')))
    f = unpack(np.r_[q[:12], np.zeros(5)])
    t20 = np.array([x[1] == 20 for x in r])
    miss = np.abs(e[t20])
    stopped = np.array([not x[6] for x in r])[t20]
    A = lambda v: np.array([v], float)
    checks = []             # the page's own arithmetic is tested against these
    rng = np.random.default_rng(3)
    for _ in range(40):
        s, u, w = int(rng.integers(110, 230)), int(rng.integers(12, 100)), int(rng.integers(0, 9))
        need, u2 = int(rng.integers(5, max(6, int(s * u / 100)))), int(rng.integers(6, u))
        ch = chance(p, A(u / 6), np.array([w]), A(need), A(s + 1), 'T20')[0]
        n2 = need_after(p, A(u / 6), np.array([w]), A(need), A(s + 1), A(u2 / 6), 'T20')[0]
        so = int(rng.integers(20, 150))
        tot = total_from(q, 'T20', A(u / 6), np.array([w]), A(so))[0]
        checks.append([s, u, w, need, u2, round(float(ch), 5), int(n2), so, round(float(tot), 3)])
    out = dict(
        rule=dict(Z=float(p['Z']), b=float(p['b']), F=[float(x) for x in p['F']], a=float(p['a']), n=float(p['flat']), c0=float(p['c0']), c1=float(p['c1']),
                  d=[float(x) for x in p['shift']], usual=USUAL['T20']),
        first=dict(Z=float(f['Z']), b=float(f['b']), F=[float(x) for x in f['F']], power=float(q[12]), K=float(np.exp(q[13])), average=round(float(usual), 1)),
        table=dict(F=[float(x) for x in STD_F], b=float(STD_B)), dls=[float(x) for x in dls],
        rebuilt=dict(targets=int(t20.sum()), stopped=int(stopped.sum()), median=round(float(np.median(miss[stopped])), 1), within2=int((miss[stopped] <= 2).sum())),
        wickets=priced(work), matches=json.load(open(work + '/real.json')), result=RESULT, checks=checks,
        last=max(load('T20', ['date']).date),      # the last day the rule has seen: the page's own date
        often=[[int(((c['u'] == u) & (c['down'] == w)).sum()) for w in range(10)] for u in OVERS_SHOWN],
        seen=dict(chases=len(np.unique(c['match'])), hits=sum(x['g'] == 'T20' and x['method'] == 'D/L' and bool(x['target']) and x['date'] >= '2010' for x in json.load(open(work + '/rain_hits.json')))))
    picture(p)
    path = Path(__file__).parent.parent / 'data/rain/rain.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, separators=(',', ':'), ensure_ascii=False), encoding='utf8', newline='\n')
    print(path.stat().st_size, out['rebuilt'], out['rule'], out['first'])
    share = lambda u, w: float(100 * par_need(p, A(u), np.array([w]), A(161))[0] / par_need(p, A(20), np.array([0]), A(161))[0])
    for w in range(0, 10):
        print(w, [round(share(u, w)) for u in (20, 15, 10, 5, 2)])


if __name__ == '__main__':
    if sys.argv[2:3] == ['wickets']:
        wickets(sys.argv[1], sys.argv[3])
    else:
        main(sys.argv[1])
