"""The Stat Machine: invents cricket statistics by the thousand and keeps the ones that measure something about a player.

    python scripts/heavy.py scripts/stat_machine.py run       T20 bat --out DIR   # one or two minutes for each format and role
    python scripts/heavy.py scripts/stat_machine.py nonsense  T20 bat --out DIR   # what luck looks like
    python scripts/heavy.py scripts/stat_machine.py ladder    T20 bat --out DIR   # the different things there are to know, on the discovery men
    python scripts/stat_machine.py freeze --out DIR                               # writes data/stat-machine/ladders.json
    python scripts/heavy.py scripts/stat_machine.py held      T20 bat --out DIR   # then, once, the held-out men
    python scripts/stat_machine.py verdicts --out DIR
    python scripts/heavy.py scripts/stat_machine.py publish   T20 bat --out DIR   # every man's figures; then scripts/stat_machine_page.py --out DIR

A candidate is WHO (batter, bowler, the man at the other end) x WHAT (runs, wickets, dots, ...) x WHEN (a set of balls) x HOW
(the rate then; the rate then against the rest of his balls; a slope; a spread).

Every ball is measured against what an average player would have done with it: an additive table of league and year, over and
wickets down, balls faced, place in the order, kind of bowling, ball of the over and the state of the chase, then the opponent's
record in OTHER matches and against OTHER men, then how the rest of the match went. A player's own record is never in it, so
one half of his matches cannot leak into the other. Batters are those who bat in the top seven, bowlers those who bowl regularly.

For each candidate, over 8 random halvings of each man's matches:
  t         does it repeat? (mean product of the two halves, players as the unit)
  avsr_t    the same, once what it shares with average, strike rate and the facts of a career is taken off;
  new_t     and once dots, fours and sixes are taken off too. The shares come from products ACROSS halves, so
            noise in the known stats doesn't pass for news.
  next      does one calendar year repeat in the next?
  half      balls until half of the spread between players is skill
Half the men are for discovery (D) and half are held out (C). Fakes: the same stat with every man's second half swapped for
another man's; and nonsense stats, such as balls from bowlers whose names begin with A to K.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, vstack
from every_ball import BOWLERS, load
from venues import CITY_COUNTRY, TEAM_COUNTRY

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data/stat-machine'
SPLITS, FOLDS, SEED, CUT = 6, 10, 2027, .05
WICKET = {'TEST': 32, 'ODI': 17, 'T20': 7}          # runs a wicket is worth, for the one "runs less wickets" number
ASIA = {'India', 'Pakistan', 'Sri Lanka', 'Bangladesh', 'UAE'}
TYPES = ['rf', 'lf', 'os', 'ls', 'la']              # right-arm pace, left-arm pace, off-spin, leg-spin (wrist), left-arm orthodox


def held_out(pid):
    return int(hashlib.md5(f'stat-machine {pid}'.encode()).hexdigest(), 16) % 2 == 1


def bowling_types():
    s = pd.read_csv(ROOT / 'data/bowler_styles.csv').set_index('cricsheet_id')
    t = s.source_style.fillna('').str.lower().str.split(',').str[0]
    left, wrist = t.str.contains('left'), t.str.contains('leg|wrist')
    kind = np.select([(s['style'] == 'Pace') & ~left, (s['style'] == 'Pace') & left, (s['style'] == 'Spin') & wrist, (s['style'] == 'Spin') & left,
                      s['style'] == 'Spin'], ['rf', 'lf', 'ls', 'la', 'os'], '')
    return dict(zip(s.index, kind))


def before(key, *vals):
    """Running total of each value within a key, not counting this row. Rows are in time order."""
    o = np.argsort(key, kind='stable')
    k = key[o]
    new = np.r_[True, k[1:] != k[:-1]]
    first = np.maximum.accumulate(np.where(new, np.arange(len(k)), 0))
    out = []
    for v in vals:
        c = np.cumsum(v[o], dtype=np.float64) - v[o]
        r = np.empty(len(k), np.float32)
        r[o] = c - c[first]
        out.append(r)
    return out


def last(key, *vals, lag=1):
    """The value on the row `lag` earlier with the same key, or 0."""
    o = np.argsort(key, kind='stable')
    k = key[o]
    ok = np.zeros(len(k), bool)
    ok[lag:] = k[lag:] == k[:-lag]
    out = []
    for v in vals:
        r = np.zeros(len(k), v.dtype)
        r[o[ok]] = v[o[np.flatnonzero(ok) - lag]]
        out.append(r)
    return out


def since(key, event):
    """Rows since the event last happened within the key; large if it hasn't."""
    o = np.argsort(key, kind='stable')
    k, e, i = key[o], event[o], np.arange(len(key))
    new = np.r_[True, k[1:] != k[:-1]]
    first = np.maximum.accumulate(np.where(new, i, 0))
    hit = np.r_[-1, np.maximum.accumulate(np.where(e, i, -1))[:-1]]
    r = np.empty(len(k), np.int32)
    r[o] = np.where(hit >= first, i - hit, 9999)
    return r


