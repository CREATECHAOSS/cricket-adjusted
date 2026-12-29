"""Player profiles for the Draft page's match engine (assets/draft-engine.js): how each T20 player's balls end.

  python scripts/draft_profiles.py --raw-dir raw [--cache-dir DIR]                     # writes data/draft/profiles.json
  python scripts/draft_profiles.py --raw-dir raw --backtest 2026 --out FILE            # profiles from earlier seasons only,
                                                                                       # plus that season's real matches

Reads the 11 leagues of t20_global_ridge.py. Every ball that isn't a wide ends in one of seven ways: 0, 1, 2, 3, 4 or 6 off
the bat, or a wicket to the bowler. The chance of ending k is proportional to a product of factors:
  over x innings, phase x wickets down, phase x required rate (chasing), how long the batter has been in,
  league x season, ground, batter, batter x phase, batter x pace/spin, bowler, bowler x phase.
Each factor is observed / expected events, shrunk toward 1 (toward the player's own overall factor for his phase and
pace/spin splits) with a gamma prior whose strength is the most likely one given all players. Fitting them together adjusts
each player for his opponents, grounds, seasons and match situations.
Those factors know nothing about how strong each league is, so each player's are then tilted, by one number, until his value
against average opposition equals his True Talent rating (Model B, as on the T20 Leagues page but without his
wides and run-outs, which are played separately). The situation, season and ground factors are then fitted once more.
Run-outs, wides, no-balls and byes come from league-wide rates, wides also from the bowler's own.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
import pickle
from pathlib import Path
import sys
import time

import numpy as np
from scipy.special import gammaln

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t20_forecast_freeze as fz  # noqa: E402
import t20_global_ridge as tg  # noqa: E402
import wb_ridge_model as wb  # noqa: E402

RUNS = np.array([0, 1, 2, 3, 4, 6, 0])            # the seven endings; the last is a wicket
K = len(RUNS)
PHASES = (6, 15)                                  # a player's phases: overs 1-6, 7-15, 16-20
FINE = (6, 11, 15, 17, 19)                        # the match situation's: 1-6, 7-11, 12-15, 16-17, 18-19, 20
RATES = (5, 6.5, 8, 9.5, 11, 13, 16)              # required runs an over, chasing
SET = (3, 8, 15, 25, 40)                          # balls the batter has faced
GAMMA = np.array([1, 2, 4, 8, 15, 30, 60, 120, 250, 500, 1000, 4000, 1e5])
ROUNDS = 12
MIN_ELSEWHERE = 200                               # balls outside SMAT needed to be in the pool
RECENT = 3                                        # seasons behind the wide, no-ball, bye and run-out rates
LEVEL = 1                                         # seasons whose scoring the game plays at: it rises every year, so the latest
GROUNDS = (   # the page's grounds: name in the data, name shown, town
    ('Wankhede Stadium', 'Wankhede Stadium', 'Mumbai'), ('M Chinnaswamy Stadium', 'Chinnaswamy Stadium', 'Bengaluru'),
    ('MA Chidambaram Stadium', 'Chepauk', 'Chennai'), ('Eden Gardens', 'Eden Gardens', 'Kolkata'),
    ('Narendra Modi Stadium', 'Narendra Modi Stadium', 'Ahmedabad'), ('Arun Jaitley Stadium', 'Arun Jaitley Stadium', 'Delhi'),
    ('MCG', 'MCG', 'Melbourne'), ('SCG', 'SCG', 'Sydney'), ('Perth Stadium', 'Perth Stadium', 'Perth'),
    ('Adelaide Oval', 'Adelaide Oval', 'Adelaide'), ("Lord's", 'Lord’s', 'London'), ('The Oval', 'The Oval', 'London'),
    ('Edgbaston', 'Edgbaston', 'Birmingham'), ('Newlands', 'Newlands', 'Cape Town'), ('Wanderers Stadium', 'The Wanderers', 'Johannesburg'),
    ('Dubai International Cricket Stadium', 'Dubai International Stadium', 'Dubai'), ('Sharjah Cricket Stadium', 'Sharjah Cricket Stadium', 'Sharjah'),
    ('Gaddafi Stadium', 'Gaddafi Stadium', 'Lahore'), ('Providence Stadium', 'Providence Stadium', 'Guyana'),
    ('Warner Park', 'Warner Park', 'St Kitts'), ('R Premadasa Stadium', 'Premadasa Stadium', 'Colombo'),
    ('Shere Bangla National Stadium', 'Shere Bangla Stadium', 'Dhaka'), ('Grand Prairie Stadium', 'Grand Prairie Stadium', 'Dallas'),
    ('Rajiv Gandhi International Stadium', 'Rajiv Gandhi Stadium', 'Hyderabad'), ('Sawai Mansingh Stadium', 'Sawai Mansingh Stadium', 'Jaipur'),
    ('Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium', 'Ekana Stadium', 'Lucknow'),
    ('Maharaja Yadavindra Singh International Cricket Stadium', 'New Chandigarh Stadium', 'New Chandigarh'))
CLUBS = {     # the real IPL: each club's letters and its home among GROUNDS
    'Chennai Super Kings': ('CSK', 'Chepauk'), 'Delhi Capitals': ('DC', 'Arun Jaitley Stadium'), 'Gujarat Titans': ('GT', 'Narendra Modi Stadium'),
    'Kolkata Knight Riders': ('KKR', 'Eden Gardens'), 'Lucknow Super Giants': ('LSG', 'Ekana Stadium'), 'Mumbai Indians': ('MI', 'Wankhede Stadium'),
    'Punjab Kings': ('PBKS', 'New Chandigarh Stadium'), 'Rajasthan Royals': ('RR', 'Sawai Mansingh Stadium'),
    'Royal Challengers Bengaluru': ('RCB', 'Chinnaswamy Stadium'), 'Sunrisers Hyderabad': ('SRH', 'Rajiv Gandhi Stadium')}
REAL = 2027                                        # the season of data/draft/ipl_<REAL>_squads.csv
MIN_BOWLED = 60                                    # a squad man the leagues page doesn't rate bowls in the game from this many balls


# ----------------------------------------------------------------------------- reading what the shared reader leaves out

def extras_and_keepers(raw):
    """Byes and leg byes per delivery (in wb_ridge_model's order), stumpings per player id, and each match's facts."""
    byes, stumped, facts = [], Counter(), []
    for g, file in enumerate(tg.LEAGUES.values()):
        for stem, d in wb.read_matches(raw / file):
            info = d['info']
            if info.get('gender') != 'male' or len(info.get('teams', [])) != 2:
                continue
            people, totals, sides = info.get('registry', {}).get('people', {}), [], []
            pid = lambda n: people.get(n) or 'name:' + n
            for inn in [i for i in d.get('innings', []) if not i.get('super_over')][:2]:
                total = [0, 0, 0]
                for over in inn.get('overs', []):
                    for dl in over['deliveries']:
                        ex = dl.get('extras', {})
                        byes.append(ex.get('byes', 0) + ex.get('legbyes', 0))
                        total[0] += dl['runs']['total']
                        total[1] += len([w for w in dl.get('wickets', []) if not w['kind'].startswith('retired')])
                        total[2] += not ('wides' in ex or 'noballs' in ex)
                        for w in dl.get('wickets', []):
                            if w['kind'] == 'stumped':
                                stumped.update(pid(f['name']) for f in w.get('fielders', []) if 'name' in f and not f.get('substitute'))
                totals.append(total)
                sides.append(inn['team'])
            facts.append(dict(league=g, id=stem, sides=sides, totals=totals, winner=info.get('outcome', {}).get('winner'),
                              method=info.get('outcome', {}).get('method'), overs=info.get('overs'),
                              xi={t: [pid(n) for n in p] for t, p in info.get('players', {}).items()}))
    return np.array(byes), stumped, facts


# ----------------------------------------------------------------------------- factors

def situations(B, byes):
    """Per delivery: over, wickets down, balls the striker has faced, required rate (0 when setting)."""
    key = B['match'].astype(np.int64) * 3 + B['inn']
    start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    size = np.diff(np.r_[start, len(key)])
    before = lambda x: (np.cumsum(x) - x) - np.repeat((np.cumsum(x) - x)[start], size)
    total = B['r_bat'] + B['pen_ex'] + byes
    score, down = before(total), wb.innings_state(B)['w_before']
    first = np.add.reduceat(total, start)
    inn, match = B['inn'][start], B['match'][start]
    target = np.zeros(B['match'].max() + 1)
    target[match[inn == 1]] = first[inn == 1] + 1
    left = np.maximum(B['length'] - B['legal_before'], 1)
    rate = np.where(B['inn'] == 2, 6 * np.maximum(target[B['match']] - score, 1) / left, 0)
    faced = (B['wide'] == 0).astype(int)
    who = key * (len(B.names) + 1) + B['bat']
    order = np.argsort(who, kind='stable')
    f, w = faced[order], who[order]
    c = np.cumsum(f) - f
    head = np.flatnonzero(np.r_[True, w[1:] != w[:-1]])
    c -= np.repeat(c[head], np.diff(np.r_[head, len(w)]))
    seen = np.empty(len(w), int)
    seen[order] = c
    return dict(down=down, rate=rate, seen=seen)


def best_gamma(O, E):
    """The gamma prior strength that makes these counts most likely (negative binomial)."""
    s = E > 1e-9
    O, E = O[s], E[s]
    ll = [np.sum(gammaln(O + a) - gammaln(a) + a * np.log(a / (a + E)) + O * np.log(E / (a + E))) for a in GAMMA]
    return GAMMA[int(np.argmax(ll))]


def split_gamma(O, E, chance):
    """Prior strength for a player's splits (his phases, or pace and spin), by moments: how much more they differ from his own
    total than luck allows. best_gamma would miss it, because the total is fitted to the same balls."""
    big = (O.sum(1) >= 20) & (E.min(1) > 1)
    O, E = O[big], E[big]
    want = E * (O.sum(1) / E.sum(1))[:, None]
    excess = np.sum((O - want) ** 2 / want) - (1 - chance) * big.sum() * (O.shape[1] - 1)
    room = np.sum(want * (1 - E / E.sum(1)[:, None]))
    return float(np.clip(room / max(excess, 1e-9), 1, 1e5))


def fit_factors(end, blocks, train):
    """end: ending per ball. blocks: name -> (level per ball or -1, levels, 'free' | 'gamma'). Returns name -> levels x K."""
    F = {b: np.ones((n, K)) for b, (_, n, _) in blocks.items()}
    prior = {}
    idx = {b: (x[0][train], x[1]) for b, x in blocks.items()}
    e = end[train]
    base = np.bincount(e, minlength=K) / len(e)
    for it in range(ROUNDS):
        for k in range(K):
            hit = e == k
            rate = np.full(len(e), base[k])
            for b, (i, _) in idx.items():
                rate *= np.where(i >= 0, F[b][np.maximum(i, 0), k], 1.)
            for b, (i, n) in idx.items():
                ok = i >= 0
                old = F[b][:, k].copy()
                O = np.bincount(i[ok & hit], minlength=n).astype(float)
                E = np.bincount(i[ok], weights=rate[ok] / old[i[ok]], minlength=n)
                split = {'bat_phase': 3, 'bowl_phase': 3, 'bat_style': 2}.get(b)
                if blocks[b][2] == 'free':
                    a = 5.
                else:
                    if it % 4 == 0:
                        prior[b, k] = split_gamma(O.reshape(-1, split), E.reshape(-1, split), base[k]) if split else best_gamma(O, E)
                    a = prior[b, k]
                new = (O + a) / (E + a)
                if split:                          # a player's splits average 1; his overall factor carries the rest
                    x, w = new.reshape(-1, split), np.maximum(E, 1e-9).reshape(-1, split)
                    new = (x / (np.sum(w * x, 1) / w.sum(1))[:, None]).ravel()
                elif blocks[b][2] == 'gamma':
                    new /= np.average(new, weights=np.maximum(E, 1e-9))
                F[b][:, k] = new
                rate[ok] *= (new / old)[i[ok]]
    print('  prior strength in events (large = players barely differ), by ending 0 1 2 3 4 6 W:')
    for b in blocks:
        if blocks[b][2] == 'gamma':
            print(f'    {b:12}' + ' '.join(f'{prior[b, k]:7.0f}' for k in range(K)))
    return F, base


def build(B, byes, train_match, season):
    """All factors from the training matches, and Model B's ratings from the same matches."""
    S = situations(B, byes)
    P, over = len(B.names), np.minimum(B['over'], 19)
    phase, fine = np.searchsorted(PHASES, over, side='right'), np.searchsorted(FINE, over, side='right')
    league = np.array([m['league'] for m in B.matches])[B['match']]
    year = np.array([m['year'] for m in B.matches])[B['match']]
    venues = sorted({m['venue'] for m in B.matches})
    v_of = {v: i for i, v in enumerate(venues)}
    venue = np.array([v_of[m['venue']] for m in B.matches])[B['match']]
    _, _, style = wb.player_roles(B, 'IPL')
    st = style[B['bowl']]
    end = np.searchsorted([1, 2, 3, 4, 5.5], B['r_bat'], side='right')
    end = np.where(B['k1'] == wb.K_BOWLER, 6, end)
    second = B['inn'] == 2
    ls = league * 100 + (year - 2000)
    blocks = dict(
        over=((B['inn'] - 1) * 20 + over, 40, 'free'),
        wickets=(fine * 10 + S['down'], 60, 'free'),
        rate=(np.where(second, fine * 8 + np.searchsorted(RATES, S['rate'], side='right'), -1), 48, 'free'),
        set=(np.searchsorted(SET, S['seen'], side='right') * 3 + phase, 18, 'free'),
        season=(ls, 1100, 'gamma'), ground=(venue, len(venues), 'gamma'),
        bat=(B['bat'], P, 'gamma'), bowl=(B['bowl'], P, 'gamma'),
        bat_phase=(B['bat'] * 3 + phase, 3 * P, 'gamma'), bowl_phase=(B['bowl'] * 3 + phase, 3 * P, 'gamma'),
        bat_style=(np.where(st < 2, B['bat'] * 2 + st, -1), 2 * P, 'gamma'))
    seen = train_match[B['match']]
    ball = (B['wide'] == 0) & seen
    F, base = fit_factors(end, blocks, ball)
    # side events
    rare = {}
    w = np.bincount(B['bowl'][seen], weights=B['wide'][seen], minlength=P)
    n = np.bincount(B['bowl'][seen], minlength=P).astype(float)
    recent = seen & (year >= season - RECENT)
    wide_by = lambda s: np.bincount(phase[s], weights=B['wide'][s], minlength=3) / np.bincount(phase[s], minlength=3)
    rare['wide'] = wide_by(recent)
    a = best_gamma(w, n * B['wide'][seen].mean())
    wide = (w + a) / (n * B['wide'][seen].mean() + a)
    s = recent & (B['wide'] == 1)
    rare['wide_runs'] = np.bincount(np.minimum(B['pen_ex'][s], 5), minlength=6)[1:] / s.sum()
    s = recent & (B['wide'] == 0)
    rare['no_ball'] = B['noball'][s].mean()
    rare['bye'] = (byes[s] > 0).mean()
    rare['bye_four'] = (byes[s & (byes > 0)] >= 4).mean()
    ro = s & (B['k1'] == wb.K_OTHER)
    rare['run_out'] = np.bincount(fine[ro], minlength=6) / np.bincount(fine[s], minlength=6)
    rare['run_out_striker'] = (B['o1'][ro] == B['bat'][ro]).mean()
    rare['run_out_runs'] = np.bincount(np.minimum(B['r_bat'][ro], 2), minlength=3) / ro.sum()
    # ratings, runs per ball
    V = wb.ball_values(B)
    G, C = wb.contest_groups(B, V), fz.context(B)
    tr = train_match[G.match]
    share = G.n * tr
    for who in (G.bat, G.bowl):
        new = np.bincount(who, weights=G.n * tr, minlength=P) == 0
        share = share + 1e-9 * G.n * (~tr & new[who])
    d, lam, phi = tg.model_setup('Model B', G, C, share, tr)
    fit = tg.fit_pcg(d, G.n * tr, G.s1 * tr, G.s2 * tr, 'gaussian', wb.penalty_vector(d, lam), phi)
    M = fz.extract('Model B', d, fit, C, G, tr, season, B.ids)
    talent = {}
    for role, sign, who in (('bat', 1, G.bat), ('bowl', -1, G.bowl)):
        x = np.array([M[role].get(i, np.nan) for i in B.ids])
        if role == 'bowl':                         # what spin adds or saves on average belongs to the spinner, as on the page
            mix = np.bincount((G.inn - 1) * 3 + G.phase, weights=G.n * tr, minlength=6)
            x = x + np.where(style == 1, mix @ np.array(M['spin_context']) / mix.sum(), 0.)
        balls = np.bincount(who, weights=G.n * tr, minlength=P)
        has = balls > 0
        talent[role] = sign * 100 * (x - (x[has] @ balls[has]) / balls[has].sum())
    post = tg.side_terms(B, V)
    page = {r: talent[r] + s * 100 * post[r][0] for r, s in (('bat', 1), ('bowl', -1))}    # with run-outs and wides
    c = seen & (B['k1'] == wb.K_BOWLER)
    cost = (V['y'] - B['r_bat'])[c].mean() - (V['y'] - B['r_bat'])[seen & V['contest'] & ~c].mean()
    counts = {r: np.bincount(B[c_], weights=(B['wide'] == 0) & seen, minlength=P) for r, c_ in (('bat', 'bat'), ('bowl', 'bowl'))}
    value = np.where(np.arange(K) == K - 1, cost, RUNS)
    # a man with no balls in a role is rated a typical newcomer: the 25th percentile of batters with few
    few = np.nanpercentile(np.where((counts['bat'] > 0) & (counts['bat'] < 100), talent['bat'], np.nan), 25)
    talent['bat'] = np.where(counts['bat'] > 0, talent['bat'], few)
    tilted = {}
    for role, sign in (('bat', 1), ('bowl', -1)):
        f = F[role][:, None] * F[role + '_phase'].reshape(P, 3, K)
        tilted[role] = tilt(base, f, MIX[role], value, sign * np.where(counts[role] > 0, talent[role], few if role == 'bat' else 0.) / 100)
    F = level_again(end, blocks, ball, F, base, tilted)
    return dict(tilted=tilted, F=F, base=base, rare=rare, wide=wide, talent=talent, page=page, cost=cost, style=style, venues=venues, counts=counts)


MIX = dict(bat=np.array([.35, .4, .25]), bowl=np.array([.3, .45, .25]))    # share of a player's balls by phase


def tilt(base, f, weights, value, target):
    """Multiplies exp(x * value) into each player's factors (players x phases x endings) so that his mean value, against
    `base`, is `target` runs per ball."""
    ref, lo, hi = base @ value, np.full(len(f), -1.5), np.full(len(f), 1.5)
    for _ in range(45):
        mid = (lo + hi) / 2
        p = base * f * np.exp(mid[:, None, None] * value)
        low = (p @ value / p.sum(2)) @ weights - ref < target
        lo, hi = np.where(low, mid, lo), np.where(low, hi, mid)
    if (np.abs(mid) > 1.49).any():
        raise ValueError('A rating is out of reach of any tilt')
    return f * np.exp(mid[:, None, None] * value)


def level_again(end, blocks, train, F, base, T, rounds=6):
    """Refits the situation, season and ground factors with the tilted players T held fixed, on true (summing to 1) chances."""
    e = end[train]
    idx = {b: x[0][train] for b, x in blocks.items()}
    fixed = np.log(base) + np.log(F['bat_style'])[np.maximum(idx['bat_style'], 0)] * (idx['bat_style'] >= 0)[:, None]
    for role in ('bat', 'bowl'):
        fixed += np.log(T[role]).reshape(-1, K)[idx[role + '_phase']]
    free = ('over', 'wickets', 'rate', 'set', 'season', 'ground')
    add = lambda b: np.log(F[b])[np.maximum(idx[b], 0)] * (idx[b] >= 0)[:, None]
    eta = fixed + sum(add(b) for b in free)
    prior = dict(over=5., wickets=5., rate=5., set=5., season=60., ground=200.)
    for _ in range(rounds):
        for b in free:
            p = np.exp(eta - eta.max(1, keepdims=True))
            p /= p.sum(1, keepdims=True)
            ok, n = idx[b] >= 0, blocks[b][1]
            new = np.empty((n, K))
            for k in range(K):
                O = np.bincount(idx[b][ok & (e == k)], minlength=n)
                E = np.bincount(idx[b][ok], weights=p[ok, k], minlength=n)
                # shrink toward no effect, as before: the prior sees events expected without this block's current factor
                new[:, k] = (O + prior[b]) / (E / F[b][:, k] + prior[b])
            eta -= add(b)
            F[b] = new
            eta += add(b)
    p = np.exp(eta - eta.max(1, keepdims=True))
    p /= p.sum(1, keepdims=True)
    print('  endings, seen and fitted: ' + '  '.join(f'{x:.4f}/{y:.4f}' for x, y in zip(np.bincount(e, minlength=K) / len(e), p.mean(0))))
    return F


def log_factors(M, p, role):
    """Three phases (then pace and spin, for a batter) of log factors x 100."""
    f = M['tilted'][role][p]
    if role == 'bat':
        f = np.concatenate([f, M['F']['bat_style'][2 * p:2 * p + 2]])
    return np.round(100 * np.log(np.clip(f, 1e-3, 1e3))).astype(int).tolist()


def situation_tables(M):
    ln = lambda x: np.round(np.log(np.clip(x, 1e-4, 1e4)), 4).tolist()
    F = M['F']
    r = M['rare']
    return dict(base=ln(M['base']), over=ln(F['over']), wickets=ln(F['wickets']), rate=ln(F['rate']), set=ln(F['set']),
                cuts=dict(phase=PHASES, fine=FINE, rate=RATES, set=SET), runs=RUNS.tolist(),
                value=np.round(np.where(np.arange(K) == K - 1, M['cost'], RUNS), 3).tolist(),
                rare={k: np.round(v, 5).tolist() for k, v in r.items()})


def seasons_level(M, B, train_match, season, leagues):
    """The scoring of the last LEVEL seasons in the given leagues, weighted by matches (the last three where there are none)."""
    for back in (LEVEL, RECENT, 99):
        n = Counter(m['league'] * 100 + m['year'] - 2000 for m, t in zip(B.matches, train_match)
                    if t and m['league'] in leagues and m['year'] >= season - back)
        if n:
            break
    k = np.array(list(n)); w = np.array(list(n.values()), float)
    return np.exp((w / w.sum()) @ np.log(M['F']['season'][k]))


# ----------------------------------------------------------------------------- output

def tidy_style(source):
    s = ' '.join(source.split('|')[0].split(',')[0].replace('-', ' ').split())
    return s[:1].upper() + s[1:].lower() if s else ''


def add_t20i(rows):
    """Balls in full-member T20Is, [faced, bowled]: experience only, for the game's overalls. Players under 250 there have none."""
    balls = defaultdict(lambda: [0, 0])
    for r in json.loads((wb.ROOT / 'data' / 'white-ball' / 'wb_ridge_T20I.json').read_text(encoding='utf-8'))['rows']:
        balls[r['id']][r['role'] != 'bat'] = r['balls']
    for r in rows:
        if r['id'] in balls:
            r['t20i'] = balls[r['id']]


def player_rows(M, B, stumped, ids, rated=None):
    code = {i: p for p, i in enumerate(B.ids)}
    out = []
    for i in ids:
        p = code[i]
        pos = B.positions.get(p) or [11]
        r = dict(id=i, name=B.names[p], pos=round(float(np.mean(sorted(pos)[len(pos) // 4: max(3 * len(pos) // 4, len(pos) // 4 + 1)])), 1),
                 wide=round(float(M['wide'][p]), 2))
        for role in ('bat', 'bowl'):
            # everyone can bat; to bowl he needs a record, and in the game's pool a rating on the page
            if role == 'bat' or (role in rated[i] if rated else M['counts'][role][p] > 0):
                r[role] = round(float(M['talent'][role][p]), 1)
                r[role + 'f'] = log_factors(M, p, role)
        if stumped[i] >= 2:
            r['keep'] = int(stumped[i])
        if M['style'][p] < 2:
            r['type'] = int(M['style'][p])        # 0 pace, 1 spin
        out.append(r)
    return out


def ipl_squads(M, B, stumped, rows, site):
    """The real squads from data/draft/ipl_<REAL>_squads.csv, with a row for every man the game's pool leaves out for having played too
    little. His rating leans on the average player's, the more so the less he has played. Men with no T20 on record are only named."""
    code, known = {i: p for p, i in enumerate(B.ids)}, {r['id'] for r in rows}
    clubs = {c: dict(name=c, code=x, ground=g, squad=[], abroad=[], absent=[]) for c, (x, g) in CLUBS.items()}
    with open(wb.ROOT / 'data' / 'draft' / f'ipl_{REAL}_squads.csv', encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            c, i = clubs[r['club']], r['cricsheet_id']
            if i not in code:
                c['absent'].append(r['player'])
                continue
            c['squad'].append(i)
            if r['overseas']:
                c['abroad'].append(i)
    ids = [i for c in clubs.values() for i in c['squad']]
    if len(set(ids)) != len(ids):
        raise SystemExit('A player is in two IPL squads.')
    few = [i for i in ids if i not in known]
    n = {i: [int(M['counts'][x][code[i]]) for x in ('bat', 'bowl')] for i in few}
    out = player_rows(M, B, stumped, few, {i: ('bowl',) if 'bowl' in site.get(i, {}) or n[i][1] >= MIN_BOWLED else () for i in few})
    last = defaultdict(int)
    for m, bat, bowl in zip(B['match'], B['bat'], B['bowl']):
        y = B.matches[m]['year']
        last[bat], last[bowl] = max(last[bat], y), max(last[bowl], y)
    for r in out:
        r.update(true=[None, None], last=int(last[code[r['id']]]) or REAL - 1, lg=[], balls=n[r['id']])
    return dict(season=REAL, clubs=list(clubs.values()), players=out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw-dir', type=Path, default=wb.ROOT / 'raw')
    ap.add_argument('--cache-dir', type=Path, default=None)
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--backtest', type=int, metavar='SEASON')
    ap.add_argument('--out', type=Path, default=wb.ROOT / 'data' / 'draft' / 'profiles.json')
    ap.add_argument('--model', type=Path, help='also leave the model here, for ball_matches.py')
    args = ap.parse_args(argv)
    if args.backtest and args.out == ap.get_default('out'):
        ap.error('--backtest needs its own --out')
    t0 = time.perf_counter()
    B = tg.load_all(args.raw_dir, args.cache_dir, args.workers)
    byes, stumped, facts = extras_and_keepers(args.raw_dir)
    if len(byes) != len(B['match']) or len(facts) != len(B.matches) or any(f['id'] != m['id'] for f, m in zip(facts, B.matches)):
        raise SystemExit('The two readers disagree on the deliveries.')
    print(f'Read {len(B.matches):,} matches in {time.perf_counter() - t0:.0f}s', flush=True)
    year = np.array([m['year'] for m in B.matches])
    season = args.backtest or int(year.max()) + 1
    train = year < season
    M = build(B, byes, train, season)
    if args.model:
        args.model.write_bytes(pickle.dumps(M))
    T = situation_tables(M)
    print(f'  a wicket costs {M["cost"]:.2f} runs; {time.perf_counter() - t0:.0f}s', flush=True)

    if args.backtest:
        test = [(f, m) for f, m in zip(facts, B.matches) if m['year'] == season]
        code = {i: p for p, i in enumerate(B.ids)}
        ids = sorted({i for f, _ in test for x in f['xi'].values() for i in x if i in code})
        rows = player_rows(M, B, stumped, ids)
        for r in rows:
            r['known'] = [int(M['counts'][x][code[r['id']]]) for x in ('bat', 'bowl')]
        games = []
        for f, m in test:
            if len(f['sides']) == 2 and f['winner'] and not f['method'] and f['overs'] == 20 and all(len(f['xi'].get(t, [])) >= 11 for t in f['sides']):
                env = seasons_level(M, B, train, season, [f['league']]) * M['F']['ground'][M['venues'].index(m['venue'])]
                games.append(dict(xi=[f['xi'][t] for t in f['sides']], totals=f['totals'], won=int(f['winner'] == f['sides'][1]),
                                  league=tg.NAMES[f['league']], env=np.round(np.log(env), 4).tolist()))
        wb.write_json(args.out, dict(tables=T, players=rows, games=games))
        print(f'Wrote {args.out}: {len(rows)} players, {len(games)} matches; {time.perf_counter() - t0:.0f}s')
        return

    rated = json.loads((wb.ROOT / 'data' / 'leagues' / 't20_global.json').read_text(encoding='utf-8'))['players']
    site = defaultdict(dict)
    for r in rated:
        site[r['id']][r['role']] = r
    code = {i: p for p, i in enumerate(B.ids)}
    for role in ('bat', 'bowl'):
        a = np.array([[r['true'], M['page'][role][code[r['id']]]] for r in rated if r['role'] == role])
        gap = np.abs((a[:, 0] - a[:, 1]) - np.median(a[:, 0] - a[:, 1])).max()
        print(f'  {role}: ratings against the T20 Leagues page, r = {np.corrcoef(a.T)[0, 1]:.4f}, median gap {np.median(a[:, 0] - a[:, 1]):+.2f}, largest {gap:.1f}')
        if np.corrcoef(a.T)[0, 1] < .98:
            raise SystemExit('Ratings do not match data/leagues/t20_global.json; run t20_global_ridge.py --export first.')
    smat = tg.NAMES.index('SMAT')
    pool = sorted(i for i, r in site.items() if max(sum(b for g, b in x['lg'] if g != smat) for x in r.values()) >= MIN_ELSEWHERE)

    rows = player_rows(M, B, stumped, pool, site)
    styles = {r['id']: r for r in rows}
    with open(wb.ROOT / 'data' / 'bowler_styles.csv', encoding='utf-8', newline='') as f:
        for line in csv.DictReader(f):
            r = styles.get(line['cricsheet_id'])
            if r and 'bowl' in r and 'type' in r:
                r['style'] = tidy_style(line['source_style'])
    for r in rows:
        s = site[r['id']]
        lg = Counter()
        for x in s.values():
            for g, b in x['lg']:
                lg[g] += b
        r['true'] = [s[x]['true'] if x in s else None for x in ('bat', 'bowl')]      # as the T20 Leagues page prints them
        r.update(last=max(x['last'] for x in s.values()), lg=[g for g, _ in lg.most_common()],
                 balls=[int(M['counts'][x][code[r['id']]]) for x in ('bat', 'bowl')])
    add_t20i(rows)
    grounds = []
    for v, shown, town in GROUNDS:
        lgs = Counter(m['league'] for m in B.matches if m['venue'] == v)
        if not lgs:
            raise SystemExit(f'No matches at {v}: has its name changed?')
        main_lg = lgs.most_common(1)[0][0]
        env = seasons_level(M, B, train, season, [main_lg]) * M['F']['ground'][M['venues'].index(v)]
        grounds.append(dict(name=shown, city=town, league=tg.NAMES[main_lg], matches=sum(lgs.values()), env=np.round(np.log(env), 4).tolist()))
    neutral = seasons_level(M, B, train, season, [g for g in range(len(tg.NAMES)) if g != smat])
    wb.write_json(args.out, dict(
        tables=T, players=rows, grounds=[dict(name='Neutral ground', city='', league='', env=np.round(np.log(neutral), 4).tolist()), *grounds],
        meta=dict(script='scripts/draft_profiles.py', matches=len(B.matches), last=max(m['date'] for m in B.matches), leagues=tg.NAMES,
                  note='Log factors x 100 on seven endings of a ball (0, 1, 2, 3, 4, 6, wicket); batf: powerplay, middle, death, '
                       'then against pace and spin; bowlf: the three phases. bat and bowl: True Talent without wides and run-outs, runs per 100 balls; true: as on T20 Leagues. '
                       't20i: balls faced and bowled in T20Is between full members, where there are 250 or more.')))
    if args.out == ap.get_default('out'):
        real = ipl_squads(M, B, stumped, rows, site)
        path = args.out.with_name('ipl.json')
        wb.write_json(path, real)
        print(f'Wrote {path} ({path.stat().st_size / 1024:.0f} KB): {sum(len(c["squad"]) for c in real["clubs"])} men in {len(real["clubs"])} IPL squads, {len(real["players"])} of them new to the game')
    print(f'Wrote {args.out} ({args.out.stat().st_size / 1024:.0f} KB): {len(rows)} players, {len(grounds)} grounds; {time.perf_counter() - t0:.0f}s')


if __name__ == '__main__':
    main()
