"""Without Him: cricket's results with one man taken out and an ordinary man of his time, country and role in his place.

    python scripts/heavy.py scripts/without.py practice      # odd years, where it was built
    python scripts/heavy.py scripts/without.py final         # even years, once
    python scripts/heavy.py scripts/without.py write         # data/without/check.json, by hand

No new rating of players: a man's worth in a match is Match Winners' (wins.py), and the ordinary man is its stand-in, held at the level of his own side's
stand-ins of the time (wins.own_next).

THE RULE, written on 29 December 2026 before any forecast here was scored.
THE QUESTION. When a regular really was missing, was his side's chance lower by what we say he was worth?
  A regular played at least 7 of his side's last 10 matches in the format and came back within its next 10 (as in wins_check.missing). That he came back is
    known only later; it keeps out men who had been dropped for good, and is used to choose matches, never to forecast.
  His worth: his wins a match over a stand-in, in the matches he had ALREADY played, pulled in towards none. His side's stand-ins: its earlier matches only.
  The prediction: the chance of the match without the news that he's missing, moved by the worth of the men missing on both sides.
  Matches: full members only. Every match where the two sides' missing men differ in worth.
AGAINST: 1. "no change": the very same chance, not moved. It has Elo, home and, in Tests, the usual share of draws, with weights learnt on odd years.
         2. "plain Elo": the textbook sum (K 24, home worth 50), draws at the usual share.
YEARS. Choices are made on ODD years. EVEN years are opened once, when the design is committed: Tests from 1900, ODIs from 1976, T20Is from 2008. Match Winners'
  own check of missing men has seen all these years, but compared sides with themselves and scored no forecast; so they are new for forecasts, not untouched.
A FORMAT PASSES if on its even years, ranges from drawing whole series again (a year and two sides):
  a. its log loss is lower than both rivals', with the 90% range of the gain over "no change" above none;
  b. the drop is honest: for each win promised the real drop's 90% range is above 0 and takes in 1.
A format that fails is not on the page. If all fail there is no page. T20 leagues aren't tried: Match Winners failed its own test there.
WHAT PASSING MEANS. That men like him are worth about what we say to a side's chance. Not that any one match would have gone the other way.

THE DESIGN, chosen on odd years and committed before the even years were opened. The same for every format:
  a man's record is pulled in twice as hard as Match Winners' own sum of chance says (TRUST), and his side's own stand-ins count sooner (OWN 20 matches, not 60).
  Tried: stand-ins from everywhere (worse in all three: a gain of -2.3, -1.1 and -2.1), half and half (worse), a lighter pull (worse).
  No format reached the bar on odd years even so. The even years are the verdict all the same, and the bar isn't moved.

THE VERDICT, 29 December 2026: no format passed on the even years, so there is no page and no man's absence is quoted anywhere. See README, Without Him.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit

import wins as W
from wins_check import elo, fit, home, steady

ROOT = Path(__file__).resolve().parent.parent
OUT, DEST = ROOT / '.refresh' / 'without', ROOT / 'data' / 'without'
FROM = dict(TEST=1900, ODI=1976, T20=2008)
SHOW = W.SHOW
TRUST, OWN = 2, 20


def table(fmt):
    """Match Winners' table and every man's wins a match, a win priced on odd years."""
    T = W.Table(fmt)
    V = W.value(T, price=((T.m.year % 2 == 1) & (T.m.comp == SHOW[fmt])).to_numpy() if fmt != 'T20' else (T.m.year % 2 == 1).to_numpy())
    return T, V, W.per_match(T, V)


def absent(T, x, k):
    """For each match and side: what the regulars missing had been worth above the side's own earlier stand-ins, and how many they were."""
    rank = np.empty(T.M, int)
    rank[T.order] = np.arange(T.M)
    x = x.assign(r=rank[x.m]).sort_values('r')
    waiting = np.zeros((T.M, 2))
    waiting[x.m, x.side] = W.own_next(T, x, k=OWN, before=True)
    lost, gone_n = np.zeros((T.M, 2)), np.zeros((T.M, 2), int)
    for _, q in x[x.comp == SHOW[T.fmt]].groupby('team'):
        ms = q[['r', 'm', 'side']].drop_duplicates('r')
        ps, pi = pd.factorize(q.p)
        at = np.searchsorted(ms.r, q.r)
        A, S = np.zeros((len(ms) + 20, len(pi)), int), np.zeros((len(ms) + 20, len(pi)))
        A[at + 10, ps], S[at + 10, ps] = 1, q.wins
        c, s = (np.vstack([np.zeros(len(pi)), a.cumsum(0)]) for a in (A, S))
        i = np.arange(len(ms)) + 10
        before, after = c[i] - c[i - 10], c[np.minimum(i + 11, len(c) - 1)] - c[i + 1]
        gone = (A[i] == 0) & (before >= 7) & (after >= 1)
        rate = s[i] / (c[i] + k)                              # his matches so far for this side
        lost[ms.m, ms.side] = (gone * (rate - waiting[ms.m, ms.side][:, None])).sum(1)
        gone_n[ms.m, ms.side] = gone.sum(1)
    return lost, gone_n


