"""Perfect Innings, step 4: the best plan. Works the innings backwards, one ball at a time, for average players.

    from perfect_plan import Plan
    p = Plan('T20', settings)            # settings: usual(), below
    p.first()                            # best and usual expected runs, best attack and the price of a wicket, by balls left and wickets down
    p.chase(...)                         # the same for a chase, on the chance of winning, by runs needed

A state is balls left, wickets down and how settled the two batters are (four steps). Attack is a shift in the log odds of getting out
from what teams usually do in that state: 0 is the usual, +0.7 doubles the risk. Runs move with risk by the trade perfect_trade.py
measured. Attack is never taken beyond the risk teams really run in the last over, because nobody has been seen batting there.
"""
import numpy as np
import pandas as pd

RUNS = np.array([0, 1, 2, 4, 6, 0])
STEPS = {'T20': [3, 10, 20], 'ODI': [5, 20, 45]}
SHIFT = np.round(np.arange(-.8, 1.61, .1), 1)
W, K = 5, 6


def settings(d, g, years):
    """How balls usually end in the first innings, smoothed: over, wickets down and how settled, from the given seasons."""
    from sklearn.linear_model import LogisticRegression
    n, cut = (20, 50)[g == 'ODI'], STEPS[g]
    q = d[(d.inn == 0) & d.year.isin(years)]
    live = q[q.faced == 1]
    s = np.digitize(live.bf, cut)
    c = pd.DataFrame({'o': live.over, 'w': live.down.clip(0, 9), 's': s, 'k': live.k}).value_counts().reset_index()
    def X(o, w, s):
        t, eye = o / n, np.eye(4)[s]
        late = np.maximum(t - .5, 0)
        end = np.maximum(t - .8, 0)
        block = np.eye(n)[o] if g == 'T20' else np.stack([np.maximum(0, 1 - abs(o - k) / 5) for k in range(0, 51, 5)], 1)
        down = np.eye(10)[w]
        return np.c_[block * 3, down * 2, down * t[:, None] * 2, down * late[:, None] * 3, down * end[:, None] * 5, eye * 2, eye * late[:, None] * 2, eye * end[:, None] * 3]
    fit = LogisticRegression(C=10, max_iter=1000).fit(X(c.o.to_numpy(), c.w.to_numpy(), c.s.to_numpy()), c.k, sample_weight=c['count'])
    o, w, s = (a.ravel() for a in np.meshgrid(np.arange(n), np.arange(10), np.arange(4), indexing='ij'))
    P = fit.predict_proba(X(o, w, s)).reshape(n, 10, 4, 6)
    extra = (q.extras.sum() / len(live))                          # wides, no-balls, byes: runs that come without a ball from the count
    runout = (q.fell - q.wkt).clip(lower=0).sum() / len(live)
    return dict(P=P, extra=float(extra), runout=float(runout), balls=n * 6, over=n)


def tilt(P, ends, power, shift=SHIFT):
    """Chances for every shift in attack. `ends` says which endings give way; the runs are then held to the measured trade."""
    P = P[..., None, :]
    z = shift[:, None] * (np.asarray(ends) - ends[W])
    base = P[..., W] / (1 - P[..., W])
    risk = base * np.exp(shift)
    risk = risk / (1 + risk)
    want = (P @ RUNS) * np.exp(power * shift)                     # runs a ball after the shift
    def mix(lam):
        q = P[..., :W] * np.exp(z[:, :W] + lam[..., None] * (RUNS[:W] - 1.) / 3)
        return q / q.sum(-1, keepdims=True) * (1 - risk)[..., None]
    lo, hi = np.full(want.shape, -4.), np.full(want.shape, 4.)
    for _ in range(30):
        mid = (lo + hi) / 2
        low = mix(mid) @ RUNS[:W] < want
        lo, hi = np.where(low, mid, lo), np.where(low, hi, mid)
    q = mix((lo + hi) / 2)
    return np.concatenate([q, np.broadcast_to(risk, want.shape)[..., None]], -1)


EASE = [.32, .01, .2, -.82, -1.7, .95]                            # how endings change as a day gets harder, per unit of log odds of a wicket

BEST_DAY = {'T20': .2, 'ODI': 0.}                               # how much of a big target is an easy ground; chosen on chases before 2022


def easier(u, e):
    """The same players on an easier day: e is the log of the extra runs a ball; wickets fall away with it."""
    return dict(u, P=tilt(u['P'], EASE, -.55, np.array([-e / .55]))[..., 0, :])


