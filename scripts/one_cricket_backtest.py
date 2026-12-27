"""Does One Cricket know how a player will do in a format he has never played? Forward in time, against plain baselines.

    python scripts/heavy.py scripts/one_cricket_backtest.py bat|bowl [key=value ...] [final]

For each 1 January the model sees only earlier matches. It then says how each man who makes his debut in a competition group that year
(with a record somewhere else) will do in his first 30 innings there: how often he is out (or takes a wicket) and how fast he scores
(or is scored off), against par. Debuts of 2012-2020 are for choosing settings, with nothing after 2020 read. `final` scores the debuts
of 2021-2026, once.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from every_ball import root
from one_cricket import MET, TASKS, Skills
from one_cricket_tables import day, styles

T, M = len(TASKS), len(MET)
RUNS = np.array([0, 1, 4, 6.])
OPT = dict(k=6, tau=8., ridge=4., rounds=60, sel=1, g=1, minballs=200, stub=.0)


def table(name, who, tau, now, n):
    """Players x tasks x metrics counts, old seasons counted for less, plus the side facts used as extra cells."""
    z = np.load(root() / 'one_cricket' / f'upto_{name}.npz')
    k, v = (z['kb'], z['vb']) if who == 'bat' else (z['kw'], z['vw'])
    w = np.exp(-(now - k[:, 2] - .5).clip(0) / tau)[:, None]
    cell = k[:, 0] * T + k[:, 1]
    s = np.stack([np.bincount(cell, x, n * T) for x in np.concatenate([v * w, v], 1).T], 1).reshape(n, T, -1)
    nv = v.shape[1]
    o, e, raw = s[..., :M], s[..., M:2 * M], s[..., nv:]
    # where he comes in, by kind of format, and how much he bowls
    kb, vb, kw, vw = z['kb'], z['vb'], z['kw'], z['vw']
    side = []
    for tasks in ((0,), (1,), (2, 3, 4, 5, 6, 7)):
        u = np.isin(kb[:, 1], tasks)
        i, d = np.bincount(kb[u, 0], vb[u, 9], n), np.bincount(kb[u, 0], vb[u, 10], n)
        side.append((np.where(i > 0, d / np.maximum(i, 1), np.nan), 6. / np.maximum(i, 1)))
    inns, spells = np.bincount(kb[:, 0], vb[:, 9], n), np.bincount(kw[:, 0], vw[:, 9], n)
    side.append((np.where(inns + spells > 0, np.log((spells + 1) / (inns + 1)), np.nan), 1. / np.maximum(inns + spells, 1)))
    if who == 'bowl':
        for tasks in ((1,), (2, 3, 4, 5, 6, 7)):              # share of his balls at the start and at the end
            for p in (0, 2):
                u = np.isin(kw[:, 1], tasks)
                b = np.bincount(kw[u, 0], vw[u, 8], n)
                a = np.bincount(kw[u & (kw[:, 3] == p), 0], vw[u & (kw[:, 3] == p), 8], n)
                side.append((np.where(b > 0, a / np.maximum(b, 1), np.nan) * 3, 30. / np.maximum(b, 1)))
    return o, e, raw, np.stack([a for a, _ in side], 1), np.stack([b for _, b in side], 1)


class Later:
    """What each player really did, innings by innings, against par."""

    def __init__(self, who):
        z = np.load(root() / 'one_cricket' / 'innings.npz')
        k, v = z[f'k_{who}'], z[f'v_{who}']
        key = ((k[:, 0].astype('int64') * T + k[:, 1]) * 11000 + k[:, 2]) * 60000 + k[:, 3] * 4 + k[:, 4]
        u, at, inv = np.unique(key, return_index=True, return_inverse=True)
        self.p, self.t, self.day = k[at, 0], k[at, 1], k[at, 2]
        self.v = np.stack([np.bincount(inv, x, len(u)) for x in v.T], 1)
        start = np.r_[True, (self.p[1:] != self.p[:-1]) | (self.t[1:] != self.t[:-1])]
        first = np.maximum.accumulate(np.where(start, np.arange(len(u)), 0))
        self.nth, self.debut = np.arange(len(u)) - first, self.day[first]
        self.n = int(self.p.max()) + 1

    def first(self, year, until, innings=30):
        """(player, task) debuts in the year, with o and e over the first innings that were over by `until` (a year)."""
        u = (self.debut >= day(year)) & (self.debut < day(year + 1)) & (self.nth < innings) & (self.day < day(until))
        c, inv = np.unique(self.p[u].astype('int64') * T + self.t[u], return_inverse=True)
        s = np.stack([np.bincount(inv, x, len(c)) for x in self.v[u].T], 1)
        return c // T, c % T, s[:, :M], s[:, M:2 * M], np.bincount(inv)

    def phi(self, before=2010):
        u = (self.day < day(before)) & (self.v[:, M] > 0)
        o, e = self.v[u, :M], self.v[u, M:2 * M]
        key = self.p[u].astype('int64') * T + self.t[u]
        _, inv = np.unique(key, return_inverse=True)
        out = []
        for m in range(M):
            so, se = np.bincount(inv, o[:, m]), np.bincount(inv, e[:, m])
            r = ((so + 5) / (se + 5))[inv]
            out.append(np.sum((o[:, m] - r * e[:, m])**2) / np.sum(r * e[:, m]))
        return np.array(out)


def poisson(X, o, e, phi, pen, prior=None, steps=25):
    """Ridge Poisson regression of o on X with exposure e, pulled towards `prior`."""
    b0 = np.zeros(X.shape[1]) if prior is None else prior
    b = b0.copy()
    P = np.diag(np.broadcast_to(pen, X.shape[1]).astype(float))
    for _ in range(steps):
        mu = e * np.exp(np.clip(X @ b, -4, 3))
        step = np.linalg.solve((X * (mu / phi)[:, None]).T @ X + P, X.T @ ((o - mu) / phi) - P @ (b - b0))
        b = b + np.clip(step, -1, 1)
    return b


def run(who, opt, years, stop):
    """Predictions for every debut, by method: arrays (debut, metric) of log rate against par."""
    later = Later(who)
    phi = later.phi()
    n, need = 4623, opt['minballs']
    z = np.load(root() / 'one_cricket' / 'balls.npz')
    ids = z['ids']
    n, sty = len(ids), styles(ids)
    rows = []
    for y in range(2010, years[-1] + 1):
        o, e, raw, g, gv = table(str(y), who, opt['tau'], (day(y)) / 365, n)
        balls = raw[..., 8]
        known = balls.sum(1) > 0
        x = np.ones((n, 1)) if who == 'bat' else np.stack([np.ones(n), sty == 1, sty == 2], 1).astype(float)
        idx = np.flatnonzero(known)
        O, E = o[idx].reshape(len(idx), -1), e[idx].reshape(len(idx), -1)
        ph = np.tile(phi, T)
        G = (g[idx], gv[idx]) if opt['g'] else (None, None)
        model = Skills(opt['k'], opt['rounds'], opt['ridge']).fit(O, E, ph, x[idx], *G)
        eta, var, _, _ = model.predict(O, E, ph, x[idx], *G)
        p, t, *_ = later.first(y, stop)
        ok = (balls[p, t] == 0) & (balls[p].sum(1) >= need)
        p, t = p[ok], t[ok]
        pos = np.searchsorted(idx, p)
        # plain ratings: shrunk log rate over all his other formats together
        so, se = o[p].sum(1), e[p].sum(1)
        pr = np.array([10, 60, 25, 12.])
        rate = np.log((so + pr) / (se + pr))
        gg = np.where(np.isfinite(g[p]), g[p], np.nanmean(g[idx], 0))
        main = balls[p].argmax(1)
        rows.append(dict(y=np.full(len(p), y), p=p, t=t, eta=eta.reshape(len(idx), T, M)[pos, t], var=var.reshape(len(idx), T, M)[pos, t],
                         rate=rate, g=gg, sty=x[p], main=main, prior=balls[p].sum(1)))
    R = {k: np.concatenate([r[k] for r in rows]) for k in rows[0]}
    N = len(R['y'])
    pred = {k: np.full((N, M), np.nan) for k in ('newcomer', 'regression', 'full regression', 'model')}
    O, E, inn = np.zeros((N, M)), np.zeros((N, M)), np.zeros(N)
    for y in range(2011, years[-1] + 1):
        # what earlier debutants had done by this 1 January is all that the corrections may use
        tr, to, te = [], [], []
        for q in range(2010, y):
            a = later.first(q, y)
            look = {(i, j): r for r, (i, j) in enumerate(zip(a[0], a[1]))}
            for r in np.flatnonzero(R['y'] == q):
                h = look.get((R['p'][r], R['t'][r]))
                if h is not None:
                    tr.append(r), to.append(a[2][h]), te.append(a[3][h])
        tr, to, te = np.array(tr), np.array(to), np.array(te)
        u = np.flatnonzero(R['y'] == y)
        a = later.first(y, stop)
        look = {(i, j): r for r, (i, j) in enumerate(zip(a[0], a[1]))}
        for r in u:
            h = look[(R['p'][r], R['t'][r])]
            O[r], E[r], inn[r] = a[2][h], a[3][h], a[4][h]
        dt = np.eye(T)[R['t']]
        one = np.ones((N, 1))
        z = lambda q: (q - q[tr].mean(0)) / (q[tr].std(0) + 1e-9)
        for m in range(M):
            A = np.concatenate([one, dt], 1)
            pen = [1e-3] + [3.] * T
            F = {'newcomer': (A, pen, None, 0),
                 'regression': (np.c_[A, R['rate'][:, m]], pen + [1.], None, 0),
                 'full regression': (np.c_[A, z(R['rate']), z(R['g']), R['sty'][:, 1:]], pen + [5.] * (M + R['g'].shape[1]) + [5.] * (R['sty'].shape[1] - 1), None, 0)}
            off = R['eta'][:, m] + opt['stub'] * R['var'][:, m] / 2
            F['model'] = (A, [3.] + [8.] * T, None, off) if opt['sel'] else (A * 0, [1.] * (T + 1), None, off)
            for name, (X, pe, prior, of) in F.items():
                of = np.broadcast_to(of, N)
                b = poisson(X[tr], to[:, m], te[:, m] * np.exp(of[tr]), phi[m], np.array(pe))
                pred[name][u, m] = X[u] @ b + of[u]
    keep = np.isin(R['y'], years)
    R = {k: v[keep] for k, v in R.items()}
    return R, {k: v[keep] for k, v in pred.items()}, O[keep], E[keep], inn[keep], phi, ids


def losses(pred, O, E, phi):
    """Per debut: Poisson deviance of wickets, squared error of runs over its expected scatter."""
    mu = E * np.exp(pred)
    dev = lambda o, m: 2 * (np.where(o > 0, o * np.log(np.maximum(o, 1e-9) / m), 0) - (o - m))
    runs, rh = O @ RUNS, mu @ RUNS
    return np.stack([dev(O[:, 0], np.maximum(mu[:, 0], 1e-9)), dev(O[:, 1], mu[:, 1]) / phi[1] + dev(O[:, 2], mu[:, 2]) / phi[2] + dev(O[:, 3], np.maximum(mu[:, 3], 1e-9)) / phi[3],
                     (runs - rh)**2 / np.maximum((E * RUNS**2 * phi).sum(1), 1e-9)], 1)


def report(R, pred, O, E, inn, phi):
    # the best any forecast could do cannot be known; show how much of the loss over chance each method removes
    L = {k: losses(v, O, E, phi) for k, v in pred.items()}
    N = len(R['y'])
    players, inv = np.unique(R['p'], return_inverse=True)
    rng = np.random.default_rng(0)
    W = np.stack([np.bincount(rng.integers(0, len(players), len(players)), minlength=len(players))[inv] for _ in range(1000)])
    print(f'{N} debuts, {len(players)} players, {int(inn.sum())} innings; phi {np.round(phi, 2)}')
    for j, what in enumerate(('out / wicket', 'way of scoring', 'runs')):
        print(f'  {what}: loss per debut ' + ', '.join(f'{k} {v[:, j].mean():.4f}' for k, v in L.items()))
        for k in list(L)[:-1]:
            d = L[k][:, j] - L['model'][:, j]
            b = W @ d / W.sum(1)
            print(f'     model better than {k}: {d.mean():+.4f} [{np.quantile(b, .025):+.4f}, {np.quantile(b, .975):+.4f}]')
    base = L['full regression'] - L['model']
    print('  by target (model gain on newcomer | regression | full regression; out, runs):')
    for t in range(T):
        u = R['t'] == t
        if u.any():
            print(f'     {TASKS[t]:5s} n={u.sum():4d}', ' | '.join(' '.join(f'{(L[k][u, j] - L["model"][u, j]).mean():+.3f}' for j in (0, 2)) for k in list(L)[:-1]))
    # calibration: does the 80% range for his count hold 80% of the time?
    for j in range(M):
        mu = E[:, j] * np.exp(pred['model'][:, j])
        sd = np.sqrt(phi[j] * mu + mu**2 * (np.exp(R['var'][:, j]) - 1))
        q = (O[:, j] - mu) / np.maximum(sd, 1e-9)
        big = E[:, j] > 5
        print(f'  {MET[j]}: spread of (real - said)/stated sd {q[big].std():.2f}, inside 80% range {np.mean(np.abs(q[big]) < 1.2816):.3f}, mean {q[big].mean():+.2f}, n {big.sum()}')


if __name__ == '__main__':
    who, final = sys.argv[1], 'final' in sys.argv
    opt = dict(OPT)
    for a in sys.argv[2:]:
        if '=' in a:
            k, v = a.split('=')
            opt[k] = type(OPT[k])(float(v))
    print(who, opt)
    years, stop = (range(2021, 2027), 2028) if final else (range(2012, 2021), 2021)
    R, pred, O, E, inn, phi, ids = run(who, opt, list(years), stop)
    report(R, pred, O, E, inn, phi)
