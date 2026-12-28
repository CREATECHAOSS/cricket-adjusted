"""The Auction Brain's test: does a forecast made before the auction know more than last season, and more than the clubs?

    python scripts/heavy.py --need 1 scripts/auction_test.py WORK practice power
    python scripts/heavy.py --need 1 scripts/auction_test.py WORK final

THE RULE, written and committed on 28 December 2026, before any score was worked out for 2019 to 2026.
Every setting was chosen on 2011-2018 (practice). 2019-2026 is looked at once, with nothing changed afterwards.

Who       every new contract of those eight seasons (bought, kept or replacement, about 880), men who never got a game included
Outcome   his `worth` that season (auction_model.py)
Forecast  made for each season from earlier seasons only. All three (brain, price, last) are fitted on the same earlier signings
Score     squared miss. Ranges redraw men, with all of a man's signings kept together
PASS      only if the brain's miss is smaller than `last`'s AND smaller than `price`'s, each with its whole 95% range above nothing.
          Then it gets a page. Anything less: no page, and a write-up
Said beside it, whatever happens, and never a reason to publish: whether the brain still counts once the price is known (and the
price once the brain is), the same figures for everyone under contract, rank correlations, and each season's miss.

What practice says to expect: brain ahead of last season by 5.5% (1.9 to 9.0) and of the price by 2.2% (-3.3 to 7.9), on seasons it
was tuned on. Made-up auctions of the final size: were the clubs' price or an even mix of the two the truth, the brain would beat the
price about never; were the brain the truth, nearly always. So a miss can well mean that both know something.
Known before the look: the outcome's own ball values come from a model that saw every season. That is how worth is measured, the same
for all three forecasts. Yearly totals of worth for 2019-2026 were printed while the table was built; no forecast was set beside them.
"""
import sys

import numpy as np
import pandas as pd

from auction_model import walk

LOOKS = {'practice': (2011, 2018), 'final': (2019, 2026)}
HOWS = ('brain', 'price', 'last')


def redraw(who, n=4000, seed=0):
    """How many times each man is drawn, all his signings together."""
    _, k = np.unique(who, return_inverse=True)
    r, top = np.random.default_rng(seed), k.max() + 1
    return k, np.stack([np.bincount(r.integers(0, top, top), minlength=top) for _ in range(n)]).astype(float)


def gain(y, f, g, D):
    """Fall in the mean squared miss from using f in place of g, as a share of g's, with a 95% range."""
    k, W = D
    a, b = np.bincount(k, (y - f) ** 2, W.shape[1]), np.bincount(k, (y - g) ** 2, W.shape[1])
    return 1 - a.sum() / b.sum(), *np.percentile(1 - (W @ a) / (W @ b), [2.5, 97.5])


def both(y, F, D, season):
    """Weights when every forecast is used at once, within seasons, with 95% ranges."""
    c = lambda v: v - pd.Series(v).groupby(season).transform('mean').to_numpy()
    X, y = np.column_stack([c(f) for f in F]), c(y)
    k, W = D
    p, n = X.shape[1], W.shape[1]
    G = np.stack([np.bincount(k, X[:, i] * X[:, j], n) for i in range(p) for j in range(p)], 1)
    H = np.stack([np.bincount(k, X[:, i] * y, n) for i in range(p)], 1)
    f = lambda w: np.linalg.solve((w @ G).reshape(-1, p, p), (w @ H)[..., None])[..., 0]
    b = f(W)
    return [(m, *np.percentile(b[:, i], [2.5, 97.5])) for i, m in enumerate(f(np.ones((1, n)))[0])]


def order(q, how):
    """Average rank correlation within a season, seasons weighted by signings."""
    g = q.groupby('season')
    return np.average([d['f_' + how].corr(d.worth, 'spearman') for _, d in g], weights=g.size())


if __name__ == '__main__':
    work, look = sys.argv[1:3]
    t = pd.read_pickle(work + '/auction.pkl')
    if look == 'practice':
        t = t[t.season <= LOOKS['practice'][1]]
    r = walk(t, *LOOKS[look], HOWS)
    s = lambda v, k=100: f'{v[0] * k:.1f} ({v[1] * k:.1f} to {v[2] * k:.1f})' if k > 1 else f'{v[0]:.2f} ({v[1]:.2f} to {v[2]:.2f})'
    for name, q in (('NEW CONTRACTS', r[r.new == 1]), ('all under contract', r)):
        y, D = q.worth.to_numpy(), redraw(q.cid)
        flat = q.groupby('season').worth.transform('mean').to_numpy()
        print(f'{look}, {name}: {len(q)}, never played {1 - q.played.mean():.0%}, spread {np.std(y - flat):.1f} runs')
        for h in HOWS:
            print(f"   {h:6s} explains {100 * (1 - ((y - q['f_' + h]) ** 2).mean() / ((y - flat) ** 2).mean()):.1f}%, rank correlation {order(q, h):.3f}")
        for h in HOWS[1:]:
            print(f'   brain against {h}: miss smaller by, %', s(gain(y, q.f_brain, q['f_' + h], D)))
        w = both(y, [q.f_brain, q.f_price], D, q.season.to_numpy())
        print('   used together, weight on brain', s(w[0], 1), 'on price', s(w[1], 1), flush=True)
    q = r[r.new == 1]
    for y, g in q.groupby('season'):
        print('  ', y, len(g), {h: round(float(((g.worth - g['f_' + h]) ** 2).mean() ** .5), 1) for h in HOWS})
    if 'power' in sys.argv:                          # made-up auctions: who is right, and how often the rule passes
        rng, n = np.random.default_rng(1), 881
        fb, fp, fl = (q['f_' + h].to_numpy() for h in HOWS)
        res = q.worth.to_numpy() - (fb + fp) / 2
        for label, truth in (('clubs are right', fp), ('each half right', (fb + fp) / 2), ('brain is right', fb), ('brain is right and bolder by half', fb.mean() + 1.5 * (fb - fb.mean()))):
            got = []
            for i in range(200):
                j = rng.integers(0, len(q), n)
                y, D = truth[j] + rng.permutation(res)[rng.integers(0, len(res), n)], redraw(np.arange(n), 300, i)
                got.append((gain(y, fb[j], fp[j], D)[1] > 0, gain(y, fb[j], fl[j], D)[1] > 0, both(y, [fb[j], fp[j]], D, np.zeros(n))[0][1] > 0))
            print(f'if the {label}: beats price, beats last season, adds to price', np.mean(got, 0).round(2), flush=True)
