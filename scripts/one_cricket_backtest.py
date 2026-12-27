"""Does One Cricket know how a player will do in a format he has never played? Forward in time, against plain baselines.

    python scripts/heavy.py scripts/one_cricket_backtest.py bat|bowl [key=value ...] [final]

For each 1 January the model sees only earlier matches. It then says how each man who makes his debut in a competition group that year
(with a record somewhere else) will do in his first 30 innings there: how often he is out (or takes a wicket) and how fast he scores
(or is scored off), against par. Debuts of 2012-2020 are for choosing settings, with nothing after 2020 read. `final` scores the debuts
of 2021-2026, once.

The baselines: the average newcomer to that group; a regression from his shrunk rating over his other formats, learned from earlier
debutants; and a fuller regression with all four ratings, batting position and workload (with pairs=1 the regressions learn from every
player with both records instead, the stronger version for some outcomes).

Settled on the 2012-2020 debuts and written down before 2021-2026 were looked at. Batting and bowling are judged apart. Published if
  (a) the loss over all four outcomes (out, small runs, fours, sixes) beats the newcomer and the regression, 95% range above nothing;
  (b) neither the loss on wickets nor the loss on runs is worse than either of those two;
  (c) the 80% ranges hold between 75% and 85% of the time, over the four outcomes together.

Situations (add `phase` or `style`): a man's first overs in a phase, or first balls from pace or spin, that he has never met in that
format. Same settings, nothing tuned for it. Written down before any of it was run: being out and way of scoring are judged apart here,
and each passes only if it beats the newcomer and the regression, 95% range above nothing, on 2012-2020 and then on 2021-2026.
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
PRIOR = np.array([10, 60, 25, 12.])
IDS = np.load(root() / 'one_cricket' / 'balls.npz')['ids']
LATER, FIRST = {}, {}
VIEWS = {'comp': TASKS, 'phase': [f'{k} {p}' for k in ('Test', 'ODI', 'T20') for p in ('start', 'middle', 'end')],
         'style': [f'{k} v {s}' for k in ('Test', 'ODI', 'T20') for s in ('pace', 'spin')]}


def view(name):
    """Choose what a cell is: a competition, or a phase or kind of bowling within Tests, ODIs and all T20s together."""
    global VIEW, NAMES, T, LIKE
    VIEW, NAMES = name, VIEWS[name]
    T = len(NAMES)
    c = np.arange(T * M)
    LIKE = np.where(c >= 2 * M, c % M, -1) if name == 'comp' else np.full(T * M, -1)


def cell(task, style, phase):
    """Cell of each row, -1 where it has none (a bowler of unknown kind)."""
    kind = np.minimum(task, 2)
    return task if VIEW == 'comp' else kind * 3 + phase if VIEW == 'phase' else np.where(style < 2, kind * 2 + style, -1)


view('comp')
OPT = dict(k=6, tau=12., ridge=30., rounds=40, pool=1000., pf=1., g=1, minballs=200, sel=1e9, tpen=200., rpen=50., pairs=0)


def table(name, who, tau, now, n):
    """Players x tasks x metrics counts, old seasons counted for less, plus the side facts used as extra cells."""
    z = np.load(root() / 'one_cricket' / f'upto_{name}.npz')
    k, v = (z['kb'], z['vb']) if who == 'bat' else (z['kw'], z['vw'])
    w = np.exp(-(now - k[:, 2] - .5).clip(0) / tau)[:, None]
    t = cell(k[:, 1], k[:, 3], k[:, -1])
    s = np.stack([np.bincount((k[:, 0] * T + t)[t >= 0], x[t >= 0], n * T) for x in np.concatenate([v * w, v], 1).T], 1).reshape(n, T, -1)
    nv = v.shape[1]
    o, e, raw = s[..., :M], s[..., M:2 * M], s[..., nv:]
    # where he comes in, by kind of format, and how much he bowls
    kb, vb, kw, vw = z['kb'], z['vb'], z['kw'], z['vw']
    side = []
    for tasks in ((0,), (1,), tuple(range(2, 14))):
        u = np.isin(kb[:, 1], tasks)
        i, d = np.bincount(kb[u, 0], vb[u, 9], n), np.bincount(kb[u, 0], vb[u, 10], n)
        side.append((np.where(i > 0, d / np.maximum(i, 1), np.nan), 6. / np.maximum(i, 1)))
    inns, spells = np.bincount(kb[:, 0], vb[:, 9], n), np.bincount(kw[:, 0], vw[:, 9], n)
    side.append((np.where(inns + spells > 0, np.log((spells + 1) / (inns + 1)), np.nan), 1. / np.maximum(inns + spells, 1)))
    if who == 'bowl':
        for tasks in ((1,), tuple(range(2, 14))):              # share of his balls at the start and at the end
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
        c = cell(k[:, 1], k[:, 5], k[:, 6])
        k, v = np.c_[k[:, 0], c, k[:, 2:]][c >= 0], v[c >= 0]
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


def fits(who, opt, last, stop):
    """Every debut from 2010 to `last`: the model's forecast and the plain ratings on 1 January, and what happened before `stop`."""
    later, n = LATER.setdefault(who, Later(who)), len(IDS)
    phi, sty = later.phi(), styles(IDS)
    rows, pairs = [], []
    for y in range(2010, last + 1):
        o, e, raw, g, gv = table(str(y), who, opt['tau'], (day(y)) / 365, n)
        balls = raw[..., 8]
        x = np.ones((n, 1)) if who == 'bat' else np.stack([np.ones(n), sty == 1, sty == 2], 1).astype(float)
        idx = np.flatnonzero(balls.sum(1) > 0)
        O, E = o[idx].reshape(len(idx), -1), e[idx].reshape(len(idx), -1)
        ph = np.tile(phi * opt['pf'], T)
        G = (g[idx], gv[idx]) if opt['g'] else (None, None)
        model = Skills(opt['k'], opt['rounds'], opt['ridge'], LIKE, opt['pool']).fit(O, E, ph, x[idx], *G)
        eta, var, _, _ = model.predict(O, E, ph, x[idx], *G)
        p, t, oo, ee, inn = later.first(y, stop)
        ok = (balls[p, t] == 0) & (balls[p].sum(1) >= opt['minballs'])
        p, t, oo, ee, inn = p[ok], t[ok], oo[ok], ee[ok], inn[ok]
        pos = np.searchsorted(idx, p)
        mean = np.nanmean(g[idx], 0)
        rate = lambda so, se: np.log((so + PRIOR) / (se + PRIOR))      # shrunk log rate over all his other formats together
        rows.append(dict(y=np.full(len(p), y), p=p, t=t, eta=eta.reshape(len(idx), T, M)[pos, t], var=var.reshape(len(idx), T, M)[pos, t],
                         rate=rate(o[p].sum(1), e[p].sum(1)), g=np.where(np.isfinite(g[p]), g[p], mean), sty=x[p], o=oo, e=ee, inn=inn))
        # everyone already seen in two groups: what the plain regressions learn from
        q, u = np.nonzero((balls >= 100) & (balls.sum(1, keepdims=True) - balls >= opt['minballs']))
        pairs.append(dict(y=np.full(len(q), y), t=u, o=o[q, u], e=e[q, u], rate=rate(o[q].sum(1) - o[q, u], e[q].sum(1) - e[q, u]),
                          g=np.where(np.isfinite(g[q]), g[q], mean), sty=x[q]))
    join = lambda z: {k: np.concatenate([r[k] for r in z]) for k in z[0]}
    return join(rows), join(pairs), phi


