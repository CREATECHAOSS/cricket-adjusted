"""What a captain's choice was worth: The Long Game's odds asked of the road not taken.

    python scripts/heavy.py --need 1.6 scripts/captain_model.py 2009 2016 [0 2]     # third innings -> .refresh/captain/<year>.parquet (every other year with 0 2)
    python scripts/heavy.py scripts/captain_model.py all 2009 2016 [0 2]            # the first two innings and follow-ons too, for the test

For every declaration, at that moment and at every fourth over of the 40 before it: the odds of closing the innings there, and of
batting on for 1, 2, 3, 5 ... 40 overs more and closing then (or being bowled out on the way). When a follow-on could be asked for, the
odds of asking and of batting again.

TIME LEFT. The files don't say what rain and light took, but the captain knew. In 2009-2012 the plain clock expected 29% draws after third-innings
declarations and 49% were drawn: they were made when time was shorter than the files show. How early a captain closes with a given lead tells most of
it, so for the third innings the overs left are learnt from earlier declarations: how long those Tests went on, a won one having had at least that
many. All overs of the same innings share the answer. The first two innings and the follow-on keep The Long Game's clock.
TEMPO. Before a declaration sides hit out. The third innings' value of batting on uses the runs and wickets an over of the last ten overs
before earlier declarations, against what such positions usually bring.

Both roads are worked out by the same model from the same earlier Tests. To see how far its answer depends on which Tests it learnt
from, everything is done three times: on all earlier Tests, and on each half of them (`_a`, `_b`; a coin for every Test). Three more
bend one assumption each: 15 overs less left than thought (`_short`), 15 more (`_long`), and 15% more runs an over while batting on (`_fast`).
A win is 100 points, a draw 50, a defeat 0.
"""
import functools
import json
import sys
import zipfile
import zlib

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

import long_game as L
import long_model as Q
import long_page as P
from every_ball import root

OUT = L.HERE.parent / '.refresh' / 'captain'
WAIT = np.array([1, 2, 3, 5, 8, 12, 16, 20, 25, 30, 40])      # "bat on for this many overs, then close"
LEADS = np.arange(0, 321, Q.STEP * 2)                      # runs that may be added by then
REACH, STEP = 40, 4                                        # overs before the declaration that are looked at, and every which one
FLOOR = {0: 250, 1: -100, 2: 100}                          # the least lead worth asking about
MARGIN = 200                                              # runs behind that allow a follow-on (150 if a day is lost, which the files don't say)


@functools.cache
def declared():
    """{(match, innings)} marked as declared. An innings can also end early because nobody else is fit to bat: India's 36 in Adelaide."""
    out = set()
    with zipfile.ZipFile(root() / 'tests_json.zip') as z:
        for n in z.namelist():
            if n.endswith('.json'):
                x = z.read(n)
                if b'"declared"' in x:
                    out |= {(n[:-5], i) for i, q in enumerate(q for q in json.loads(x)['innings'] if not q.get('super_over')) if q.get('declared')}
    return out


def closed(o):
    """The rows of o whose innings was declared, as true or false."""
    d = declared()
    return np.fromiter(((m, i) in d for m, i in zip(o.mid, o.inn)), bool, len(o))


class Seen:
    """The overs left as a third-innings declaration shows them: a bell curve cut off at none, its middle from the lead and the plain clock."""
    def __init__(self, o, m, clock):
        c = o[(o.inn == 2) & o['last'] & ~o.over_match & o.mid.isin(m.mid)]
        c = c[closed(c)]
        t, T, drawn = c.t.to_numpy() + 1, (c.n - c.t - 1).to_numpy() * 1., (c.end == 1).to_numpy()
        X = self.row((c['lead'] + c.r).to_numpy(), clock.left(c.mid.map(m.set_index('mid').country).to_numpy(), t).mean(1))
        def f(b):
            s, mu = np.exp(b[-1]), X @ b[:-1]
            return -(np.where(drawn, norm.logpdf((T - mu) / s) - b[-1], norm.logsf((T - mu) / s)) - norm.logsf(-mu / s)).sum() + .5 * ((b[1] - 40) / 30) ** 2 + .5 * ((b[2] - 40) / 30) ** 2
        self.b, self.n = minimize(f, [95., 40., 40., np.log(40)], method='Nelder-Mead', options=dict(maxiter=2000)).x, len(c)

    def row(self, lead, clock):
        return np.stack([np.ones(len(lead)), (clock - 100) / 100, lead / 100 - 4], 1)

    def left(self, lead, clock):
        """Ten equally likely answers for each declaration."""
        mu, s = self.row(lead, clock) @ self.b[:-1], np.exp(self.b[-1])
        lo = norm.cdf(-mu / s)[:, None]
        return np.clip(mu[:, None] + s * norm.ppf(lo + (1 - lo) * (np.arange(10) + .5) / 10), .5, Q.LAST - 1)


