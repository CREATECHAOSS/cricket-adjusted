"""The Auction Brain: what a signing will be worth next season, from what was known on the day.

worth   runs better than a stand-in in that IPL (Runs Added with bat and ball, plus .05 for every ball he bats or bowls).
        A man who never plays is worth 0. Wins = worth / RUNS_A_WIN.
brain   half `parts`: how many balls he is likely to bat and bowl, times what he adds a ball; half `line`: one heavily damped
        regression on everything known. Both learn from earlier seasons' signings only, and neither sees a price or who was kept.
Rivals  each turned into a forecast by the line that fitted the same earlier seasons best:
        `last`  his worth in the last IPL;  `price`  what he cost as a share of the purse, and its square root
"""
import numpy as np
import pandas as pd

SPARE = .05


def features(t):
    g = lambda c: t[c].fillna(0).to_numpy(float)
    x = {}
    for h in ('2', '5'):                                             # what he adds a ball beyond a stand-in
        x['b' + h], x['w' + h] = g('rb' + h) + SPARE * t.seen, g('rw' + h) + SPARE * t.seen
    lb = lambda v: np.log1p(v / 60)
    for c in ('nb2', 'nw2', 'nb5', 'nw5', 'bf1', 'bb1', 'bf1o', 'bb1o', 'bfs', 'bbs', 'ibf1', 'ibb1', 'ibf2', 'ibb2', 'ever'):
        x[c] = lb(g(c))
    for c in ('worth1', 'worth2', 'worth3'):
        x[c] = g(c) / 30
    for c in ('in1', 'in2', 'abroad', 'seen', 'new'):
        x[c] = g(c)
    x['idle'], x['first'] = np.minimum(g('idle'), 3), np.minimum(g('first'), 12) / 6
    age = t.age.astype(float)
    x['capped'] = age.notna().to_numpy(float)
    x['old'], x['young'] = (age - 32).clip(0, 10).fillna(0).to_numpy() / 4, (25 - age).clip(0, 8).fillna(0).to_numpy() / 4
    x['pb'], x['pw'], x['pbi'], x['pwi'] = x['b5'] * x['bf1'], x['w5'] * x['bb1'], x['b5'] * x['ibf1'], x['w5'] * x['ibb1']
    x['usual'] = (x['worth1'] + .6 * x['worth2'] + .35 * x['worth3']) / 1.95
    return pd.DataFrame({k: np.asarray(v, float) for k, v in x.items()}, index=t.index)


def ridge(X, y, w, lam):
    m, s = np.average(X, axis=0, weights=w), X.std(0) + 1e-9
    Z = (X - m) / s
    c = np.average(y, weights=w)
    b = np.linalg.solve((Z * w[:, None]).T @ Z + lam * np.eye(Z.shape[1]), (Z * w[:, None]).T @ (y - c))
    return lambda Q: (Q - m) / s @ b + c


USE = ['in1', 'in2', 'abroad', 'seen', 'new', 'idle', 'first', 'capped', 'old', 'young', 'ever']
BAT, BOWL = ['nb2', 'nb5', 'bf1', 'bf1o', 'bfs', 'ibf1', 'ibf2', 'b2', 'b5'], ['nw2', 'nw5', 'bb1', 'bb1o', 'bbs', 'ibb1', 'ibb2', 'w2', 'w5']


def forecast(old, new, how):
    if how == 'brain':
        return (forecast(old, new, 'parts') + forecast(old, new, 'line')) / 2
    X, Q, y, w = features(old), features(new), old.worth.to_numpy(), np.where(old.new == 1, 1., .5)
    if how == 'parts':                                               # balls he'll bat and bowl, times what he adds a ball
        f, q = {}, {}
        for r, cols, n in (('b', BAT, 'bf'), ('w', BOWL, 'bb')):
            c = USE + cols
            z = ridge(X[c].to_numpy(), np.sqrt(old[n].to_numpy()), w, 30.)
            sd = np.average((np.sqrt(old[n].to_numpy()) - z(X[c].to_numpy())) ** 2, weights=w)
            f[r], q[r] = (np.maximum(z(v[c].to_numpy()), 0) ** 2 + sd for v in (X, Q))
        S = lambda v, n: np.column_stack([n['b'] * v.b5, n['w'] * v.w5, n['b'] * v.b2, n['w'] * v.w2, v.worth1 * 30, v.worth2 * 30, n['b'], n['w'], v.abroad * 10, v.seen * 10])
        A, B = S(X, f), S(Q, q)
        return ridge(A, y, w, 60.)(B)
    if how == 'line':
        return ridge(X.to_numpy(), y, w, 400.)(Q.to_numpy())
    if how == 'last':
        Z = lambda t: np.column_stack([t.worth1, t.in1])
    if how == 'price':
        Z = lambda t: np.column_stack([t.pct, np.sqrt(t.pct), t.new])
    return ridge(Z(old).astype(float), y, w, 1.)(Z(new).astype(float))


def walk(t, first, last, hows):
    out = []
    for y in range(first, last + 1):
        new = t[t.season == y].copy()
        for h in hows:
            new['f_' + h] = forecast(t[t.season < y], new, h)
        out.append(new)
    return pd.concat(out)