def odds(T):
    """Before each match: q, the first side's chance if somebody wins, for "no change" and for the textbook Elo, and the usual share of draws."""
    E, H = elo(T), home(T)
    m = T.m
    draw = np.zeros(T.M)
    if T.fmt == 'TEST':
        y, d = m.year.to_numpy(), (m.res == .5).to_numpy()
        for v in np.unique(y):
            w = np.where(y < v, .5 ** ((v - y) / 5), 0)
            draw[y == v] = (w @ d + 4) / (w.sum() + 12)
    on = ((m.year % 2 == 1) & (m.year >= FROM[T.fmt]) & (m.res != .5) & (m.comp == SHOW[T.fmt])).to_numpy()
    X = np.c_[E, H]
    c = fit(X[on], m.res.to_numpy()[on])
    return X @ c, np.log(10) * (E + 50 * H / 400), draw


def mark(T, lost, n, on, reps=4000, seed=1):
    base, plain, draw = odds(T)
    d = lost[:, 0] - lost[:, 1]
    on = on & (abs(d) > 1e-9)
    y, shift = T.m.res.to_numpy()[on], (-4 * d / (1 - draw))[on]
    b0, p0, D = base[on], plain[on], draw[on]
    dec = y != .5
    def ll(l):
        v = np.logaddexp(0, l) - y * l
        return np.where(dec | (T.fmt != 'TEST'), v - np.log(1 - D), -np.log(np.maximum(D, 1e-9)))
    us, same, elo_ = ll(b0 + shift), ll(b0), ll(p0)
    m = T.m[on]
    pair = [' '.join(sorted(t)) for t in zip(m.t0, m.t1)]
    u, i = np.unique([f'{a} {b}' for a, b in zip(m.year, pair)], return_inverse=True)
    w = np.random.default_rng(seed).multinomial(len(u), np.full(len(u), 1 / len(u)), reps)
    c = np.bincount(i)
    def rng(v):
        x = (w @ np.bincount(i, v)) / (w @ c) * 1000
        return [round(float(z), 2) for z in (v.mean() * 1000, *np.quantile(x, [.05, .95]))]
    yy, bb, ss, ii = y[dec], b0[dec], shift[dec], i[dec]
    def slope(z):
        g = z[ii]
        f = lambda k: float(g @ (np.logaddexp(0, bb + k * ss) - yy * (bb + k * ss)))
        return minimize_scalar(f, bounds=(-6, 8), method='bounded').x
    S = [slope(z) for z in w[:1000]]
    drop = [round(float(v), 2) for v in (slope(np.ones(len(u))), *np.quantile(S, [.05, .95]))]
    out = dict(matches=int(on.sum()), decided=int(dec.sum()), absences=int(n[on].sum()), moved=round(float(100 * abs(d[on]).mean()), 1), loss=dict(ours=round(float(us.mean() * 1000), 1), same=round(float(same.mean() * 1000), 1), elo=round(float(elo_.mean() * 1000), 1)),
               ahead=dict(same=rng(same - us), elo=rng(elo_ - us)), drop=drop)
    out['passed'] = bool(out['ahead']['same'][1] > 0 and out['ahead']['elo'][0] > 0 and drop[1] > 0 and drop[1] <= 1 <= drop[2])
    return out


def ready(fmt, even):
    T, V, x = table(fmt)
    x = x[x.comp == SHOW[fmt]].reset_index(drop=True)
    k = TRUST * steady(x[x.year % 2 == 1])
    y = T.m.year.to_numpy()
    return T, k, *absent(T, x, k), (T.m.comp == SHOW[fmt]).to_numpy() & (y >= FROM[fmt]) & (y % 2 == (0 if even else 1))


def hope(T, lost, on):
    """Worked out after the verdict, from no result: if every worth were exactly right, the gain over "no change" to expect, and luck's usual size in it."""
    base, _, draw = odds(T)
    d = lost[:, 0] - lost[:, 1]
    on = on & (abs(d) > 1e-9)
    s = (-4 * d / (1 - draw))[on]
    q, dec = expit(base[on] + s), 1 - draw[on]
    v = dec * q * (1 - q) * s ** 2
    return dict(gain=round(float(500 * v.mean()), 1), luck=round(float(1000 * np.sqrt(v.mean() / on.sum())), 1), biggest=round(float(100 * abs(d[on]).max()), 1))


def look(even):
    out = {}
    for fmt in W.FMTS:
        T, k, lost, n, on = ready(fmt, even)
        out[SHOW[fmt]] = dict(steady=round(float(k), 1), **mark(T, lost, n, on))
        print(SHOW[fmt], json.dumps(out[SHOW[fmt]]), flush=True)
    return out


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == 'practice':
        (OUT / 'practice.json').write_text(json.dumps(look(False)), encoding='utf-8')
    elif sys.argv[1] == 'final':
        if (OUT / 'final.json').exists():
            sys.exit('The even years have been opened: ' + str(OUT / 'final.json'))
        (OUT / 'final.json').write_text(json.dumps(look(True)), encoding='utf-8')
    elif sys.argv[1] == 'write':
        a, b = (json.loads((OUT / f'{f}.json').read_text(encoding='utf-8')) for f in ('practice', 'final'))
        for fmt in W.FMTS:
            T, k, lost, n, on = ready(fmt, True)
            b[SHOW[fmt]]['hope'] = hope(T, lost, on)
        DEST.mkdir(exist_ok=True)
        (DEST / 'check.json').write_text(json.dumps(dict(script='scripts/without.py', opened='2026-12-29', practice=a, final=b), indent=1) + '\n', encoding='utf-8', newline='\n')
