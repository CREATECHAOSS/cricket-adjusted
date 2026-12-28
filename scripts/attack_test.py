"""Is there a best way to spend 20 overs? The test of The Bowling Plan, on seasons it never saw.

    python scripts/heavy.py --need 2.5 scripts/attack_test.py WORK practice power
    python scripts/heavy.py --need 2.5 scripts/attack_test.py WORK final

THE RULE, written after practising on 2015-21 and before looking at 2022-26. The plan gives each bowler a cost in each over, learnt
only from the years before. It is judged once on 2022-26. A page that plans an attack is published only if ALL THREE pass, each
with its whole 95% range (whole matches redrawn) above zero:

  1. Over by over (`order`). Against what was expected as the over began, and against the rest of the same innings, overs given to
     the man the plan wanted there cost less than his usual. 1 is a perfect plan, 0 a useless one.
  2. Closer sides (`gap`). Among attacks with as many men used and as much to gain, the third of sides furthest from the plan give
     away more than the third closest to it.
  3. Totals (`own`). First-innings totals called at the toss, each man named bowling when he usually does, miss by less than the
     same call with the same overs a man bowled at any time.

If only some pass, it is written up in the README with all three results, and nothing on the site tells a captain what to do.

Known beforehand. In practice: 1 gave 0.59 (0.16 to 1.07), 2 pointed the wrong way (-1.05 runs, -2.79 to 0.80), 3 gained nothing
(-0.32, -0.75 to 0.11). In made-up seasons where the plan is exactly right, 1 passes 100 times in 100, 2 passes 39 and 3 passes 3;
where it is useless they pass 5, 2 and 0. So a fail at 2 or 3 does not show the plan is wrong. It shows that timing is worth too
little to be seen in a side's results, which is an answer to the question. Test 2 also leans against the plan: a weak bowler gets
his full four overs mostly on days he is bowling well.
Reported beside it, but not part of the rule: how well WHO bowls carries over (`who`), and what the best plan is worth in runs.
"""
import sys

import numpy as np
from attack_model import PH, Side, cut, design, read
from attack_plan import BALLS, Costs, best, share

LOOKS = {'practice': (2015, 2021), 'final': (2022, 2026)}


def usual_slot(d, people):
    """Where each batter has usually come in, from earlier matches (7 if he has none)."""
    first = np.unique(d['i'].astype('int64') * 100000 + d['bat'], return_index=True)[1]
    n, s = np.bincount(d['bat'][first], minlength=people), np.bincount(d['bat'][first], np.maximum(d['slot'][first], 2), people)
    return (s + 7) / (n + 1)


def facing(d):
    """Share of each over's balls faced by the man at each place in the order: 20 x 11."""
    k = d['inn'] == 0
    # places 1 and 2 are both openers: whoever faced second is told apart only by the slot count
    key = d['i'][k].astype('int64') * 100000 + d['bat'][k]
    u, at, inv = np.unique(key, return_index=True, return_inverse=True)
    i = d['i'][k][at]
    o = np.lexsort((at, i))
    start = np.r_[True, i[o][1:] != i[o][:-1]]
    rank = np.empty(len(o), int)
    rank[o] = np.arange(len(o)) - np.maximum.accumulate(np.where(start, np.arange(len(o)), 0))
    F = np.bincount(d['over'][k].astype(int) * 11 + np.minimum(rank[inv], 10), minlength=220).reshape(20, 11).astype(float)
    return F / F.sum(1, keepdims=True)