class Plan:
    def __init__(self, g, usual, ends, power, cap=None):
        self.g, self.u = g, usual
        self.T = tilt(usual['P'], ends, power)                    # over, down, settled, shift, ending
        last = usual['P'][-1][..., W]                             # the risk usually run in the last over, by wickets down and settled
        cap = np.maximum(last, usual['P'][..., W]) if cap is None else cap
        self.ok = self.T[..., W] <= cap[..., None] + 1e-9
        self.ok[..., SHIFT == 0] = True
        m = np.array(STEPS[g])
        self.up = np.r_[1 / np.diff(np.r_[0, m]), 0]              # chance of moving up a step after a ball faced
        self.zero = int(np.flatnonzero(SHIFT == 0)[0])

    def after(self, V, turn):
        """Value after each ending. V[down, striker, other, ...]; returns [down, striker, other, ending, ...]."""
        settle = V.copy()
        settle[:, :3] += self.up[:3].reshape((1, 3) + (1,) * (V.ndim - 2)) * (V[:, 1:] - V[:, :3])
        stay, cross = settle, None
        c = np.swapaxes(V, 1, 2).copy()                           # striker and other change ends: the old striker is now the other
        c[:, :3] += self.up[:3].reshape((1, 3) + (1,) * (V.ndim - 2)) * (np.swapaxes(V, 1, 2)[:, 1:] - np.swapaxes(V, 1, 2)[:, :3])
        cross = c
        new = np.concatenate([V[1:], np.zeros_like(V[:1])], 0)    # one more down; the new man is on strike
        gone = np.repeat(new[:, :1], 4, 1)
        if turn:
            stay, cross = cross, stay
            gone = np.repeat(new[:, :, :1].swapaxes(1, 2), 4, 1)   # an over's last ball: the partner faces, the new man waits
        return stay, cross, gone

    def first(self, policy=None):
        """Expected runs still to come. policy None: the best attack; 'usual': shift 0 everywhere; or an array [balls bowled, down, striker, other]."""
        u, n = self.u, self.u['balls']
        V = np.zeros((n + 1, 10, 4, 4))
        best, price = np.zeros((n, 10, 4, 4)), np.zeros((n, 10, 4, 4))
        for b in range(1, n + 1):
            t, o = n - b, (n - b) // 6
            stay, cross, gone = self.after(V[b - 1], (t + 1) % 6 == 0)
            T = self.T[o][:, :, None]                             # down, striker, 1, shift, ending
            q = T[..., 0] * stay[..., None] + T[..., 1] * (1 + cross[..., None]) + T[..., 2] * (2 + stay[..., None]) \
                + T[..., 3] * (4 + stay[..., None]) + T[..., 4] * (6 + stay[..., None]) + T[..., 5] * gone[..., None]
            q = np.where(self.ok[o][:, :, None], q, -1e9)
            r = u['runout']
            if policy is None:
                j = q.argmax(-1)
            elif isinstance(policy, str):
                j = np.full(q.shape[:-1], self.zero)
            else:
                j = policy[t]
            v = np.take_along_axis(q, j[..., None], -1)[..., 0]
            V[b] = v + u['extra'] - r * (stay - gone)
            best[t], price[t] = SHIFT[j], stay - gone
        return dict(V=V, attack=best, price=price)

    def chase(self, most, policy=None, balls=None, other=2):
        """Chance of winning with x runs needed, x = 0..most. V is [balls left, down, striker's step, x] for a partner on step `other`;
        attack is [balls bowled, ...], an index into SHIFT. policy as in first(), or a function (over, down, needed, balls left) -> shift."""
        u, n = self.u, balls or self.u['balls']
        N = most + 1
        V = np.zeros((10, 4, 4, N), 'float32')
        V[..., 0] = 1
        out = np.zeros((n + 1, 10, 4, N), 'float32')
        out[0] = V[:, :, other]
        best = np.zeros((n, 10, 4, N), 'int8')
        gain = lambda A, r: np.concatenate([np.ones(A.shape[:-1] + (min(r, N),), 'float32'), A[..., :max(N - r, 0)]], -1) if r else A
        e = u['extra'] / (1 + u['extra'])                         # an extra run before the ball counts
        for b in range(1, n + 1):
            t = u['balls'] - b
            o = t // 6
            stay, cross, gone = self.after(V, (t + 1) % 6 == 0)
            parts = [stay, gain(cross, 1), gain(stay, 2), gain(stay, 4), gain(stay, 6), gone]
            q = np.full((len(SHIFT),) + V.shape, -1., 'float32')
            for a in range(len(SHIFT)):
                ok = self.ok[o][:, :, a]
                if ok.any():
                    T = self.T[o][:, :, a].astype('float32')
                    v = sum(T[:, :, None, None, k] * parts[k] for k in range(6))
                    q[a] = np.where(ok[:, :, None, None], v, -1)
            if policy is None:
                j = q.argmax(0)
            elif isinstance(policy, str):
                j = np.full(V.shape, self.zero)
            else:
                j = np.clip(np.round((policy(o, np.arange(10)[:, None, None, None], np.arange(N), b) - SHIFT[0]) / .1), 0, len(SHIFT) - 1).astype(int)
                j = np.broadcast_to(j, V.shape)
                top = np.where(self.ok[o], np.arange(len(SHIFT)), 0).max(-1)
                j = np.minimum(j, top[:, :, None, None])
            v = np.take_along_axis(q, j[None], 0)[0]
            v = v - u['runout'] * (stay - gone)
            v = v.copy()
            v[..., 0] = 1
            for x in range(1, N):                                 # extras first: x runs needed with a wide is x-1 needed, same ball
                v[..., x] = (1 - e) * v[..., x] + e * v[..., x - 1]
            V = np.clip(v, 0, 1).astype('float32')
            out[b], best[n - b] = V[:, :, other], j[:, :, other]
        return dict(V=out, attack=best)


