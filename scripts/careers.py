"""The rest of a career: how many more matches, runs and wickets a man will add, year by year, in one format.

    from careers import State, Model, simulate
    m = Model(c, cut)                       # c from career_data.load; learns from years up to and including `cut` only
    m = Model(c, cut, Model(odis, cut))     # for T20Is, which are young: ODIs help say how men come, stay and go
    out = simulate(m, years=16, sims=2000)  # out['runs'][man, sim]: added after `cut`; also m, h, w, f, last (the last year he plays)

At the end of each year every man has a state: his age, how much of his side's cricket he played in each of the last three years, how long he
has been out, how much he has played, and his runs and wickets a match against the average of the day, with recent years counting for more.
Small regressions, learned from every man-year on file by then, take him one year on: is he picked at all; if so, in how many of the side's
matches; how many runs and wickets he makes, around a true level drawn once for each future; how many hundreds and five-fors are among them. Nobody is told to retire: a man who is
old, dropped or out of form is picked less and less, and one who has missed five years is taken to have finished. How many matches each side
plays is drawn from how past years differed from the years before them.
"""
from types import SimpleNamespace

import numpy as np

GONE = 5                                                            # years out of a side that is playing, after which he is finished
SET = dict(decay=.75, k=1., half=15., back=45, ridge=4.)            # chosen on cut-offs before 2010 only (scripts/careers_test.py)
FIELDS = ('m', 'runs', 'w', 'h', 'f')


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def fresh(shape):
    s = SimpleNamespace(**{k: np.zeros(shape) for k in ('s1', 's2', 's3', 'gap', 'exp', 'M', 'R', 'W', 'H', 'F', 'Md', 'Rd', 'Wd', 'Hd', 'Fd')})
    return s


def step(s, N, m, r, w, h, f, decay):
    """One year on. N: his side's matches; m, r (runs over the average man's a match), w (same), h, f: what he did."""
    on = N > 0
    share = np.minimum(m / np.maximum(N, 1), 1)
    s.s3, s.s2, s.s1 = (np.where(on, a, b) for a, b in ((s.s2, s.s3), (s.s1, s.s2), (share, s.s1)))
    s.gap = np.where(m > 0, 0, s.gap + on)
    s.exp = s.exp + 1
    for a, b, x in (('M', 'Md', m), ('R', 'Rd', r), ('W', 'Wd', w), ('H', 'Hd', h), ('F', 'Fd', f)):
        setattr(s, a, getattr(s, a) + x)
        setattr(s, b, np.where(on, getattr(s, b) * decay, getattr(s, b)) + x)


def rates(s, k):
    f = lambda x, m: np.log((x + .3 * k) / (m + k))
    return f(s.Rd, s.Md), f(s.R, s.M), f(s.Wd, s.Md), f(s.W, s.M)


def pick_x(s, age, pace, N, k):
    """What the chance of being picked, and the share of matches played, may depend on."""
    rd, rc, wd, wc = rates(s, k)
    a = (age - 28) / 5
    a33, a36, young = np.maximum(age - 33, 0) / 3, np.maximum(age - 36, 0) / 3, np.maximum(24 - age, 0) / 3
    best = np.maximum(rd - .2, wd - .2)
    bat, bowl = np.minimum(np.exp(rd), 3) - 1, np.minimum(np.exp(wd), 4) - 1
    new = s.exp <= 1
    return np.stack([np.ones_like(rd), np.log(N + 1) - 2, s.s1, s.s2 * (s.exp > 1), s.s3 * (s.exp > 2), new * 1., new * s.s1, (s.exp == 2) * 1.,
                     (s.gap == 1) * 1., (s.gap == 2) * 1., (s.gap >= 3) * 1., (s.gap == 0) * (s.s1 > .75),
                     a, a * a, a33, a36, young, a33 * s.s1, a * pace, a33 * pace, pace,
                     best, best * best, bat, bowl, bat * bat, bowl * bowl, best * s.s1, a33 * best, bat * a, bowl * a, bat * a33, bowl * a33, bat * s.s1, bowl * s.s1, np.log(s.M + 1) - 3, (np.log(s.M + 1) - 3) * a33,
                     rd - rc + 0., wd - wc + 0.], -1)


def runs_x(s, age, k):
    rd, rc, wd, wc = rates(s, k)
    a, t = (age - 28) / 5, 1 / (1 + s.Md / 6)
    return np.stack([np.ones_like(rd), rd, rc, rd * t, t, wd, wd * t, a, a * a, np.maximum(age - 34, 0) / 3, np.maximum(rd, 0), s.s1], -1)