def correct(who, R, Q, phi, opt, years):
    """The plain baselines, and the model with a cautious correction from how earlier debutants did. (debut, metric) log rates."""
    later, N = LATER[who], len(R['y'])
    pred = {k: np.full((N, M), np.nan) for k in ('newcomer', 'regression', 'full regression', 'model')}
    for y in years:
        tr, to, te = [], [], []                          # earlier debutants, by what they had done by this 1 January
        for q in range(2010, y):
            a = FIRST.setdefault((who, q, y), None) or later.first(q, y)
            FIRST[who, q, y] = a
            code, r = a[0] * T + a[1], np.flatnonzero(R['y'] == q)
            at = np.searchsorted(code, R['p'][r] * T + R['t'][r]).clip(0, len(code) - 1)
            hit = code[at] == R['p'][r] * T + R['t'][r]
            tr.append(r[hit]), to.append(a[2][at[hit]]), te.append(a[3][at[hit]])
        tr, to, te = np.concatenate(tr), np.concatenate(to), np.concatenate(te)
        u, v = np.flatnonzero(R['y'] == y), np.flatnonzero(Q['y'] == y)
        for m in range(M):
            def fit(D, i, o, e, cols, pens, off=0.):
                X = lambda D, i: np.c_[np.ones(len(i)), np.eye(T)[D['t'][i]], *[c(D)[i] for c in cols]]
                off = np.zeros(len(D['y'])) + off
                b = poisson(X(D, i), o, e * np.exp(off[i]), phi[m], np.r_[1e-3 if D is Q or cols or not off.any() else opt['sel'], np.full(T, opt['tpen']), pens])
                return X(R, u) @ b
            z = lambda k: lambda D: (D[k] - Q[k][v].mean(0)) / (Q[k][v].std(0) + 1e-9)
            pred['newcomer'][u, m] = fit(R, tr, to[:, m], te[:, m], [], [])
            one, full = lambda D: D['rate'][:, m], [z('rate'), z('g'), lambda D: D['sty'][:, 1:]]
            size = np.full(M + R['g'].shape[1] + R['sty'].shape[1] - 1, opt['rpen'])
            for name, cols, pens in (('regression', [one], [1.]), ('full regression', full, size)):
                b = fit(Q, v, Q['o'][v, m], Q['e'][v, m], cols, pens) if opt['pairs'] else fit(R, tr, to[:, m], te[:, m], cols, pens)
                if opt['pairs']:                         # then the same cautious correction the model gets
                    whole = np.zeros(N)
                    BASE = pred.setdefault('_' + name, np.full((N, M), np.nan))
                    BASE[u, m] = b
                    whole = np.nan_to_num(BASE[:, m])
                    b = b + (fit(R, tr[np.isfinite(BASE[tr, m])], to[np.isfinite(BASE[tr, m]), m], te[np.isfinite(BASE[tr, m]), m], [], [], whole) if np.isfinite(BASE[tr, m]).any() else 0)
                pred[name][u, m] = b
            pred['model'][u, m] = R['eta'][u, m] + (fit(R, tr, to[:, m], te[:, m], [], [], R['eta'][:, m]) if opt['sel'] < 1e4 else 0)
    return {k: v for k, v in pred.items() if k[0] != '_'}


