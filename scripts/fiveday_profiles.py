"""Player profiles and match tables for the five-day engine (assets/test-engine.js): how each Test player's balls end, and how
captains use their bowlers, declare and enforce the follow-on.

  python scripts/fiveday_profiles.py --raw-dir raw [--cache-dir DIR] --out FILE       # every Test, for trying the engine out
  python scripts/fiveday_profiles.py --raw-dir raw --backtest 2018 2023 --out DIR     # per season: profiles from earlier seasons
                                                                                      # only, plus that season's real matches

A ball that isn't a wide ends in one of seven ways: 0, 1, 2, 3, 4 or 6 off the bat, or a wicket to the bowler. The chance of
ending k is proportional to a product of factors:
  ball age x pace/spin, innings x pace/spin, overs bowled in the match x pace/spin x Asia or not, balls the batter has faced,
  wickets down, state of the match (lead or target against overs left), home side batting or bowling, length of the bowler's
  spell, overs he has bowled in the innings, host country x pace/spin, ground, season, batter, batter x pace/spin, bowler.
Factors are fitted as in draft_profiles.py: observed / expected events, shrunk toward 1 by a gamma prior.
Each player's are then moved so that his runs and wickets a ball in average conditions are those of his Test True Talent rating
(ridge_model.py's two models, refitted here on the same matches), and the other factors are fitted again around them.

An experiment: the engine failed its backtest (README, "Test engine"), so nothing here writes to data/ and no page reads it.

The overs a match really had (rain, bad light, slow over rates) aren't recorded. A draw shows them; a win on day d after T overs
says they were about 5T/d to 5T/(d-1). overs_available() turns that into a distribution for each host country.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parent))
import draft_profiles as dp  # noqa: E402
import fiveday_read  # noqa: E402
import ridge_model as rm  # noqa: E402
from bowler_styles import load_styles  # noqa: E402

RUNS, K, W = dp.RUNS, dp.K, dp.K - 1
CUTS = dict(age=(6, 12, 20, 30, 45, 60, 70), wear=(90, 180, 270, 360), set=(5, 10, 20, 35, 60, 100, 150),
            spell=(2, 4, 6, 8, 11), load=(5, 10, 15, 20, 30))
# state of the match: innings 1 by overs left; 2 and 3 by lead and overs left; 4 by runs an over needed and wickets down
STATE = dict(left1=(240, 330), lead2=(-100, 50), left2=(120, 240), lead3=(-150, -50, 50, 150, 250, 350), left3=(100, 160),
             rate4=(.75, 1.5, 2.5, 3.5, 4.5, 6, 9), down4=(4, 7))
FACED = np.array([95, 90, 95, 95, 85, 75, 60, 45, 32, 24, 16]) # balls a man faces in an innings, by place in the order
STATES = 3 + 9 + 21 + 24
ASIA = {'India', 'Sri Lanka', 'Bangladesh', 'Pakistan', 'UAE'}
FULL = 460                                        # the most overs a match can have; bins of ten
RECENT = 5                                        # seasons behind the rates of extras and run-outs
MIN_BALLS = 500                                   # batted or bowled, to be in the published file
LEVEL = 2                                         # seasons whose scoring the next one is expected to have
# ridge_model.py's prior SDs, tuned as there but on Tests before 2018, so no test season has any say in them
SDS = dict(
    scoring=dict(bat_spec=.17796, bat_tail=.29915, bowl_front=.12819, bowl_part=.12449, match=.08163, venue=4e-5, host=3e-5, era=3e-5, style_host=.04048),
    hazard=dict(bat_spec=.23902, bat_tail=.3772, bowl_front=.10906, bowl_part=.10515, match=.12267, venue=.00106, host=8e-5, era=6e-5, style_host=.06491),
    phi=2.3587)
SDS_EARLY = dict(                                 # the same on Tests before 2012, for backtests of 2012-2017
    scoring=dict(bat_spec=0.17774, bat_tail=0.31351, bowl_front=0.12727, bowl_part=0.11184, match=0.0772, venue=0.00026, host=0.00014, era=3e-05, style_host=0.02999),
    hazard=dict(bat_spec=0.25067, bat_tail=0.37289, bowl_front=0.11669, bowl_part=0.12179, match=0.12178, venue=0.0044, host=0.06018, era=5e-05, style_host=0.00012),
    phi=2.3619)
PRIOR = dict(age=30., inn=30., wear=30., set=30., wickets=30., state=60., home=30., spell=60., load=60., host=150., ground=250., season=100.)


# ----------------------------------------------------------------------------- the clock

def overs_available(M, prior=20.):
    """Overs each match could have had: per match its expected number, and per host country a distribution over bins of ten."""
    lo, hi, host = [], [], []
    for m in M:
        t = sum(i['overs'] for i in m['innings'])
        if m['result'] == 2:
            a, b = t, t
        else:
            d = min(m['days'], 5)
            a, b = max(5 * t / d, t), 5 * t / (d - 1) if d > 1 else FULL
        lo.append(min(a, FULL - 5)); hi.append(min(max(b, a), FULL - 1)); host.append(m['host'])
    n, mid = FULL // 10, np.arange(FULL // 10) * 10 + 5
    lo, hi, host = np.array(lo), np.array(hi), np.array(host)
    can = (mid[None] + 5 > lo[:, None]) & (mid[None] - 5 <= hi[:, None])
    p = np.full(n, 1 / n)
    for _ in range(300):
        post = can * p
        post /= post.sum(1, keepdims=True)
        p = (post.sum(0) + .05) / (len(M) + .05 * n)
    by = {}
    for h in sorted(set(host)):
        s, q = host == h, p.copy()
        for _ in range(100):
            w = can[s] * q
            w /= w.sum(1, keepdims=True)
            q = (w.sum(0) + prior * p) / (s.sum() + prior)
        by[h] = q
    post = can * np.array([by[h] for h in host])
    post /= post.sum(1, keepdims=True)
    return np.maximum(post @ mid, lo), p, by


# ----------------------------------------------------------------------------- where each ball stands

def situations(B, avail):
    """Per delivery, in the order bowled: index of every situation factor, and what they are made from."""
    key = B['match'].astype(np.int32) * 4 + B['inn']
    start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    size = np.diff(np.r_[start, len(key)])
    before = lambda x: (np.cumsum(x) - x) - np.repeat((np.cumsum(x) - x)[start], size)
    total = (B['runs'] + B['wide'] + B['noball'] + B['bye']).astype(np.int32)
    score, down = before(total), before((B['out'] > 0).astype(np.int32))
    M = B.matches
    base = np.zeros((len(M), 4), np.int32)          # overs bowled before each innings
    lead0 = np.zeros((len(M), 4), np.int32)         # batting side's lead before each innings
    side = np.zeros((len(M), 4), np.int8)
    for j, m in enumerate(M):
        t, runs = 0, [0, 0]
        for n, i in enumerate(m['innings']):
            base[j, n], side[j, n], lead0[j, n] = t, i['team'], runs[i['team']] - runs[1 - i['team']]
            t += i['overs']
            runs[i['team']] += i['runs']
    mi = B['match'], B['inn']
    spent = base[mi] + B['over']
    lead = lead0[mi] + score
    left = np.maximum(avail[B['match']] - spent, 1)
    # balls the striker has faced
    faced = (B['wide'] == 0).astype(np.int32)
    who = key.astype(np.int64) * 4096 + B['bat']
    order = np.argsort(who, kind='stable')
    f, w = faced[order], who[order]
    c = np.cumsum(f) - f
    head = np.flatnonzero(np.r_[True, w[1:] != w[:-1]])
    c -= np.repeat(c[head], np.diff(np.r_[head, len(w)]))
    seen = np.empty(len(w), np.int32)
    seen[order] = c
    spell, load = spells(B, key)
    return dict(score=score, down=np.minimum(down, 9), spent=spent, lead=lead, left=left, seen=seen, spell=spell, load=load, side=side[mi], key=key)


def spells(B, key):
    """Overs the bowler has already bowled in this spell (still going if he bowled the last over but one) and in this innings."""
    code = key.astype(np.int64) * 200 + B['over']
    first = np.flatnonzero(np.r_[True, code[1:] != code[:-1]])
    k, o, b = key[first], B['over'][first], B['bowl'][first]
    spell, load = np.zeros(len(first), np.int16), np.zeros(len(first), np.int16)
    now, last, long, n = -1, {}, {}, {}
    for j in range(len(first)):
        if k[j] != now:
            now, last, long, n = k[j], {}, {}, {}
        w = b[j]
        long[w] = long[w] + 1 if last.get(w) == o[j] - 2 else 0
        spell[j], load[j] = long[w], n.get(w, 0)
        last[w], n[w] = o[j], n.get(w, 0) + 1
    size = np.diff(np.r_[first, len(key)])
    return np.repeat(spell, size), np.repeat(load, size)


def state_index(inn, lead, left, down):
    """inn 0-3. In the fourth innings the runs still needed are 1 - lead."""
    cut = lambda k, x: np.searchsorted(STATE[k], x, side='right')
    return np.select([inn == 0, inn == 1, inn == 2],
                     [cut('left1', left), 3 + cut('lead2', lead) * 3 + cut('left2', left), 12 + cut('lead3', lead) * 3 + cut('left3', left)],
                     33 + cut('rate4', np.maximum(1 - lead, 1) / left) * 3 + cut('down4', down))


def blocks_of(B, S, spin):
    M = B.matches
    of = lambda x: np.array(x)[B['match']]
    cut = lambda k, x: np.searchsorted(CUTS[k], x, side='right')
    st = spin[B['bowl']]
    hosts, grounds = sorted({m['host'] for m in M}), sorted({m['venue'] for m in M})
    years = sorted({m['year'] for m in M})
    asia = of([m['host'] in ASIA for m in M]).astype(int)
    home_side = of([next((s for s in (0, 1) if rm.TEAM_COUNTRY.get(m['teams'][s]) == m['host']), -1) for m in M])
    home = np.where(home_side < 0, 1, np.where(home_side == S['side'], 0, 2))
    P = len(B.ids)
    i = lambda x: x.astype(np.int32)
    out = dict(
        age=(i(cut('age', B['over'] % 80) * 2 + st), 16, 'free'), inn=(i(B['inn'] * 2 + st), 8, 'free'),
        wear=(i((cut('wear', S['spent']) * 2 + st) * 2 + asia), 20, 'free'), set=(i(cut('set', S['seen'])), 8, 'free'),
        wickets=(i(S['down']), 10, 'free'), state=(i(state_index(B['inn'], S['lead'], S['left'], S['down'])), STATES, 'free'),
        home=(i(home), 3, 'free'), spell=(i(cut('spell', S['spell']) * 2 + st), 12, 'free'), load=(i(cut('load', S['load']) * 2 + st), 12, 'free'),
        host=(i(of([hosts.index(m['host']) for m in M]) * 2 + st), 2 * len(hosts), 'gamma'),
        ground=(i(of([grounds.index(m['venue']) for m in M])), len(grounds), 'gamma'),
        season=(i(of([years.index(m['year']) for m in M])), len(years), 'gamma'),
        bat=(i(B['bat']), P, 'gamma'), bowl=(i(B['bowl']), P, 'gamma'), bat_style=(i(B['bat'].astype(np.int32) * 2 + st), 2 * P, 'gamma'))
    return out, hosts, grounds, years


# ----------------------------------------------------------------------------- True Talent (ridge_model.py)

def ridge(B, train, styles, sds):
    """ridge_model.py's scoring and dismissal ratings from the training matches: runs and wickets a ball in neutral conditions,
    relative to the average player. sds: prior SDs, or None to estimate them on these matches."""
    legal = train[B['match']] & (B['wide'] == 0) & (B['noball'] == 0)
    a = B['over'][legal] % 80
    phase = (a >= 10).astype(np.int64) + (a >= 25) + (a >= 50) + (a >= 70)
    key = (((B['match'][legal].astype(np.int64) * 4 + B['inn'][legal]) * 5 + phase) * 2048 + B['bat'][legal]) * 2048 + B['bowl'][legal]
    u, at = np.unique(key, return_inverse=True)
    r, w = B['runs'][legal].astype(float), (B['out'][legal] == 1).astype(float)
    totals = np.column_stack([np.bincount(at, weights=x) for x in (np.ones(len(r)), r, r * r, w)])
    keys = list(zip((u // (2048 * 2048 * 20)).tolist(), (u // (2048 * 2048 * 5) % 4 + 1).tolist(), (u // (2048 * 2048) % 5).tolist(),
                    (u // 2048 % 2048).tolist(), (u % 2048).tolist()))
    M = {j: m for j, m in enumerate(B.matches) if train[j]}
    positions, apps = {}, Counter(p for m in M.values() for x in m['xi'] for p in x)
    for m in M.values():
        for i in m['innings']:
            for n, p in enumerate(i['order'], 1):
                positions.setdefault(p, []).append(n)
    balls = np.bincount(B['bowl'][legal], minlength=len(B.ids))
    data = rm.Data(keys, totals, {}, {}, {}, {p: dict(balls=int(n)) for p, n in enumerate(balls)}, Counter(),
                   {j: dict(date=m['date'], year=m['year'], venue=m['venue'], host=m['host'], teams=m['teams']) for j, m in M.items()},
                   {(j, n): m['teams'][i['team']] for j, m in M.items() for n, i in enumerate(m['innings'], 1)}, positions, apps)
    d = rm.make_design(data, {p: styles[p] for p in range(len(B.ids))})
    n, y, y2, wk = totals.T
    fits, used = [], {}
    for name, family, a, b in (('scoring', 'poisson', y, y2), ('hazard', 'binomial', wk, wk)):
        if sds is None:
            lam, phi = rm.eb_tune(d, n, a, b, family, 25, name)
            used[name] = {g: round(lam[g] ** -.5, 5) for g in lam}
        else:
            lam = {g: s ** -2 for g, s in sds[name].items()}
            phi = sds['phi'] if family == 'poisson' else 1.
        if family == 'poisson':
            used['phi'] = round(phi, 4)
        fits.append(rm.fit_glm(d, n, a, b, family, rm.penalty_vector(d, lam), phi))
    nb = (train[B['match']] & (B['out'] == 2)).sum() / n.sum()
    R = rm.ratings(*fits, d, n, nb)
    out = {}
    for role in ('bat', 'bowl'):
        level, x = d.levels[role], R[role]
        full = {k: np.full(len(B.ids), np.nan) for k in ('s', 'h', 'raa', 'avg')}
        full['s'][level], full['h'][level], full['raa'][level], full['avg'][level] = x['s'] / x['s_ref'], x['h'] / x['h_ref'], x['raa_ball'], x['avg']
        full['balls'] = np.zeros(len(B.ids))
        full['balls'][level] = np.asarray(d.X.T @ n).ravel()[d.blocks[role]]
        out[role] = full
    out['ref'] = R['bat']['ref']
    return out, used, positions


def newcomers(T, pos):
    """A man without a record is rated as others were in their first few hundred balls, by place in the order."""
    few = (T['bat']['balls'] > 0) & (T['bat']['balls'] < 400)
    for tail in (False, True):
        s = few & ((pos > 7) == tail)
        none = np.isnan(T['bat']['s']) & ((pos > 7) == tail)
        for k in ('s', 'h', 'raa'):
            T['bat'][k][none] = np.average(T['bat'][k][s], weights=T['bat']['balls'][s])
    s = (T['bowl']['balls'] > 0) & (T['bowl']['balls'] < 1500)
    for k in ('s', 'h', 'raa'):
        T['bowl'][k][np.isnan(T['bowl'][k])] = np.average(T['bowl'][k][s], weights=T['bowl']['balls'][s])


def to_talent(base, f, s, h):
    """Moves factors f (players x endings) so that, on average chances `base`, runs a ball are s and wickets h times the average."""
    p = base[None, :W] * f[:, :W]
    r, want = RUNS[:W].astype(float), s * (base @ RUNS)
    out = np.clip(base[W] * h, 1e-4, .5)
    lo, hi = np.full(len(f), -1.5), np.full(len(f), 1.5)
    for _ in range(40):
        x = (lo + hi) / 2
        q = p * np.exp(x[:, None] * r)
        low = (q @ r) / q.sum(1) * (1 - out) < want
        lo, hi = np.where(low, x, lo), np.where(low, hi, x)
    q *= ((1 - out) / q.sum(1))[:, None]
    return np.column_stack([q, out]) / base


# ----------------------------------------------------------------------------- the ball model

def fit_factors(end, blocks, train, rounds=12):
    """draft_profiles.fit_factors, for blocks that every ball belongs to: the same steps with events counted once."""
    F = {b: np.ones((n, K)) for b, (_, n, _) in blocks.items()}
    idx = {b: x[0][train] for b, x in blocks.items()}
    e = end[train]
    base = np.bincount(e, minlength=K) / len(e)
    prior = {}
    for k in range(K):
        hit, rate = e == k, np.full(len(e), base[k])
        O = {b: np.bincount(i[hit], minlength=blocks[b][1]).astype(float) for b, i in idx.items()}
        for it in range(rounds):
            for b, i in idx.items():
                old, split = F[b][:, k].copy(), b == 'bat_style'
                E = np.bincount(i, weights=rate, minlength=len(old)) / old
                if blocks[b][2] == 'free':
                    a = 5.
                else:
                    if it % 4 == 0:
                        prior[b, k] = dp.split_gamma(O[b].reshape(-1, 2), E.reshape(-1, 2), base[k]) if split else dp.best_gamma(O[b], E)
                    a = prior[b, k]
                new = (O[b] + a) / (E + a)
                if split:                          # against pace and spin: averages 1, his overall factor carries the rest
                    x, w = new.reshape(-1, 2), np.maximum(E, 1e-9).reshape(-1, 2)
                    new = (x / (np.sum(w * x, 1) / w.sum(1))[:, None]).ravel()
                elif blocks[b][2] == 'gamma':
                    new /= np.average(new, weights=np.maximum(E, 1e-9))
                F[b][:, k] = new
                rate *= (new / old)[i]
    print('  prior strength in events (large = little difference), by ending 0 1 2 3 4 6 W:')
    for b in blocks:
        if blocks[b][2] == 'gamma':
            print(f'    {b:12}' + ' '.join(f'{prior[b, k]:7.0f}' for k in range(K)))
    return F, base


def refit(end, blocks, train, F, base, T, rounds=6):
    """Fits every factor but the players' again, on chances that add up to 1, with the players held at T. Returns those chances too."""
    e = end[train]
    idx = {b: x[0][train] for b, x in blocks.items()}
    eta = np.zeros((len(e), K), np.float32) + np.log(base).astype(np.float32)
    eta += np.log(F['bat_style']).astype(np.float32)[idx['bat_style']]
    for role in ('bat', 'bowl'):
        eta += np.log(T[role]).astype(np.float32)[idx[role]]
    free = [b for b in blocks if b not in ('bat', 'bowl', 'bat_style')]
    for b in free:
        eta += np.log(F[b]).astype(np.float32)[idx[b]]
    seen = {b: np.bincount(idx[b] * K + e, minlength=blocks[b][1] * K).reshape(-1, K) for b in free}
    for _ in range(rounds):
        for b in free:
            p = np.exp(eta)
            p /= p.sum(1, keepdims=True)
            E = np.column_stack([np.bincount(idx[b], weights=p[:, k], minlength=blocks[b][1]) for k in range(K)])
            new = (seen[b] + PRIOR[b]) / (E / F[b] + PRIOR[b])
            eta += np.log(new / F[b]).astype(np.float32)[idx[b]]
            F[b] = new
    p = np.exp(eta)
    p /= p.sum(1, keepdims=True)
    return F, p


