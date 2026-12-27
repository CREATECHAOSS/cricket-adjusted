"""Where the gain comes from, looked at after the final look (so it explains, it does not decide).

    python scripts/rain_why.py WORK

D/L starts every chase level, whether 120 or 220 is wanted. Ours says 220 is behind before a ball is bowled. This splits the
final T20 seasons by our chance at the start of the chase, to see what is left when a chase really does start level.
"""
import json
import sys

import numpy as np
from rain_dl import reconstruct
from rain_rule import chance, states
from rain_test import LOOKS, SHORTEST, each_year, interval, judge, need_after, needs_after, pars, yearly


def main(work):
    dls = reconstruct(json.load(open(work + '/rain_hits.json')))[0]
    c, _ = states(work, 'T20')
    a, b = LOOKS['final']['T20']
    rules = yearly(c, 'T20', a, b)
    k = (c['year'] >= a) & (c['year'] <= b)
    c = {q: v[k] for q, v in c.items()}
    n = len(c['u'])
    begin = each_year(rules, c['year'], lambda p, k: chance(p, np.full(k.sum(), 20.), np.zeros(k.sum(), int), c['target'][k], c['target'][k], 'T20'))
    ours = each_year(rules, c['year'], lambda p, k: chance(p, c['u'][k], c['down'][k], c['need'][k], c['target'][k], 'T20'))
    j = judge(c, np.ones(n))
    r = np.random.default_rng(1)
    u2 = np.floor(2 + r.random(n) * (c['u'] - 2))
    d = dict(c)
    need = needs_after(d, 'T20', dls, np.maximum(u2, 1))
    need['ours'] = each_year(rules, c['year'], lambda p, k: need_after(p, c['u'][k], c['down'][k], c['need'][k], c['target'][k], np.maximum(u2[k], 1), 'T20'))
    before = j(c['u'], c['down'], c['need'], c['target'])
    par = pars(c, 'T20', dls)
    won = c['won'] == 1
    for lo, hi in ((0, .3), (.3, .45), (.45, .55), (.55, .7), (.7, 1)):
        g = (begin >= lo) & (begin < hi)
        late = g & (20 - c['u'] >= SHORTEST['T20'])
        print(f'\nstart {lo}-{hi}: targets {c["target"][g].min()}-{c["target"][g].max()}, {len(np.unique(c["match"][g]))} chases, {100 * won[g & (c["u"] == 19)].mean():.0f}% won')
        for q in ('D/L standard', 'DLS rebuilt'):
            x = interval(100. * ((ours > .5) == won)[late] - 100. * ((c['score'] > par[q]) == won)[late], c['match'][late])
            near = late & (np.abs(c['score'] - par[q]) <= 5)
            m = interval(100. * won[near], c['match'][near])
            print(f'   {q}: leader, ours less it {x[0]:+.2f} ({x[1]:+.2f} to {x[2]:+.2f}); within 5 runs of its par {m[0]:.0f}% won ({m[1]:.0f} to {m[2]:.0f})')
        near = late & (np.abs(ours - .5) < .1)
        m = interval(100. * won[near], c['match'][near])
        s = g & (u2 >= 2) & (u2 < c['u']) & (before > .03) & (before < .97)
        print(f'   ours: 40-60% called, {m[0]:.0f}% won ({m[1]:.0f} to {m[2]:.0f})   chance moved:',
              {q: f'{100 * np.abs(j(u2, c["down"], np.maximum(v, 1), c["target"]) - before)[s].mean():.1f} ({100 * (j(u2, c["down"], np.maximum(v, 1), c["target"]) - before)[s].mean():+.1f})' for q, v in need.items() if q != 'nothing done'})


if __name__ == '__main__':
    main(sys.argv[1])