def wkts_x(s, age, k):
    rd, rc, wd, wc = rates(s, k)
    a, t = (age - 28) / 5, 1 / (1 + s.Md / 6)
    return np.stack([np.ones_like(rd), wd, wc, wd * t, t, rd, rd * t, a, a * a, np.maximum(age - 34, 0) / 3, np.maximum(wd, 0), s.s1], -1)


def ahead(x, age, j, own, new):
    """The same, `j` more years on: skill lasts, but fades with age and a little towards the average man's."""
    a = (age - 28) / 5
    j = np.broadcast_to(j / 5., a.shape)
    return np.concatenate([x, np.stack([j, j * a, j * np.maximum(age - 32, 0) / 3, j * own, j * own * own, j * new], -1)], -1)


def big_x(big, small, m, own, own_small, level):
    """Hundreds given runs (or five-fors given wickets): how high his runs a match were, and how often his runs have come in hundreds."""
    rate = np.log((small + .1 * level) / (m * level))
    habit = np.log((own + 1.) / (own_small / level * big + 1.))
    return np.stack([np.ones_like(rate), rate, rate * rate, habit, np.log(m)], -1)


def logit_fit(X, y, n, wt, ridge, rounds=40):
    b, pen = np.zeros(X.shape[1]), ridge * np.eye(X.shape[1])
    pen[0, 0] = 1e-6
    for _ in range(rounds):
        p = sigmoid(X @ b)
        g, h = X.T @ (wt * (y - n * p)) - pen @ b, (X * (wt * n * p * (1 - p) + 1e-9)[:, None]).T @ X + pen
        d = np.linalg.solve(h, g)
        b += d
        if np.abs(d).max() < 1e-6:
            break
    return b


def log_fit(X, y, off, wt, ridge, rounds=60, start=True):
    b, pen = np.zeros(X.shape[1]), ridge * np.eye(X.shape[1])
    if start:
        pen[0, 0] = 1e-6
        b[0] = np.log((wt * y).sum() / (wt * off).sum())
    for _ in range(rounds):
        mu = off * np.exp(np.clip(X @ b, -12, 6))
        g, h = X.T @ (wt * (y - mu)) - pen @ b, (X * (wt * mu)[:, None]).T @ X + pen
        d = np.linalg.solve(h, g)
        b += d * min(1, 1 / np.abs(d).max())
        if np.abs(d).max() < 1e-6:
            break
    return b


def lasting(e, who, t):
    """Of the gap between forecast and fact, the part that stays with a man: mean product of his gaps in two different years, by matches so far."""
    key = who * 1000 + t
    o = np.argsort(key, kind='stable')
    key, e = key[o], e[o]
    k, start = np.unique(key, return_index=True)
    tot, sq, n = np.add.reduceat(e, start), np.add.reduceat(e * e, start), np.diff(np.append(start, len(e)))
    ok = n > 1
    return o[start][ok], ((tot ** 2 - sq) / np.maximum(n * (n - 1), 1))[ok], n[ok]


def spread(y, mu, m, wt, count, keep):
    """(a, t) with variance = mu² (a / m + t), plus mu for counts: how far a year falls from its forecast, by how many matches it had."""
    e = (((y - mu) ** 2 - (mu if count else 0)) / mu ** 2)[keep]
    X = np.stack([1 / m, np.ones_like(m)], 1)[keep]
    w = wt[keep] / (1 / m[keep] + .1) ** 2
    a = np.linalg.solve((X * w[:, None]).T @ X, X.T @ (w * e))
    if a[1] < .005:
        a = np.array([(w * X[:, 0] * (e - .005)).sum() / (w * X[:, 0] ** 2).sum(), .005])
    return np.maximum(a, [.02, .005])


