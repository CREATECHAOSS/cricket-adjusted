"""Real T20 matches settled by Duckworth-Lewis, put through our rule as it stood that season (fitted on earlier years only).

The scorecards give the final target but not when it rained. So a match is used only if one plain story explains its
target: the chase was stopped, or shortened before it began, or the first innings was ended early. "Explains" means our
rebuilt DLS lands within two runs of the recorded number. The rest are counted and left out.
"""
import json
import sys

import numpy as np
from rain_dl import later, later_par, match_factor, reconstruct
from rain_rule import chance, states
from rain_test import first_yearly, need_after, total_from, yearly



def stories(x, dls):
    s, t, n = x['s1'], x['target'], x['target_overs']
    o, b = divmod(round(n * 10), 10)
    balls = o * 6 + b
    whole = x['b1'] >= 120 or x['w1'] == 10
    A = lambda v: np.array([v], float)
    if whole and t <= s and balls == x['b2'] and balls < 120 and x['w2'] < 10:
        par = later_par(dls, A(s), A(20), A(20), A(20 - balls / 6), np.array([x['w2']]))[0]
        yield 'stopped', abs(np.floor(par) + 1 - t)
    if whole and t <= s and b == 0 and o < 20:
        yield 'shortened', abs(np.floor(later_par(dls, A(s), A(20), A(o), A(0), np.array([0]))[0]) + 1 - t)
    if not whole and b == 0 and s > 0:
        u, lo, hi = 20 - x['b1'] / 6, .1, 8.
        for _ in range(40):
            mid = (lo + hi) / 2
            if later(dls, 20., 0, mid, True) - later(dls, u, x['w1'], mid, True) < s:
                lo = mid
            else:
                hi = mid
        if o * 6 <= x['b1'] + 5:
            yield 'first cut', abs(np.floor(later(dls, float(o), 0, lo, True)) + 1 - t)


def main(work, out):
    hits = [x for x in json.load(open(work + '/rain_hits.json')) if x['g'] == 'T20' and x['method'] == 'D/L' and x['target'] and x['date'] >= '2010']
    dls = reconstruct(json.load(open(work + '/rain_hits.json')))[0]
    c, d = states(work, 'T20')
    now = max(int(x['date'][:4]) for x in hits)
    rules, firsts = yearly(c, 'T20', 2010, now), first_yearly(d, 'T20', 2010, now)
    rows, left = [], 0
    A = lambda v: np.array([v], float)
    for x in hits:
        fits = sorted(((m, k) for k, m in stories(x, dls)), key=lambda q: q[0])
        if not fits or fits[0][0] > 2:
            left += 1
            continue
        k, p = fits[0][1], rules[int(x['date'][:4])]
        s, t, o = x['s1'], x['target'], int(x['target_overs'])
        r = dict(kind=k, **{q: x[q] for q in 'comp mid date venue first second s1 b1 w1 s2 b2 w2 target target_overs winner event'.split()})
        if k == 'stopped':
            u, w = A(20 - x['b2'] / 6), np.array([x['w2']])
            r['chance'] = chance(p, u, w, A(s + 1 - x['s2']), A(s + 1), 'T20')[0]
            grid = np.arange(0, s + 1.)
            r['ours'] = int(np.argmax(chance(p, u, w, s + 1 - grid, A(s + 1), 'T20') > .5))
        else:
            full = s + 1. if k == 'shortened' else total_from(firsts[int(x['date'][:4])][0], 'T20', A(20 - x['b1'] / 6), np.array([x['w1']]), A(s))[0] + 1
            zero = np.array([0])
            r['full'] = float(full - 1)
            r['before'] = chance(p, A(20), zero, A(full), A(full), 'T20')[0]
            r['chance'] = chance(p, A(o), zero, A(t), A(full), 'T20')[0]
            r['ours'] = int(need_after(p, A(20), zero, A(full), A(full), A(o), 'T20')[0])
        rows.append({q: (round(float(v), 3) if isinstance(v, (float, np.floating)) else v) for q, v in r.items()})
    print(len(hits), 'matches', len(rows), 'explained', left, 'left out', {k: sum(r['kind'] == k for r in rows) for k in ('stopped', 'shortened', 'first cut')})
    wrong = [r for r in rows if r['kind'] == 'stopped' and (r['chance'] > .5) != (r['winner'] == r['second'])]
    print('stopped with the side behind on ours winning:', len(wrong))
    for r in sorted(wrong, key=lambda r: -abs(r['chance'] - .5)):
        print('  ', r['date'], r['comp'], r['first'], r['s1'], 'v', r['second'], f"{r['s2']}/{r['w2']} in {r['target_overs']}", 'DLS to win', r['target'], 'ours', r['ours'], 'chasers', r['chance'], 'won by', r['winner'])
    rest = [r for r in rows if r['kind'] != 'stopped' and r['winner']]
    w = np.array([r['winner'] == r['second'] for r in rest], float)
    f = lambda q: np.mean([r[q] for r in rest]).round(3)
    print('new targets', len(rest), 'chasers won', w.mean().round(3), '+-', (w.std() / len(w) ** .5).round(3), 'our chance at the real target', f('chance'), 'before the rain', f('before'), 'log loss', -np.mean([np.log(r['chance'] if y else 1 - r['chance']) for r, y in zip(rest, w)]).round(3))
    for r in sorted(rest, key=lambda r: -abs(r['chance'] - r['before']))[:14]:
        print('  ', r['kind'], r['date'], r['comp'], r['first'], f"{r['s1']}/{r['w1']} ({r['b1'] / 6:.1f})", 'v', r['second'], 'DLS', r['target'], 'in', r['target_overs'], 'ours', r['ours'], 'chance', r['before'], '->', r['chance'], 'won by', r['winner'])
    json.dump(rows, open(out, 'w'), indent=0)


if __name__ == '__main__':
    main(*sys.argv[1:])