def tempo(M, o, mids, n=10):
    """Runs and wickets an over in the last overs before third-innings declarations, against the usual."""
    c = o[(o.inn == 2) & o.mid.isin(mids)]
    size = c.groupby('mid').over.transform('max') - c.over
    c = c[(size < n) & (c.over_match.groupby(c.mid).transform('max') == 0)]
    c = c[closed(c)]
    X = Q.features(2, c['lead'], c.wkts, np.full(len(c), 120.))
    return float(np.log(c.r.sum() / np.exp(X @ M.rn[2]).sum())), float(np.log(c.k.sum() / np.exp(X @ M.wk[2]).sum()))


def chases(M, pitch):
    """Q.backwards for the fourth innings alone, which needs none of the others: value[overs left, side's edge, wickets, lead, (win, draw)]."""
    n, S, G, p = len(Q.G), Q.TABLE.shape[1], Q.G, 3
    V = np.zeros((Q.LAST, 3, 10, n, 2), 'f4')
    V[0, ..., 1] = 1
    V[:, :, :, G > 0] = (1, 0)
    at, w = np.minimum(np.arange(n)[:, None] + np.arange(S)[None], n - 1), np.arange(10)[:, None]
    U = np.zeros((n, 2), 'f4')
    U[G == 0], U[G > 0] = (.5, 0), (1, 0)
    for T in range(1, Q.LAST):
        if T <= 40 or T % 5 == 1:
            X = Q.features(p, G[None], w, T)
            lam, mu, kern = X @ M.wk[p], X @ M.rn[p], []
            for e in range(3):
                x = pitch + Q.SCALE[e]
                lk, mm = np.exp(lam - .67 * x), np.clip(np.exp(mu + .33 * x), .3, 9)
                kern.append((np.exp(-lk)[..., None], (lk * np.exp(-lk))[..., None], Q.TABLE[np.rint((mm - .3) / 8.7 * 99).astype(int)]))
        for e, (p0, p1, K) in enumerate(kern):
            near = np.concatenate([V[T - 1, e], np.repeat(U[None], 2, 0)])[:, at]
            E = [np.einsum('wls,wlso->wlo', K, near[k:k + 10]) for k in range(3)]
            V[T, e] = p0 * E[0] + p1 * E[1] + (1 - p0 - p1) * E[2]
        V[T][:, :, G > 0] = (1, 0)
    return V


def ahead(M, p, lead, w, T, shift, hit):
    """Batting on: where the innings may be after each of WAIT overs. Two tables, both (WAIT, runs added in LEADS): still batting then, and
    bowled out since the last. shift: this match's (log wickets, log runs) an over beyond the usual."""
    fine = np.arange(0, LEADS[-1] + 1, Q.STEP)
    n = len(fine)
    X = np.zeros((11, n))
    X[w, 0] = 1
    alive, gone, W = [], [], np.arange(10)[:, None]
    on = np.maximum(1 - np.abs(fine[:, None] - LEADS[None]) / (LEADS[1] - LEADS[0]), 0)       # onto the coarser LEADS
    for j in range(1, WAIT[-1] + 1):
        F = Q.features(p, lead + fine[None], W, max(T - j + 1, 1))
        lk = np.exp(F @ M.wk[p] + shift[0] + hit[1])
        K = Q.TABLE[np.rint((np.clip(np.exp(F @ M.rn[p] + shift[1] + hit[0]), .3, 9) - .3) / 8.7 * 99).astype(int)]
        p0, p1 = np.exp(-lk), lk * np.exp(-lk)
        N = np.zeros((12, n))
        for k, q in enumerate((p0, p1, 1 - p0 - p1)):
            step = np.zeros((10, n))
            for x in range(K.shape[2]):
                y = X[:10] * q * K[:, :, x]
                step[:, x:] += y[:, :n - x]
                step[:, -1] += y[:, n - x:].sum(1)
            for i in range(10):
                N[min(i + k, 10)] += step[i]
        X[:10] = N[:10]
        X[10] += N[10]
        if j in WAIT:
            alive.append(X[:10].sum(0) @ on)
            gone.append(X[10] @ on)
            X[10] = 0
    return np.array(alive), np.array(gone)


def ask(M, t, s, now, grids, T=None):
    """Q.odds for states s read off the grids given (one a pitch), for the side batting: (win, draw)."""
    T = M.clock.left(s.mid.map(now.country).to_numpy(), s.t.to_numpy()) if T is None else T
    more = M.shift(s)
    s = s.copy()
    odds = np.stack([Q.ask(V, s, T, more) for V in grids], 1)
    for a in range(3):
        for b in range(3):
            s[f'w{a}{b}'], s[f'd{a}{b}'] = odds[:, a, b].T
    s['rest'], s['unit'], s['edge'] = T.mean(1), M.edge, s.mid.map(now.edge).to_numpy()
    s['ground_rpw'], s['ground_speed'] = M.ground(now, s.mid)
    A = Q.odds(t, Q.ready(s))
    return np.where(s.side.to_numpy() == 0, A[:, 0], A[:, 2]), A[:, 1], T.mean(1)