class Model:
    def __init__(self, c, cut, extra=None, lend=1., **kw):
        self.c, self.cut, self.set = c, cut, SimpleNamespace(**{**SET, **kw})
        q = self.set
        E = cut - c.y0 + 1                                          # years on file by then
        Y = {k: v[:, :E] for k, v in c.y.items()}
        n = c.n[:, :E]
        P = len(c.names)
        smooth = lambda x: np.array([x[:, max(0, i - 4):i + 1].sum() for i in range(E)])
        def held(x, y):                                             # carried over the war years, when nobody played
            out = np.where(y > 0, x / np.maximum(y, 1e-9), 0)
            for i in range(1, E):
                out[i] = out[i] or out[i - 1]
            return out
        self.er, self.ew = held(smooth(Y['runs']), smooth(Y['m'])), held(smooth(Y['w']), smooth(Y['m']))   # the average man's runs and wickets a match, last five years
        self.mr, self.mw = held(smooth(Y['h']), smooth(Y['runs']) / self.er), held(smooth(Y['f']), smooth(Y['w']) / self.ew)
        pace = np.array([float('fast' in x.lower() or 'medium' in x.lower()) for x in c.style])
        debut = np.where(Y['m'].any(1), np.argmax(Y['m'] > 0, 1), 9999)
        ages = c.y0 + debut + .5 - c.born
        self.debuts = ages[np.isfinite(ages) & (ages > 15) & (ages < 42) & (debut < E) & (debut > E - 40)]
        s, states = fresh(P), []
        rows = {k: [] for k in ('x', 'play', 'N', 'm', 'rx', 'r', 'wx', 'w', 'hx', 'h', 'fx', 'f', 'wt', 'capr', 'capw')}
        for i in range(E):
            t = c.team[:, i]
            N = np.where(t >= 0, n[np.maximum(t, 0), i], 0)
            m, r, w, h, f = (Y[k][:, i] for k in FIELDS)
            N = np.maximum(N, m)
            r, w = r / self.er[i], w / self.ew[i]
            go = (debut < i) & (s.gap < GONE) & np.isfinite(c.born) & (t >= 0) & (N > 0)
            if go.any() and i > max(E - 1 - q.back, 2):
                g = SimpleNamespace(**{k: v[go] for k, v in vars(s).items()})
                states.append((i, np.where(go)[0], g))
                age = c.y0 + i + .5 - c.born[go]
                rows['x'].append(pick_x(g, age, pace[go], N[go], q.k)), rows['rx'].append(runs_x(g, age, q.k)), rows['wx'].append(wkts_x(g, age, q.k))
                mm = np.maximum(m[go], 1)
                rows['hx'].append(big_x(self.mr[i], Y['runs'][go, i], mm, g.H, g.R * self.er[i], self.er[i]))
                rows['fx'].append(big_x(self.mw[i], Y['w'][go, i], mm, g.F, g.W * self.ew[i], self.ew[i]))
                for k, v in (('play', m > 0), ('N', N), ('m', m), ('r', r), ('w', w), ('h', h), ('f', f), ('capr', Y['runs'][:, i] // 100), ('capw', Y['w'][:, i] // 5)):
                    rows[k].append(v[go])
                rows['wt'].append(np.full(go.sum(), .5 ** ((E - 1 - i) / q.half)))
            seen = debut <= i
            old = SimpleNamespace(**{k: v.copy() for k, v in vars(s).items()})
            step(s, N, m, r, w, h, f, q.decay)
            for k in vars(s):
                setattr(s, k, np.where(seen, getattr(s, k), getattr(old, k)))
        d = {k: np.concatenate(v).astype(float) for k, v in rows.items()}
        self.rows = d
        wt, on = d['wt'], d['m'] > 0
        z = {k: d[k] for k in ('x', 'play', 'm', 'N', 'wt')}
        if extra is not None:                                       # a young format borrows from an older one how men come, stay and go
            z = {k: np.concatenate([v, extra.rows[k] * (lend if k == 'wt' else 1)]) for k, v in z.items()}
        self.b_play = logit_fit(z['x'], z['play'], np.ones(len(z['wt'])), z['wt'], q.ridge)
        k = (z['m'] > 0) & (z['N'] > 1)
        self.b_share = logit_fit(z['x'][k], z['m'][k] - 1, z['N'][k] - 1, z['wt'][k] / (1 + (z['N'][k] - 1) * .25), q.ridge)
        k = on & (d['N'] > 1)
        mu, nn = sigmoid(d['x'][k] @ self.b_share), d['N'][k] - 1
        z = ((d['m'][k] - 1 - nn * mu) ** 2 / (nn * mu * (1 - mu)) - 1)            # beta-binomial: 1 + (n - 1) rho
        big = nn >= 3
        self.rho = float(np.clip((wt[k] * z)[big].sum() / (wt[k] * (nn - 1))[big].sum(), .02, .9))
        m = d['m'][on]
        can = on & (d['capr'] > 0)
        self.b_h = log_fit(d['hx'][can], d['h'][can], d['capr'][can], wt[can], q.ridge)
        can = on & (d['capw'] > 0)
        self.b_f = log_fit(d['fx'][can], d['f'][can], d['capw'][can], wt[can], q.ridge)
        self.skill(states, Y, n, c, debut, E)
        self.s, self.pace = s, pace
        self.team = c.team[:, E - 1]
        self.active = (debut < E) & (Y['m'][:, -2:].sum(1) > 0) & (self.team >= 0)
        self.level, self.shock = self.volume(n)
        self.E, self.Y = E, Y

    def skill(self, states, Y, n, c, debut, E, far=8):
        """Runs and wickets a match up to `far` years on, given the state now; how far a man's true level may be from that; how far one year strays."""
        q = self.set
        got = {k: [] for k in ('rx', 'wx', 'r', 'w', 'm', 'wt', 'who', 't', 'M', 'j')}
        for i, who, g in states:
            for j in range(min(far, E - i)):
                m = Y['m'][who, i + j]
                on = m > 0
                h = SimpleNamespace(**{k: v[on] for k, v in vars(g).items()})
                age = c.y0 + i + .5 - c.born[who[on]]
                rx, wx = runs_x(h, age, q.k), wkts_x(h, age, q.k)
                got['rx'].append(ahead(rx, age, j, rx[:, 1], rx[:, 4])), got['wx'].append(ahead(wx, age, j, wx[:, 1], wx[:, 4]))
                got['r'].append(Y['runs'][who[on], i + j] / self.er[i + j]), got['w'].append(Y['w'][who[on], i + j] / self.ew[i + j])
                got['m'].append(m[on]), got['who'].append(who[on]), got['t'].append(np.full(on.sum(), i)), got['M'].append(h.Md)
                got['wt'].append(np.full(on.sum(), .5 ** ((E - 1 - i - j) / q.half))), got['j'].append(np.full(on.sum(), j))
        d = {k: np.concatenate(v) for k, v in got.items()}
        for k, x, level, floor in (('r', 'rx', self.er[-1], -.7), ('w', 'wx', self.ew[-1], -.5)):
            now, base = d['j'] == 0, d[x].shape[1] - 6               # the next year first, by itself; then what more years change
            b = log_fit(d[x][now, :base], d[k][now], d['m'][now], d['wt'][now], q.ridge)
            off = d['m'] * np.exp(np.clip(d[x][:, :base] @ b, -12, 6))
            b = np.concatenate([b, log_fit(d[x][~now, base:], d[k][~now], off[~now], d['wt'][~now], q.ridge, start=False)])
            mu = d['m'] * np.exp(d[x] @ b)
            keep = d[x][:, 1] > floor
            first, cross, num = lasting(d[k][keep] / mu[keep] - 1, d['who'][keep], d['t'][keep])
            Z = np.stack([np.ones(len(first)), 1 / (1 + d['M'][keep][first] / 6)], 1)
            w = d['wt'][keep][first] * num
            stay = np.linalg.solve((Z * w[:, None]).T @ Z, Z.T @ (w * cross))
            if stay.min() < 0:
                stay = np.array([(w * cross).sum() / w.sum(), 0]) if stay[1] < 0 else np.array([.01, (w * Z[:, 1] * (cross - .01)).sum() / (w * Z[:, 1] ** 2).sum()])
            total = spread(d[k] * level, mu * level, d['m'], d['wt'], k == 'w', keep)
            mean = (d['wt'][keep] * (stay[0] + stay[1] / (1 + d['M'][keep] / 6))).sum() / d['wt'][keep].sum()
            total[1] = max(total[1] - mean, .005)
            setattr(self, 'b_' + k, b), setattr(self, 'v_' + k, total), setattr(self, 'stay_' + k, np.maximum(stay, 0))

    def volume(self, n):
        """How many matches each side plays: a level (recent years count for more) and how far each past year fell from the level before it."""
        full = np.where(self.c.full)[0]
        L, shock = np.zeros(len(n)), []
        w = np.zeros(len(n))
        for i in range(n.shape[1]):
            if i >= n.shape[1] - 25:
                ok = [t for t in full if w[t] > 2 and L[t] / w[t] >= 1]
                if len(ok) >= 4:
                    shock.append(np.array([n[t, i] / (L[t] / w[t]) for t in ok]))
            began = n[:, :i + 1].any(1)
            L, w = np.where(began, L * .7 + n[:, i], 0), np.where(began, w * .7 + 1, 0)
        flat = np.mean(np.concatenate(shock))
        return L / np.maximum(w, 1e-9), [x / flat for x in shock]


def simulate(m, years, sims=1000, seed=1, who=None):
    """What each man in `who` (default: everyone who played in the last two years) adds after the cut-off, in `sims` futures."""
    c, q, rng = m.c, m.set, np.random.default_rng(seed)
    who = np.where(m.active)[0] if who is None else np.asarray(who)
    shape = (len(who), sims)
    s = SimpleNamespace(**{k: np.broadcast_to(v[who][:, None], shape).copy() for k, v in vars(m.s).items()})
    pace = np.broadcast_to(m.pace[who][:, None], shape)
    age = np.broadcast_to((m.cut + .5 - c.born[who])[:, None], shape).copy()
    none = ~np.isfinite(c.born[who])
    if none.any():                                                  # age not on file: drawn from ages at debut
        age[none] = rng.choice(m.debuts, (none.sum(), sims)) + s.exp[none] - 1
    L = np.broadcast_to(m.level[:, None], (len(c.teams), sims)).copy()
    er, ew = m.er[-1], m.ew[-1]
    a0 = age + 1
    r0, w0 = runs_x(s, a0, q.k), wkts_x(s, a0, q.k)
    own = 1 / (1 + s.Md / 6)
    draw = lambda v: rng.gamma(1 / (v[0] + v[1] * own + 1e-4), v[0] + v[1] * own + 1e-4)
    true_r, true_w = draw(m.stay_r), draw(m.stay_w)                 # his true level against the forecast, the same all through one future
    out = {k: np.zeros(shape) for k in FIELDS}
    out['last'] = np.zeros(shape)
    path = {k: [] for k in ('m', 'runs', 'w')}
    for i in range(years):
        age += 1
        pick = rng.integers(len(m.shock), size=sims)
        N = np.empty_like(L)
        for j, sh in enumerate(m.shock):
            g = pick == j
            N[:, g] = L[:, g] * rng.choice(sh, (len(L), g.sum()))
        N = np.floor(np.minimum(N, 80) + rng.random(N.shape))
        L = L + (N - L) * .3
        n = N[m.team[who]]
        x = pick_x(s, age, pace, n, q.k)
        play = (rng.random(shape) < sigmoid(x @ m.b_play)) & (n > 0) & (s.gap < GONE)
        mu = np.clip(sigmoid(x @ m.b_share), .002, .998)
        ab = (1 - m.rho) / m.rho
        p = rng.beta(mu * ab, (1 - mu) * ab)
        k = np.where(play, 1 + rng.binomial(np.maximum(n - 1, 0).astype(int), p), 0)
        one = np.maximum(k, 1)
        mr = one * np.exp(np.clip(ahead(r0, a0, min(i, 12), r0[..., 1], r0[..., 4]) @ m.b_r, -8, 1.2)) * true_r
        mw = one * np.exp(np.clip(ahead(w0, a0, min(i, 12), w0[..., 1], w0[..., 4]) @ m.b_w, -8, 1.6)) * ew * true_w
        vr, vw = m.v_r[0] / one + m.v_r[1], m.v_w[0] / one + m.v_w[1]
        r = np.where(play, np.round(rng.gamma(1 / vr, mr * vr) * er), 0)
        w = np.where(play, rng.poisson(rng.gamma(1 / vw, mw * vw)), 0)
        h = big(rng, r, 100, big_x(m.mr[-1], r, one, s.H, s.R * er, er), m.b_h)
        f = big(rng, w, 5, big_x(m.mw[-1], w, one, s.F, s.W * ew, ew), m.b_f)
        step(s, n, k, r / er, w / ew, h, f, q.decay)
        for a, b in zip(FIELDS, (k, r, w, h, f)):
            out[a] += b
        out['last'] = np.where(k > 0, m.cut + 1 + i, out['last'])
        for a, b in (('m', k), ('runs', r), ('w', w)):
            path[a].append(b)
    out['who'], out['path'] = who, {k: np.stack(v) for k, v in path.items()}
    return out


def big(rng, small, unit, x, b):
    cap = small // unit
    return np.minimum(rng.poisson(cap * np.exp(np.clip(x @ b, -8, 1))), cap)
