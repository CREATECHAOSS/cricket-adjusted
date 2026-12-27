"""Is the rain rule fairer? Tests on full matches cut short on paper.

    python scripts/rain_test.py WORK practice [1234]      # T20 2016-21, ODI 2011-19: used to check the tests have the power
    python scripts/rain_test.py WORK final [1234]         # T20 2022-26, ODI 2020-26: one look

THE RULE FOR PUBLISHING, written on 28 December 2026 before anything from the final seasons was scored.
Every season is judged with a model fitted on earlier seasons only. T20 and ODI pass or fail separately.
Opponents: simple run rate; the Duckworth-Lewis Standard Edition (its published 2002 table); and a rebuilt later edition
(DLS), its numbers worked back from targets on real scorecards of 2015-26, which can only flatter it.
 1. The leader. Chases are stopped at each over from the 5th (T20) or 20th (ODI). The side the rule has in front should be
    the side that went on to win. Needed: clearly better than run rate (95% range clear of zero, whole matches redrawn),
    and not behind either D/L on the average. We say "calls the leader better than D/L" only if that range is clear too.
 2. The target. Overs are lost at random in mid-chase. Boosted trees fitted on the held-out chases themselves say how
    likely the chase was before, and is after each rule's new target. Needed: ours moves it clearly less than all three.
 3. The total. First innings are stopped at each over and the full total foretold. Needed: clearly smaller squared misses
    than run rate and than D/L used either way (score scaled up, or score plus an average side's remaining runs).
A nearest-neighbour judge is printed beside the trees in 2 as a check; it does not decide.
What 2 calls fair, the same chance after the rain as before, is our choice. D/L aims at the same share of the first
side's score instead, and 1 is the test that does not depend on that choice.

Practice, 28 December: T20 leader 84.4% right against 78.6 run rate, 82.1 Standard, 82.0 rebuilt; chance moved 3.6 points
against 12.0, 8.1, 7.7; totals missed by 18.7 runs against 24.8, 25.9, 19.4. ODI 88.5% against 81.4, 86.8, 87.7; 6.5 points
against 18.8, 9.1, 9.3; 31.5 runs against 44.8, 40.7, 32.9. All differences clear of zero.

THE FINAL LOOK, 28 December. T20, 2,737 chases of 2022-26: PASSED on all three. Leader 84.9% right against 79.4 run rate,
82.5 Standard, 82.4 rebuilt (+2.4, range 1.7 to 3.1, over the Standard); chance moved 3.6 points against 12.6, 8.0, 7.7;
totals missed by 19.6 runs against 25.7, 27.9, 20.8. ODI, 342 chases of 2020-26: NOT PASSED. Clearly better than run rate
throughout and ahead of both D/L editions on all three, but not clearly: leader +1.2 (-0.5 to +3.0), chance moved -1.2
(-2.5 to +0.2) against the Standard, totals -36 squared runs (-78 to +7). So nothing is published for ODIs.

A FOURTH PART, for T20 first innings that rain ends early, written after that look but before this part was run on the
final seasons. The first side's lost overs are paid for at our price (runs so far + day factor x runs to come), which gives
a full-length score, and that score is then cut to the chasers' overs as in 2. Innings are cut at random after the 5th
over and the chasers get between 5 overs and as many as the first side faced. Two judges fitted on the held-out seasons
(first-innings states, and chases) say how far the chasers' chance moves. Needed for the calculator to offer it: moved
clearly less than under run rate, the Standard Edition and the rebuilt DLS.
"""
import json
import sys

import numpy as np
from scipy.optimize import minimize
from rain_dl import later, later_par, match_factor, reconstruct, share
from rain_rule import OVERS, USUAL, chance, fit, start, states, to_come, unpack, z_score

LOOKS = {'practice': {'T20': (2016, 2021), 'ODI': (2011, 2019)}, 'final': {'T20': (2022, 2026), 'ODI': (2020, 2026)}}
SHORTEST = {'T20': 5, 'ODI': 20}
MEMORY = {'T20': 6., 'ODI': 6.}         # years for a season to count half


