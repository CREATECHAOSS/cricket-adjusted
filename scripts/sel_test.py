"""Do an eleven's own figures tell us who wins, and does changing the men change the result? The two tests of The Selection Room.

    python scripts/heavy.py --need 1.5 scripts/sel_test.py practice      # 2015 to 2020, the years the design was chosen on
    python scripts/heavy.py --need 1.5 scripts/sel_test.py final         # 2021 to 2026, the one look -> data/selection/check.json

Before each match both elevens are turned into runs from what One Cricket knew on the first of that month (sel_model.py, sel_data.py). A rating
of the sides, learnt match by match, says what those runs are worth, and adds the side's own strength and the home edge.

THE RULE, written on 28 December 2026 before `final` was run or any match after 2020 was scored with these numbers.
Two groups, judged apart: the 11 leagues, and T20Is between full members.
  1. THE ODDS. On the matches of 2021 to 2026 with a winner, made from the elevens that really played: the log-loss is below that of a team Elo
     and below that of The Ledger's odds match by match (fixed each quarter, on the same matches), with a 95% range on each lead above 0
     (matches dealt again 4,000 times), and the odds need a stretch of between .8 and 1.25.
  2. THE CHANGES. On the matches of 2021 to 2026 in which a side made two or more changes from its match before (within 60 days): take the
     forecast as if those sides had named the same men again, and see what is left of the result and margin. The change in our number must
     forecast it: slope above 0 with its 95% range. If the range also leaves out 1, the page must use the size found here, not ours.
A group may offer an eleven to pick only if 1 passes, and may call one eleven better than another only if 2 passes as well.
If neither group passes 2 there is no page that ranks elevens.

Said in advance, from the practice years: the leagues should pass both, the second with little to spare (slope 1.1, give or take .5). Their odds were a
little too timid (stretch 1.26), so that part could fail. T20Is
may pass 1, though 272 matches weren't enough against Elo, and will probably fail 2: there the changes said nothing (-1.0, give or take .9), on 163 matches.
Greatest Sides' own odds, made on the morning of the match, are a harder guess to beat than The Ledger's. They are shown, but not in the rule.
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sel_model import WORK, rate  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / 'data' / 'selection'
PRIOR = .02 * np.array([-6, 1, 1, 1, 3, -1, -1, -1.])                    # what a wicket and a run are worth before any match: batting, then bowling
DOUBT = 4e-4 * np.array([4, 1, 1, 1, 4, 1, 1, 1.]) ** 2


def settings(name):
    from sides import SET
    return {k: v for k, v in SET[name].items() if k in ('q', 'r', 'p0', 'w', 'h0', 'vh', 'back', 'new', 'join')}


def leads(name, a):
    """Our lead before every match, what the changes since last time did to it, and result with margin."""
    H, s = a['H'], settings(name)
    X = np.nan_to_num(a['X'])
    mu, B = rate(H, (X[:, 0, 0] - X[:, 1, 0]).reshape(-1, 8), PRIOR, DOUBT, **s)
    sw = a['swapped'] >= 2
    ch = np.where(sw[:, :, None, None], X[:, :, 0] - X[:, :, 1], 0)
    move = ((ch[:, 0] - ch[:, 1]).reshape(-1, 8) * B).sum(1)
    return mu, move, sw.any(1), s['w'] * 9 * np.tanh(H.z / 9) + (1 - s['w']) * (H.res - .5)


def chances(H, mu, last, back=3):
    """Leads into odds, by a scale learnt each year from the three before. The Syed Mushtaq Ali Trophy, whose 38 sides are far less equal than any
    other league's, has a scale of its own once 150 of its matches are behind it."""
    from sides import learn, odds
    P = np.full((H.M, 3), np.nan)
    own = np.array([c == 'SMA' for c in H.comps])[H.comp]
    for y in range(2014, last + 1):
        past = (H.year >= max(2012, y - back)) & (H.year < y)
        for part in (own, ~own):
            now = (H.year == y) & part
            if now.any():
                P[now] = odds(learn(mu, None, H.res, past & part if (past & part).sum() >= 150 else past), mu[now], None)
    return P


def ledger(name, last):
    """The Ledger's odds, fixed on the first day of each quarter, by match."""
    import ledger_model as L
    from sides import odds
    qs = [q for q in quarters(L) if q <= f'{last}Q4']
    H, date, site, cut, states, _ = L.snapshots(name, [L.starts(q) for q in qs])
    key = (lambda t: H.teams[t]) if name == 'LEAGUES' else (lambda t: H.teams[t].split('|')[1])
    rows = []
    for q, i0, i1 in zip(qs, cut, [*cut[1:], H.M]):
        if i0 in states:
            F = L.fixed(name, H, states[i0])
            for i in range(i0, i1):
                z = L.leads(name, F, key(H.a[i]), key(H.b[i]), H.lands[H.land[i]], site[i], H.comps[H.comp[i]])
                if z:
                    rows.append((q, int(q[:4]), H.res[i], z[0], z[1], H.m.mk[i]))
    import pandas as pd
    X = pd.DataFrame(rows, columns='q year res d g mk'.split())
    out = {}
    for q in sorted(X.q[X.year >= 2015].unique()):
        x = X[X.q == q]
        for m, p in zip(x.mk, odds(L.scales(name, X, q)[0], x.d.to_numpy(), None)):
            out[m] = p
    return out