def balls(group):
    """One dict of arrays: ids, outcomes and the state of the match before each ball."""
    d = load(group, 'comp mid date venue inn bat bowl over legal striker_id non_id bowler_id bowler striker non runs extras byes wide nb kind out '
                    'toss_won target_runs target_overs overs'.split())
    b = dict(group=group, n=len(d))
    comp = d.comp.astype('category')
    b['comp'], b['comps'] = comp.cat.codes.to_numpy().astype(np.int16), list(comp.cat.categories)
    b['match'] = d.groupby(['comp', 'mid'], sort=False).ngroup().to_numpy().astype(np.int32)
    b['date'] = pd.to_datetime(d.date).to_numpy().astype('datetime64[D]').astype(np.int32)
    b['year'] = d.date.str[:4].astype(np.int16).to_numpy()
    b['inn'] = d.inn.to_numpy().astype(np.int16)
    I = b['innings'] = b['match'].astype(np.int64) * 5 + b['inn']
    ids = pd.Index(pd.unique(pd.concat([d.striker_id, d.non_id, d.bowler_id])))
    b['ids'] = ids
    P = len(ids)
    for k, c in (('bat', 'striker_id'), ('non', 'non_id'), ('bowl', 'bowler_id')):
        b[k] = ids.get_indexer(d[c]).astype(np.int32)
    b['runs'] = d.runs.to_numpy().astype(np.float32)
    b['wide'], b['nb'] = d.wide.to_numpy(bool), d.nb.to_numpy(bool)
    b['faced'] = ~b['wide']
    legal = b['faced'] & ~b['nb']
    b['total'] = (d.runs + d.extras).to_numpy().astype(np.float32)
    b['charged'] = (d.runs + d.extras - d.byes).to_numpy().astype(np.float32)
    kind = d.kind.to_numpy().astype(str)
    b['wkt'] = np.isin(kind, BOWLERS)
    b['fell'] = kind != ''
    b['kind'] = kind
    b['out_me'] = b['fell'] & (d.out == d.striker).to_numpy()
    b['out_non'] = b['fell'] & (d.out == d.non).to_numpy() & ~b['out_me']
    b['runout'] = kind == 'run out'
    b['over'], b['ob'] = d.over.to_numpy().astype(np.int16), (d.legal % 6).to_numpy().astype(np.int8)
    b['down'], b['team'], legs = (x for x in before(I, b['fell'].astype(np.float32), b['total'], legal.astype(np.float32)))
    # both batters: balls and runs so far, and place in the order
    n = b['n']
    key = np.empty(2 * n, np.int64)
    key[::2], key[1::2] = I * P + b['bat'], I * P + b['non']
    v, w = np.zeros(2 * n, np.float32), np.zeros(2 * n, np.float32)
    v[::2], w[::2] = b['faced'], b['runs']
    bf, sc = before(key, v, w)
    b['bf'], b['nbf'], b['score'], b['nscore'] = bf[::2], bf[1::2], sc[::2], sc[1::2]
    u, first, inv = np.unique(key, return_index=True, return_inverse=True)
    o = np.lexsort((first, u // P))
    g = (u // P)[o]
    start = np.maximum.accumulate(np.where(np.r_[True, g[1:] != g[:-1]], np.arange(len(g)), 0))
    pos = np.empty(len(u), np.int8)
    pos[o] = np.arange(len(g)) - start + 1
    b['pos'], b['npos'] = pos[inv[::2]], pos[inv[1::2]]
    del key, v, w, bf, sc, inv, u
    # what has just happened
    S, B = I * P + b['bat'], I * P + b['bowl']
    dot = b['faced'] & (b['runs'] == 0) & ~b['wkt']
    b['dot'] = dot
    b['p_dot'], b['p_four'], b['p_six'], b['p_one'], b['p_any'] = last(S, dot, b['runs'] == 4, b['runs'] == 6, b['runs'] == 1, b['faced'])
    b['p2_dot'], = last(S, dot, lag=2)
    b['p3_dot'], = last(S, dot, lag=3)
    b['bp_bound'], b['bp_dot'], b['bp_wkt'], b['bp_extra'] = last(B, b['runs'] >= 4, dot, b['wkt'], b['wide'] | b['nb'])
    b['s_wkt'], b['s_bound'] = since(I, b['fell']), since(I, b['runs'] >= 4)
    b['s_own4'] = since(S, b['runs'] >= 4)
    # the bowler's day
    b['bb'], b['bw'], b['bc'] = before(B, legal.astype(np.float32), b['wkt'].astype(np.float32), b['charged'])
    prev, any_ = last(B, b['over'], np.ones(n, bool))
    b['spell_new'] = ~any_ | (b['over'] - prev > 2)
    spell = before(B, b['spell_new'].astype(np.float32))[0] + b['spell_new']
    b['spell'] = spell.astype(np.int16)
    b['sb'], = before(B * 60 + np.minimum(b['spell'], 59), legal.astype(np.float32))
    # the bowler at the other end: whoever bowled the over before
    ov = I * 1000 + b['over']
    e = np.flatnonzero(np.r_[True, ov[1:] != ov[:-1]])
    lab, first_b = np.repeat(np.arange(len(e)), np.diff(np.r_[e, n])), b['bowl'][e]
    ok = np.r_[False, ov[e][1:] - ov[e][:-1] == 1]
    b['other'] = np.where(ok, np.r_[-1, first_b[:-1]], -1)[lab].astype(np.int32)
    prev_runs = np.add.reduceat(b['total'], e)
    b['p_over'] = np.where(ok, np.r_[0, prev_runs[:-1]], np.nan)[lab].astype(np.float32)
    # the chase, or the lead
    tot = np.bincount(np.unique(I, return_inverse=True)[1], b['total'])
    ui = np.unique(I)
    score = dict(zip(ui.tolist(), tot.tolist()))
    if group == 'TEST':
        team = d.groupby(I, sort=True).bat.first().to_dict()
        lead = {i: sum(score[j] * (1 if team[j] == team[i] else -1) for j in range(i - i % 5, i) if j in score) for i in ui.tolist()}
        b['lead'] = (pd.Series(I).map(lead).to_numpy() + b['team']).astype(np.float32)
        b['rrr'] = b['left'] = np.full(n, np.nan, np.float32)
        b['need'] = np.where(b['inn'] == 3, -b['lead'] + 1, np.nan).astype(np.float32)
    else:
        first_inn = pd.Series(I - 1).map(score).to_numpy(float) + 1
        target = np.where(b['inn'] == 1, d.target_runs.fillna(pd.Series(first_inn)).to_numpy(float), np.nan)
        overs = np.where(b['inn'] == 1, d.target_overs.fillna(d.overs).to_numpy(float), d.overs.to_numpy(float))
        whole = np.floor(overs)
        b['left'] = np.maximum(whole * 6 + np.round((overs - whole) * 10) - legs, 1).astype(np.float32)
        b['need'] = (target - b['team']).astype(np.float32)
        b['rrr'] = np.clip(b['need'] * 6 / b['left'], 0, 36).astype(np.float32)
        b['lead'] = np.zeros(n, np.float32)
    # where and who
    kinds = bowling_types()
    b['type'] = np.array([TYPES.index(kinds[i]) if kinds.get(i) else -1 for i in ids], np.int8)[b['bowl']]
    city = sorted(CITY_COUNTRY, key=len, reverse=True)
    where = {}
    intl = d.comp.isin(['TEST', 'ODI', 'T20I']).to_numpy()
    host_guess = d[intl].groupby('venue').bat.agg(lambda s: s.value_counts().index[0]).to_dict()
    for v in d.venue[intl].unique():
        where[v] = next((CITY_COUNTRY[c] for c in city if c in str(v)), host_guess.get(v))
    land = d.venue.where(intl).map(where)
    b['intl'] = intl
    b['home'] = intl & (land == d.bat.map(TEAM_COUNTRY)).to_numpy()
    b['away'] = intl & (land == d.bowl.map(TEAM_COUNTRY)).to_numpy()
    b['asia'] = intl & land.isin(ASIA).to_numpy()
    b['toss'] = d.toss_won.to_numpy(bool)
    b['venue'] = d.venue.astype('category').cat.codes.to_numpy().astype(np.int16)
    b['bname'] = d.bowler.str.split().str[-1].str[0].fillna('Z').to_numpy().astype(str)
    b['sname'] = d.striker.str.split().str[-1].str[0].fillna('Z').to_numpy().astype(str)
    b['names'] = {}
    for a, c in (('striker_id', 'striker'), ('bowler_id', 'bowler')):
        b['names'].update(d.drop_duplicates([a, c])[[a, c]].itertuples(index=False, name=None))
    return b


def bins(x, edges):
    return np.searchsorted(edges, np.nan_to_num(x, nan=1e9), side='right').astype(np.int64)


def phase(b):
    return bins(b['over'], {'TEST': [20, 50, 80], 'ODI': [10, 25, 40], 'T20': [6, 11, 16]}[b['group']])


def factors(b):
    """What an average player's chances depend on: each is a table of cells, and the tables add up."""
    ph, t = phase(b), b['type'].astype(np.int64) + 1
    era = np.clip((b['year'] - 2002) // 4, 0, 6).astype(np.int64)
    over = np.minimum(b['over'] // 5, 24) if b['group'] == 'TEST' else b['over']
    if b['group'] == 'TEST':
        state = b['inn'] * 8 + bins(b['lead'], [-300, -150, -50, 50, 150, 300])
    else:
        state = np.where(b['inn'] == 1, 1 + bins(b['rrr'], [2, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20]) * 8 + bins(b['left'], [12, 30, 60, 120, 180, 240]), 0)
    pos = np.minimum(b['pos'], 11).astype(np.int64)
    out = [b['comp'] * 100 + (b['year'] - 2000), over * 10 + np.minimum(b['down'], 9), (b['inn'] > 0) * 100 + over,
           bins(b['bf'], [1, 2, 4, 7, 11, 16, 21, 31, 46, 61, 81, 101, 151, 201]) * 4 + ph, pos * 4 + ph, pos * 6 + t,
           t * 4 + ph, (t * 7 + era), era * 4 + ph, b['comp'] * 4 + ph, b['comp'] * 6 + t, b['ob'] * 4 + ph, state,
           np.where(b['s_wkt'] < 9999, np.minimum(b['s_wkt'], 60) // 6, 11), b['venue']]
    return [np.unique(np.asarray(f, np.int64), return_inverse=True)[1].astype(np.int32) for f in out]


def outcomes(b, role):
    """(name, what happened, which balls count). The last three are shares: of wickets, of boundaries, of balls run."""
    r, w = b['runs'], b['wkt']
    faced, bound = b['faced'], (r == 4) | (r == 6)
    run = faced & ~bound & ~w
    k = b['kind']
    out = [('runs', r, 'faced'), ('wkt', w, 'faced'), ('net', r - WICKET[b['group']] * w, 'faced'), ('dot', b['dot'], 'faced'), ('one', r == 1, 'faced'),
           ('two', (r == 2) | (r == 3), 'faced'), ('four', r == 4, 'faced'), ('six', r == 6, 'faced'), ('bound', bound, 'faced'),
           ('caught', np.isin(k, ['caught', 'caught and bowled']), 'wkt'), ('bowled', k == 'bowled', 'wkt'), ('lbw', k == 'lbw', 'wkt'),
           ('stumped', k == 'stumped', 'wkt'), ('sixshare', r == 6, 'bound'), ('running', r, 'run'), ('hard', (r == 2) | (r == 3), 'scamper')]
    if role in ('bowl', 'other'):
        out += [('wide', b['wide'], 'all'), ('noball', b['nb'], 'all')]
    masks = dict(faced=faced, wkt=w & faced, bound=bound & faced, run=run, scamper=run & (r > 0), all=np.ones(b['n'], bool))
    return out, masks


def fit_tables(y, idx, F, rounds=5, prior=40):
    """The additive tables, fitted by going round them in turn; returns what is left over."""
    r = y[idx].astype(np.float32)
    r -= r.mean()
    fs = [(f[idx], np.bincount(f[idx])) for f in F]
    for _ in range(rounds):
        for f, n in fs:
            r -= (np.bincount(f, r, len(n)) / (n + prior)).astype(np.float32)[f]
    return r


ROLES = {'bat': ['bowl'], 'bowl': ['bat'], 'non': ['bat', 'bowl'], 'other': ['bowl', 'bat']}


def code(*a):
    k = np.zeros(len(a[0]), np.int64)
    for x in a:
        k = k * (int(x.max()) + 2) + x + 1
    return np.unique(k, return_inverse=True)[1].astype(np.int32)


def residuals(b, role, F):
    """Balls x (outcomes, then counts): each outcome less what was expected of an average player in this role, on this ball."""
    me, mt = b[role], b['match']
    outs, masks = outcomes(b, role)
    names = [o[0] for o in outs] + ['n_' + m for m in masks]
    R = np.zeros((b['n'], len(names)), np.float32)
    mine = code(mt, me)
    codes = [(b[o], code(b[o], mt), code(b[o], me), code(b[o], me, mt)) for o in ROLES[role]]
    for j, (_, y, m) in enumerate(outs):
        idx = np.flatnonzero(masks[m])
        r = fit_tables(np.asarray(y, np.float32), idx, F)
        prior = {'faced': 300, 'all': 300, 'run': 200, 'scamper': 100}.get(m, 20)

        def rest(plus, minus):
            s = n = 0
            for sign, cs in ((1, plus), (-1, minus)):
                for c in cs:
                    c = c[idx]
                    s, n = s + sign * np.bincount(c, r)[c], n + sign * np.bincount(c)[c]
            return (s / (n + prior)).astype(np.float32)
        # each opponent's record in other matches against other men, and the rest of this match without this man
        X = [rest([a, d], [c, e]) for a, c, e, d in codes] + [rest([mt], [mine])]
        X = np.column_stack(X + [np.ones(len(idx), np.float32)])
        R[idx, j] = r - X @ np.linalg.lstsq(X.T @ X, X.T @ r, rcond=None)[0].astype(np.float32)
    for j, m in enumerate(masks):
        R[:, len(outs) + j] = masks[m]
    return R, outs, list(masks)


def contexts(b, role):
    """WHEN: name -> (balls, family). Pairs are made from those in PAIR."""
    g, o = b['group'], b['over']
    c = {}

    def add(family, **kw):
        c.update({k: (np.asarray(v, bool), family) for k, v in kw.items()})
    test, t20 = g == 'TEST', g == 'T20'
    if test:
        add('phase', new_ball=o < 15, overs_15_40=(o >= 15) & (o < 40), old_ball=(o >= 40) & (o < 80), second_new=(o >= 80) & (o < 95), late=o >= 95)
        add('innings', inn1=b['inn'] == 0, inn2=b['inn'] == 1, inn3=b['inn'] == 2, inn4=b['inn'] == 3, second_dig=b['inn'] >= 2)
        add('state', behind=b['lead'] < -100, level=np.abs(b['lead']) <= 100, ahead=b['lead'] > 100, trail_big=b['lead'] < -250)
    else:
        a, z = (6, 15) if t20 else (10, 40)
        add('phase', powerplay=o < a, middle=(o >= a) & (o < z), death=o >= z, first2=o < 2, last2=o >= (18 if t20 else 47))
        add('innings', chasing=b['inn'] == 1)
        ch = b['inn'] == 1
        add('state', ask_low=ch & (b['rrr'] < (6 if t20 else 4)), ask_fair=ch & (b['rrr'] >= (7 if t20 else 5)) & (b['rrr'] <= (10 if t20 else 7)),
            ask_high=ch & (b['rrr'] > (10 if t20 else 7)), ask_huge=ch & (b['rrr'] > (13 if t20 else 9)),
            tight_finish=ch & (b['left'] <= (24 if t20 else 48)) & (b['rrr'] > 5) & (b['rrr'] < 14))
    add('wickets', down0=b['down'] == 0, down1_3=(b['down'] >= 1) & (b['down'] <= 3), down4_6=(b['down'] >= 4) & (b['down'] <= 6), down7=b['down'] >= 7,
        collapse=(b['down'] >= 3) & (o < {'TEST': 20, 'ODI': 12, 'T20': 6}[g]))
    add('ball', ball1=b['ob'] == 0, ball6=b['ob'] == 5, ball1_2=b['ob'] < 2, ball5_6=b['ob'] >= 4)
    cut = {'TEST': [10, 30, 60, 100, 150], 'ODI': [10, 20, 40, 60, 100], 'T20': [5, 10, 20, 30, 45]}[g]
    e = [0, *cut, 9999]
    add('set', **{f'bf{i}': (b['bf'] >= e[i]) & (b['bf'] < e[i + 1]) for i in range(6)}, bf_first=b['bf'] == 0, set_=b['bf'] >= cut[2])
    add('score', off_mark=b['score'] == 0, thirties=(b['score'] >= 30) & (b['score'] < 40), forties=(b['score'] >= 40) & (b['score'] < 50),
        after50=(b['score'] >= 50) & (b['score'] < 60), past50=b['score'] >= 50)
    if not t20:
        add('score', eighties=(b['score'] >= 80) & (b['score'] < 90), nineties=(b['score'] >= 90) & (b['score'] < 100), after100=(b['score'] >= 100) & (b['score'] < 120))
    add('last ball', aft_dot=b['p_dot'], aft_dot2=b['p_dot'] & b['p2_dot'], aft_dot3=b['p_dot'] & b['p2_dot'] & b['p3_dot'], aft_four=b['p_four'],
        aft_six=b['p_six'], aft_bound=b['p_four'] | b['p_six'], aft_one=b['p_one'], dry=(b['s_own4'] > (24 if test else 12)) & (b['bf'] > (24 if test else 12)))
    add('wicket fell', aft_wkt1=b['s_wkt'] <= 1, aft_wkt6=b['s_wkt'] <= 6, aft_wkt12=b['s_wkt'] <= 12, stand_long=(b['s_wkt'] > (150 if test else 60)) & (b['s_wkt'] < 9999))
    add('over before', aft_big=b['p_over'] >= (6 if test else 10), aft_quiet=b['p_over'] <= (0 if test else 3))
    t = b['type']
    if role != 'bowl':
        for i, k in enumerate(TYPES):
            add('bowling', **{'v_' + k: t == i})
        add('bowling', v_pace=(t == 0) | (t == 1), v_spin=t >= 2, v_leftarm=(t == 1) | (t == 4))
    add('partner', p_new=b['nbf'] < 10, p_set=b['nbf'] >= cut[2], p_tail=b['npos'] >= 8, p_top=b['npos'] <= 3, p_ahead=b['nscore'] > b['score'] + 20,
        p_behind=b['nscore'] < b['score'] - 20)
    add('bowler day', bw_first=b['bb'] < 6, bw_new_spell=b['sb'] < 6, bw_tired=b['sb'] >= (36 if test else 12), bw_late=b['bb'] >= {'TEST': 90, 'ODI': 42, 'T20': 18}[g],
        bw_got1=b['bw'] >= 1, bw_got2=b['bw'] >= 2, bw_hit=b['bp_bound'], bw_dotted=b['bp_dot'], bw_struck=b['bp_wkt'], bw_extra=b['bp_extra'],
        bw_costly=(b['bb'] >= 6) & (b['bc'] * 6 > b['bb'] * {'TEST': 4.5, 'ODI': 6.5, 'T20': 10}[g]))
    add('match', toss=b['toss'])
    if not t20:
        add('place', home=b['home'], away=b['away'], asia=b['asia'])
    if role == 'bowl':
        add('batter', to_top=b['pos'] <= 3, to_middle=(b['pos'] >= 4) & (b['pos'] <= 7), to_tail=b['pos'] >= 8, to_new=b['bf'] < 10)
    rest, last_score = lately(b, role)
    add('lately', busy=rest <= 3, rusty=(rest > 60) & (rest < 9999))
    if role == 'bat':
        add('lately', after_duck=last_score == 0, after_fail=(last_score >= 0) & (last_score < 10), after_fifty=last_score >= 50)
    # nonsense, to show what luck looks like
    day = b['date']
    rng = np.random.default_rng(SEED)
    add('nonsense', z_name_AK=(b['bname'] if role != 'bowl' else b['sname']) < 'L', z_even_date=day % 2 == 0, z_tuesday=(day + 3) % 7 < 3, z_third_ball=np.arange(b['n']) % 3 == 0,
        z_odd_over=o % 2 == 1, z_match_coin=(rng.random(b['match'].max() + 1) < .4)[b['match']], z_innings_coin=(rng.random(b['innings'].max() + 1) < .3)[b['innings']],
        z_opponent_coin=(rng.random(len(b['ids'])) < .4)[b['bowl' if role != 'bowl' else 'bat']])
    return c


def lately(b, role):
    """Days since the man's last match on file, and what he made in it (batters; -1 for none)."""
    k = b[role].astype(np.int64) * (b['match'].max() + 1) + b['match']
    u, i, inv = np.unique(k, return_index=True, return_inverse=True)
    who, day, made = b[role][i], b['date'][i], np.bincount(inv, b['runs'])
    o = np.lexsort((day, who))
    same = np.r_[False, who[o][1:] == who[o][:-1]]
    rest, last_score = np.full(len(u), 9999), np.full(len(u), -1.)
    rest[o[same]] = (day[o] - np.r_[0, day[o][:-1]])[same]
    last_score[o[same]] = np.r_[0, made[o][:-1]][same]
    return rest[inv], last_score[inv]


PAIR = {'TEST': 'new_ball old_ball second_dig behind set_ bf0 v_spin v_pace v_lf v_os aft_dot aft_bound aft_wkt12 p_tail p_new bw_first bw_tired home asia to_top to_tail down4_6 toss',
        'ODI': 'powerplay middle death chasing ask_high set_ bf0 v_spin v_pace v_lf v_os aft_dot aft_bound aft_wkt12 p_new p_set bw_first bw_costly home to_top to_new down4_6',
        'T20': 'powerplay middle death chasing ask_high set_ bf0 v_spin v_pace v_lf v_os v_ls aft_dot aft_bound aft_wkt6 p_new p_set bw_first bw_costly to_top to_new down4_6'}


class Table:
    """Per player per match sums, the random halvings, and the tests."""
    def __init__(self, b, role, group):
        me, mt = b[role], b['match']
        keep = me >= 0
        size = np.bincount(me[keep], b['faced'][keep], len(b['ids']))
        ids = np.maximum(me, 0)
        games = np.bincount(np.unique(me[keep].astype(np.int64) * (mt.max() + 1) + mt[keep]) // (mt.max() + 1), minlength=len(b['ids']))
        if role == 'bat':                                            # top seven only: a No. 11 is not an opener, and any stat can tell
            regular = np.bincount(me[keep], b['pos'][keep] * b['faced'][keep], len(b['ids'])) <= 7 * size
        else:
            regular = size >= {'TEST': 60, 'ODI': 24, 'T20': 9}[group] * games
        keep &= (size >= 200)[ids] & regular[ids]                    # men with fewer balls say nothing about repeating
        self.rows = np.flatnonzero(keep)
        o = np.lexsort((mt[self.rows], b['date'][self.rows], me[self.rows]))
        self.rows = self.rows[o]
        k = me[self.rows].astype(np.int64) * (mt.max() + 1) + mt[self.rows]
        new = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
        self.pm = np.repeat(np.arange(len(new)), np.diff(np.r_[new, len(k)]))
        self.npm = len(new)
        head = self.rows[new]
        who, year = me[head], b['year'][head]
        self.pstart = np.flatnonzero(np.r_[True, who[1:] != who[:-1]])
        self.who = who[self.pstart]
        self.np = len(self.who)
        self.player = np.repeat(np.arange(self.np), np.diff(np.r_[self.pstart, self.npm]))
        ky = self.player.astype(np.int64) * 3000 + year
        self.ystart = np.flatnonzero(np.r_[True, ky[1:] != ky[:-1]])
        ky = ky[self.ystart]
        nxt = np.flatnonzero(ky[1:] - ky[:-1] == 1)
        self.y0, self.y1, self.yp = nxt, nxt + 1, ky[nxt] // 3000
        self.held = np.array([held_out(b['ids'][w]) for w in self.who])
        rng = np.random.default_rng(SEED)
        self.half = []
        for _ in range(SPLITS):                                      # alternate matches in a random order, so halves are even
            r = np.lexsort((rng.random(self.npm), self.player))
            h = np.empty(self.npm, np.float32)
            h[r] = (np.arange(self.npm) - self.pstart[self.player[r]] + rng.integers(0, 2, self.np)[self.player[r]]) % 2
            self.half.append(h[:, None])
        self.swap = []                                               # a fake: his second half is another man's, within the same half of the men
        within = np.where(self.held, np.cumsum(self.held), np.cumsum(~self.held)) - 1
        for _ in range(2):
            p = np.arange(self.np)
            for s in (False, True):
                q = rng.permutation(np.flatnonzero(self.held == s))
                p[q] = within[np.roll(q, 1)]
            self.swap.append(p)                                      # his partner's place among the men of the same set
        self.fold = rng.integers(0, FOLDS, self.np)

        ones = np.ones(self.npm, np.float32)
        whole = csr_matrix((ones, np.arange(self.npm), np.r_[self.pstart, self.npm]), (self.np, self.npm))
        self.cut = vstack([whole.multiply(h[:, 0]).tocsr() for h in self.half] + [whole]).tocsr()
        self.yearly = csr_matrix((ones, np.arange(self.npm), np.r_[self.ystart, self.npm]), (len(self.ystart), self.npm))

    def sums(self, R, flag=None):
        """Per man per match. R must already be in self.rows order."""
        i = np.arange(len(R)) if flag is None else np.flatnonzero(flag)
        return csr_matrix((np.ones(len(i), np.float32), i, np.searchsorted(self.pm[i], np.arange(self.npm + 1))), (self.npm, len(R))) @ R

    whole = False                                                    # True: one 'half' that is his whole career, for the final figures

    def halves(self, S):                                             # half x split x player x column
        if self.whole:
            return (self.cut[-self.np:] @ S)[None, None]
        H = (self.cut @ S).reshape(SPLITS + 1, self.np, S.shape[1])
        return np.stack([H[:-1], H[-1:] - H[:-1]])

    def years(self, S):
        return self.yearly @ S


def rate(S, n):
    with np.errstate(all='ignore'):
        return np.nan_to_num(S / n, nan=0, posinf=0, neginf=0), n


def contrast(S, n, S0, n0):
    a, b = rate(S, n)[0], rate(S0, n0)[0]
    with np.errstate(all='ignore'):
        return a - b, np.nan_to_num(n * n0 / (n + n0), nan=0)


def tstat(p):
    s = np.sqrt((p * p).sum(0))
    return np.where(s > 0, p.sum(0) / np.where(s > 0, s, 1), 0)


def shares(A, B, w, d0, d1, fold):
    """How much of each known stat a candidate carries (a regression on what repeats, not on what was seen).

    V is what the known stats share across halves, c what the candidate shares with them; both from products of one half with the
    other, so chance in either half drops out. Returns the coefficients from all the men, then from all but each fold of them."""
    Vs, cs = [], []
    for f in range(FOLDS):
        i = fold == f
        Aw, Bw = A[:, i] * w[:, i, None], B[:, i] * w[:, i, None]
        Aw, Bw = Aw.reshape(-1, A.shape[-1]), Bw.reshape(-1, A.shape[-1])
        V = Aw.T @ B[:, i].reshape(-1, A.shape[-1])
        Vs.append((V + V.T) / 2)
        cs.append((Aw.T @ d1[:, i].reshape(-1, d1.shape[-1]) + Bw.T @ d0[:, i].reshape(-1, d0.shape[-1])) / 2)
    Vt, ct, out = sum(Vs), sum(cs), []
    for V, c in [(Vt, ct)] + [(Vt - V, ct - c) for V, c in zip(Vs, cs)]:
        sd = np.sqrt(np.maximum(np.diag(V), 1e-12))
        ev, U = np.linalg.eigh(V / sd / sd[:, None])
        good = ev > CUT
        out.append(U[:, good] @ ((U[:, good].T @ (c / sd[:, None])) / ev[good, None]) / sd[:, None])
    return np.stack(out)


def assess(T, d, I, dy, Iy, known, share, tiers=('avsr_', 'new_'), sets=None):
    """d, I: half x split x player x m; dy, Iy: player-year x m. known: (halves, years, how many of them are average and strike rate
    and the facts of a career). -> dict of arrays, m long. D_ is for the men used in discovery, C_ for those held out."""
    m = d.shape[-1]
    pos = I > 0
    k = np.array([np.quantile(I[..., j][pos[..., j]], .8) if pos[..., j].any() else 1 for j in range(m)])
    w = I / (I + k)
    wy = Iy / (Iy + k)
    K, KY, few = known
    groups = {}
    for j in range(m):                                               # outcomes counted over the same balls share their weights
        groups.setdefault(I[0, 0, :, j].tobytes(), []).append(j)
    res = {}
    for tag, men in sets or (('D', ~T.held), ('C', T.held)):
        W, D, Km = w[:, :, men], d[:, :, men], K[:, :, men]
        ww, fold = W[0] * W[1], T.fold[men]
        ymen = men[T.yp]
        y0, y1, yp = T.y0[ymen], T.y1[ymen], T.yp[ymen]
        den = np.maximum(ww.mean(0).sum(0), 1e-9)
        yw = np.maximum((wy[y0] * wy[y1]).sum(0), 1e-9)

        def products(D, dy):
            """Per man: half times half, half times another man's half, and year times next year, all about the average man."""
            mean = (W * D).sum((0, 1, 2)) / np.maximum(W.sum((0, 1, 2)), 1e-9)
            X = (D - mean) * W
            nxt = np.zeros((T.np, m))
            np.add.at(nxt, yp, (dy[0] - mean) * wy[y0] * (dy[1] - mean) * wy[y1])
            return [(X[0] * X[1]).mean(0), (X[0] * X[1][:, T.swap[0][men]]).mean(0), (X[0] * X[1][:, T.swap[1][men]]).mean(0), nxt[men]], mean

        def store(ps, name):
            for p, x in zip(ps, ('t', 'fake0', 'fake1', 'next')):
                res[f'{tag}_{name}{x}'] = tstat(p)
            res[f'{tag}_{name}tau2'], res[f'{tag}_{name}se'] = ps[0].sum(0) / den, np.sqrt((ps[0] ** 2).sum(0)) / den
            res[f'{tag}_{name}next_tau2'] = ps[3].sum(0) / yw
        ps, mean = products(D, (dy[y0], dy[y1]))
        store(ps, '')
        with np.errstate(all='ignore'):
            gap = np.nan_to_num(1 / I[0] + 1 / I[1], posinf=0)[:, men]
        res[f'{tag}_sig2'] = (ww * (D[0] - D[1]) ** 2).sum((0, 1)) / np.maximum((ww * gap).sum((0, 1)), 1e-9)
        res[f'{tag}_men'], res[f'{tag}_mean'] = (ww.mean(0) > .05).sum(0), mean
        for name, q in zip(tiers, (few, np.arange(K.shape[-1]))):
            beta = np.zeros((1 + FOLDS, len(q), m))
            for js in groups.values():
                wj = ww[:, :, js[0]]
                Kq = Km[..., q]
                mu = np.einsum('sp,hspk->k', wj, Kq) / max(2 * wj.sum(), 1e-9)
                beta[:, :, js] = shares(Kq[0] - mu, Kq[1] - mu, wj, D[0][..., js] - mean[js], D[1][..., js] - mean[js], fold)
            # fitted with him in, chance is over-explained; fitted without him, under-explained. By the same amount: take the middle
            inside = products(D - Km[..., q] @ beta[0], (dy[y0] - KY[y0][:, q] @ beta[0], dy[y1] - KY[y1][:, q] @ beta[0]))[0]
            mine = beta[1 + fold]
            whole = beta[1 + T.fold[yp]]
            outside = products(D - np.einsum('hspk,pkm->hspm', Km[..., q], mine, optimize=True),
                               tuple(dy[y] - np.einsum('pk,pkm->pm', KY[y][:, q], whole) for y in (y0, y1)))[0]
            store([(a + c) / 2 for a, c in zip(inside, outside)], name)
    res['share'] = np.full(m, share)
    return res


def known_stats(b, T, R, col, role):
    """What is taken as known, per half and per year: runs and wickets a ball (so average and strike rate, and how they bend), the facts
    of a career, which no split changes, and then dots, fours and sixes. Phase and spin splits are left out on purpose: they are
    so noisy that with them in, even boundaries less fours less sixes, which is nothing, came out as four times what it began as."""
    base, n = T.sums(R), col['n_faced']

    def make(cut):
        a = cut(base)
        r = [a[..., col[o]] / np.maximum(a[..., n], 1) for o in ('runs', 'wkt', 'dot', 'four', 'six')]
        return np.stack(r[:2] + [r[0] ** 2, r[1] ** 2, r[0] * r[1]] + r[2:], -1)
    H, Y = make(T.halves), make(T.years)
    # career facts, the same in both halves: when he played, where, and where he bats
    rows = T.rows
    f = [b['year'][rows], np.minimum(b['pos'][rows], 11), np.minimum(b['pos'][rows], 11) ** 2, b['over'][rows], b['asia'][rows], b['home'][rows]]
    f += [b['comp'][rows] == i for i, c in enumerate(b['comps']) if c in ('IPL', 'NTB', 'SMA', 'BBL', 'T20I')]
    if role == 'bowl':
        f += [b['type'][rows] == i for i in range(5)]
    F = np.column_stack([np.asarray(x, np.float32) for x in f])
    F = np.asarray((T.cut @ T.sums(F))[-T.np:])
    F /= np.bincount(T.player[T.pm])[:, None]
    F = F[:, F.std(0) > 1e-6]
    F = (F - F.mean(0)) / F.std(0)
    H = np.concatenate([H, np.broadcast_to(F, (*H.shape[:3], F.shape[1]))], -1)
    few = np.r_[np.arange(5), 8 + np.arange(F.shape[1])]
    return H.astype(np.float64), np.concatenate([Y, F[T.player[T.ystart]]], -1).astype(np.float64), few


def slopes_x(b, role, R, col):
    x = dict(bf=np.log1p(b['bf']), over=b['over'], down=b['down'], partner_bf=np.log1p(b['nbf']), bowler_balls=np.log1p(b['bb']), spell=np.log1p(b['sb']),
             year=b['year'], pos=b['pos'], since_wkt=np.log1p(np.minimum(b['s_wkt'], 300)), since_bound=np.log1p(np.minimum(b['s_bound'], 100)))
    if b['group'] == 'TEST':
        x['lead'] = np.clip(b['lead'], -400, 400) / 100
    else:
        x['ask'] = np.where(b['inn'] == 1, np.clip(b['rrr'], 0, 20), np.nan)
    # how good the other man is, and how the rest of the match went, from balls this man had no part in
    opp, me, mt = b[ROLES[role][0]], b[role], b['match']
    for name, key, less in (('opp', opp, code(opp, me)), ('pitch', mt, code(mt, me))):
        for o in ('runs', 'wkt'):
            y, n = R[:, col[o]], R[:, col['n_faced']]
            s = [np.bincount(k, y)[k] - np.bincount(l, y)[l] for k, l in ((key, less),)][0]
            m = [np.bincount(k, n)[k] - np.bincount(l, n)[l] for k, l in ((key, less),)][0]
            x[f'{name}_{o}'] = s / (m + 300)
    return x


def by_innings(b, role, T):
    """The stats people quote: one row per man per innings, summed to his matches. name -> (columns needed, how to combine them)."""
    P, me = len(b['ids']), b[role]
    key = b['innings'] * P + me
    u, i, inv = np.unique(key, return_index=True, return_inverse=True)
    who, match = me[i], b['match'][i]
    add = lambda x, k=inv, n=len(u): np.bincount(k, x, n)
    f = [np.unique(x, return_inverse=True)[1].astype(np.int32) for x in (b['comp'][i] * 100 + b['year'][i] - 2000, np.minimum(b['pos'][i], 11) if role == 'bat' else b['over'][i] // 5, b['inn'][i])]
    every = np.arange(len(u))

    def less(y, n):                                                  # less what is usual for the league, year, innings and place in the order
        idx, out = every[n > 0], np.zeros(len(u))
        out[idx] = fit_tables(y.astype(np.float32), idx, f, prior=20)
        return out
    cols, stats = [], {}

    def have(x):
        cols.append(np.asarray(x, np.float64))
        return len(cols) - 1

    def ratio(name, y, n):
        j, k = have(y * (n > 0)), have(n)
        stats[name] = lambda A: rate(A[..., j], A[..., k])
    ones = np.ones(len(u))
    if role == 'bat':
        made, faced = add(b['runs']), add(b['faced'])
        both = np.concatenate([key, b['innings'] * P + b['non']])
        at = np.searchsorted(u, both)
        ok = (at < len(u)) & (u[np.minimum(at, len(u) - 1)] == both)
        here = lambda x, y: np.bincount(at[ok], np.concatenate([x, y])[ok], len(u))
        out = here(b['out_me'], b['out_non'])
        ball = b['faced'].astype(float)
        together, his = here(ball, ball), here(b['runout'] & b['out_me'], b['runout'] & b['out_non'])
        theirs = here(b['runout'] & b['out_non'], b['runout'] & b['out_me'])
        ratio('average', made, out)
        ratio('strike rate', made, faced)
        ratio('balls per dismissal', faced, out)
        ratio('boundaries per ball', add(b['runs'] >= 4), faced)
        ratio('dots', add(b['dot']), faced)
        ratio('not out', less(1 - np.minimum(out, 1), ones), ones)
        ratio('duck', less((made == 0) & (out > 0), ones), ones)
        ratio('out under 10', less((made < 10) & (out > 0), ones), ones)
        for lo, hi in ((30, 50), (50, 100)):
            n = ((made >= lo) & ((out > 0) | (made >= hi))).astype(float)
            ratio(f'{lo} to {hi}', less(made >= hi, n), n)
        ratio('strike share', less(faced / np.maximum(together, 1), ones), ones)
        ratio('run out', less(his, ones), ones)
        ratio('partner run out', less(theirs, ones), ones)
        size = less(np.minimum(made, 150), ones)
    else:
        w, balls_, gave = add(b['wkt']), add(b['faced'] & ~b['nb']), add(b['charged'])
        ratio('bowling average', gave, w)
        ratio('economy', gave, balls_)
        ratio('balls per wicket', balls_, w)
        ratio('dots', add(b['dot']), balls_)
        ok = np.where(balls_ >= 12, 1., 0)
        ratio('three-fors' if b['group'] != 'TEST' else 'five-fors', less(w >= (3 if b['group'] != 'TEST' else 5), ones), ones)
        ratio('wicketless', less(w == 0, ok), ok)
        ov = b['innings'] * 1000 + b['over']
        e, first = np.unique(ov, return_index=True)
        o = np.searchsorted(e, ov)
        cost, many = np.bincount(o, b['charged']), np.bincount(o, b['faced'] & ~b['nb'])
        n = np.bincount(inv[first], many >= 6, len(u))
        ratio('maidens', np.bincount(inv[first], (cost == 0) & (many >= 6), len(u)), n)
        ratio('big overs', np.bincount(inv[first], cost >= {'TEST': 10, 'ODI': 12, 'T20': 16}[b['group']], len(u)), np.bincount(inv[first], minlength=len(u)))
        size = less(np.minimum(w, 6), ones)
    j, k, n = have(size), have(size ** 2), have(ones)

    def uneven(A):                                                   # how much one innings differs from the next, for his average
        with np.errstate(all='ignore'):
            return np.nan_to_num((A[..., k] - A[..., j] ** 2 / A[..., n]) / np.maximum(A[..., n] - 1, 1)), np.maximum(A[..., n] - 1, 0)
    stats['consistency'] = uneven
    o = np.lexsort((b['date'][i], who))
    before_ = np.zeros(len(u))
    same = np.r_[False, who[o][1:] == who[o][:-1]]
    before_[o[same]] = np.r_[0, size[o][:-1]][same]
    l = have(size * before_)

    def form(A):                                                     # does a good one follow a good one?
        with np.errstate(all='ignore'):
            return np.nan_to_num(A[..., l] / A[..., n] - (A[..., j] / A[..., n]) ** 2), A[..., n]
    stats['form'] = form
    k_ = who.astype(np.int64) * (b['match'].max() + 1) + match
    mine = b[role][T.rows].astype(np.int64) * (b['match'].max() + 1) + b['match'][T.rows]
    keys = mine[np.flatnonzero(np.r_[True, mine[1:] != mine[:-1]])]
    look = np.argsort(keys)
    at = np.minimum(np.searchsorted(keys, k_, sorter=look), len(keys) - 1)
    ok = keys[look[at]] == k_
    S = np.column_stack([np.bincount(look[at[ok]], c[ok], T.npm) for c in cols])
    return S, stats


class Machine:
    """Everything needed to work out any candidate for one format and one kind of player."""
    def __init__(self, group, role):
        self.t0, self.group, self.role = time.time(), group, role
        b = self.b = balls(group)
        R0, self.outs, masks = residuals(b, role, factors(b))
        T = self.T = Table(b, role, group)
        self.names, self.q = [o[0] for o in self.outs], len(self.outs)
        self.col = {n: i for i, n in enumerate(self.names + ['n_' + m for m in masks])}
        self.ni = np.array([self.col['n_' + o[2]] for o in self.outs])
        self.X = slopes_x(b, role, R0, self.col)
        self.R = R0[T.rows]
        self.cx = {k: (f[T.rows], fam) for k, (f, fam) in contexts(b, role).items()}
        self.known = known_stats(b, T, self.R, self.col, role)
        self.base = T.sums(self.R)
        self.say(T.np, 'men', T.npm, 'player-matches')

    def say(self, *a):
        print(self.group, self.role, *a, round(time.time() - self.t0), 's', flush=True)

    def blocks(self, want=None):
        """Yields (when, within, family, how, names, d, I, dy, Iy, share of balls), many outcomes at a time. want: only these (when, within)."""
        T, R, q, ni, cx, base = self.T, self.R, self.q, self.ni, self.cx, self.base
        faced, names = self.col['n_faced'], self.names
        wanted = lambda *k: want is None or k in want
        HB0, YB0 = T.halves(base), T.years(base)

        def cells(S, share, S0, when, within, family, level):
            H, Y = T.halves(S), T.years(S)
            HB, YB = (HB0, YB0) if S0 is None else (T.halves(S0), T.years(S0))
            if level:
                yield when, within, family, 'rate', names, *rate(H[..., :q], H[..., ni]), *rate(Y[..., :q], Y[..., ni]), share
            if when != 'all' and not (when == 'v_pace' and not within):             # that one is v_spin the other way up
                yield (when, within, family, 'against the rest', names, *contrast(H[..., :q], H[..., ni], HB[..., :q] - H[..., :q], HB[..., ni] - H[..., ni]),
                       *contrast(Y[..., :q], Y[..., ni], YB[..., :q] - Y[..., :q], YB[..., ni] - Y[..., ni]), share)
        if wanted('all', ''):
            yield from cells(base, 1, None, 'all', '', 'all', True)
        typed = T.sums(R, self.b['type'][T.rows] >= 0) if self.role == 'bat' else None
        for k, (f, fam) in cx.items():
            if wanted(k, ''):
                s = T.sums(R, f)
                if s[:, faced].sum() >= 5000:
                    yield from cells(s, f.mean(), typed if fam == 'bowling' else None, k, '', fam, True)
        pair = [p for p in PAIR[self.group].split() if p in cx]
        for w in pair:
            whole = None
            for a in pair:
                if a == w or cx[a][1] == cx[w][1] or not wanted(a, w):
                    continue
                if whole is None:
                    whole = T.sums(R, cx[w][0])
                s = T.sums(R, cx[a][0] & cx[w][0])
                rest = whole if cx[a][1] != 'bowling' else T.sums(R, cx[w][0] & (self.b['type'][T.rows] >= 0))
                if min(s[:, faced].sum(), (rest - s)[:, faced].sum()) >= 8000:
                    yield from cells(s, s[:, faced].sum() / rest[:, faced].sum(), rest, a, w, cx[a][1], False)
        for k, x in self.X.items():                                  # slopes: how each outcome moves with a quantity, within the man
            if not wanted(k, 'slope'):
                continue
            x = np.asarray(x, np.float32)[T.rows]
            ok = np.isfinite(x)
            x = np.where(ok, (x - x[ok].mean()) / x[ok].std(), 0)[:, None].astype(np.float32)
            s = T.sums(np.concatenate([R * ok[:, None], R * x, R[:, q:] * x * x], 1).astype(np.float32))
            w = R.shape[1]

            def slope(A):
                y, n, xy, sx, sxx = A[..., :q], A[..., ni], A[..., w:w + q], A[..., w + ni], A[..., 2 * w + ni - q]
                with np.errstate(all='ignore'):
                    var = np.nan_to_num(sxx - sx * sx / n)
                    d = np.nan_to_num((xy - sx * y / n) / var, posinf=0, neginf=0)
                return np.where(var > 5, d, 0), np.where(var > 5, var, 0)
            yield k, 'slope', 'slope', 'slope', names, *slope(T.halves(s)), *slope(T.years(s)), 1
        if wanted('ball after ball', 'streak') or wanted('match to match', 'spread'):
            lag = np.zeros((len(R), q), np.float32)
            lag[1:] = R[1:, :q] * R[:-1, :q] * (T.pm[1:] == T.pm[:-1])[:, None]
            s = np.concatenate([base, T.sums(lag), base[:, :q] ** 2 / np.maximum(base[:, ni], 1), (base[:, ni] > 0)], 1)
            w = R.shape[1]

            def streak(A):
                y, n, l = A[..., :q], A[..., ni], A[..., w:w + q]
                with np.errstate(all='ignore'):
                    return np.nan_to_num(l / n - (y / n) ** 2), n

            def spread(A):                                          # how much his matches differ, beyond what the balls themselves would give
                y, n, sq, g = A[..., :q], A[..., ni], A[..., w + q:w + 2 * q], A[..., w + 2 * q:]
                with np.errstate(all='ignore'):
                    return np.nan_to_num((sq - y * y / n) / np.maximum(g - 1, 1)), np.maximum(g - 1, 0)
            H, Y = T.halves(s), T.years(s)
            yield 'ball after ball', 'streak', 'streak', 'streak', names, *streak(H), *streak(Y), 1
            yield 'match to match', 'spread', 'spread', 'spread', names, *spread(H), *spread(Y), 1
        if wanted('innings', 'innings'):
            S, stats = by_innings(self.b, self.role, T)
            H, Y = T.halves(S), T.years(S)
            h, y = [f(H) for f in stats.values()], [f(Y) for f in stats.values()]
            yield ('innings', 'innings', 'quoted', 'innings', list(stats), np.stack([a for a, _ in h], -1), np.stack([n for _, n in h], -1),
                   np.stack([a for a, _ in y], -1), np.stack([n for _, n in y], -1), 1)


KEY = ['who', 'what', 'when', 'within', 'how']


def table(M):
    rows = []
    for when, within, family, how, names, d, i, dy, iy, share in M.blocks():
        df = pd.DataFrame(assess(M.T, d, i, dy, iy, M.known, share))
        for k, v in dict(who=M.role, what=names, when=when, within=within, family=family, how=how).items():
            df[k] = v
        rows.append(df)
    df = pd.concat(rows, ignore_index=True)
    df['group'], df['balls_a_match'] = M.group, M.base[:, M.col['n_faced']].sum() / M.T.npm
    return df


def run(group, out, role):
    M = Machine(group, role)
    df = table(M)
    held = [c for c in df if c.startswith('C_')]
    df.drop(columns=held).to_parquet(out / f'{group}_{role}.parquet')
    df[[*KEY, *held]].to_parquet(out / f'{group}_{role}_held_out.parquet')      # not to be opened until the shortlist is written
    M.say(len(df), 'candidates')


def nonsense(group, out, role, n=72):
    """Statistics that cannot mean anything: balls picked by tossing a coin for each match, innings, opponent, over or ball."""
    M = Machine(group, role)
    b, rows, rng = M.b, M.T.rows, np.random.default_rng(SEED + 1)
    keys = [b['match'], b['innings'], b[ROLES[role][0]], b['innings'] * 1000 + b['over'], np.arange(b['n'])]
    M.cx = {}
    for i in range(n):
        k = keys[i % len(keys)]
        M.cx[f'coin{i}'] = ((rng.random(int(k.max()) + 1) < rng.choice([.15, .3, .5]))[k][rows], 'nonsense')
    M.X = {}
    df = table(M)
    df[df.family == 'nonsense'].to_parquet(out / f'{group}_{role}_nonsense.parquet')
    M.say((df.family == 'nonsense').sum(), 'nonsense stats')


def null(out, group, role, tag, x):
    """What this test gives a stat that means nothing: centre and spread, never kinder than the textbook's 0 and 1."""
    z = pd.read_parquet(out / f'{group}_{role}_nonsense.parquet')
    v = z[z.how == 'against the rest'][f'{tag}_{x}']
    return max(v.mean(), 0), max(v.std(), 1)


# The ladder. Start from average, strike rate and the facts of a career. Take the stat with the most to add, put it among the known,
# and test everything again, until nothing passes. A rung must repeat (t), last into the next year (next), add to all the rungs
# below (add) and keep at least a fifth of what it measures once they are taken off (left): a sum of known stats keeps none. More than
# all of it can't be left, so that is a sum gone wrong; and once a rung is on the ladder, no rung may have anything left (check).
RULE = dict(t=3, next=1.64, add=3)
LEFT, MOST, CHECK, RUNGS = .2, 1.15, .1, 15
RAW = ['average', 'strike rate', 'balls per dismissal', 'boundaries per ball', 'dots', 'bowling average', 'economy', 'balls per wicket']   # known already
# Confirmed, once, on the held-out men, against the same rungs below: t and add at a false discovery rate of 5% over every rung of
# every ladder (Benjamini-Hochberg), next above 1.64, and left at least a fifth.
FDR = .05


def climb(M, stats, tag, nulls, pick=None):
    """Walks the ladder. pick: rungs already chosen (to confirm them), or None to choose them from `stats` (discovery)."""
    keys = pick or stats
    got = {}
    for when, within, family, how, names, dd, i, dy, iy, share in M.blocks({(k[2], k[3]) for k in keys}):
        for j, n in enumerate(names):
            got[M.role, n, when, within, how] = [x[..., j] for x in (dd, i, dy, iy)]
    A = [np.stack([got[k][c] for k in keys], -1) for c in range(4)]
    K, KY, few = M.known
    K, KY = K[..., few], KY[..., few]
    # a plain stat before a fancy one: each condition costs a point
    cost = np.array([(k[2] not in ('all', 'innings')) + (k[3] not in ('', 'slope', 'streak', 'spread', 'innings')) for k in keys], float)
    left, rungs, below = np.arange(len(keys)), [], np.arange(len(few))
    while len(left):
        r = assess(M.T, *(x[..., left] for x in A), (K, KY, below), 1, tiers=('add_',))
        z = {'t': r[f'{tag}_t'], 'next': r[f'{tag}_next'], 'add': (r[f'{tag}_add_t'] - nulls[0]) / nulls[1]}
        keep = r[f'{tag}_add_tau2'] / np.maximum(r[f'{tag}_tau2'], 1e-12)
        if pick:
            best = 0
        else:
            good = (z['t'] > RULE['t']) & (z['next'] > RULE['next']) & (z['add'] > RULE['add']) & (keep >= LEFT) & (keep <= MOST) & (r[f'{tag}_men'] >= 100)
            if not good.any() or len(rungs) == RUNGS:
                break
            best = int(np.argmax(np.where(good, z['add'] - cost[left], -99)))
        c = left[best]
        rungs.append(dict(zip(KEY, keys[c]), **{tag: dict({x: round(float(v[best]), 2) for x, v in z.items()}, left=round(float(keep[best]), 2))}))
        dd, i, dy, iy = (x[..., c] for x in A)
        soft = np.quantile(i[i > 0], .5) / 10
        was = K, KY, below
        K = np.concatenate([K, (dd * i / (i + soft))[..., None]], -1)
        KY = np.concatenate([KY, (dy * iy / (iy + soft))[..., None]], -1)
        below = np.arange(K.shape[-1])
        # the sums must still add up: what is on the ladder can have nothing left once it is on the ladder
        on = [keys.index(tuple(g[k] for k in KEY)) for g in rungs]
        again = assess(M.T, *(x[..., on] for x in A), (K, KY, below), 1, tiers=('add_',))
        over = float(np.abs(again[f'{tag}_add_tau2'] / np.maximum(again[f'{tag}_tau2'], 1e-12)).max())
        rungs[-1][tag]['check'] = round(over, 2)
        if over > CHECK and not pick:
            M.say('left out, the sums no longer add up:', *keys[c][1:], round(over, 2))
            rungs.pop()
            K, KY, below = was
        left = np.delete(left, best)
    return rungs


def ladder(group, out, role):
    """The discovery men only."""
    d = pd.read_parquet(out / f'{group}_{role}.parquet')
    nulls = null(out, group, role, 'D', 'avsr_t')
    d = d[(d.family != 'nonsense') & (d.D_men >= 100) & ~d.what.isin(RAW)]
    ok = d[(d.D_t > RULE['t']) & (d.D_next > RULE['next']) & ((d.D_avsr_t - nulls[0]) / nulls[1] > RULE['add'] - .5)]
    fakes = sum(int(((d[f'D_fake{f}'] > RULE['t']) & ((d[f'D_avsr_fake{f}'] - nulls[0]) / nulls[1] > RULE['add'])).sum()) for f in (0, 1)) / 2
    M = Machine(group, role)
    rungs = climb(M, [k for k in ok[KEY].itertuples(index=False, name=None)], 'D', nulls) if len(ok) else []
    report = dict(group=group, who=role, candidates=len(d), repeat=int((d.D_t > RULE['t']).sum()), beyond=len(ok), fakes=fakes, null=[round(float(x), 2) for x in nulls], rungs=rungs)
    (out / f'{group}_{role}_ladder.json').write_text(json.dumps(report, indent=1))
    M.say(json.dumps({k: v for k, v in report.items() if k != 'rungs'}))
    for x in rungs:
        print('  ', *(x[k] for k in KEY[1:]), x['D'])


def freeze(out):
    """The ladders, written down before the held-out men are looked at."""
    g = [json.loads((out / f'{a}_{b}_ladder.json').read_text()) for a in ('TEST', 'ODI', 'T20') for b in ('bat', 'bowl')]
    DATA.mkdir(exist_ok=True)
    (DATA / 'ladders.json').write_text(json.dumps(dict(rule=RULE, left=LEFT, fdr=FDR, groups=g), indent=1) + '\n', encoding='utf-8')


def held(group, out, role):
    """One ladder on the held-out men."""
    g = next(g for g in json.loads((DATA / 'ladders.json').read_text())['groups'] if (g['group'], g['who']) == (group, role))
    if g['rungs']:
        g['rungs'] = [dict(a, C=c['C']) for a, c in zip(g['rungs'], climb(Machine(group, role), None, 'C', null(out, group, role, 'C', 'avsr_t'), [tuple(r[k] for k in KEY) for r in g['rungs']]))]
    (out / f'{group}_{role}_held.json').write_text(json.dumps(g, indent=1))


def verdicts(out):
    from scipy.stats import norm
    f = json.loads((DATA / 'ladders.json').read_text())
    f['groups'] = [json.loads((out / f"{g['group']}_{g['who']}_held.json").read_text()) for g in f['groups']]
    every = [r for g in f['groups'] for r in g['rungs']]
    ok = {}
    for x in ('t', 'add'):
        p = norm.sf([r['C'][x] for r in every])
        o = np.argsort(p)
        n = np.flatnonzero(p[o] <= FDR * np.arange(1, len(p) + 1) / len(p))
        ok[x] = np.isin(np.arange(len(p)), o[:n.max() + 1 if len(n) else 0])
    for i, r in enumerate(every):
        real = bool(ok['t'][i] and r['C']['next'] > RULE['next'])
        sound = r['C']['check'] <= CHECK and r['C']['left'] <= 1.5   # added after they were opened: it can only turn a pass into a fail
        r['verdict'] = 'confirmed' if real and sound and ok['add'][i] and r['C']['left'] >= LEFT else 'repeats' if real else 'failed'
    for g in f['groups']:
        print(g['group'], g['who'])
        for r in g['rungs']:
            print('  ', r['verdict'].ljust(9), *(r[k] for k in KEY[1:]), '| D', r['D'], '| C', r['C'])
    (DATA / 'ladders-held-out.json').write_text(json.dumps(f, indent=1) + '\n', encoding='utf-8')


def publish(group, out, role):
    """Every man this time: what each candidate is worth, and every man's figure on each rung. Nothing is chosen here."""
    M = Machine(group, role)
    T, b = M.T, M.b
    everyone = (('A', np.ones(T.np, bool)),)
    balls_ = np.bincount(T.player, M.base[:, M.col['n_faced']], T.np)
    raw = np.array([np.asarray(y, float)[M.T.rows][m[M.T.rows]].mean() for y, m in ((o[1], outcomes(b, role)[1][o[2]]) for o in M.outs)])
    rows = []
    for when, within, family, how, names, d, i, dy, iy, share in M.blocks():
        r = assess(T, d, i, dy, iy, M.known, share, tiers=('avsr_',), sets=everyone)
        df = pd.DataFrame(r)
        df['per_ball'] = (i[0] + i[1]).mean(0).sum(0) / balls_.sum()  # evidence gathered with every ball he faces or bowls, of any kind
        for k, v in dict(who=role, what=names, when=when, within=within, family=family, how=how).items():
            df[k] = v
        rows.append(df)
    pd.concat(rows, ignore_index=True).to_parquet(out / f'{group}_{role}_all.parquet')
    rungs = next(g for g in json.loads((DATA / 'ladders-held-out.json').read_text())['groups'] if (g['group'], g['who']) == (group, role))['rungs']
    keys = [tuple(r[k] for k in KEY) for r in rungs]
    T.whole = True
    got, usual = {}, {}
    for when, within, family, how, names, d, i, dy, iy, share in M.blocks({(k[2], k[3]) for k in keys}):
        for j, n in enumerate(names):
            got[role, n, when, within, how] = d[0, 0, :, j], i[0, 0, :, j]
    for k in keys:                                                   # what usually happens on those balls
        if k[1] in M.names:
            o = M.outs[M.names.index(k[1])]
            m = outcomes(b, role)[1][o[2]][T.rows]
            for c in k[2:4]:
                m = m & (M.cx[c][0] if c in M.cx else True)
            usual[k] = float(np.asarray(o[1], float)[T.rows][m].mean())
        else:
            usual[k] = 0.
    team = pd.Series(b['year'][T.rows]).groupby(T.player[T.pm])
    men = dict(id=[b['ids'][w] for w in T.who], name=[b['names'][b['ids'][w]] for w in T.who], balls=balls_.astype(int).tolist(),
               first=team.min().tolist(), last=team.max().tolist())
    x_sd = {k: (float(np.nanmean(np.asarray(x, float)[T.rows])), float(np.nanstd(np.asarray(x, float)[T.rows]))) for k, x in M.X.items() if k in {q[2] for q in keys}}
    np.savez(out / f'{group}_{role}_men.npz', d=np.stack([got[k][0] for k in keys], -1), i=np.stack([got[k][1] for k in keys], -1))
    (out / f'{group}_{role}_men.json').write_text(json.dumps(dict(men=men, usual=[usual[k] for k in keys], x=x_sd, keys=keys, raw=dict(zip(M.names, raw)),
                                                                  matches=int(len(np.unique(b['match']))), balls=int(b['n']), through=str(np.datetime64(int(b['date'].max()), 'D')))))
    M.say('published')


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('do', choices=['run', 'nonsense', 'ladder', 'freeze', 'held', 'verdicts', 'publish'])
    a.add_argument('group', choices=['TEST', 'ODI', 'T20'], nargs='?')
    a.add_argument('who', choices=['bat', 'bowl'], nargs='?')
    a.add_argument('--out', required=True, type=Path)
    o = a.parse_args()
    o.out.mkdir(parents=True, exist_ok=True)
    if o.group:
        dict(run=run, nonsense=nonsense, ladder=ladder, held=held, publish=publish)[o.do](o.group, o.out, o.who)
    else:
        dict(freeze=freeze, verdicts=verdicts)[o.do](o.out)
