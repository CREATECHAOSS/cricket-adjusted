"""Why the order of bowlers is worth so little: numbers for the write-up of The Bowling Plan. Explains the past; nothing here is a forecast.

    python scripts/heavy.py --need 2.5 scripts/attack_why.py WORK

1. Is there such a thing as a specialist? How much of a bowler's own-phase skill, learnt from earlier years, shows up in the next two;
   and the same in made-up seasons where a known amount of it was planted, to show the method would have found it.
2. In runs an innings: what a perfect plan would add, what a better attack would add, pace against spin, and where a good man saves most.
"""
import pickle
import sys

import numpy as np
from attack_model import PH, Side, cut, design, read
from attack_test import boot_ratio, innings


def specialists(d, label):
    out, together = [], []
    for y in range(2015, 2026, 2):
        old, new = cut(d, d['year'] < y), cut(d, (d['year'] >= y) & (d['year'] < y + 2))
        m = Side(old, 'tot', 5.)
        A, s = m.A['bowler'], m.S['bowler']
        own = A - A.mean(1, keepdims=True)
        nu, z = m.state(new) * np.exp(m.own(new)), own[new['bowler'], PH[new['over']]]
        together.append(s[0, 2] / np.sqrt(s[0, 0] * s[2, 2]))
        out.append(((new['tot'] - nu) * z + nu * z * z, nu * z * z, new['m']))
    a, b, c = (np.concatenate([o[i] for o in out]) for i in range(3))
    print(f'{label:24s} powerplay and death skill go together {min(together):.2f} to {max(together):.2f}; own-phase skill that carries over %.2f (%.2f to %.2f)' % boot_ratio(a, b, c), flush=True)


def main(work):
    d = read(work)
    specialists(d, 'real')
    m, r, ph = Side(d, 'tot', 50.), np.random.default_rng(3), PH[d['over']]
    base = m.state(d) * np.exp(m.A['bat'][d['bat'], ph] + m.A['venue'][d['venue'], 0] + m.A['day'][np.unique(d['i'], return_inverse=True)[1], 0] + m.A['bowler'].mean(1)[d['bowler']])
    for s in (0, .04, .08):
        v = r.normal(0, s, (m.n['bowler'], 3))
        v -= v.mean(1, keepdims=True)
        mu = base * np.exp(v[d['bowler'], ph])
        specialists(dict(d, tot=np.minimum(r.negative_binomial(mu / .83, 1 / 1.83), 7).astype('int8')), f'planted, {100 * s:.0f} in 100')
    O, _, _, C = pickle.load(open(f'{work}/overs_final.pkl', 'rb'))
    I = innings(O)
    print('runs an innings, 2022-26, as the plan sees it: same overs a man, best order %.2f; best shares too %.2f; captains against a random order %.2f' % (
        (I['real'] - I['order']).mean(), (I['real'] - I['best']).mean(), (I['own'] - I['real']).mean()))
    q = np.quantile(I['equal'], [.1, .9])
    print('attacks: best tenth %.1f, worst tenth %.1f runs an innings against average' % (I['equal'][I['equal'] <= q[0]].mean(), I['equal'][I['equal'] >= q[1]].mean()))
    K = C.kind
    cost = [C.mu * (np.exp(K['tot'][k, PH]) - 1) - C.w * C.q * (np.exp(K['wkt'][k, PH]) - 1) for k in (0, 1)]
    print('spin less pace, runs an over, by phase', [round(float((cost[1] - cost[0])[PH == j].mean()), 2) for j in range(3)])
    a, b = C.mu * .07, C.w * C.q * .1                                # a man 7% tighter and 10% likelier to take a wicket
    print('a good man saves, runs an over: by over', (a + b).round(2).tolist(), 'of which wickets', b.round(2).tolist())
    print('a wicket is worth, by over', C.w.round(1).tolist())


if __name__ == '__main__':
    main(sys.argv[1])