def contrast(ends, ease, mix):
    """Weights that read a shift in attack off how balls ended, without being fooled by an easy or hard day (`ease`)."""
    mix = mix / mix.sum()
    W0 = np.zeros((6, 6))
    W0[1:, 1:] = np.linalg.inv(np.diag(mix[1:]) - np.outer(mix[1:], mix[1:]))
    D = np.stack([np.asarray(ends) * mix, np.asarray(ease) * mix], 1)
    return np.linalg.inv(D.T @ W0 @ D) @ D.T @ W0


def chasing(d, u, g, ends, power):
    """How hard teams usually attack in a chase, as a shift from the first innings' usual there: a table [over, down, required rate band].
    Read off runs and wickets together: the shift that explains both best at the measured trade."""
    q = d[(d.inn == 1) & (d.faced == 1) & (d.left > 0) & (d.tgt > d.sc)]
    rate = 6 * (q.tgt - q.sc) / q.left
    band, n = bands(rate.to_numpy(), g), u['over']
    P = u['P'][q.over, q.down.clip(0, 9), np.digitize(q.bf, STEPS[g])]
    r, w = P @ RUNS, P[:, W]
    block, few = (q.over // (n // 10)).to_numpy(), np.digitize(q.down, [2, 4, 6])
    cell = (block * 4 + few) * 30 + band
    add = lambda x: np.bincount(cell, x, 1200)
    # Poisson runs (spread 1.6 a run) and Bernoulli wickets: one Fisher step each, shrunk to the neighbours below
    num = add((q.runs.to_numpy() - r) * power / 1.6) + add(q.wkt.to_numpy() - w)
    den = add(r * power**2 / 1.6) + add(w * (1 - w))
    num, den = num.reshape(10, 4, 30), den.reshape(10, 4, 30)
    for _ in range(40):                                            # smooth over neighbouring blocks, wickets and rates
        s = np.divide(num, den, out=np.zeros_like(num), where=den > 0) if _ == 0 else s
        pad = np.pad(s, 1, mode='edge')
        near = (pad[:-2, 1:-1, 1:-1] + pad[2:, 1:-1, 1:-1] + pad[1:-1, :-2, 1:-1] + pad[1:-1, 2:, 1:-1] + 2 * pad[1:-1, 1:-1, :-2] + 2 * pad[1:-1, 1:-1, 2:]) / 8
        s = (num + 25 * near) / (den + 25)
    table = np.zeros((n, 10, 30))
    for o in range(n):
        table[o] = s[o // (n // 10)][np.digitize(np.arange(10), [2, 4, 6])]
    return table


def bands(rate, g):
    return np.clip(rate * (1.5 if g == 'T20' else 2), 0, 29).astype(int)


def chase_policy(table, g):
    return lambda o, down, need, left: table[o][np.arange(10)][:, bands(6 * need / left, g)][:, None, None, :]


def partner(d, F):
    """Balls faced so far by the man at the other end."""
    out, seen, now = np.zeros(len(d), 'int16'), {}, -1
    for j, (i, s, o, f) in enumerate(zip(d.i.tolist(), F['s'].tolist(), F['o'].tolist(), d.faced.tolist())):
        if i != now:
            seen, now = {}, i
        out[j] = seen.get(o, 0)
        if f:
            seen[s] = seen.get(s, 0) + 1
    return out
