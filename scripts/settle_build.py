"""The numbers behind the Getting In page, for T20s, the one format that passed (see settle_test.py).

    python scripts/heavy.py --need 3 scripts/settle_build.py WORK check     # runs still to come, foretold for 2022-26
    python scripts/heavy.py --need 3 scripts/settle_build.py WORK           # data/settle/settle.json
    python scripts/settle_build.py picture                                  # data/home/settle.svg, from that file

Each man has one number of his own, his level: how much likelier than the usual man in his place he is to be out on any
ball. Everybody shares the settling curve. Runs still to come follow from the two, his scoring speed, and how fast overs and
partners go. The standard innings is an IPL first innings, coming in when his place usually does.
"""
import json
import os
import sys

import numpy as np
from settle_model import OVERS, Model, context, cut, early, hinges, read, settling
from settle_test import Scores

G = 'T20'
FIRST = 300                                         # balls faced before a man is listed


def journey(S, model, s, own=None, speed=None):
    """Ball by ball from the first: chance of getting out, runs a ball, chance the innings is cut off, for each row of `s`."""
    n, T = len(s['slot']), S.T
    h, r, c = np.zeros((n, T)), np.zeros((n, T)), np.zeros((n, T))
    x = {k: v for k, v in s.items()}
    x['bowlq'] = np.full(n, S.meanq, 'float32')
    speed = S.speed[s['bat']] if speed is None else speed
    for t in range(T):
        over = s['over'] + S.pace * t
        x['t'] = np.full(n, t, 'int16')
        x['over'] = np.minimum(over, 19).astype(int)
        x['down'] = np.minimum(np.round(s['down'] + S.fall * t), 9).astype(int)
        z = model.offset(x)
        h[:, t] = np.exp(np.clip(z + (model.own(x) if own is None else own), -12, -.05))
        c[:, t] = np.where(over > 19, 1., S.cut[x['over'], x['down']])
        r[:, t] = S.rpb[S.tk[t], x['over']] * speed
    return h, r, c


def ahead(h, r, c):
    """Runs still to come at each ball, given he is there to face it."""
    V = np.zeros((h.shape[0], h.shape[1] + 1))
    for t in range(h.shape[1] - 1, -1, -1):
        V[:, t] = r[:, t] + (1 - h[:, t]) * (1 - c[:, t]) * V[:, t + 1]
    return V[:, :-1]


def check(d, begin=2022, end=2026):
    """Curve, speeds and the rest from before `begin`, levels from the year before; then real runs against called ones."""
    d = cut(d, d['year'] <= end)
    old = cut(d, d['year'] < begin)
    m, S = Model(old, G, 'shared'), Scores(old, G)
    S.meanq = float(old['bowlq'].mean())
    new = cut(d, d['year'] >= begin)
    k = new['t'] == 0
    start = cut(new, k)
    n = new['key'].max() + 1
    total, faced = np.bincount(new['key'], new['run'], n)[start['key']], np.bincount(new['key'], minlength=n)[start['key']]
    V = np.zeros((k.sum(), S.T))
    for y in range(begin, end + 1):
        past = cut(d, d['year'] < y)
        m.now = y
        m.learn(past, m.offset(past))
        S.speed = Scores(past, G).speed
        j = start['year'] == y
        V[j] = ahead(*journey(S, m, cut(start, j)))
    sofar = {t: np.bincount(new['key'][new['t'] < t], new['run'][new['t'] < t], n)[start['key']] for t in (0, 10, 20, 30)}
    for inn in (0, 1):
        for t, had in sofar.items():
            i = np.flatnonzero((faced > t) & (start['inn'] == inn))
            real, called = (total - had)[i], V[i, t]
            f = np.searchsorted(np.quantile(called, [.2, .4, .6, .8]), called)
            print(f'innings {inn + 1}, after {t} balls, {len(i)}: called {called.mean():.1f}, real {real.mean():.1f}; by fifth',
                  [(round(float(called[f == q].mean()), 1), round(float(real[f == q].mean()), 1)) for q in range(5)], flush=True)