def quarters(L):
    q = '2010Q1'
    while q < '2027Q1':
        yield q
        q = L.after(q)


def lead_of(a, b, rng):
    d = b - a
    n = rng.integers(0, len(d), (4000, len(d)))
    return [round(float(v), 4) for v in (d.mean(), *np.quantile(d[n].mean(1), (.025, .975)))]


def stretch(p, r):
    x, f = np.log(p[:, 0] / p[:, 2]), np.linspace(.4, 2.2, 181)
    return round(float(f[np.argmin([-np.log(1 / (1 + np.exp(np.where(r == 1, -k * x, k * x)))).mean() for k in f])]), 2)


def slope(x, y):
    b = (x * y).sum() / (x * x).sum()
    e = np.sqrt((((y - b * x) * x) ** 2).sum()) / (x * x).sum()
    return [round(float(v), 2) for v in (b, b - 1.96 * e, b + 1.96 * e)]


def main(first, last):
    from sides import ELO, SET, elo, kalman, loss
    A, rng, out = pickle.load(open(WORK / f'games_{last}.pkl', 'rb')), np.random.default_rng(5), {}
    for name, a in A.items():
        H = a['H']
        mu, move, changed, y = leads(name, a)
        s = dict(SET[name])
        s.pop('elevens')
        P, E, M = (chances(H, v, last) for v in (mu, elo(H, **ELO[name]), kalman(H, a['lev'], **s)[0]))        # the guesses get the same scaling as we do
        led = ledger(name, last)
        Q = np.array([led.get(k, [np.nan] * 3) for k in H.m.mk])
        on = (H.year >= first) & (H.year <= last) & (H.res != .5) & np.isfinite(P[:, 0])
        both = on & np.isfinite(Q[:, 0])
        l = lambda p, u: loss(p[u], H.res[u])
        o = dict(matches=int(on.sum()), loss=round(float(l(P, on).mean()), 4), elo=round(float(l(E, on).mean()), 4), morning=round(float(l(M, on).mean()), 4),
                 with_ledger=int(both.sum()), loss_with_ledger=round(float(l(P, both).mean()), 4), ledger=round(float(l(Q, both).mean()), 4),
                 lead_elo=lead_of(l(P, on), l(E, on), rng), lead_ledger=lead_of(l(P, both), l(Q, both), rng), lead_morning=lead_of(l(P, on), l(M, on), rng),
                 stretch=stretch(P[on], H.res[on]), right=round(float(((P[on][:, 0] > .5) == (H.res[on] == 1)).mean()), 3))
        u = on & changed
        x = move[u]
        o['changes'] = dict(matches=int(u.sum()), slope=slope(x, (y - (mu - move))[u]), typical=round(float(np.median(np.abs(x))), 4), big=round(float(np.quantile(np.abs(x), .95)), 4),
                            up=round(float((y - (mu - move))[u][x > np.median(x)].mean()), 4), down=round(float((y - (mu - move))[u][x <= np.median(x)].mean()), 4))
        o['by'] = {c: dict(n=int(k.sum()), loss=round(float(l(P, k).mean()), 4), elo=round(float(l(E, k).mean()), 4), slope=slope(move[k & changed], (y - (mu - move))[k & changed]))
                   for j, c in enumerate(H.comps) if (k := on & (H.comp == j)).sum() >= 50}
        p, r = np.r_[P[on][:, 0], P[on][:, 2]], np.r_[H.res[on] == 1, H.res[on] == 0]
        o['bins'] = [[round(float(p[k].mean()), 3), round(float(r[k].mean()), 3), int(k.sum())] for lo in np.arange(0, 1, .1) if (k := (p >= lo) & (p < lo + .1)).sum() >= 20]
        o['odds'] = o['lead_elo'][1] > 0 and o['lead_ledger'][1] > 0 and .8 <= o['stretch'] <= 1.25
        o['change'] = o['changes']['slope'][1] > 0
        out[name] = o
        print(name, json.dumps(o))
    return out


if __name__ == '__main__':
    if sys.argv[1] == 'final':
        OUT.mkdir(exist_ok=True)
        (OUT / 'check.json').write_text(json.dumps(dict(rule='2026-12-28', first=2021, last=2026, **main(2021, 2026)), indent=1), encoding='utf-8')
    else:
        main(2015, 2020)