def whole(o):
    """The batting averages of each whole eleven, as they stood that morning: {(match, side)}."""
    f = o[o.wkts == 0].groupby(['mid', 'side']).left.first()
    return f.to_dict()


def next_in(s, full, again=False):
    """The position once the innings is closed: the other side to bat, nobody out. again: the same side bats, 0 for 0 (after the other's innings)."""
    x = s.copy()
    x['inn'], x['wkts'], x['set'] = s.inn + 1, 0, 0.
    if not again:
        x['side'], x['lead'] = 1 - s.side, -s['lead']
    x['left'] = [full.get((m, i), np.nan) for m, i in zip(x.mid, x.side)]
    x['left'] = x.left.fillna(o_mean(full))
    return x


def o_mean(full):
    return float(np.nanmean(list(full.values())))


def half(mids, which):
    return np.array([zlib.crc32(f'coin {m}'.encode()) % 2 == which for m in mids])


def closing(s):
    """A row for the moment each innings ended: the position after its last over. `called`: it was declared."""
    e = s[(s.inn < 3) & s['last'] & ~s.over_match].copy()
    e['down'] = e.wkts + e.k
    for a, c in (('gw', 'k'), ('gr', 'r'), ('ew', 'ew1'), ('er', 'er1')):
        e[a] = e[a] + e[c]
    e['t'], e['lead'], e['over'] = e.t + 1, e['lead'] + e.r, e.over + 1
    e['called'], e['wkts'] = closed(e), np.minimum(e.down, 9)
    return e


def lean(M, t, s, now):
    """This match's pitch and the batting side's edge as the correction reads them, as (log wickets, log runs) an over."""
    rpw, _ = M.ground(now, s.mid)
    k = np.exp(t[0])
    pull = k / (k + s.ew)
    pitch = np.log((s.gr + 32 * k) / (s.er + 32 * k)) - np.log((s.gw + k) / (s.ew + k)) + t[2] * rpw * pull
    x = (pitch + t[3] * np.where(s.side == 0, 1, -1) * s.mid.map(now.edge) * M.edge).clip(-.8, .8).to_numpy()
    return np.stack([-.67 * x, .33 * x], 1)