def curve(d, m):
    """The settling curve with the state of the game held still, against the first ball, with 95% ranges; top order."""
    H = 0
    for s in range(0, len(d['t']), 200000):
        x = cut(d, slice(s, s + 200000))
        X = np.column_stack([context(x, G), settling(x, G)]).astype('float64')
        p = m.weight(x) * m.chance(x)
        H = H + (X * p[:, None]).T @ X
    C = np.linalg.inv(H + 3 * np.eye(len(H)))
    B = np.zeros((41, len(H)))
    B[:, -8:-2] = hinges(np.arange(41), G)
    z, sd = B @ m.beta, np.sqrt(np.einsum('ij,jk,ik->i', B, C, B))
    return [[round(float(v), 3) for v in np.exp(z + q * sd)] for q in (0, -1.96, 1.96)]


def pace(d):
    """Runs a ball by time in, against what the over, the wickets down and the batter's own usual speed would give."""
    i = d['over'] * 10 + d['down']
    cell = np.bincount(i, d['run'], 200) / np.maximum(np.bincount(i, minlength=200), 1)
    e = cell[i]
    n = int(d['people'])
    e = e * ((np.bincount(d['bat'], d['run'], n) + 60) / (np.bincount(d['bat'], e, n) + 60))[d['bat']]
    q = np.digitize(d['t'], [5, 10, 20, 30])
    k = d['t'] < 60
    f = lambda v: np.bincount(q[k], v[k])
    return dict(speed=(f(d['run'] * 1.) / f(e)).round(3).tolist(), real=(100 * f(d['run'] * 1.) / f(np.ones(len(e)))).round(0).tolist(),
                out=(100 * f(d['out'] * 1.) / f(np.ones(len(e)))).round(2).tolist())


def sides():
    """The country a man has played T20Is for, else the last team he batted for."""
    import pandas as pd
    from every_ball import load
    x = load('T20', ['comp', 'date', 'bat', 'striker_id']).drop_duplicates(['comp', 'date', 'striker_id'])
    x['intl'] = x.comp == 'T20I'
    return x.sort_values(['intl', 'date'], kind='stable').groupby('striker_id').bat.last().to_dict()


def tables(d, m, S, comps):
    """What assets/settle-engine.js needs to play out any innings: every effect as a plain table."""
    b, o, j = m.beta, len(OVERS[G]), 1
    over = np.r_[0, b[j:j + o - 1]][np.searchsorted(OVERS[G], np.arange(20), 'right') - 1]
    j += o - 1
    slot = np.zeros(12)
    slot[[s for s in range(1, 12) if s != 4]] = b[j:j + 10]
    j += 10
    w = np.arange(10)
    down = b[j] * w / 5 + b[j + 1] * (w >= 7) + b[j + 2] * (w >= 9)
    j += 3 + 1 + 2                                   # second innings and the rate a chase needs are left out: a first innings
    comp = np.r_[0, b[j:j + len(comps) - 1]][comps.index('IPL')]
    j += len(comps) - 1
    base = b[0] + comp + b[j] * S.meanq
    t = np.arange(S.T)
    h = hinges(t, G) @ b[-8:-2]
    return dict(base=round(float(base), 5), over=over.round(5).tolist(), slot=slot.round(5).tolist(), down=down.round(5).tolist(), top=h.round(5).tolist(),
                late=[round(float(b[-2]), 5), round(float(b[-1]), 5)], early=early(t, G).round(5).tolist(), cut=S.cut.round(5).tolist(), rpb=S.rpb.round(5).tolist(),
                kind=S.tk.tolist(), pace=round(float(S.pace), 5), fall=round(float(S.fall), 5))