def swings(B, S, train, end, p):
    """How much matches and innings differ beyond luck, once everything known is allowed for: SDs of the log chance of a wicket
    and of the tilt towards runs, shared by a match and particular to an innings."""
    key = S['key'][train]
    n = (key.max() // 4 + 1) * 4
    out = {}
    r = RUNS.astype(float)
    mean = p @ r
    var = p @ (r * r) - mean ** 2
    for name, o, e, v in (('wicket', (end[train] == W).astype(float), p[:, W], p[:, W]), ('runs', r[end[train]], mean, var)):
        O, E, V = (np.bincount(key, weights=x, minlength=n) for x in (o, e, v))
        # residual in units of the effect: d = (O - E) / slope
        slope = E if name == 'wicket' else V
        O, E, V, slope = (x.reshape(-1, 4) for x in (O, E, V, slope))
        d, w = np.where(slope > 0, (O - E) / np.maximum(slope, 1e-9), 0), slope ** 2 / np.maximum(V, 1e-9)
        total = np.sum(w * d * d - (w > 0)) / np.sum(w)
        num = den = 0.
        for a in range(4):
            for b in range(a + 1, 4):
                c = np.sqrt(w[:, a] * w[:, b])
                num += np.sum(c * d[:, a] * d[:, b]); den += c.sum()
        shared = max(num / den, 0)
        out[name] = [round(float(np.sqrt(shared)), 4), round(float(np.sqrt(max(total - shared, 0))), 4)]
        same = [np.sum(np.sqrt(w[:, a] * w[:, b]) * d[:, a] * d[:, b]) / np.sum(np.sqrt(w[:, a] * w[:, b])) for a, b in ((0, 1), (0, 2), (1, 3), (1, 2), (2, 3), (0, 3))]
        print(f'  {name}: SD shared by a match {out[name][0]:.3f}, by one innings {out[name][1]:.3f}; covariances 1-2 1-3 2-4 2-3 3-4 1-4: ' + ' '.join(f'{x:+.4f}' for x in same))
    return out


# ----------------------------------------------------------------------------- captains

def logit(X, y, l2=1.):
    """Penalised logistic regression; the first column is the constant."""
    pen = np.r_[1e-6, np.full(X.shape[1] - 1, l2)]

    def f(c):
        z = X @ c
        q = 1 / (1 + np.exp(-z))
        return np.sum(np.logaddexp(0, z) - y * z) + .5 * pen @ (c * c), X.T @ (q - y) + pen * c
    return minimize(f, np.zeros(X.shape[1]), jac=True, method='L-BFGS-B', options=dict(maxiter=500)).x


def declare_features(inn, runs, lead, left, down):
    """What a captain looks at before an over. inn 0-2; the same sums are in test-engine.js."""
    one = np.ones(len(runs))
    w = down / 10
    if inn < 2:
        x = lead / 100 if inn else runs / 100
        return np.column_stack([one, np.minimum(runs, 700) / 100, np.minimum(x, 5), np.minimum(x, 5) ** 2 / 5, w, w * w, left / 100, (left / 100) ** 2])
    need = np.clip((lead + 1) / np.maximum(left, 10), 0, 12)      # runs an over the others would need
    x = np.clip(lead / 100, 0, 6)
    return np.column_stack([one, x, x * x / 5, np.minimum(need, 4), np.minimum(need, 4) ** 2 / 4, np.minimum(need, 12) / 4, w, left / 100, (left / 100) ** 2])


def declarations(B, S, train):
    """Chance of declaring before each over (from the second on), one regression per innings."""
    first = np.flatnonzero(np.r_[True, (S['key'][1:] != S['key'][:-1]) | (B['over'][1:] != B['over'][:-1])])
    out = []
    ends = {(j, n): i for j, m in enumerate(B.matches) for n, i in enumerate(m['innings'])}
    for inn in range(3):
        s = first[(B['inn'][first] == inn) & train[B['match'][first]] & (B['over'][first] > 0)]
        rows = [S['score'][s], S['lead'][s], S['left'][s], S['down'][s]]
        end = [(j, i) for (j, n), i in ends.items() if n == inn and i['declared'] and train[j]]
        # the over that never came
        extra = np.array([[i['runs'], 0, 0, min(i['wickets'], 9)] for _, i in end], float)
        last = {k: q for q, k in enumerate(S['key'])}     # last ball of every innings
        q = np.array([last[j * 4 + inn] for j, _ in end])
        total = (B['runs'] + B['wide'] + B['noball'] + B['bye'])[q]
        extra[:, 0], extra[:, 1], extra[:, 2] = S['score'][q] + total, S['lead'][q] + total, np.maximum(S['left'][q] - 1, 1)
        r = [np.r_[a, extra[:, c]] for c, a in enumerate(rows)]
        ok = (r[0] >= 100) | (r[1] > 100)
        y = np.r_[np.zeros(len(s)), np.ones(len(extra))]
        X = declare_features(inn, *[a[ok] for a in r])
        out.append(logit(X, y[ok], .5))
    return out


def follow_on(M, avail):
    rows, y = [], []
    for m, a in zip(M, avail):
        i = m['innings']
        if len(i) > 2 and i[0]['runs'] - i[1]['runs'] >= 200:
            rows.append([1, (i[0]['runs'] - i[1]['runs']) / 100, (a - i[0]['overs'] - i[1]['overs']) / 100, i[1]['overs'] / 100])
            y.append(i[2]['team'] == i[1]['team'])
    return logit(np.array(rows), np.array(y, float), .5)


CHOICE = ('share', 'opens x new ball', 'pace x new ball', 'spin x wear', 'spin x Asia', 'fresh', 'resting: overs', 'in a spell', 'spell', 'spell squared',
          'spell x spin', 'load', 'load squared', 'load x spin', 'rating', 'wickets today', 'wickets x in a spell', 'spin x mid ball', 'share x new ball')


def choice_features(share, opens, spin, rating, age, wear, asia, over, last, spell, load, took):
    """Everything is an array over candidates; last: the over he last bowled in this innings, or -1. The same sums are in test-engine.js."""
    new, on = float(age < 12), ((last >= 0) & (last == over - 2)).astype(float)
    fresh = (last < 0).astype(float)
    rest = np.where((last >= 0) & (on == 0), np.minimum(over - last, 30) / 10, 0)
    s, l = on * np.minimum(spell, 20) / 10, np.minimum(load, 60) / 10
    return np.stack(np.broadcast_arrays(share, opens * (age < 2), (1 - spin) * new, spin * wear / 100, spin * asia, fresh, rest, on, s, s * s, s * spin, l, l * l / 5,
                                        l * spin, rating, np.minimum(took, 5) / 5, np.minimum(took, 5) / 5 * on, spin * ((age >= 25) & (age < 80)), share * new), -1)


def usage(B, train):
    """Each player's usual share of his side's overs, and how often he takes the new ball (first two overs), shrunk."""
    n = len(B.ids)
    first = np.flatnonzero(np.r_[True, (B['over'][1:] != B['over'][:-1]) | (B['inn'][1:] != B['inn'][:-1]) | (B['match'][1:] != B['match'][:-1])])
    first = first[train[B['match'][first]]]
    his = np.bincount(B['bowl'][first], minlength=n).astype(float)
    new = np.bincount(B['bowl'][first][B['over'][first] < 2], minlength=n).astype(float)
    team, inns = np.zeros(n), np.zeros(n)
    for j in np.flatnonzero(train):
        m = B.matches[j]
        for i in m['innings']:
            for p in m['xi'][1 - i['team']]:
                team[p] += i['overs']; inns[p] += 1
    share = (his + .4) / (team + 100)             # a man never seen to bowl: 0.4%
    return share, (new + .1) / (inns + 2), his, team


def bowling_choice(B, S, train, share, opens, spin, rating, step=3):
    """Who bowls the next over: a conditional logit over the men who didn't bowl the last one."""
    first = np.flatnonzero(np.r_[True, (S['key'][1:] != S['key'][:-1]) | (B['over'][1:] != B['over'][:-1])])
    year = np.array([m['year'] for m in B.matches])
    late = year >= year[train].max() - 9
    k, o, b, mt = S['key'][first], B['over'][first], B['bowl'][first], B['match'][first]
    wk = np.add.reduceat((B['out'] == 1).astype(int), first)
    spent = S['spent'][first]
    X, y, now = [], [], -1
    for j in range(len(first)):
        if not (train[mt[j]] and late[mt[j]]):
            continue
        if k[j] != now:
            now = k[j]
            m = B.matches[mt[j]]
            xi = np.array(m['xi'][1 - m['innings'][now % 4]['team']])
            at = {p: c for c, p in enumerate(xi)}
            last, spell, load, took = np.full(11, -1), np.zeros(11), np.zeros(11), np.zeros(11)
            asia, prev = m['host'] in ASIA, -1
            fix = np.log(share[xi]), opens[xi], spin[xi], rating[xi]
        c = at.get(b[j], -1)
        if (j % step == 0 or o[j] < 2) and c >= 0 and c != prev:
            f = choice_features(*fix, o[j] % 80, spent[j], asia, o[j], last, spell, load, took).astype(np.float32)
            if prev >= 0:
                f[prev] = np.nan
            X.append(f); y.append(c)
        if c >= 0:
            spell[c] = spell[c] + 1 if last[c] == o[j] - 2 else 1
            last[c], load[c], took[c] = o[j], load[c] + 1, took[c] + wk[j]
        prev = c
    X, y = np.array(X), np.array(y)
    ok = ~np.isnan(X[:, :, 0])
    X = np.nan_to_num(X)

    def f(c):
        z = np.where(ok, X @ c.astype(np.float32), -np.inf).astype(float)
        z -= z.max(1, keepdims=True)
        q = np.exp(z)
        q /= q.sum(1, keepdims=True)
        resid = q.astype(np.float32)
        resid[np.arange(len(y)), y] -= 1
        return -np.log(q[np.arange(len(y)), y]).sum() + .5 * c @ c, np.einsum('ij,ijk->k', resid, X).astype(float) + c
    r = minimize(f, np.zeros(X.shape[2]), jac=True, method='L-BFGS-B', options=dict(maxiter=300))
    print(f'  who bowls next: {len(y):,} overs, {np.exp(-r.fun / len(y)):.3f} chance given to the real choice on average; '
          + ', '.join(f'{n} {c:+.2f}' for n, c in zip(CHOICE, r.x)))
    return r.x


# ----------------------------------------------------------------------------- everything from the training matches

def build(B, train, styles, sds):
    M, P = B.matches, len(B.ids)
    spin = np.array([styles[p] == 'Spin' for p in range(P)]).astype(int)
    year = np.array([m['year'] for m in M])
    avail = np.full(len(M), 400.)
    use = [m for m, t in zip(M, train) if t]
    avail[train], clock, clocks = overs_available(use)
    S = situations(B, avail)
    blocks, hosts, grounds, years = blocks_of(B, S, spin)
    end = np.searchsorted([1, 2, 3, 4, 5.5], B['runs'], side='right')
    end = np.where(B['out'] == 1, W, end).astype(np.int8)
    ball = (B['wide'] == 0) & train[B['match']]
    F, base = fit_factors(end, blocks, ball)
    T, used, positions = ridge(B, train, styles, sds)
    n_apps = Counter(p for m in use for x in m['xi'] for p in x)
    pos = np.array([usual_place(positions.get(p)) for p in range(P)])
    share, opens, his, team = usage(B, train)
    newcomers(T, np.nan_to_num(pos, nan=5.))
    few = (T['bat']['balls'] > 0) & (T['bat']['balls'] < 400) & (pos > 7)
    tail = [np.average(T['bat'][k][few], weights=T['bat']['balls'][few]) for k in ('s', 'h')]
    fixed = {r: to_talent(base, F[r], T[r]['s'], T[r]['h']) for r in ('bat', 'bowl')}
    F, p = refit(end, blocks, ball, F, base, fixed)
    seen = np.bincount(end[ball], minlength=K) / ball.sum()
    print('  endings, seen and fitted: ' + '  '.join(f'{x:.4f}/{y:.4f}' for x, y in zip(seen, p.mean(0))))
    sd = swings(B, S, ball, end, p)
    del p
    s = ball & (year[B['match']] >= year[train].max() - RECENT + 1)
    wides = train[B['match']] & (B['wide'] > 0) & (year[B['match']] >= year[train].max() - RECENT + 1)
    every = s.sum() + wides.sum()
    st = spin[B['bowl']]
    rare = dict(wide=wides.sum() / every, wide_runs=np.bincount(np.minimum(B['wide'][wides], 5), minlength=6)[1:] / wides.sum(),
                no_ball=[(B['noball'][s & (st == x)] > 0).mean() for x in (0, 1)], bye=[(B['bye'][s & (st == x)] > 0).mean() for x in (0, 1)],
                bye_four=(B['bye'][s & (B['bye'] > 0)] >= 4).mean(), run_out=(B['out'][s] == 2).mean(),
                run_out_striker=B['out_striker'][s & (B['out'] == 2)].mean())
    rating = T['bowl']['raa'] * 100
    cap = dict(declare=declarations(B, S, train), follow=follow_on(use, avail[train]), bowl=bowling_choice(B, S, train, share, opens, spin, rating))
    recent = [years.index(y) for y in years if y > year[train].max() - LEVEL and y in set(year[train])]
    weight = np.array([(year[train] == years[y]).sum() for y in recent], float)
    level = np.exp(weight / weight.sum() @ np.log(F['season'][recent]))
    return dict(F=F, base=base, fixed=fixed, T=T, sds=used, pos=pos, share=share, opens=opens, spin=spin, clock=clock, clocks=clocks, hosts=hosts,
                grounds=grounds, sd=sd, rare=rare, cap=cap, level=level, apps=n_apps, rating=rating, avail=avail,
                tail=[np.round(100 * np.log(to_talent(base, np.ones((1, K)), *np.array(tail)[:, None])[0])).astype(int).tolist()] * 2)


def team_ratings(B, D, m):
    """Both sides' True Talent, in runs a match above average: usual balls by place in the order, usual share of 90 overs."""
    out = []
    for xi in m['xi']:
        xi = sorted(xi, key=lambda p: np.nan_to_num(D['pos'][p], nan=6.))
        share = D['share'][xi] / D['share'][xi].sum()
        out.append(round(float(FACED @ D['T']['bat']['raa'][xi] + 540 * share @ D['T']['bowl']['raa'][xi]), 2))
    return out


def ratings_only(B, first, last, styles):
    """Team ratings for every Test of the given seasons, each from earlier seasons: what the backtest's baseline is fitted on."""
    year, out = np.array([m['year'] for m in B.matches]), {}
    for season in range(first, last + 1):
        train = year < season
        T, _, positions = ridge(B, train, styles, SDS)
        pos = np.array([usual_place(positions.get(p)) for p in range(len(B.ids))])
        newcomers(T, np.nan_to_num(pos, nan=5.))
        D = dict(T=T, pos=pos, share=usage(B, train)[0])
        out.update({m['id']: team_ratings(B, D, m) for m in B.matches if m['year'] == season})
        print(f'  {season} rated', flush=True)
    return out


def usual_place(p):
    if not p:
        return np.nan
    p = np.sort(p[-40:])
    a, b = len(p) // 4, max(3 * len(p) // 4, len(p) // 4 + 1)
    return float(p[a:b].mean())


# ----------------------------------------------------------------------------- output

ln = lambda x, d=4: np.round(np.log(np.clip(x, 1e-4, 1e4)), d).tolist()


def tables(D):
    F = D['F']
    r = lambda x, d=5: np.round(np.asarray(x, float), d).tolist()
    return dict(base=ln(D['base']), cuts=CUTS, stateCuts=STATE, runs=RUNS.tolist(), sd=D['sd'],
                **{b: ln(F[b]) for b in ('age', 'inn', 'wear', 'set', 'wickets', 'state', 'home', 'spell', 'load')},
                rare={k: r(v) for k, v in D['rare'].items()},
                captain=dict(declare=[r(c, 4) for c in D['cap']['declare']], follow=r(D['cap']['follow'], 4), bowl=r(D['cap']['bowl'], 4)))


def ground_env(D, host, ground):
    """Log factors of a ground next season: against pace, then spin."""
    F, h = D['F'], D['hosts'].index(host) if host in D['hosts'] else None
    env = np.log(D['level'])[None] + (np.log(F['host'].reshape(-1, 2, K)[h]) if h is not None else 0)
    if ground in D['grounds']:
        env = env + np.log(F['ground'][D['grounds'].index(ground)])
    return np.round(np.broadcast_to(env, (2, K)), 4).tolist()


def clock_of(D, host):
    return np.round(D['clocks'].get(host, D['clock']), 4).tolist()


def player_rows(D, B, codes):
    out = []
    for p in codes:
        r = dict(id=B.ids[p], name=B.names[p], pos=None if np.isnan(D['pos'][p]) else round(D['pos'][p], 1), tests=D['apps'][p])
        for role in ('bat', 'bowl'):
            r[role] = round(float(100 * D['T'][role]['raa'][p]), 2)
            f = np.log(np.clip(D['fixed'][role][p], 1e-3, 1e3))
            if role == 'bat':
                r['batf'] = np.round(100 * (f + np.log(D['F']['bat_style'].reshape(-1, 2, K)[p]))).astype(int).tolist()
            else:
                r['bowlf'] = np.round(100 * f).astype(int).tolist()
        r.update(share=round(float(np.log(D['share'][p])), 2), opens=round(float(D['opens'][p]), 2), spin=int(D['spin'][p]))
        out.append(r)
    return out


def publish(B, D, path):
    """Everyone with a real record, the grounds in use, and the tables. Stops if the ratings aren't those on the Tests page."""
    page = json.loads((rm.ROOT / 'data' / 'tests' / 'tests_ridge.json').read_text(encoding='utf-8'))['rows']
    code, true = {i: p for p, i in enumerate(B.ids)}, {}
    for role in ('bat', 'bowl'):
        rows = [(r['true_avg'], D['T'][role]['avg'][code[r['id']]]) for r in page if r['role'] == role and r['id'] in code]
        x = np.array(rows, float)
        r, gap = np.corrcoef(np.log(x).T)[0, 1], np.abs(x[:, 0] / x[:, 1] - 1)
        print(f'  {role}: True Avg against the Tests page, {len(rows)} players, r = {r:.4f}, typical gap {100 * np.median(gap):.1f}%, largest {100 * gap.max():.1f}%')
        if r < .97:
            raise SystemExit('Ratings do not match data/tests/tests_ridge.json; run ridge_model.py first.')
        true.update({(r['id'], role): r['true_avg'] for r in page if r['role'] == role})
    balls = {k: D['T'][k]['balls'] for k in ('bat', 'bowl')}
    last, teams, stumped = {}, {}, Counter(p for m in B.matches for p in m['stumped'])
    for m in B.matches:
        for t, xi in zip(m['teams'], m['xi']):
            for p in xi:
                last[p] = m['year']
                teams.setdefault(p, Counter())[t] += 1
    pool = [p for p in range(len(B.ids)) if balls['bat'][p] >= MIN_BALLS or balls['bowl'][p] >= MIN_BALLS]
    rows = player_rows(D, B, pool)
    for r, p in zip(rows, pool):
        r.update(last=last[p], teams=[t for t, _ in teams[p].most_common()], balls=[int(balls[k][p]) for k in ('bat', 'bowl')],
                 true=[true.get((r['id'], k)) for k in ('bat', 'bowl')])      # as the Tests page prints them; none under 1,000 balls
        if stumped[p]:
            r['keep'] = stumped[p]
    seen = Counter(m['venue'] for m in B.matches)
    recent = {m['venue']: m for m in B.matches if m['year'] >= B.matches[-1]['year'] - 9}
    grounds = [dict(name=v, city=m['city'], host=m['host'], matches=seen[v], asia=int(m['host'] in ASIA), env=ground_env(D, m['host'], v))
               for v, m in sorted(recent.items()) if seen[v] >= 5]
    write(path, dict(tables=tables(D), players=rows, clocks={h: clock_of(D, h) for h in sorted({g['host'] for g in grounds})},
                     grounds=[dict(name='Neutral ground', city='', host='', matches=0, asia=0, env=ground_env(D, '', ''), clock=np.round(D['clock'], 4).tolist()), *grounds],
                     meta=dict(script='scripts/fiveday_profiles.py', matches=len(B.matches), last=B.matches[-1]['date'],
                               note='Log factors x 100 on seven endings of a ball (0, 1, 2, 3, 4, 6, wicket); batf: against pace, then spin. bat and bowl: runs '
                                    'per 100 balls above the average Test player, after True Talent; true: True Avg as on the Tests page. share: log of his usual share of '
                                    'the overs; opens: how often he takes the new ball. clocks: chance of 0-9, 10-19... overs being possible in a Test there.')))
    print(f'Wrote {path} ({path.stat().st_size / 1024:.0f} KB): {len(rows)} players, {len(grounds)} grounds')


def write(path, d):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d, separators=(',', ':'), ensure_ascii=False, allow_nan=False), encoding='utf-8', newline='\n')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw-dir', type=Path, default=rm.ROOT / 'raw')
    ap.add_argument('--cache-dir', type=Path)
    ap.add_argument('--backtest', type=int, nargs=2, metavar=('FROM', 'TO'))
    ap.add_argument('--ratings', type=int, nargs=2, metavar=('FROM', 'TO'), help="write both sides' ratings for those seasons' Tests")
    ap.add_argument('--tune-priors', type=int, metavar='SEASON', help='print ridge prior SDs estimated on Tests before SEASON')
    ap.add_argument('--out', type=Path)
    a = ap.parse_args(argv)
    if not a.out and not a.tune_priors:
        ap.error('--out is needed')
    if a.out and (rm.ROOT / 'data') in a.out.resolve().parents:
        ap.error('The engine failed its backtest: its files stay out of data/')
    t0 = time.perf_counter()
    B = fiveday_read.read(a.raw_dir, a.cache_dir)
    listed = load_styles()
    styles = [listed.get(i, 'Unknown') for i in B.ids]
    year = np.array([m['year'] for m in B.matches])
    print(f'Read {len(B.matches):,} Tests in {time.perf_counter() - t0:.0f}s', flush=True)
    if a.tune_priors:
        print(ridge(B, year < a.tune_priors, styles, None)[1])
        return
    if a.ratings:
        old = json.loads(a.out.read_text()) if a.out.exists() else {}
        write(a.out, {**old, **ratings_only(B, *a.ratings, styles)})
        return
    if not a.backtest:
        publish(B, build(B, np.ones(len(B.matches), bool), styles, SDS), a.out)
        return
    for season in range(a.backtest[0], a.backtest[1] + 1):
        D = build(B, year < season, styles, SDS if season >= 2018 else SDS_EARLY)
        games = []
        for m in (m for m in B.matches if m['year'] == season):
            home = next((s for s in (0, 1) if rm.TEAM_COUNTRY.get(m['teams'][s]) == m['host']), -1)
            games.append(dict(m, home=home, env=ground_env(D, m['host'], m['venue']), clock=clock_of(D, m['host']), asia=int(m['host'] in ASIA)))
        codes = sorted({p for g in games for x in g['xi'] for p in x})
        write(a.out / f'fiveday_{season}.json', dict(tables=tables(D), tail=D['tail'], codes=codes, players=player_rows(D, B, codes), games=games))
        print(f'{season}: {len(games)} Tests, {len(codes)} players; {time.perf_counter() - t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()
