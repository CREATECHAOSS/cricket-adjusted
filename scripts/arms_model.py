"""The Arms Race: where each T20 measure goes next.

Everything is on a log scale. A competition's season is the world's level, plus how that competition differs, plus the luck of a season:

    world     goes up by a drift each year, and the drift itself changes and fades (fade 1 = goes on for ever, 0.6 = nearly gone in three years)
    league    its difference from the world wanders slowly
    season    luck of the matches (known, from arms_data.ratio) and of the pitches and weather that year (learnt)

How big each of these is isn't known, so 400 sets of sizes are drawn and each is weighed by how well it fits the seasons so far. Nothing later is read.
"""
import numpy as np

DRAWS = 400
SCALE = {m: (.05 if m[:2] == 'wk' else .1 if m[:3] == 'six' else .04) * (1.5 if m.endswith('_pp') else 1)
         for m in [r + p for r in ('rr', 'six', 'wk') for p in ('', '_pp', '_mid', '_death')] + ['par']}    # chosen on seasons to 2018


def sizes(rng, scale):
    """scale: roughly how much a year moves the measure."""
    h = lambda s: np.abs(rng.normal(0, s, DRAWS))
    return dict(world=h(scale), turn=h(scale / 2), start=h(scale), league=h(scale), luck=h(scale), fade=rng.uniform(.5, 1, DRAWS))


def forecast(rows, last, ahead=5, scale=.03, seed=7, draws=2000, extra=()):
    """rows: comp, season, value, se of one measure, seasons up to `last` only. Gives {comp: samples[draws, ahead]} on the real scale.
    extra: competitions to add as a newcomer nobody has seen."""
    rows = rows[rows.season <= last]
    rng = np.random.default_rng(seed)
    comps = list(dict.fromkeys(rows.comp)) + list(extra)
    first = int(rows.season.min())
    T = last - first + 1 + ahead
    y = np.log(rows.value.to_numpy())
    err = (rows.se / rows.value).to_numpy()
    c, t = rows.comp.map(comps.index).to_numpy(), (rows.season - first).to_numpy()
    fc, ft = np.repeat(np.arange(len(comps)), ahead), np.tile(np.arange(T - ahead, T), len(comps))
    C, S = np.r_[c, fc], np.r_[t, ft]
    n = len(y)
    z = sizes(rng, scale)
    fits, preds = [], []
    same, low = C[:, None] == C[None], np.minimum(S[:, None], S[None])
    for k in range(DRAWS):
        f = z['fade'][k]
        # the world's level at t: its start, the first drift's pull, each year's own shock, and each later turn of the drift
        pull = np.array([sum(f ** j for j in range(m)) for m in range(T + 1)])
        G = np.zeros((T, 1 + 2 * T))
        G[:, 0] = z['start'][k] * pull[:T]
        for s in range(1, T):
            G[s:, s] = z['world'][k]
            G[s:, T + s] = z['turn'][k] * pull[1:T - s + 1]
        W = (G @ G.T)[np.ix_(S, S)]
        K = 4. + W + same * (.15 ** 2 + z['league'][k] ** 2 * low)                    # 4: the starting level can be anything
        K[np.arange(len(C)), np.arange(len(C))] += np.r_[err ** 2, np.zeros(len(fc))] + z['luck'][k] ** 2
        A = K[:n, :n]
        L = np.linalg.cholesky(A)
        m0 = y.mean()
        a = np.linalg.solve(L, y - m0)
        B = np.linalg.solve(L, K[:n, n:])
        fits.append(-.5 * a @ a - np.log(np.diag(L)).sum())
        preds.append((m0 + B.T @ a, K[n:, n:] - B.T @ B))
    w = np.exp(np.array(fits) - max(fits))
    w /= w.sum()
    out = []
    for k, m in enumerate(rng.multinomial(draws, w)):
        if m:
            out.append(rng.multivariate_normal(*preds[k], size=m, method='cholesky'))
    X = np.exp(np.concatenate(out)).reshape(draws, len(comps), ahead)
    return {q: X[:, i] for i, q in enumerate(comps)}, dict(fade=float(w @ z['fade']), sets=float(1 / (w ** 2).sum()))
