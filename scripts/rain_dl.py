"""Duckworth-Lewis as far as it is public.

1. The Standard Edition: the resource table published in 2002 (the values below are the ones printed on Wikipedia's page
   on the method, wickets lost 0, 2, 4, 5, 6, 7, 8, 9), joined up with the curve its authors published:
   P(u, w) = F(w) (1 - exp(-b u / F(w))) / (1 - exp(-50 b)).
2. The shape of the later editions (Duckworth and Lewis 2004): a high first total stretches the curve by a match factor
   lam, Z = Z0 F(w) lam^(n(w)+1) (1 - exp(-b u / (F(w) lam^n(w)))). Its numbers are not public. Here they are worked back
   from targets and par scores on real scorecards (`recorded`), so it is our reconstruction and not the official table.
"""
import numpy as np
from scipy.optimize import least_squares

LEFT = np.array([50, 40, 30, 20, 10, 5])
TABLE = {0: [100, 89.3, 75.1, 56.6, 32.1, 17.2], 2: [85.1, 77.8, 67.3, 52.4, 30.8, 16.8], 4: [62.7, 59.5, 54.1, 44.6, 28.3, 16.1],
         5: [49.0, 47.6, 44.7, 38.6, 26.1, 15.4], 6: [34.9, 34.6, 33.6, 30.8, 22.8, 14.3], 7: [22.0, 22.0, 21.8, 21.2, 17.9, 12.5],
         8: [11.9, 11.9, 11.9, 11.9, 11.4, 9.4], 9: [4.7, 4.7, 4.7, 4.7, 4.7, 4.6]}
G50 = 245


def curve(u, F, b):
    return F * (1 - np.exp(-b * u / F))


def standard():
    """(F for 0-9 wickets lost, b per over) that redraw the published table; 1 and 3 down are read off a smooth line."""
    w = np.array(sorted(TABLE))
    y = np.array([TABLE[k] for k in w])

    def miss(p):
        F = np.r_[1, p[1:]]
        return (100 * curve(LEFT[None], F[:, None], p[0]) / (1 - np.exp(-50 * p[0])) - y).ravel()

    s = least_squares(miss, np.r_[.035, .85, .63, .49, .35, .22, .12, .05])
    from scipy.interpolate import PchipInterpolator
    F = PchipInterpolator(w, np.r_[1, s.x[1:]])(np.arange(10))
    return F, s.x[0], np.abs(s.fun).max()


STD_F, STD_B, STD_MISS = standard()


def share(balls, down, full=300, F=STD_F, b=STD_B):
    """Published share of a `full`-ball innings still to come."""
    down = np.asarray(down)
    f = np.append(F, 1e-9)[np.minimum(down, 10)]
    return np.where(down >= 10, 0, curve(np.asarray(balls) / 6, f, b)) / curve(full / 6, 1., b)


def standard_target(s, r1, r2, g):
    """Runs to win: scale down if the chasers have less, add an average side's extra runs if they have more."""
    return np.floor(np.where(r2 <= r1, s * r2 / r1, s + g * (r2 - r1)) + 1e-9) + 1



# ---- the later editions, worked back from scorecards --------------------------------------------------------------

def later(p, u, w, lam, t20):
    """Runs still to come under the 2004 form. p = Z0, b, n at 0 down, n's fall per wicket (one pair for
    each format, chosen by `t20`), then F for 1-9 down."""
    F = np.r_[1, p[4:13], 1e-9][np.minimum(w, 10)]
    n = np.maximum(np.where(t20, p[13] - p[14] * np.minimum(w, 10), p[2] - p[3] * np.minimum(w, 10)), 0)
    return np.where(np.asarray(w) >= 10, 0, p[0] * F * lam ** (n + 1) * (1 - np.exp(-p[1] * u / (F * lam ** n))))


def match_factor(p, s, u):
    """The stretch that makes an average side score `s` in `u` overs."""
    lo, hi = np.full(np.shape(s), .2), np.full(np.shape(s), 5.)
    for _ in range(40):
        mid = (lo + hi) / 2
        up = later(p, u, 0, mid, u == 20) < s
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    return (lo + hi) / 2


def later_par(p, s, first, overs, left, down):
    """Score that ties: `s` made in a full `first` overs, chasers were given `overs`, stopped with `left` overs and `down` lost."""
    lam, t = match_factor(p, s, first), np.asarray(first) == 20
    return s * (later(p, overs, 0, lam, t) - later(p, left, down, lam, t)) / later(p, first, 0, lam, t)


def recorded(hits, since='2015-02'):
    """Real targets the form can be checked on: first innings full length, then a shorter chase or a chase that was stopped."""
    out = []
    for x in hits:
        full = x['overs']
        if x['method'] != 'D/L' or x['date'] < since or not x['target'] or not x['target_overs']:
            continue
        if not (x['b1'] >= full * 6 or x['w1'] == 10) or x['target'] > x['s1']:
            continue
        o, b = divmod(round(x['target_overs'] * 10), 10)
        balls = o * 6 + b
        stopped = b > 0 or (balls == x['b2'] and x['winner'] == x['second'] and 'runs' in x['by'])
        if balls == x['b2'] and not stopped:
            continue            # lost after exactly this many balls: stopped by rain or batted through, the file does not say
        out.append((x['s1'], full, full, (full - balls / 6) if stopped else 0, x['w2'] if stopped else 0, x['target'] - 1, not stopped, balls / 6, x['date'], x['first'], x['second']))
    return out


def reconstruct(hits, since='2015-02'):
    """Robust least squares on recorded pars. A whole-over target is read as overs lost before the chase began; those that
    were lost in the middle of a chase do not fit and are down-weighted, not hand-picked."""
    r = recorded(hits, since)
    s, first, overs, left, down, par, short, given = (np.array([x[i] for x in r], float) for i in range(8))
    overs = np.where(short == 1, given, overs)
    down = down.astype(int)

    def miss(q):
        p = np.r_[q[0] * 100, q[1] / 10, q[2], q[3], np.cumprod(1 / (1 + np.exp(-q[4:13]))), q[13], q[14]]
        return later_par(p, s, first, overs, left, down) - par - .5, p

    f = STD_F
    ratio = f[1:] / f[:-1]
    q0 = np.r_[3.3, .27, 2., .2, np.log(ratio / (1 - ratio)), 2., .2]
    pull = np.r_[.3, .05, 2, .3, np.full(9, .25), 2, .3]
    fit = least_squares(lambda q: np.r_[miss(q)[0], (q - q0) / pull], q0, loss='cauchy', f_scale=1.)
    e, p = miss(fit.x)
    return p, e, r


if __name__ == '__main__':
    import json
    import sys
    if len(sys.argv) > 1:
        p, e, r = reconstruct(json.load(open(sys.argv[1] + '/rain_hits.json')))
        print('p', p.round(4).tolist())
        full, short = np.array([x[1] for x in r]), np.array([x[6] for x in r])
        for g in (50, 20):
            for q in (0, 1):
                k = (full == g) & (short == q)
                print(g, 'shorter chase' if q else 'stopped', k.sum(), 'within 1, 2, 5:', [(np.abs(e[k]) <= t).sum().item() for t in (1, 2, 5)], 'median', np.median(np.abs(e[k])).round(2))
        for x, m in sorted(zip(r, e), key=lambda t: -abs(t[1]))[:25]:
            print(round(m, 1), x)
    print('F', STD_F.round(4), 'b', round(STD_B, 5), 'worst miss, points', round(STD_MISS, 3))