def overs(d, E, first, last, memory=5.):
    """One row per over bowled in the judged years: what it cost against what its state and batters said, average bowlers bowling.
    Everything about a year is learnt from the years before it. C is the plan's cost of that bowler in each of the 20 overs.
    Also every man named for each innings (E) with his usual overs, and how each innings ended."""
    out, before, ends, K = [], [], [], kinds(d)
    for y in range(first, last + 1):
        old, new = cut(d, d['year'] < y), cut(d, d['year'] == y)
        M = {q: Side(old, q, memory) for q in ('tot', 'wkt')}
        C = Costs(old, M['tot'], M['wkt'])
        T = C.table(M['tot'], M['wkt'], np.arange(int(d['n_bowler'])), K)
        ph, k = PH[new['over']], new['kind']
        # an average bowler of the usual mix of pace and spin: take out his style in this phase, put in the mix
        e = {q: m.state(new) * np.exp(m.A['bat'][new['bat'], ph] + m.A['venue'][new['venue'], 0] - C.kind[q][k, ph]) for q, m in M.items()}
        W = C.W[new['over'], new['down']]
        r = new['tot'] - e['tot'] - W * (new['wkt'] - e['wkt'])
        full = new['i'].astype('int64') * 20 + new['over']
        key, at, j = np.unique(full, return_index=True, return_inverse=True)
        s = lambda v: np.bincount(j, v)
        # the order they were likely to bat in, and how it takes to pace and spin
        slot, F = usual_slot(old, int(d['n_bat'])), facing(old)
        pair, pi = np.unique(new['i'].astype('int64') * 100000 + new['bat'], return_inverse=True)
        inn, man = pair // 100000, pair % 100000
        o = np.lexsort((slot[man], inn))
        start = np.r_[True, inn[o][1:] != inn[o][:-1]]
        rank = np.arange(len(o)) - np.maximum.accumulate(np.where(start, np.arange(len(o)), 0))
        ids, ii = np.unique(inn[o], return_inverse=True)
        like, bats = np.zeros((len(ids), 20, 2)), np.zeros(len(ids))
        for x in range(20):                                          # the batting side's strength and the ground, in runs over an innings
            f = F[x, np.minimum(rank, 10)]
            bats += np.bincount(ii, f * (C.mu[x] * M['tot'].A['bat'][man[o], PH[x]] - C.w[x] * C.q[x] * M['wkt'].A['bat'][man[o], PH[x]]), len(ids))
        q = np.unique(new['i'], return_index=True)[1]
        bats += C.mu.sum() * M['tot'].A['venue'][new['venue'][q], 0]
        # what this league's innings have come to lately
        z = old['inn'] == 0
        _, h = np.unique(old['i'][z], return_inverse=True)
        t0, a0 = np.bincount(h, old['tot'][z]), np.unique(h, return_index=True)[1]
        lately = np.average(t0, weights=.5 ** (y - old['year'][z][a0].astype(float)))
        wt = .5 ** (y - old['year'][z][a0].astype(float))
        lg = (np.bincount(old['comp'][z][a0], wt * t0, 12) + 20 * lately) / (np.bincount(old['comp'][z][a0], wt, 12) + 20)
        for g in (0, 1):
            tr = C.mu * F[:, np.minimum(rank, 10)].T * M['tot'].A['taste'][man[o], g][:, None]
            tw = -C.w * C.q * F[:, np.minimum(rank, 10)].T * M['wkt'].A['taste'][man[o], g][:, None]
            for x in range(20):
                like[:, x, g] = np.bincount(ii, tr[:, x] + tw[:, x], len(ids))
        kb = K[new['bowler'][at]]
        # before the toss is forgotten: every man named who has bowled, his usual overs a match by phase (three matches' worth of the
        # average man mixed in), and the plan's cost of him in each over
        z = np.unique(old['i'].astype('int64') * 20 + old['over'], return_index=True)[1]
        N, B, past = int(d['n_bowler']), old['bowler'][z], np.isin(E['i'], old['i'])
        games = np.bincount(E['bowler'][past], minlength=N)
        given = np.bincount(B * 3 + PH[old['over'][z]], minlength=N * 3).reshape(N, 3)
        usual = (given + 3 * given.sum(0) / games.sum()) / (games[:, None] + 3)
        now = np.isin(E['i'], ids)
        ei, eb = E['i'][now], E['bowler'][now]
        like_e = np.where(K[eb][:, None] < 2, like[np.searchsorted(ids, ei), :, np.minimum(K[eb], 1)], 0)
        q, first_ball = np.unique(new['i'], return_index=True)
        last_ball = np.r_[first_ball[1:], len(new['i'])] - 1
        done = (new['over'][last_ball] == 19) | (new['down'][last_ball] + new['fell'][last_ball] >= 10)
        before.append(dict(i=ei, usual=usual[eb], C=T[eb] + like_e))
        ends.append(dict(i=q, m=new['m'][last_ball], comp=new['comp'][last_ball], year=new['year'][last_ball], bats=bats, league=lg[new['comp'][last_ball]],
                         tot=np.bincount(np.searchsorted(q, new['i']), new['tot']), done=done))
        extra = np.where(kb[:, None] < 2, like[np.searchsorted(ids, new['i'][at]), :, np.minimum(kb, 1)], 0)
        out.append(dict(i=new['i'][at], m=new['m'][at], inn=new['inn'][at], over=new['over'][at].astype(int), bowler=new['bowler'][at], side=new['side'][at], comp=new['comp'][at], year=new['year'][at], kind=kb,
                        balls=s(np.ones(len(j))), cost=s(r), runs=s(new['tot'] - e['tot']), wkts=s(new['wkt'] - e['wkt']), tot=s(new['tot'] * 1.), exp=s(e['tot']),
                        C=T[new['bowler'][at]] + extra, bats=bats[np.searchsorted(ids, new['i'][at])], league=lg[new['comp'][at]], taste=extra, seen=np.bincount(old['bowler'], minlength=int(d['n_bowler']))[new['bowler'][at]]))
    join = lambda v: {q: np.concatenate([x[q] for x in v]) for q in v[0]}
    return join(out), join(before), join(ends), C