def year(o, m, y, whole_match=False):
    """whole_match: first and second innings and follow-ons too, which takes four times the time and memory. Only the test needs them."""
    when = m.date.str[:4].astype(int)
    now = m[when == y].set_index('mid')
    full = whole(o)
    s = o[o.mid.isin(now.index)].reset_index(drop=True)
    base, t = P.fitted(o, m, y)
    past = m[when < y] if y >= P.OLD else m[(when >= P.OLD) & (when < 2017)]
    keep = ends = fourth = None
    grids = {}
    for tag in ('', '_a', '_b'):
        mine = past if not tag else past[half(past.mid, '_a_b'.index(tag) // 2)].reset_index(drop=True)
        M = base if not tag else Q.Overs(o, mine, y if y >= P.OLD else 2017)
        clock = lambda x: M.clock.left(x.mid.map(now.country).to_numpy(), x.t.to_numpy())
        for k, v in M.so_far(s, clock(s).mean(1)).items():
            s[k] = v
        s['ew1'], s['er1'] = M.expected(s, clock(s).mean(1))
        e = closing(s)
        V = [Q.backwards(M, x) for x in Q.SCALE] if whole_match else [[chases(M, x)] * 4 for x in Q.SCALE]      # only the fourth innings is asked
        # the innings that were declared, from REACH overs before: every STEP-th over and the moment itself
        c = e[e.called & (whole_match | (e.inn == 2))]
        b = s.merge(c[['mid', 'inn', 'over']].rename(columns=dict(over='last_over')), on=['mid', 'inn'])
        b = b[(b.last_over - b.over <= REACH) & ((b.last_over - b.over) % STEP == 0) & (b['lead'] >= b.inn.map(FLOOR))]
        b = pd.concat([b.assign(end_row=False), c.assign(end_row=True, last_over=c.over)], ignore_index=True).sort_values(['date', 'mid', 'inn', 'over'], kind='stable').reset_index(drop=True)
        T = clock(b)
        third = c[c.inn == 2]
        shown = {}
        if len(third):
            q = Seen(o, mine, M.clock).left(third['lead'].to_numpy(), clock(third).mean(1))
            shown = dict(zip(third.mid, q))
            t_end = dict(zip(third.mid, third.t))
            for j in np.flatnonzero((b.inn == 2).to_numpy()):
                T[j] = np.minimum(shown[b.mid[j]] + t_end[b.mid[j]] - b.t[j], Q.LAST - 1)
        if keep is None:
            keep = b[['mid', 'date', 'inn', 'over', 't', 'side', 'lead', 'wkts', 'r', 'k', 'end_row', 'last_over', 'end']].copy()
        keep['rest' + tag] = T.mean(1)
        if tag == '':
            hazard(keep, M, b, T.mean(1))
        # the odds of closing after each of WAIT overs with each of LEADS more
        x, hit = lean(M, t, b, now), {p: tempo(M, o, set(mine.mid)) if p == 2 else (0., 0.) for p in range(3)}
        for name, more_time, fast in ((tag, 0, 0.),) + ((('_short', -15, 0.), ('_long', 15, 0.), ('_fast', 0, .14)) if tag == '' else ()):
            Tn = np.clip(T + more_time, .5, Q.LAST - 1)
            grids['odds' + name] = grid(M, t, b, now, V, Tn, full) if name != '_fast' else grids['odds']
            A = [ahead(M, p, l, w, r, z, (hit[p][0] + fast, hit[p][1])) for p, l, w, r, z in zip(b.inn, b['lead'], b.wkts, Tn.mean(1), x)]
            grids['alive' + name], grids['gone' + name] = (np.array([a[i] for a in A], 'f4').reshape(len(b), len(WAIT), len(LEADS)) for i in (0, 1))
        # how every fourth innings started, for the correction (captain_judge.chase)
        f = e[e.inn == 2]
        if len(f):
            T4 = clock(f)
            for j, x in enumerate(f.mid):
                T4[j] = shown.get(x, T4[j])
            W, D, _ = ask(M, t, next_in(f, full), now, V, T4)
            fourth = f[['mid', 'date', 'lead', 'called', 'end', 'side']].copy() if fourth is None else fourth
            fourth['w' + tag], fourth['d' + tag], fourth['rest' + tag] = 1 - W - D, D, T4.mean(1)
        f = e[(e.inn == 1) & (e['lead'] <= -MARGIN)]
        if whole_match and len(f):
            ends = f[['mid', 'date', 'lead', 't', 'end', 'side', 'called']].copy() if ends is None else ends
            W, D, rest = ask(M, t, next_in(f, full, again=True), now, V)     # they bat again: the trailing side's odds
            ends['ew_ask' + tag], ends['ed_ask' + tag] = 1 - W - D, D
            W, D, _ = ask(M, t, next_in(f, full), now, V)                    # the leading side bats
            ends['ew_bat' + tag], ends['ed_bat' + tag], ends['rest' + tag] = W, D, rest
    return keep, grids, fourth, ends


def grid(M, t, b, now, V, T, full):
    """The odds of closing the innings after each of WAIT overs (none first) with each of LEADS more: (position, overs, runs, (win, draw))."""
    nh, nl = len(WAIT) + 1, len(LEADS)
    g = next_in(b, full).loc[np.repeat(b.index, nh * nl)].reset_index(drop=True)
    later = np.tile(np.repeat(np.r_[0, WAIT], nl), len(b))
    g['lead'], g['t'] = g['lead'] - np.tile(LEADS, len(b) * nh), g.t + later
    W, D, _ = ask(M, t, g, now, V, np.maximum(np.repeat(T, nh * nl, 0) - later[:, None], .5))
    return np.stack([1 - W - D, D], -1).reshape(len(b), nh, nl, 2).astype('f4')


def hazard(out, M, b, rest):
    """How often captains close an innings at the end of the over before, from the same lead, wickets and time."""
    out['calls'] = 0.
    for p in range(3):
        i = (b.inn == p).to_numpy()
        out.loc[i, 'calls'] = 1 / (1 + np.exp(-np.clip(Q.calls(p, b['lead'][i], b.wkts[i], rest[i]) @ M.dec[p], -15, 15)))


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    args, every = [x for x in sys.argv[1:] if x != 'all'], 'all_' if 'all' in sys.argv else ''
    a, b, i, n = (*map(int, args), 0, 1)[:4]
    o, m = L.read()
    for y in range(a, b + 1):
        if y % n == i and not (OUT / f'{every}{y}.parquet').exists():
            k, g, f, e = year(o, m, y, bool(every))
            np.savez_compressed(OUT / f'{every}{y}.npz', **g)
            for x, name in ((f, 'fourth'), (e, 'follow')):
                if x is not None:
                    x.to_parquet(OUT / f'{every}{name}_{y}.parquet')
            k.to_parquet(OUT / f'{every}{y}.parquet')
            print(y, len(k), flush=True)