def yearly(c, g, first, last):
    """The rule each season would have used: fitted on the seasons before it only, recent ones counting more."""
    out = {}
    for y in range(first, last + 1):
        k = (c['year'] < y) & ((c['left'] // 6 + c['match']) % (2 if g == 'T20' else 4) == 0)
        n = np.bincount(c['match'][k], minlength=c['match'].max() + 1)[c['match'][k]]
        out[y] = unpack(fit(g, *(c[q][k] for q in ('u', 'down', 'need', 'target', 'won')), 5. / n * .5 ** ((y - 1 - c['year'][k]) / MEMORY[g]))[0])
    return out


def each_year(rules, year, f):
    out = np.zeros(len(year))
    for y in np.unique(year):
        k = year == y
        out[k] = f(rules[y], k)
    return out


def pars(c, g, dls):
    """Tie scores of the three other rules at every state."""
    full, s, u, w = OVERS[g], c['target'] - 1., c['u'], c['down']
    return {'run rate': s * (1 - u / full), 'D/L standard': s * (1 - share(u * 6, w, full * 6)),
            'DLS rebuilt': later_par(dls, s, np.full(len(s), full), np.full(len(s), full), u, w)}


def needs_after(c, g, dls, u2):
    """Runs still wanted by each of the three after the chase drops from u to u2 overs left."""
    full, s, u, w = OVERS[g], c['target'] - 1., c['u'], c['down']
    F = np.full(len(s), float(full))
    lam, t = match_factor(dls, s, F), F == 20
    r = {'nothing done': s, 'run rate': s * (full - u + u2) / full,
         'D/L standard': s * (1 - share(u * 6, w, full * 6) + share(u2 * 6, w, full * 6)),
         'DLS rebuilt': s * (1 - (later(dls, u, w, lam, t) - later(dls, u2, w, lam, t)) / later(dls, F, 0, lam, t))}
    return {k: np.floor(v + 1e-9) + 1 - c['score'] for k, v in r.items()}


def need_after(p, u, w, need, target, u2, g):
    """Ours: the runs wanted that leave the chance where it was (never below 1)."""
    z = z_score(p, u, w, need, target, USUAL[g], OVERS[g])
    m = to_come(p, u2, w, target, USUAL[g])
    f = u2 / OVERS[g]
    s = np.sqrt(p['c0'] * m + p['c1'] * m * m + 1)
    return np.maximum(np.round(m + .5 - s * (z - p['shift'][0] * f - p['shift'][1] * f * f)), 1)


def interval(x, match, n=2000, seed=0):
    """Mean over matches of a per-state number, with a 95% range from redrawing whole matches."""
    ids, i = np.unique(match, return_inverse=True)
    m = np.bincount(i, x) / np.bincount(i)
    r = np.random.default_rng(seed)
    b = [m[r.integers(0, len(m), len(m))].mean() for _ in range(n)]
    return m.mean(), *np.percentile(b, [2.5, 97.5])


def leaders(c, g, rules, dls, out):
    """1. If the match ended now: does the side the rule has in front go on to win?"""
    k = OVERS[g] - c['u'] >= SHORTEST[g]
    c = {q: v[k] for q, v in c.items()}
    ours = each_year(rules, c['year'], lambda p, k: chance(p, c['u'][k], c['down'][k], c['need'][k], c['target'][k], g))
    won = c['won'] == 1
    right = {'ours': (ours > .5) == won}
    for name, par in pars(c, g, dls).items():
        level = np.abs(c['score'] - par) < .5
        right[name] = np.where(level, .5, (c['score'] > par) == won)
    print(g, 'leader right:', {q: float(round(100 * interval(v.astype(float), c['match'], 2)[0], 2)) for q, v in right.items()})
    for q in list(right)[1:]:
        d = interval(100. * right['ours'] - 100. * right[q], c['match'])
        apart = right['ours'] != right[q]
        a, i = np.unique(c['match'][apart], return_inverse=True)
        out[g, 'leader', q] = d
        print(f'   ours less {q}: {d[0]:+.2f} points ({d[1]:+.2f} to {d[2]:+.2f}); they differ in {100 * apart.mean():.1f}% of overs, ours right {100 * right["ours"][apart].mean():.1f}%, {len(a)} matches')
    # level with par: how often do the chasers win? by wickets down, from a straight line in the lead
    for q in ('run rate', 'D/L standard', 'DLS rebuilt', 'ours'):
        if q == 'ours':
            lead = each_year(rules, c['year'], lambda p, k: 10 * z_score(p, c['u'][k], c['down'][k], c['need'][k], c['target'][k], USUAL[g], OVERS[g]))
        else:
            lead = (c['score'] - pars(c, g, dls)[q]) / np.sqrt(c['need'].clip(5) / 1.) * 3
        row = []
        for lo, hi in ((0, 1), (2, 3), (4, 5), (6, 7), (8, 9)):
            j = (c['down'] >= lo) & (c['down'] <= hi) & (np.abs(lead) < 5)
            row.append((f'{lo}-{hi}', int(100 * won[j].mean() + .5), int(j.sum())))
        print('   level with par, % won by wickets down,', q, row)


def judge(c, w, seed=0):
    from sklearn.ensemble import HistGradientBoostingClassifier
    X = lambda u, d, need, t: np.c_[u, d, need, t, need / u]
    m = HistGradientBoostingClassifier(max_iter=120, learning_rate=.08, max_leaf_nodes=16, min_samples_leaf=150, l2_regularization=20,
                                       monotonic_cst=[1, -1, -1, 0, -1], random_state=seed, early_stopping=False)
    m.fit(X(c['u'], c['down'], c['need'], c['target']), c['won'], sample_weight=w)
    return lambda u, d, need, t: m.predict_proba(X(u, d, need, t))[:, 1]


def neighbours(c, g):
    """A judge with no model at all: the share won of the 200 held-out overs most like this one."""
    from sklearn.neighbors import NearestNeighbors
    f = 20 / OVERS[g]
    X = lambda u, d, need, t: np.c_[u * f, 1.5 * d, 12 * need / (u + 1) * f ** .5, t / USUAL[g] * 4]
    m = NearestNeighbors(n_neighbors=200).fit(X(c['u'], c['down'], c['need'], c['target']))
    return lambda u, d, need, t: c['won'][m.kneighbors(X(u, d, need, t), return_distance=False)].mean(1)


def lost_overs(c, g, rules, dls, out, draws=20):
    """2. Overs lost in mid-chase, on paper. A judge that has seen none of the rules (boosted trees on the held-out chases
    themselves) says how likely the chase was before and is after each rule's new target."""
    r = np.random.default_rng(1)
    full, u = OVERS[g], c['u']
    least = 2 if g == 'T20' else 5
    u2 = np.floor(least + r.random(len(u)) * (u - least))
    k = (u2 < u) & (u > least) & (r.random(len(u)) < (.5 if g == 'T20' else .4))
    d = {q: v[k] for q, v in c.items()}
    u2 = u2[k]
    need = needs_after(d, g, dls, u2)
    need['ours'] = each_year(rules, d['year'], lambda p, k: need_after(p, d['u'][k], d['down'][k], d['need'][k], d['target'][k], u2[k], g))
    ids, i = np.unique(c['match'], return_inverse=True)
    res = {q: [] for q in need}
    tilt = {q: [] for q in need}
    for b in range(draws + 1):
        w = np.bincount(r.integers(0, len(ids), len(ids)), minlength=len(ids))[i].astype(float) if b else np.ones(len(i))
        j = judge(c, w, b)
        before = j(d['u'], d['down'], d['need'], d['target'])
        live = (before > .03) & (before < .97)
        ww = w[k][live]
        for q, n in need.items():
            after = np.where(n <= 0, 1, j(u2, d['down'], np.maximum(n, 1), d['target']))
            e = (after - before)[live]
            res[q].append(100 * np.average(np.abs(e), weights=ww))
            tilt[q].append(100 * np.average(e, weights=ww))
    print(g, 'chance moved by the new target, points:', {q: (float(round(v[0], 2)), 'to chasers', float(round(tilt[q][0], 2))) for q, v in res.items()}, len(u2))
    for q in list(need)[:-1]:
        x = np.array(res['ours']) - np.array(res[q])
        s = x[1:].std(ddof=1)
        out[g, 'lost overs', q] = (x[0], x[0] - 1.96 * s, x[0] + 1.96 * s)
        print(f'   ours less {q}: {x[0]:+.2f} ({x[0] - 1.96 * s:+.2f} to {x[0] + 1.96 * s:+.2f})')
    j, r = neighbours(c, g), {}
    before = j(d['u'], d['down'], d['need'], d['target'])
    live = (before > .03) & (before < .97)
    for q, n in need.items():
        r[q] = float(round(100 * np.abs(np.where(n <= 0, 1, j(u2, d['down'], np.maximum(n, 1), d['target'])) - before)[live].mean(), 2))
    print('   by nearest neighbours:', r)


# ---- first innings -------------------------------------------------------------------------------------------------

def total_from(q, g, u, w, score):
    """Final total: runs so far + a day factor times the usual runs to come. The day factor leans towards 1 early on."""
    p = unpack(np.r_[q[:12], np.zeros(5)])
    m = to_come(p, u, w, 1., 1.)
    usual = to_come(p, OVERS[g], 0, 1., 1.) - m
    day = ((score + np.exp(q[13])) / (np.maximum(usual, 1) + np.exp(q[13]))) ** q[12]
    return score + day * m


def total_fit(d, g, w):
    """Least squares on full totals, one row per over, `w` the weight of each."""
    q0 = np.r_[start(g)[:11], 0, .5, np.log(40.)]
    pull = np.r_[1, 1, np.full(9, .5), 1e-3, .5, 1]
    f = lambda x: (w * (total_from(q0 + x * pull, g, d['left'] / 6, d['down'], d['score']) - d['total']) ** 2).sum() / 900. / 6 + .5 * (x ** 2).sum()
    return q0 + minimize(f, np.zeros(14), method='L-BFGS-B', options=dict(maxiter=80)).x * pull


def first_yearly(d, g, first, last):
    out = {}
    for y in range(first, last + 1):
        k = (d['year'] < y) & ((d['left'] // 6 + d['match']) % 3 == 0)
        old = d['year'] < y
        out[y] = (total_fit({q: v[k] for q, v in d.items()}, g, .5 ** ((y - 1 - d['year'][k]) / MEMORY[g])),
                  np.average(d['total'][old][::7], weights=.5 ** ((y - 1 - d['year'][old][::7]) / MEMORY[g])))
    return out


def totals(d, g, first, last, out):
    """3. First innings cut short on paper: who foresees the full total best?"""
    fits = first_yearly(d, g, first, last)
    k = (d['year'] >= first) & (d['year'] <= last) & (OVERS[g] - d['left'] / 6 >= SHORTEST[g])
    d = {q: v[k] for q, v in d.items()}
    u, s, full = d['left'] / 6, d['score'], OVERS[g]
    P = share(d['left'], d['down'], full * 6)
    G = each_year(fits, d['year'], lambda f, k: f[1])
    guess = {'run rate': s * full / (full - u), 'D/L scaled up': s / (1 - P), 'D/L plus average': s + P * G,
             'ours': each_year(fits, d['year'], lambda f, k: total_from(f[0], g, u[k], d['down'][k], s[k]))}
    miss = {q: (v - d['total']) ** 2 for q, v in guess.items()}
    print(g, 'total missed by (root mean square):', {q: float(round(interval(v, d['match'], 2)[0] ** .5, 2)) for q, v in miss.items()})
    for q in list(guess)[:-1]:
        a = interval(miss['ours'] - miss[q], d['match'])
        out[g, 'totals', q] = a
        print(f'   ours less {q}, squared runs: {a[0]:+.0f} ({a[1]:+.0f} to {a[2]:+.0f})')


def first_cut(c, d, g, rules, dls, first, last, out, draws=20):
    """4. A first innings ended by rain with u overs unused; the chasers then get N overs."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    fits = first_yearly(d, g, first, last)
    k = (d['year'] >= first) & (d['year'] <= last)
    d = {q: v[k] for q, v in d.items()}
    r, full, u, w, s = np.random.default_rng(2), OVERS[g], d['left'] / 6, d['down'], d['score'].astype(float)
    won = np.zeros(max(c['match'].max(), d['match'].max()) + 1)
    won[c['match']] = c['won']
    y, X = won[d['match']], np.c_[u, w, s, s / (full - u)]
    k = (full - u >= 5) & (r.random(len(u)) < .5) & (s > 10)
    N = np.floor(5 + r.random(len(u)) * (full - u - 4))
    G, t, F = each_year(fits, d['year'], lambda f, k: f[1]), full == 20, np.full(len(u), float(full))
    r1, r2 = 1 - share(u * 6, w, full * 6), share(N * 6, 0, full * 6)
    lo, hi = np.full(len(u), .1), np.full(len(u), 8.)
    for _ in range(40):
        mid = (lo + hi) / 2
        up = later(dls, F, 0, mid, t) - later(dls, u, w, mid, t) < s
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    whole = each_year(fits, d['year'], lambda f, k: total_from(f[0], g, u[k], w[k], s[k])) + 1
    ours = each_year(rules, d['year'], lambda p, k: need_after(p, F[k], 0 * w[k], whole[k], whole[k], N[k], g))
    need = {'run rate': np.floor(s * N / (full - u)) + 1, 'D/L standard': np.floor(np.where(r2 < r1, s * r2 / r1, s + G * (r2 - r1))) + 1,
            'DLS rebuilt': np.floor(later(dls, N, 0, lo, t)) + 1, 'ours': ours}
    ids, res, tilt = np.unique(c['match']), {q: [] for q in need}, {q: [] for q in need}
    for b in range(draws + 1):
        m = np.bincount(ids[r.integers(0, len(ids), len(ids))], minlength=len(won)) if b else np.ones(len(won))
        j = judge(c, m[c['match']], b)
        a = HistGradientBoostingClassifier(max_iter=80, learning_rate=.08, max_leaf_nodes=8, min_samples_leaf=300, l2_regularization=20,
                                           monotonic_cst=[-1, 1, -1, -1], early_stopping=False).fit(X, y, sample_weight=m[d['match']])
        before = a.predict_proba(X[k])[:, 1]
        for q, n in need.items():
            e = j(N[k], 0 * w[k], n[k], whole[k]) - before
            res[q].append(100 * np.average(np.abs(e), weights=m[d['match'][k]]))
            tilt[q].append(100 * np.average(e, weights=m[d['match'][k]]))
    print(g, 'first innings cut, chance moved:', {q: (float(round(v[0], 2)), 'to chasers', float(round(tilt[q][0], 2))) for q, v in res.items()}, k.sum())
    for q in list(need)[:-1]:
        x = np.array(res['ours']) - np.array(res[q])
        e = x[1:].std(ddof=1)
        out[g, 'first cut', q] = (x[0], x[0] - 1.96 * e, x[0] + 1.96 * e)
        print(f'   ours less {q}: {x[0]:+.2f} ({x[0] - 1.96 * e:+.2f} to {x[0] + 1.96 * e:+.2f})')


def main(work, look, parts='123'):
    dls = reconstruct(json.load(open(work + '/rain_hits.json')))[0]
    out = {}
    for g, (first, last) in LOOKS[look].items():
        c, d = states(work, g)
        if set(parts) & set('124'):
            rules = yearly(c, g, first, last)
        k = (c['year'] >= first) & (c['year'] <= last)
        t = {q: v[k] for q, v in c.items()}
        print('\n', look, g, first, last, len(np.unique(t['match'])), 'chases')
        if '1' in parts:
            leaders(t, g, rules, dls, out)
        if '2' in parts:
            lost_overs(t, g, rules, dls, out)
        if '3' in parts:
            totals(d, g, first, last, out)
        if '4' in parts and g == 'T20':
            first_cut(t, d, g, rules, dls, first, last, out)
    return out


if __name__ == '__main__':
    main(*sys.argv[1:])