def kinds(d):
    k = np.full(int(d['n_bowler']), 2)
    k[d['bowler']] = d['kind']
    return k


def centre(v, *groups):
    v = v.astype(float).copy()
    for _ in range(6 if len(groups) > 1 else 1):
        for g in groups:
            v -= (np.bincount(g, v) / np.maximum(np.bincount(g), 1))[g]
    return v


def code(*v):
    c = np.zeros(len(v[0]), 'int64')
    for x in v:
        c = c * 3000 + np.asarray(x).astype('int64')
    return np.unique(c, return_inverse=True)[1]


def draws(m, n=2000, seed=0):
    """How many times each match is drawn, redrawn n times."""
    _, k = np.unique(m, return_inverse=True)
    r, top = np.random.default_rng(seed), k.max() + 1
    return k, np.stack([np.bincount(r.integers(0, top, top), minlength=top) for _ in range(n)]).astype('float32')


def boot_ratio(num, den, m, seed=0):
    """Ratio of sums with whole matches redrawn."""
    k, W = draws(m, seed=seed)
    a, b = np.bincount(k, num, W.shape[1]), np.bincount(k, den, W.shape[1])
    return a.sum() / b.sum(), *np.percentile((W @ a) / (W @ b), [2.5, 97.5])


def slope(y, X, D):
    """Least squares through the centred columns X, with whole matches redrawn: the first column's slope and its 95% range."""
    k, W = D
    X = X.reshape(len(y), -1)
    p, n = X.shape[1], W.shape[1]
    G = np.stack([np.bincount(k, X[:, i] * X[:, j], n) for i in range(p) for j in range(p)], 1)
    H = np.stack([np.bincount(k, X[:, i] * y, n) for i in range(p)], 1)
    f = lambda w: np.linalg.solve((w @ G).reshape(-1, p, p), (w @ H)[..., None])[..., 0, 0]
    return f(np.ones((1, n)))[0], *np.percentile(f(W), [2.5, 97.5])


def by_over(O):
    """The clean test: every over against what was expected as it began. Slope 1 is a perfect plan, 0 a useless one."""
    n, w = np.arange(len(O['i'])), O['balls'] / BALLS
    lev, all_ = O['C'].mean(1) * w, O['C'][n, O['over']] * w
    cell, inn, D = code(O['over'], O['inn'], O['year']), code(O['i']), draws(O['m'])
    c = lambda v: centre(v, cell, inn)
    return {'who': slope(c(O['cost']), c(lev), D), 'order': slope(c(O['cost'] - lev), c(all_ - lev), D), 'both': slope(c(O['cost']), c(all_), D)}