def main(work, d):
    who = json.load(open(f'{work}/settle_{G}_people.json'))
    m, S = Model(d, G, 'shared'), Scores(d, G)
    recent = d['year'] >= 2022
    S.meanq = float(d['bowlq'][recent].mean())
    first = np.unique(d['key'], return_index=True)[1]
    n = int(d['people'])
    balls, outs, inns = np.bincount(d['bat'], minlength=n), np.bincount(d['bat'], d['out'], n).astype(int), np.bincount(d['bat'][first], minlength=n)
    a, sd = m.A[:, 0], np.sqrt(m.V[:, 0, 0])
    mid = np.average(a, weights=np.bincount(d['bat'], m.weight(d), n))        # the average man, by balls faced lately
    # usual place: where he has come in most, late years counting for more
    slot = np.maximum(d['slot'][first], 2)
    P = np.zeros((n, 12))
    np.add.at(P, (d['bat'][first], slot), m.weight(cut(d, first)))
    place = P.argmax(1)
    start = {int(p): int(np.median(d['over'][first][slot == p])) for p in range(2, 12)}
    start[2] = 0
    last, began = np.zeros(n, int), np.full(n, 9999)
    np.maximum.at(last, d['bat'], d['year'])
    np.minimum.at(began, d['bat'], d['year'])
    team = sides()
    keep = np.flatnonzero(balls >= FIRST)
    rows = [[who['names'][i], team.get(who['ids'][i], ''), int(place[i]), int(began[i]), int(last[i]), int(inns[i]), int(balls[i]), int(outs[i]),
             round(float(a[i] - mid), 4), round(float(sd[i]), 4), round(float(S.speed[i]), 4)] for i in keep[np.argsort(-balls[keep])]]
    T = tables(d, m, S, who['comps'])
    T['base'] = round(T['base'] + float(mid + .5 * np.median(sd[keep]) ** 2), 5)
    speed = float(np.average(S.speed, weights=np.bincount(d['bat'][recent], minlength=n)))
    out = dict(meta=dict(least=FIRST, men=len(rows), balls=int(len(d['t'])), innings=int(len(first)), years=[int(d['year'].min()), int(d['year'].max())], last=str(np.datetime64('2000-01-01') + int(d['day'].max())), start=start, speed=round(speed, 4), spread=round(float(np.sqrt(m.S[0, 0])), 3)),
               curve=curve(d, m), pace=pace(cut(d, d['year'] >= 2017)), table=T, players=rows)
    os.makedirs('data/settle', exist_ok=True)
    json.dump(out, open('data/settle/settle.json', 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, separators=(',', ':'))
    print(out['meta'], [c[::10] for c in out['curve']], out['pace'], 'bytes', os.path.getsize('data/settle/settle.json'))
    # a few innings played out here, for the engine's test
    s = keep[np.argsort(-balls[keep])][[0, 1, 2, 3, 3]]               # the fifth row only tells context() how many competitions there are
    p = place[s]
    x = dict(slot=np.where(p == 2, 1, p), bat=s, over=np.array([start[q] for q in p]), down=p - 2, inn=np.zeros(5, int), need=np.zeros(5, 'float32'),
             comp=np.r_[np.full(4, who['comps'].index('IPL')), len(who['comps']) - 1], ground=np.zeros(5, 'float32'), pitch=np.zeros(5, 'float32'))
    V = ahead(*journey(S, m, x, own=a[s] + .5 * np.median(sd[keep]) ** 2))
    json.dump({who['names'][s[j]]: [round(float(v), 3) for v in V[j, [0, 10, 30]]] for j in range(4)}, open('data/settle/fixture.json', 'w', newline='\n'))


def picture():
    """The home page's card: danger against the first ball, from the published file."""
    mid, lo, hi = json.load(open('data/settle/settle.json', encoding='utf-8'))['curve']
    x, y = lambda t: 130 + 19 * t, lambda v: 470 - 200 * v
    line = lambda c: ' '.join(f'{x(t):.0f},{y(v):.1f}' for t, v in enumerate(c))
    back = ' '.join(f'{x(t):.0f},{y(v):.1f}' for t, v in reversed(list(enumerate(lo))))
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs><rect width="960" height="540" fill="url(#g)"/>']
    for v in (0, 1, 2):
        out.append(f'<path d="M130 {y(v):.0f}H890" stroke="#33446e" stroke-width="2"/><text x="112" y="{y(v) + 9:.0f}" font-size="26" fill="#b9c6e4" text-anchor="end">{v}×</text>')
    out += [f'<polygon points="{line(hi)} {back}" fill="#ffb27a" opacity=".22"/>', f'<polyline points="{line(mid)}" fill="none" stroke="#ffb27a" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>',
            f'<circle cx="{x(0)}" cy="{y(1):.0f}" r="11" fill="#fff"/>', f'<text x="{x(10):.0f}" y="{y(mid[10]) + 72:.0f}" font-size="30" font-weight="600" fill="#fff">{mid[10]:.1f}× as likely to be out</text>',
            '<text x="130" y="515" font-size="26" fill="#b9c6e4">1st ball</text><text x="890" y="515" font-size="26" fill="#b9c6e4" text-anchor="end">41st</text></svg>']
    open('data/home/settle.svg', 'w', encoding='utf-8', newline='\n').write('\n'.join(out))


if __name__ == '__main__':
    if sys.argv[1] == 'picture':
        sys.exit(picture())
    work = sys.argv[1]
    d = read(work, G)
    check(d, *map(int, sys.argv[3:])) if sys.argv[2:3] == ['check'] else main(work, d)