def run(who, opt, years, stop):
    R, Q, phi = fits(who, opt, years[-1], stop)
    pred = correct(who, R, Q, phi, opt, range(2011, years[-1] + 1))
    keep = np.isin(R['y'], years)
    R = {k: v[keep] for k, v in R.items()}
    return R, {k: v[keep] for k, v in pred.items()}, R['o'], R['e'], R['inn'], phi


def losses(pred, O, E, phi):
    """Per debut: Poisson deviance of wickets, squared error of runs over its expected scatter."""
    mu = E * np.exp(pred)
    dev = lambda o, m: 2 * (np.where(o > 0, o * np.log(np.maximum(o, 1e-9) / np.maximum(m, 1e-9)), 0) - (o - m))
    runs, rh = O @ RUNS, mu @ RUNS
    return np.stack([dev(O[:, 0], np.maximum(mu[:, 0], 1e-9)), dev(O[:, 1], mu[:, 1]) / phi[1] + dev(O[:, 2], mu[:, 2]) / phi[2] + dev(O[:, 3], np.maximum(mu[:, 3], 1e-9)) / phi[3],
                     (runs - rh)**2 / np.maximum((E * RUNS**2 * phi).sum(1), 1e-9)], 1)


def report(R, pred, O, E, inn, phi):
    """Loss of each method, and the model's lead with a 95% range from resampling whole players."""
    L = {k: losses(v, O, E, phi) for k, v in pred.items()}
    L = {k: np.c_[v[:, 0] + v[:, 1], v] for k, v in L.items()}
    N = len(R['y'])
    players, inv = np.unique(R['p'], return_inverse=True)
    rng = np.random.default_rng(0)
    W = np.stack([np.bincount(rng.integers(0, len(players), len(players)), minlength=len(players))[inv] for _ in range(2000)])
    out = dict(debuts=N, players=len(players), innings=int(inn.sum()), loss={}, lead={}, by={}, cover={})
    print(f'{N} debuts, {len(players)} players, {int(inn.sum())} innings; phi {np.round(phi, 2)}')
    for j, what in enumerate(('all four', 'out', 'scoring', 'runs')):
        out['loss'][what] = {k: round(float(v[:, j].mean()), 4) for k, v in L.items()}
        print(f'  {what}: ' + ', '.join(f'{k} {v:.3f}' for k, v in out['loss'][what].items()))
        for k in list(L)[:-1]:
            d = L[k][:, j] - L['model'][:, j]
            q = np.quantile(W @ d / W.sum(1), [.025, .975])
            out['lead'].setdefault(what, {})[k] = [round(float(x), 4) for x in (d.mean(), *q)]
            print(f'     lead over {k}: {d.mean():+.3f} [{q[0]:+.3f}, {q[1]:+.3f}]')
    print('  lead by target, all four | out | runs: over newcomer, regression')
    for t in range(T):
        u = R['t'] == t
        if u.any():
            out['by'][NAMES[t]] = [int(u.sum())] + [round(float((L[k][u, j] - L['model'][u, j]).mean()), 3) for j in (0, 1, 3) for k in ('newcomer', 'regression')]
            print(f'     {NAMES[t]:5s}', out['by'][NAMES[t]])
    # calibration: does the 80% range for his count hold 80% of the time?
    for j in range(M):
        mu = E[:, j] * np.exp(pred['model'][:, j])
        sd = np.sqrt(phi[j] * mu + mu**2 * (np.exp(R['var'][:, j]) - 1))
        q = (O[:, j] - mu) / np.maximum(sd, 1e-9)
        big = E[:, j] > 5
        out['cover'][MET[j]] = [int(big.sum()), round(float(np.mean(np.abs(q[big]) < 1.2816)), 3)]
        print(f'  {MET[j]}: spread of (real - said)/stated sd {q[big].std():.2f}, inside 80% range {np.mean(np.abs(q[big]) < 1.2816):.3f}, mean {q[big].mean():+.2f}, n {big.sum()}')
    # and the runs, from the three ways of scoring together
    mu = E * np.exp(pred['model'])
    sd = np.sqrt(((phi * mu + mu**2 * (np.exp(R['var']) - 1)) * RUNS**2)[:, 1:].sum(1))
    q, big = (O @ RUNS - mu @ RUNS) / np.maximum(sd, 1e-9), E.sum(1) > 60
    out['cover']['runs'] = [int(big.sum()), round(float(np.mean(np.abs(q[big]) < 1.2816)), 3)]
    print(f'  runs: inside 80% range {out["cover"]["runs"]}, spread {q[big].std():.2f}, mean {q[big].mean():+.2f}')
    miss = {k: np.abs(np.log((O[big] @ RUNS + 1) / ((E * np.exp(v))[big] @ RUNS + 1))) for k, v in pred.items()}
    out['miss'] = {k: round(100 * float(np.median(v)), 1) for k, v in miss.items()}
    print('  typical miss on runs a ball, 60+ expected events: ' + ', '.join(f'{k} {100 * np.median(v):.1f}%' for k, v in miss.items()))
    return out


if __name__ == '__main__':
    who, final = sys.argv[1], 'final' in sys.argv
    opt = dict(OPT)
    for a in sys.argv[2:]:
        if '=' in a:
            k, v = a.split('=')
            opt[k] = type(OPT[k])(float(v))
    view(next((a for a in sys.argv if a in VIEWS), 'comp'))
    print(who, VIEW, opt)
    years, stop = (range(2021, 2027), 2028) if final else (range(2012, 2021), 2021)
    R, pred, O, E, inn, phi = run(who, opt, list(years), stop)
    out = report(R, pred, O, E, inn, phi)
    if 'save' in sys.argv:                                  # one small file for each test, joined by the page builder
        import json
        f = Path(__file__).resolve().parent.parent / 'data' / 'one-cricket' / 'tests' / f'{who}-{VIEW}-{"final" if final else "early"}.json'
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(out, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