def innings(O):
    """Full innings with at least five men used: the plan's cost of what was done, of equal shares, and of the best that could be done."""
    I, at = np.unique(O['i'], return_index=True)
    rows = []
    for a, b in zip(at, np.r_[at[1:], len(O['i'])]):
        if b - a != 20:
            continue
        _, f, q = np.unique(O['bowler'][a:b], return_index=True, return_inverse=True)
        if len(f) < 5 or (np.bincount(q) > 4).any():
            continue
        U, x = O['C'][a:b][f], np.arange(20)
        rows.append((a, U[q, x].sum(), U.mean(1)[q].sum(), 20 * U.mean(), U[best(U, q), x].sum(), U[share(U, q), x].sum(), O['cost'][a:b].sum(), len(f), O['tot'][a:b].sum()))
    r = np.array(rows)
    a = r[:, 0].astype(int)
    out = {k: O[k][a] for k in ('i', 'm', 'inn', 'side', 'comp', 'year', 'bats', 'league')}
    return dict(out, at=a, real=r[:, 1], own=r[:, 2], equal=r[:, 3], order=r[:, 4], best=r[:, 5], cost=r[:, 6], men=r[:, 7].astype(int), tot=r[:, 8])


def closer(I, cost=None):
    """Did sides nearer the plan give away less, among attacks with as many men used and as much to gain?"""
    y = I['cost'] if cost is None else cost
    g = code(I['comp'], I['year']), code(I['inn'], I['year']), code(I['men'])
    D = draws(I['m'])
    c = lambda v: centre(v, *g)
    out = dict(slope=slope(c(y - I['equal']), np.column_stack([c(I['real'] - I['best']), c(I['best'] - I['equal'])]), D))
    w = c(I['real'] - I['best'])
    w = w - c(I['best'] - I['equal']) * (w @ c(I['best'] - I['equal'])) / (c(I['best'] - I['equal']) ** 2).sum()
    q, z = np.quantile(w, [1 / 3, 2 / 3]), c(y - I['equal'])
    a, b = w <= q[0], w > q[1]
    k, W = D
    n = W.shape[1]
    s = lambda v, j: W @ np.bincount(k[j], v[j], n) / (W @ np.bincount(k[j], minlength=n))
    v = s(z, b) - s(z, a)
    return dict(out, gap=(z[b].mean() - z[a].mean(), *np.percentile(v, [2.5, 97.5])), foretold=w[b].mean() - w[a].mean())


def called(B, Z):
    """First innings that ran their course: the plan's cost if every man named bowls as much and when he usually does; the same overs a
    man but at any time; and no word on the bowlers at all. All of it known at the toss."""
    k = (Z['i'] % 2 == 0) & Z['done']
    o = np.argsort(B['i'], kind='stable')
    a, b = np.searchsorted(B['i'][o], Z['i'][k]), np.searchsorted(B['i'][o], Z['i'][k], 'right')
    real, own, need = [], [], np.array([6, 9, 5])
    for x, y in zip(a, b):
        U, w = B['C'][o[x:y]], B['usual'][o[x:y]]
        if y - x < 5:
            real.append(np.nan)
            own.append(np.nan)
            continue
        for _ in range(30):                                          # share out the 20 overs, nobody past four
            w = w * need / w.sum(0)
            w = w * np.minimum(1, 4 / w.sum(1))[:, None]
        w = w * need / w.sum(0)
        real.append((np.stack([U[:, PH == j].mean(1) for j in range(3)], 1) * w).sum())
        own.append((U.mean(1) * w.sum(1)).sum())
    out = {q: v[k] for q, v in Z.items()}
    out.update(real=np.array(real), own=np.array(own))
    ok = ~np.isnan(out['real'])
    out = {q: v[ok] for q, v in out.items()}
    return dict(out, none=np.zeros(ok.sum()))


def totals(I, J, tot=None, fit=None):
    """First-innings totals called at the toss with the usual plan, against the same overs a man at any time (`own`) and against no word
    on the bowlers (`none`). Weights for the league, the batting and the attack come from the practice seasons `J`; `real` and `own`
    share theirs, so only the timing differs. Gain in squared error, in runs squared."""
    X = lambda I, k: np.column_stack([np.ones(len(I['m'])), I['league'], I['bats']] + ([I[k]] if k != 'none' else []))
    y, y0 = I['tot'] if tot is None else tot, J['tot'] if fit is None else fit
    fitted = {k: np.linalg.lstsq(X(J, k), y0, rcond=None)[0] for k in ('own', 'none')}
    e = {k: (lambda v: v - v.mean())(y - X(I, k) @ fitted['none' if k == 'none' else 'own']) for k in ('real', 'own', 'none')}
    k, W = draws(I['m'])
    out = {}
    for q in ('none', 'own'):
        g = e[q] ** 2 - e['real'] ** 2
        out[q] = (g.mean(), *np.percentile(W @ np.bincount(k, g) / W.sum(1), [2.5, 97.5]))
    return out, e['real'].std(), fitted['own']


if __name__ == '__main__':
    import os
    import pickle
    work, look = sys.argv[1:3]
    f = lambda l: f'{work}/overs_{l}.pkl'
    if not os.path.exists(f(look)):
        pickle.dump(overs(read(work), dict(np.load(f'{work}/elevens.npz')), *LOOKS[look]), open(f(look), 'wb'))
    O, B, Z, C = pickle.load(open(f(look), 'rb'))
    s = lambda v: '%.2f (%.2f to %.2f)' % tuple(v)
    I, H = innings(O), called(B, Z)
    J = called(*pickle.load(open(f('practice'), 'rb'))[1:3])
    print(look, len(O['i']), 'overs;', len(I['i']), 'full innings with five men or more; costs against average bowlers:',
          {k: round(float(I[k].mean()), 2) for k in ('real', 'own', 'equal', 'order', 'best')})
    print('over by over', {k: s(v) for k, v in by_over(O).items()})
    c = closer(I)
    print('innings: slope', s(c['slope']), 'furthest third less closest', s(c['gap']), 'foretold %.2f' % c['foretold'])
    t, sd, w = totals(H, J)
    print(len(H['m']), 'first innings called at the toss: gain over no bowlers', s(t['none']), 'over any order', s(t['own']), 'miss %.1f' % sd, 'weights', w.round(2),
          'spread of attack %.2f, of its timing %.2f' % (H['own'].std(), (H['real'] - H['own']).std()))
    if 'power' in sys.argv:                          # worlds where the plan is useless, six tenths right and right
        r, N = np.random.default_rng(0), 200
        g = code(I['comp'], I['year']), code(I['inn'], I['year']), code(I['men'])
        noise = centre(I['cost'] - I['equal'], *g)
        A = np.column_stack([np.ones(len(H['m'])), H['league'], H['bats'], H['own']])
        nt = H['tot'] - A @ np.linalg.lstsq(A, H['tot'], rcond=None)[0]
        D, n = draws(O['m'], 300), np.arange(len(O['i']))
        cells = code(O['over'], O['inn'], O['year']), code(O['i'])
        lev, all_ = O['C'].mean(1), O['C'][n, O['over']]
        x, y0 = centre(all_ - lev, *cells), centre(O['cost'], *cells)
        for true in (0, .6, 1):
            got = []
            for _ in range(N):
                p = r.permutation(len(noise))
                a = closer(I, I['equal'] + true * (I['real'] - I['equal']) + noise[p])
                y = H['league'] + H['bats'] + H['own'] + true * (H['real'] - H['own']) + r.permutation(nt)
                b = totals(H, H, y, y)[0]
                o = slope(true * x + r.permutation(y0), x, D) if _ < 40 else (0, 0, 0)
                got.append((o[1] > 0 if _ < 40 else np.nan, a['slope'][1] > 0, a['gap'][1] > 0, b['none'][1] > 0, b['own'][1] > 0))
            print('if the plan is', true, 'right, it passes: over by over, innings slope, thirds, totals over no bowlers, over any order:', np.nanmean(got, 0).round(2), flush=True)
